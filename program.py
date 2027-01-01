"""Index a folder of documents and answer a file of search queries with BM25.

Usage: python program.py data/ (SPEC.md describes the input, the rules and the output)

The documents are divided among PROCESSES processes, this one and forks of it. Each of them runs
work_on_part() on its own documents. Where a step needs to know something about all documents,
work_on_part() yields what it knows, and gets back what main() made of all the parts.
"""

import gc
import os
import sys
import unicodedata

# The C functions behind collections.Counter and json. Using them directly saves the import of
# collections, json and re, which would take longer than many a step of this program.
from _collections import _count_elements as count_into
from _json import make_scanner
from bisect import bisect_left, bisect_right
from datetime import date
from itertools import compress
from marshal import dumps, loads
from math import log

lazy import re

WORD = r"[^\W_]+(?:['’][^\W_]+)*"
STOPWORDS = frozenset(
    """a about all also an and are as at be been but by can could do for from had has have he her
    his if in into is it it's its more no not of on one only or other our she so some such than that
    the their them then there these they this to was we were what when which who will with would
    you your""".split()
)
# The first ending that fits is replaced, if at least MIN_STEM letters stay in front of it.
ENDINGS = {"'s": "", "ies": "y", "ings": "", "ing": "", "ed": "", "ss": "ss", "s": ""}
ENDINGS_BY_LETTER = {
    letter: [item for item in ENDINGS.items() if item[0][-1] == letter]
    for letter in {ending[-1] for ending in ENDINGS}
}
MIN_STEM = 3
PUNCTUATION = ".,;:!?\"'()[]-"

K1, B = 1.2, 0.75
TITLE_WEIGHT = 3
RESULTS_PER_QUERY = 5
TERMS_PER_YEAR = 5
ROWS_PER_TABLE = 10
EXCERPT_WORDS = 24
LEAD_WORDS = 4
PROCESSES = 4
FIRST_SHARE = 0.85  # Part 0 is smaller than the others, as its process also combines the results.


def fold(text: str) -> str:
    """Return the text in lower case and without accents."""
    if text.isascii():
        return text.lower()
    decomposed = unicodedata.normalize("NFKD", text.casefold().replace("’", "'"))
    return "".join([char for char in decomposed if not unicodedata.combining(char)])


def stem(word: str) -> str:
    for ending, replacement in ENDINGS_BY_LETTER.get(word[-1:], ()):
        if word.endswith(ending) and len(word) - len(ending) >= MIN_STEM:
            return word.removesuffix(ending) + replacement
    return word


def trim(token: str) -> str:
    """Return the token without everything in front of its first and after its last letter."""
    token = token.strip(PUNCTUATION)
    start, stop = 0, len(token)
    while start < stop and not token[start].isalnum():
        start += 1
    while start < stop and not token[stop - 1].isalnum():
        stop -= 1
    return token[start:stop]


class TermTable(dict[str, str | None]):
    """The term for each token seen so far, or None for a stop word.

    A token is a piece of text between spaces. Nearly all of them hold exactly one word. The others,
    such as "x-ray" or "--", are collected in `irregular`, and their entry means nothing.
    """

    def __init__(self) -> None:
        super().__init__(dict.fromkeys(STOPWORDS))
        self.irregular: set[str] = set()

    def __missing__(self, token: str) -> str | None:
        word = token.strip(PUNCTUATION)
        if word.isascii() and word.isalnum():
            folded = word.lower()
            # Another spelling of the word is often there already.
            term = self[folded] if folded != token else stem(folded)
        else:
            word = trim(token)
            if all([part.isalnum() for part in word.replace("’", "'").split("'")]):
                folded = fold(word)
                term = None if folded in STOPWORDS else stem(folded)
            else:
                self.irregular.add(token)
                term = None
        self[token] = term
        return term


TERMS = TermTable()


def look_up(tokens: list[str]) -> list[str | None] | None:
    """Return the term of each token, or None if not every token holds exactly one word."""
    terms = list(map(TERMS.__getitem__, tokens))
    if TERMS.irregular and not TERMS.irregular.isdisjoint(tokens):
        return None
    return terms


def cut_at_words(text: str) -> list[str]:
    """Cut the text in front of each word but the first, so that each piece holds one word."""
    starts = [match.start() for match in re.finditer(WORD, text)]
    if not starts:
        return []
    return [text[a:b] for a, b in zip([0, *starts[1:]], [*starts[1:], len(text)], strict=True)]


def look_up_words(text: str) -> list[str | None]:
    """Return the term of each word of any text, more slowly."""
    return look_up(cut_at_words(text)) or []


def extract_terms(text: str) -> list[str]:
    terms = look_up(text.split())
    if terms is None:
        terms = look_up_words(text)
    return [term for term in terms if term is not None]


def clean(value: object) -> str:
    """Return a text field in composed form and on one line, or "" if it isn't text."""
    return " ".join(unicodedata.normalize("NFC", value).split()) if isinstance(value, str) else ""


def parse_date(value: object) -> date | None:
    try:
        return date.fromisoformat(clean(value))
    except ValueError:
        return None


class Document:
    """A document with the terms of its text and, once it is counted, how often it has each term.

    The tokens of the text aren't kept, because few texts are ever shown and making the tokens
    again costs less than the memory for all of them.
    """

    __slots__ = (
        *("author", "composed_text", "date", "frequencies"),
        *("id", "length", "regular", "terms", "title"),
    )

    def __init__(self, id: str, title: str, author: str, date: date | None, text: object) -> None:
        self.id = id
        self.title = title
        self.author = author
        self.date = date
        self.composed_text = unicodedata.normalize("NFC", text) if isinstance(text, str) else ""
        terms = look_up(self.composed_text.split())
        self.regular = terms is not None  # Whether each token holds exactly one word.
        self.terms = look_up_words(self.composed_text) if terms is None else terms

    @property
    def text(self) -> str:
        return " ".join(self.composed_text.split())

    def count_terms(self) -> None:
        self.frequencies: dict[str, int] = {}
        count_into(self.frequencies, self.terms)
        self.length = len(self.terms) - self.frequencies.pop(None, 0)
        for term in extract_terms(self.title):
            self.frequencies[term] = self.frequencies.get(term, 0) + TITLE_WEIGHT
            self.length += TITLE_WEIGHT

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Document) and all(
            [
                getattr(self, name) == getattr(other, name)
                for name in ("id", "title", "author", "date", "text")
            ]
        )

    __hash__ = None


class Query:
    __slots__ = ("author", "earliest", "id", "latest", "terms", "text")

    def __init__(self, record: dict[str, object]) -> None:
        self.id = clean(record.get("id"))
        self.text = clean(record.get("text"))
        self.terms = list(dict.fromkeys(extract_terms(self.text)))
        self.author = fold(clean(record.get("author")))
        self.earliest = parse_date(record.get("from"))
        self.latest = parse_date(record.get("to"))


def parse_document(record: dict[str, object]) -> Document | None:
    document = Document(
        clean(record.get("id")),
        clean(record.get("title")),
        clean(record.get("author")),
        parse_date(record.get("date")),
        record.get("text"),
    )
    has_text = document.terms or document.text  # There are no terms in "?!".
    return document if document.id and has_text else None


def parse_query(record: dict[str, object]) -> Query | None:
    query = Query(record)
    return query if query.id and query.text else None


class JsonOptions:
    """What json.JSONDecoder would pass to its scanner. Numbers are never used here."""

    strict = True
    object_hook = object_pairs_hook = array_hook = None
    parse_float = parse_int = parse_constant = float


scan_json = make_scanner(JsonOptions)


def parse_line(line: str) -> dict[str, object]:
    """Return the JSON object on a line, or an empty one if the line holds no object."""
    line = line.strip(" \t\n\r")
    # The test of both ends keeps most broken lines from the slow way through an exception.
    if line.startswith("{") and line.endswith("}"):
        try:
            record, end = scan_json(line, 0)
        except (ValueError, StopIteration):
            return {}
        if end == len(line):
            return record
    return {}


def read_records(path: str | os.PathLike[str], start: int = 0, stop: int | None = None):
    """Yield the object on each line of a file, or an empty one if the line holds no object.

    With start and stop, yield only the lines that begin in this range of bytes.
    """
    with open(path, "rb") as file:
        if start > 0:
            file.seek(start - 1)
            file.readline()
            start = file.tell()
        if stop is None:
            data = file.read()
        elif start < stop:
            data = file.read(stop - start)
            if not data.endswith(b"\n"):
                data += file.readline()
        else:
            return
    text = data.decode("utf-8")
    if "\r" in text:
        text = text.replace("\r\n", "\n").replace("\r", "\n")
    for line in text.split("\n"):
        if line and not line.isspace():
            yield parse_line(line)


def divide_files(folder: str | os.PathLike[str], part: int, parts: int):
    """Yield path, start and stop for the files and ranges of bytes that belong to one part."""
    try:
        names = sorted([name for name in os.listdir(folder) if name.endswith(".jsonl")])
    except FileNotFoundError:
        return
    paths = [os.path.join(folder, name) for name in names]
    sizes = [os.path.getsize(path) for path in paths]
    unit = sum(sizes) / (parts - 1 + FIRST_SHARE)
    first = int(unit * (part - 1 + FIRST_SHARE)) if part > 0 else 0
    last = int(unit * (part + FIRST_SHARE)) if part < parts - 1 else sum(sizes)
    offset = 0
    for path, size in zip(paths, sizes, strict=True):
        start, stop = max(first - offset, 0), min(last - offset, size)
        if start < stop:
            yield path, start, stop
        offset += size


class Index:
    """The documents in the order in which equal scores are shown, and what is known of their terms.

    If the index holds only a part of the collection, use_totals() has to be called before a search.
    """

    def __init__(self, documents: list[Document]) -> None:
        documents.sort(key=lambda document: document.id)
        documents.sort(key=day_number, reverse=True)
        self.documents = documents
        self.document_counts: dict[str, int] = {}
        for document in documents:
            document.count_terms()
            count_into(self.document_counts, document.frequencies)
        self.size = len(documents)
        self.total_length = sum([document.length for document in documents])
        # The following are filled when a search needs them. Documents are known by their number.
        self.average_length = 0.0
        self.rarities: dict[str, float] = {}
        self.lanes: dict[str, int] = {}  # See add_lanes().
        self.numbers_by_author: dict[str, set[int]] = {}

    def remove(self, ids: set[str]) -> None:
        """Remove the documents with these ids. This has to happen before the first search."""
        for document in self.documents:
            if document.id in ids:
                self.size -= 1
                self.total_length -= document.length
                for term in document.frequencies:
                    self.document_counts[term] -= 1
                    if not self.document_counts[term]:
                        del self.document_counts[term]
        self.documents = [document for document in self.documents if document.id not in ids]

    def use_totals(self, size: int, total_length: int, document_counts: dict[str, int]) -> None:
        """Let the scores be those for a larger collection of which this is a part."""
        self.size, self.total_length = size, total_length
        self.document_counts = document_counts

    def add_lanes(self, wanted: set[str]) -> None:
        """Prepare the terms for a search.

        For each term, `lanes` gets one large integer with 16 bits for each document. They hold 0
        if the document doesn't have the term, and else the part of the BM25 score that depends on
        the document, as a number from 1 to 255. So one multiplication and one addition of such
        integers adds the scores of a term to those of all documents.
        """
        self.average_length = self.total_length / self.size if self.size else 0.0
        lanes = {term: bytearray(2 * len(self.documents)) for term in wanted}
        for number, document in enumerate(self.documents):
            frequencies = document.frequencies
            found = wanted.intersection(frequencies)
            if found:
                length_part = self.length_part(document)
                position = 2 * number
                level_of_one = int(255 / (1 + length_part)) + 1
                for term in found:
                    frequency = frequencies[term]
                    lanes[term][position] = (
                        level_of_one
                        if frequency == 1
                        else int(255 * frequency / (frequency + length_part)) + 1
                    )
        for term in wanted:
            count = self.document_counts.get(term, 0)
            self.rarities[term] = log(1 + (self.size - count + 0.5) / (count + 0.5))
            self.lanes[term] = int.from_bytes(lanes[term], "little")

    def length_part(self, document: Document) -> float:
        return K1 * (1 - B + B * document.length / self.average_length)

    def score(self, document: Document, weights: list[tuple[str, float]]) -> float:
        """Return the BM25 score of the document for terms with their rarities."""
        length_part = self.length_part(document)
        frequencies = document.frequencies
        total = 0.0
        for term, rarity in weights:
            if term in frequencies:
                frequency = frequencies[term]
                total += rarity * frequency * (K1 + 1) / (frequency + length_part)
        return total

    def numbers_that_pass(self, query: Query) -> range | list[int]:
        """Return the numbers of the documents that pass the filters."""
        documents = self.documents
        start, stop = 0, len(documents)
        if query.earliest or query.latest:
            # The newest documents come first, and those without a date (day 0) last.
            latest = query.latest.toordinal() if query.latest else date.max.toordinal()
            earliest = query.earliest.toordinal() if query.earliest else 1
            start = bisect_left(documents, -latest, key=lambda d: -day_number(d))
            stop = bisect_right(documents, -earliest, key=lambda d: -day_number(d))
        in_time = range(start, stop)
        if not query.author:
            return in_time
        if not self.numbers_by_author:
            folded: dict[str, str] = {}
            for number, document in enumerate(documents):
                author = document.author
                if author not in folded:
                    folded[author] = fold(author)
                self.numbers_by_author.setdefault(folded[author], set()).add(number)
        numbers = self.numbers_by_author.get(query.author, set())
        return [number for number in numbers if number in in_time]


def day_number(document: Document) -> int:
    return document.date.toordinal() if document.date else 0


def build_index(
    folder: str | os.PathLike[str], part: int = 0, parts: int = 1
) -> tuple[Index, dict[str, int]]:
    """Index the documents of a folder, or a part of them, and count the records left out."""
    documents, left_out = read_documents(folder, part, parts)
    return Index(documents), left_out


def read_documents(
    folder: str | os.PathLike[str], part: int, parts: int
) -> tuple[list[Document], dict[str, int]]:
    """Read a part of the documents, and count the records left out."""
    documents: dict[str, Document] = {}
    malformed = valid = 0
    for path, start, stop in divide_files(folder, part, parts):
        for record in read_records(path, start, stop):
            document = parse_document(record)
            if document is None:
                malformed += 1
            else:
                valid += 1
                documents.setdefault(document.id, document)
    left_out = {"malformed": malformed, "duplicate": valid - len(documents)}
    return list(documents.values()), left_out


def select_lanes(index: Index, lanes: int, numbers: range | list[int], offset: int) -> bytes:
    """Return the lower (offset 0) or upper (1) 8 bits of the lanes of these documents."""
    data = lanes.to_bytes(2 * len(index.documents), "little")
    if isinstance(numbers, range):
        return data[2 * numbers.start + offset : 2 * numbers.stop : 2]
    return bytes([data[2 * number + offset] for number in numbers])


def find_matches(index: Index, query: Query) -> tuple[range | list[int], bytes, int]:
    """Return the numbers of the documents that pass the filters, and which of them match.

    The second value has a byte for each of them, which is 0 if the document has none of the terms.
    The third one is the number of matches.
    """
    missing = {term for term in query.terms if term not in index.lanes}
    if missing:
        index.add_lanes(missing)
    found = 0
    for term in query.terms:
        found |= index.lanes[term]
    numbers = index.numbers_that_pass(query)
    flags = select_lanes(index, found, numbers, 0)
    return numbers, flags, len(flags) - flags.count(0)


def find_promising(
    index: Index, terms: list[str], numbers: range | list[int], limit: int
) -> list[int] | None:
    """Return the documents that can be among the best, and a few more, or None if it fails.

    The levels below are the scores as a number from 0 to 255, where 255 stands for the highest
    that is possible with these terms. Rounding makes a level too high by less than 2, or too low
    by less than 1 for each term and 1 more.
    """
    all_rarities = sum([index.rarities[term] for term in terms])
    lanes = 0
    for term in terms:
        lanes += index.lanes[term] * int(255 * index.rarities[term] / all_rarities)
    levels = select_lanes(index, lanes, numbers, 1)
    for bound in (128, 96, 64, 32):  # Sort only the highest levels, if there are enough.
        high = levels.translate(None, ALL_BYTES[:bound])
        if len(high) >= limit:
            lowest = sorted(high)[-limit] - len(terms) - 3
            if lowest > 0:
                return list(compress(numbers, levels.translate(AT_LEAST[lowest])))
    return None


ALL_BYTES = bytes(range(256))
# For each level, a table for bytes.translate() that turns it and all higher ones into 1.
AT_LEAST = [bytes(level) + b"\x01" * (256 - level) for level in range(256)]


class Matches(list[tuple[Document, float]]):
    """Matching documents with their scores, the best first, and the number of all matches."""

    total = 0


def search(index: Index, query: Query, limit: int | None = None) -> Matches:
    """Return all documents that match the query, or only the best of them."""
    numbers, flags, total = find_matches(index, query)
    candidates = None
    if limit is not None and total > 2 * limit:
        candidates = find_promising(index, query.terms, numbers, limit)
    if candidates is None:
        candidates = compress(numbers, flags)
    documents = index.documents
    weights = [(term, index.rarities[term]) for term in query.terms]
    ranked = sorted([(-round(index.score(documents[n], weights), 6), n) for n in candidates])
    matches = Matches([(documents[number], -score) for score, number in ranked[:limit]])
    matches.total = total
    return matches


def find_best_window(terms: list[str | None], wanted: set[str]) -> int:
    """Return the first word of the excerpt with the most different, then the most, wanted terms."""
    hits = [position for position, term in enumerate(terms) if term in wanted]
    last_start = max(0, len(terms) - EXCERPT_WORDS)
    best_start, best_different, best_count = 0, 0, 0
    first = after = 0  # The hits in the window are hits[first:after].
    for position in hits:
        start = min(max(0, position - LEAD_WORDS), last_start)
        while hits[first] < start:
            first += 1
        while after < len(hits) and hits[after] < start + EXCERPT_WORDS:
            after += 1
        count = after - first
        if count >= best_different:
            different = len({terms[hit] for hit in hits[first:after]})
            if (different, count) > (best_different, best_count):
                best_start, best_different, best_count = start, different, count
    return best_start


def make_excerpt(text: str, wanted: set[str], terms: list[str | None] | None = None) -> str:
    """Return the best part of the text on one line, with the wanted words in square brackets.

    If each token of the text holds exactly one word, their terms can be passed.
    """
    pieces, separator = None, " "
    if terms is None:
        pieces = text.split(" ")
        terms = look_up(pieces)
        if terms is None:
            pieces, separator = cut_at_words(text), ""
            terms = look_up(pieces)
    if not terms:
        return "(no words)"
    start = find_best_window(terms, wanted)
    stop = min(start + EXCERPT_WORDS, len(terms))
    shown = (text.split(None, stop) if pieces is None else pieces)[start:stop]
    first, last = trim(shown[0]), trim(shown[-1])
    shown[0] = shown[0][shown[0].index(first) :]
    shown[-1] = shown[-1][: shown[-1].rindex(last) + len(last)]
    for place, term in enumerate(terms[start:stop]):
        if term in wanted:
            word = trim(shown[place])
            shown[place] = shown[place].replace(word, f"[{word}]", 1)
    return ("… " if start > 0 else "") + separator.join(shown) + (" …" if stop < len(terms) else "")


def describe_match(document: Document, score: float, wanted: set[str]) -> str:
    """Return the lines of the report for one match, without its rank."""
    title, author = document.title or "(untitled)", document.author or "(unknown)"
    day = document.date.isoformat() if document.date else "no date"
    if document.regular:
        excerpt = make_excerpt(document.composed_text, wanted, document.terms)
    else:
        excerpt = make_excerpt(document.text, wanted)
    return f"{score:.4f} {document.id} | {title} | {author} | {day}\n     {excerpt}"


def most_common(counts: dict[str, int], limit: int) -> list[tuple[str, int]]:
    """Return the highest counts, with equal counts in alphabetical order."""
    if len(counts) > limit:
        lowest = sorted(counts.values())[-limit]
        counts = {name: count for name, count in counts.items() if count >= lowest}
    return sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:limit]


def add_up(tables: list[dict[str, int]]) -> dict[str, int]:
    total: dict[str, int] = {}
    for table in tables:
        for name, count in table.items():
            total[name] = total.get(name, 0) + count
    return total


# The tables of terms show only the highest counts. To find them without sending all counts of all
# processes around, each process first sends its own highest. From their sums follows a count that
# the last row has at least. A term that reaches it in total reaches a PROCESSES-th of it in one
# process or more, so then only such terms are candidates, whose exact counts are added up.
# A table is known by its year, and the one for the documents of each term by DOCUMENT_COUNTS.
DOCUMENT_COUNTS = ""


def rows_of(table: str) -> int:
    return ROWS_PER_TABLE if table == DOCUMENT_COUNTS else TERMS_PER_YEAR


def count_terms_by_year(index: Index) -> tuple[dict[str, dict[str, int]], dict[str, int]]:
    """Return the frequencies of the terms in the texts of each year, and their totals."""
    tables: dict[str, dict[str, int]] = {}
    for document in index.documents:
        year = str(document.date.year) if document.date else "no date"
        count_into(tables.setdefault(year, {}), document.terms)
    for counts in tables.values():
        counts.pop(None, None)
    return tables, {year: sum(counts.values()) for year, counts in tables.items()}


def work_on_part(folder: str, queries: list[Query], part: int):
    """Do the work for a part of the documents, as a generator.

    What it yields and gets back is described at the top of this file.
    """
    index, left_out = build_index(os.path.join(folder, "documents"), part, PROCESSES)
    repeated = yield [document.id for document in index.documents]
    if repeated[part]:
        index.remove(set(repeated[part]))
        left_out["duplicate"] += len(repeated[part])

    wanted = {term for query in queries for term in query.terms}
    authors: dict[str, int] = {}
    count_into(authors, [document.author for document in index.documents if document.author])
    tables, totals = count_terms_by_year(index)
    tables[DOCUMENT_COUNTS] = index.document_counts
    summary = yield {
        "left_out": left_out,
        "size": {"documents": index.size, "length": index.total_length},
        "authors": authors,
        "vocabulary": "\n".join(index.document_counts),
        "document_counts": {
            term: index.document_counts[term] for term in wanted if term in index.document_counts
        },
        "year_totals": totals,
        "highest": {name: dict(most_common(t, rows_of(name))) for name, t in tables.items()},
    }

    index.use_totals(*summary["size"].values(), summary["document_counts"])
    index.add_lanes(wanted)
    best_matches = [search(index, query, RESULTS_PER_QUERY) for query in queries]
    results = [
        (
            matches.total,
            [
                (-score, -day_number(document), document.id, part, place)
                for place, (document, score) in enumerate(matches)
            ],
        )
        for matches in best_matches
    ]
    candidates = {
        name: [term for term, count in tables[name].items() if count * PROCESSES >= lowest]
        for name, lowest in summary["lowest"].items()
        if name in tables
    }
    best, candidates = yield results, candidates

    matches = []
    for number, place, own_place in best[part]:
        document, score = best_matches[number][own_place]
        lines = describe_match(document, score, set(queries[number].terms))
        matches.append((number, place, lines))
    yield (
        matches,
        {
            name: {term: tables[name][term] for term in terms if term in tables[name]}
            for name, terms in candidates.items()
            if name in tables
        },
    )


def find_repeated_ids(parts: list[list[str]]) -> list[list[str]]:
    """Return for each part the ids that an earlier part has too."""
    known: set[str] = set()
    repeated = []
    for ids in parts:
        repeated.append(list(known.intersection(ids)))
        known.update(ids)
    return repeated


def combine_summaries(parts: list[dict]) -> dict:
    """Add up what the processes counted."""
    summary = {
        key: add_up([part[key] for part in parts])
        for key in ("left_out", "size", "authors", "document_counts", "year_totals")
    }
    summary["lowest"] = {}
    for name in [DOCUMENT_COUNTS, *summary["year_totals"]]:
        sums = add_up([part["highest"].get(name, {}) for part in parts])
        rows = most_common(sums, rows_of(name))
        summary["lowest"][name] = rows[-1][1] if len(rows) == rows_of(name) else 0
    return summary


def count_different_terms(parts: list[dict]) -> int:
    return len(set().union(*[part["vocabulary"].split("\n") for part in parts]) - {""})


def combine_results(parts: list[tuple]) -> tuple[list[int], list[list[tuple]], dict]:
    """Return the number of matches for each query, the best of them by part, and candidates."""
    match_counts, best = [], [[] for _ in parts]
    for number, answers in enumerate(zip(*[results for results, _ in parts], strict=True)):
        match_counts.append(sum([count for count, _ in answers]))
        ranked = sorted([match for _, matches in answers for match in matches])
        for place, (_, _, _, part, own_place) in enumerate(ranked[:RESULTS_PER_QUERY]):
            best[part].append((number, place, own_place))
    candidates: dict[str, set[str]] = {}
    for _, tables in parts:
        for name, terms in tables.items():
            candidates.setdefault(name, set()).update(terms)
    return match_counts, best, candidates


def describe_collection(
    summary: dict, different_terms: int, tables: dict[str, dict[str, int]]
) -> list[str]:
    size, length = summary["size"]["documents"], summary["size"]["length"]
    left_out = summary["left_out"]
    years = [
        f"  {year}: {total} terms, most often "
        + ", ".join([f"{term} ({n})" for term, n in most_common(tables[year], TERMS_PER_YEAR)])
        for year, total in sorted(summary["year_totals"].items())
    ]
    return [
        f"Collection of {size} documents",
        f"  left out: {left_out['malformed']} malformed, {left_out['duplicate']} duplicate",
        f"  different terms: {different_terms}",
        f"  average length: {length / size if size else 0.0:.2f}",
        "Years",
        *years,
        "Authors",
        *[f"  {name}: {n}" for name, n in most_common(summary["authors"], ROWS_PER_TABLE)],
        "Terms by number of documents",
        *[f"  {term}: {n}" for term, n in most_common(tables[DOCUMENT_COUNTS], ROWS_PER_TABLE)],
    ]


class Worker:
    """A forked process that runs work_on_part() for one part of the documents."""

    def __init__(self, folder: str, queries: list[Query], part: int, others: list[Worker]) -> None:
        from_parent, to_child = os.pipe()
        from_child, to_parent = os.pipe()
        self.pid = os.fork()
        if self.pid:
            os.close(from_parent)
            os.close(to_parent)
            self.input, self.output = open(from_child, "rb"), open(to_child, "wb")
            return
        status = 1
        try:
            # Only the parent may hold the other ends, or nobody would notice when it dies.
            for file in [to_child, from_child, *[f for w in others for f in (w.input, w.output)]]:
                os.close(file if isinstance(file, int) else file.fileno())
            self.input, self.output = open(from_parent, "rb"), open(to_parent, "wb")
            work = work_on_part(folder, queries, part)
            self.send(next(work))
            for _ in range(3):
                self.send(work.send(self.receive()))
            status = 0
        except BaseException:
            sys.excepthook(*sys.exc_info())
        finally:
            os._exit(status)  # Without the cleanup, which would only take time.

    def send(self, message: object) -> None:
        data = dumps(message)
        self.output.write(len(data).to_bytes(8) + data)
        self.output.flush()

    def receive(self):
        size = self.input.read(8)
        if not size:
            raise EOFError("The other process ended early")
        return loads(self.input.read(int.from_bytes(size)))


def main() -> None:
    gc.disable()  # The program ends soon and makes hardly any cycles.
    folder = sys.argv[1]
    records = list(read_records(os.path.join(folder, "queries.jsonl")))
    queries = [query for record in records if (query := parse_query(record))]

    workers: list[Worker] = []
    for part in range(1, PROCESSES):
        workers.append(Worker(folder, queries, part, workers))
    own_work = work_on_part(folder, queries, 0)

    def send_to_workers(reply: object) -> None:
        for worker in workers:
            worker.send(reply)

    def continue_all(reply: object) -> list:
        """Do the own next step, and return what each of the processes yields."""
        return [own_work.send(reply), *[worker.receive() for worker in workers]]

    repeated = find_repeated_ids(continue_all(None))
    send_to_workers(repeated)
    summaries = continue_all(repeated)
    summary = combine_summaries(summaries)
    send_to_workers(summary)
    different_terms = count_different_terms(summaries)
    match_counts, best, candidates = combine_results(continue_all(summary))
    send_to_workers((best, candidates))
    last_parts = continue_all((best, candidates))

    matches: list[list[tuple[int, str]]] = [[] for _ in queries]
    for described, _ in last_parts:
        for number, place, lines in described:
            matches[number].append((place, lines))
    report = []
    for query, count, described in zip(queries, match_counts, matches, strict=True):
        report.append(f"{query.id}: {query.text} ({count} matches)")
        report += [f"  {place + 1}. {lines}" for place, lines in sorted(described)]
    report.append(f"Malformed queries: {len(records) - len(queries)}")
    tables = {
        name: add_up([tables.get(name, {}) for _, tables in last_parts])
        for name in [DOCUMENT_COUNTS, *summary["year_totals"]]
    }
    report += describe_collection(summary, different_terms, tables)
    print("\n".join(report), flush=True)
    for worker in workers:
        os.waitpid(worker.pid, 0)
    os._exit(0)  # Without the cleanup of all objects, which would only take time.


if __name__ == "__main__":
    main()
