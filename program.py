"""Index a folder of documents and answer a file of search queries with BM25.

Usage: python program.py data/ (SPEC.md describes the input, the rules and the output)

How it is made fast:
- The documents are divided among a few forked processes (see Team). Each one indexes its part and
  answers all queries for it; the first process puts the partial results together.
- Texts are split at whitespace only. What a piece of text like `Bridges,` means as a term is
  worked out once and then looked up in TERMS.
- Modules that are slow to import (re, json, dataclasses, typing, pathlib) are avoided.
"""

import gc
import marshal
import math
import os
import sys
import unicodedata

# These are the C parts of `json` and `collections.Counter`, without the slow imports around them.
from _collections import _count_elements as count_elements
from _json import make_scanner
from datetime import date
from itertools import groupby

lazy from collections.abc import Iterator
lazy from pathlib import Path

STOPWORDS = frozenset(
    """a about all also an and are as at be been but by can could do for from had has have he her
    his if in into is it it's its more no not of on one only or other our she so some such than that
    the their them then there these they this to was we were what when which who will with would
    you your""".split()
)
# The first ending that fits is replaced, if at least MIN_STEM letters stay in front of it.
ENDINGS = {"'s": "", "ies": "y", "ings": "", "ing": "", "ed": "", "ss": "ss", "s": ""}
LAST_LETTERS = frozenset(ending[-1] for ending in ENDINGS)
MIN_STEM = 3

K1, B = 1.2, 0.75
TITLE_WEIGHT = 3
RESULTS_PER_QUERY = 5
EXCERPT_WORDS = 24
LEAD_WORDS = 4
PROCESSES = 4


class Document:
    __slots__ = ("id", "title", "author", "date", "chunks")

    def __init__(self, id: str, title: str, author: str, date: date | None, text: str) -> None:
        self.id = id
        self.title = title
        self.author = author
        self.date = date
        self.chunks = text.split()  # the text between whitespace, which is all that indexing needs

    @property
    def text(self) -> str:
        return " ".join(self.chunks)

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Document) and all(
            getattr(self, name) == getattr(other, name) for name in self.__slots__
        )


class Query:
    __slots__ = ("id", "text", "terms", "author", "earliest", "latest")

    def __init__(
        self,
        id: str,
        text: str,
        terms: list[str],
        author: str,
        earliest: date | None,
        latest: date | None,
    ) -> None:
        self.id = id
        self.text = text
        self.terms = terms
        self.author = author
        self.earliest = earliest
        self.latest = latest


class Team:
    """Processes that run the same code on different parts of the documents.

    The member with rank 0 is the original process. The others are forked from it and talk only to
    it. A team of one, as in the tests, needs no other process.
    """

    def __init__(self, size: int = 1) -> None:
        self.size = size
        self.rank = 0
        self.children: list[int] = []
        self.channels: list[tuple[int, int]] = []  # file descriptors to read from and to write to
        for rank in range(1, size):
            from_child, to_parent = os.pipe()
            from_parent, to_child = os.pipe()
            child = os.fork()
            if child == 0:
                self.rank = rank
                self.children = []
                for descriptors in (*self.channels, (from_child, to_child)):
                    for descriptor in descriptors:
                        os.close(descriptor)
                self.channels = [(from_parent, to_parent)]
                break
            os.close(from_parent)
            os.close(to_parent)
            self.children.append(child)
            self.channels.append((from_child, to_child))

    @staticmethod
    def _send(channel: tuple[int, int], value: object) -> None:
        message = marshal.dumps(value)
        rest = memoryview(len(message).to_bytes(8) + message)
        while rest:
            rest = rest[os.write(channel[1], rest) :]

    @staticmethod
    def _receive(channel: tuple[int, int]) -> object:
        def read(size: int) -> bytes:
            parts = []
            while size:
                part = os.read(channel[0], size)
                if not part:
                    raise EOFError("another process of the team has failed")
                parts.append(part)
                size -= len(part)
            return b"".join(parts)

        return marshal.loads(read(int.from_bytes(read(8))))

    def gather(self, value: object) -> list:
        """Return the values of all members by rank in the first process, and [] in the others."""
        if self.rank:
            self._send(self.channels[0], value)
            return []
        return [value, *map(self._receive, self.channels)]

    def scatter(self, values: list) -> object:
        """Return to each member its own one of the values that the first process passes."""
        if self.rank:
            return self._receive(self.channels[0])
        for channel, value in zip(self.channels, values[1:], strict=True):
            self._send(channel, value)
        return values[0]

    def share(self, value: object) -> object:
        """Return the value of the first process to all members."""
        return self.scatter([value] * self.size)


class Index:
    """The documents of one team member by number, and for each term those that contain it."""

    def __init__(self) -> None:
        self.documents: list[Document] = []
        self.lengths: list[int] = []
        self.postings: dict[str, dict[int, int]] = {}
        self.year_counts: dict[str, dict[str | None, int]] = {}  # None stands for stop words
        self.numbers_by_author: dict[str, set[int]] = {}  # by folded name, made when needed
        self.term_scores: dict[str, dict[int, float]] = {}  # filled by score_term
        # These describe the whole collection and not only the part of this member.
        self.collection_size = 0
        self.average_length = 0.0
        self.document_counts: dict[str, int] = {}

    def add(self, document: Document) -> None:
        number = len(self.documents)
        terms = look_up_terms(document.chunks)
        frequencies: dict[str | None, int] = {}
        count_elements(frequencies, terms)
        length = len(terms) - frequencies.pop(None, 0)
        for term in extract_terms(document.title):
            frequencies[term] = frequencies.get(term, 0) + TITLE_WEIGHT
            length += TITLE_WEIGHT
        postings = self.postings
        for term, frequency in frequencies.items():
            if term in postings:
                postings[term][number] = frequency
            else:
                postings[term] = {number: frequency}
        year = str(document.date.year) if document.date else "no date"
        count_elements(self.year_counts.setdefault(year, {}), terms)
        self.documents.append(document)
        self.lengths.append(length)


def fold(text: str) -> str:
    """Return the text in lower case and without accents."""
    folded = text.casefold().replace("’", "'")
    if folded.isascii():
        return folded
    decomposed = unicodedata.normalize("NFKD", folded)
    return "".join([char for char in decomposed if not unicodedata.combining(char)])


def stem(word: str) -> str:
    if word[-1:] in LAST_LETTERS:
        for ending, replacement in ENDINGS.items():
            if word.endswith(ending) and len(word) - len(ending) >= MIN_STEM:
                return word.removesuffix(ending) + replacement
    return word


def to_term(word: str) -> str | None:
    """Return the form under which a word is indexed, or None for a stop word."""
    folded = fold(word)
    return None if folded in STOPWORDS else stem(folded)


def find_words(text: str) -> list[str]:
    """Return the runs of letters and digits, with single apostrophes inside."""
    if text.isalnum():
        return [text]
    words: list[str] = []
    gap = ""
    for is_word, characters in groupby(text, str.isalnum):
        run = "".join(characters)
        if not is_word:
            gap = run
        elif words and gap in ("'", "’"):
            words[-1] += gap + run
        else:
            words.append(run)
    return words


class TermTable(dict[str, "str | None | tuple[str | None, ...]"]):
    """The term for each chunk of text without whitespace, worked out when it is first needed.

    Nearly all chunks contain one word, like `(Word),`. For the others, like `x-ray` or `-`, the
    value is a tuple with the terms of all their words, and they are also listed in `irregular`.
    """

    def __init__(self) -> None:
        self.irregular: set[str] = set()

    def __missing__(self, chunk: str) -> str | None | tuple[str | None, ...]:
        words = find_words(chunk)
        if len(words) == 1:
            value = to_term(words[0])
        else:
            value = tuple(map(to_term, words))
            self.irregular.add(chunk)
        self[chunk] = value
        return value


TERMS = TermTable()


def look_up_terms(chunks: list[str]) -> list[str | None]:
    """Return the term of each word in the chunks, with None for stop words."""
    terms = list(map(TERMS.__getitem__, chunks))
    if TERMS.irregular and not TERMS.irregular.isdisjoint(chunks):
        flat: list[str | None] = []
        for term in terms:
            if isinstance(term, tuple):
                flat += term
            else:
                flat.append(term)
        return flat
    return terms


def extract_terms(text: str) -> list[str]:
    return [term for term in look_up_terms(text.split()) if term is not None]


def compose(value: object) -> str:
    """Return a text field in composed form, or "" if it isn't text."""
    if not isinstance(value, str):
        return ""
    return value if value.isascii() else unicodedata.normalize("NFC", value)


def clean(value: object) -> str:
    """Return a text field in composed form and on one line, or "" if it isn't text."""
    return " ".join(compose(value).split())


def parse_date(value: object) -> date | None:
    try:
        return date.fromisoformat(clean(value))
    except ValueError:
        return None


def parse_document(record: dict[str, object]) -> Document | None:
    document = Document(
        id=clean(record.get("id")),
        title=clean(record.get("title")),
        author=clean(record.get("author")),
        date=parse_date(record.get("date")),
        text=compose(record.get("text")),
    )
    return document if document.id and document.chunks else None


def parse_query(record: dict[str, object]) -> Query | None:
    text = clean(record.get("text"))
    query = Query(
        id=clean(record.get("id")),
        text=text,
        terms=list(dict.fromkeys(extract_terms(text))),
        author=fold(clean(record.get("author"))),
        earliest=parse_date(record.get("from")),
        latest=parse_date(record.get("to")),
    )
    return query if query.id and query.text else None


class ScannerOptions:
    """The settings of json.loads, in the form in which make_scanner expects them."""

    strict = True
    object_hook = object_pairs_hook = array_hook = None
    parse_float = float
    parse_int = int
    parse_constant = float  # for NaN, Infinity and -Infinity


scan_json = make_scanner(ScannerOptions)


def read_records(path: Path | str, start: int = 0, stop: int | None = None) -> Iterator[dict]:
    """Yield the object on each line of a file, or an empty one if the line holds no object.

    With start and stop, only the lines that begin in this range of bytes are read.
    """
    with open(path, "rb") as file:
        if start:
            file.seek(start - 1)
            file.readline()
        if stop is None:
            block = file.read()
        else:
            block = file.read(max(0, stop - file.tell()))
            if block and not block.endswith(b"\n"):
                block += file.readline()
    text = block.decode()
    if "\r" in text:
        text = text.replace("\r\n", "\n").replace("\r", "\n")
    for line in text.split("\n"):
        line = line.strip(" \t")  # the other kinds of whitespace aren't allowed around JSON
        record = {}
        if line.startswith("{") and line.endswith("}"):
            try:
                value, end = scan_json(line, 0)
                if end == len(line):
                    record = value
            except StopIteration, ValueError:
                pass
        elif not line.strip():
            continue
        yield record


def read_part(folder: Path | str, team: Team) -> Iterator[dict]:
    """Yield the records in this member's part of the files, which are divided by size."""
    try:
        names = sorted(name for name in os.listdir(folder) if name.endswith(".jsonl"))
    except FileNotFoundError:
        names = []
    paths = [os.path.join(folder, name) for name in names]
    sizes = [os.stat(path).st_size for path in paths]
    part_start = sum(sizes) * team.rank // team.size
    part_stop = sum(sizes) * (team.rank + 1) // team.size
    offset = 0
    for path, size in zip(paths, sizes, strict=True):
        start, stop = max(part_start - offset, 0), min(part_stop - offset, size)
        if start < stop:
            yield from read_records(path, start, stop)
        offset += size


def find_repeated(id_lists: list[list[str]]) -> list[list[int]]:
    """Return for each list the positions of the ids that have occurred before."""
    known: set[str] = set()
    repeated: list[list[int]] = []
    for ids in id_lists:
        positions = []
        for position, document_id in enumerate(ids):
            if document_id in known:
                positions.append(position)
            known.add(document_id)
        repeated.append(positions)
    return repeated


def add_up(counts: list[dict]) -> dict:
    """Return the sums of several dictionaries with counts. The first one is changed."""
    total = counts[0]
    for others in counts[1:]:
        for key, count in others.items():
            total[key] = total.get(key, 0) + count
    return total


def build_index(folder: Path | str, team: Team = Team()) -> tuple[Index, dict[str, int]]:
    """Index this member's part of a folder and count the records that were left out of it."""
    parsed = [parse_document(record) for record in read_part(folder, team)]
    documents = [document for document in parsed if document is not None]
    repeated = team.scatter(find_repeated(team.gather([document.id for document in documents])))
    for position in reversed(repeated):
        del documents[position]
    index = Index()
    for document in documents:
        index.add(document)

    own_counts = {term: len(found) for term, found in index.postings.items()}
    parts = team.gather((len(documents), sum(index.lengths), own_counts))
    if parts:
        sizes, lengths, counts = zip(*parts, strict=True)
        size = sum(sizes)
        totals = size, sum(lengths) / size if size else 0.0, add_up(counts)
    else:
        totals = None
    index.collection_size, index.average_length, index.document_counts = team.share(totals)
    return index, {"malformed": len(parsed) - len(documents) - len(repeated), "duplicate": len(repeated)}


def score_term(index: Index, term: str) -> dict[int, float]:
    """Return what a term adds to the BM25 score of each document that contains it."""
    scores = index.term_scores.get(term)
    if scores is None:
        count = index.document_counts.get(term, 0)
        rarity = math.log(1 + (index.collection_size - count + 0.5) / (count + 0.5))
        lengths, average_length = index.lengths, index.average_length
        scores = index.term_scores[term] = {
            number: rarity
            * frequency
            * (K1 + 1)
            / (frequency + K1 * (1 - B + B * lengths[number] / average_length))
            for number, frequency in index.postings.get(term, {}).items()
        }
    return scores


def score_documents(index: Index, terms: list[str]) -> dict[int, float]:
    """Return the BM25 score of every document that contains at least one of the terms."""
    if not terms:
        return {}
    scores = score_term(index, terms[0]).copy()
    for term in terms[1:]:
        for number, score in score_term(index, term).items():
            if number in scores:
                scores[number] += score
            else:
                scores[number] = score
    return scores


def apply_filters(index: Index, query: Query, scores: dict[int, float]) -> dict[int, float]:
    """Return the scores of the documents that pass the filters of the query."""
    if query.author:
        if not index.numbers_by_author:
            for number, document in enumerate(index.documents):
                index.numbers_by_author.setdefault(fold(document.author), set()).add(number)
        numbers = index.numbers_by_author.get(query.author, set())
        scores = {number: score for number, score in scores.items() if number in numbers}
    if query.earliest or query.latest:
        earliest, latest = query.earliest or date.min, query.latest or date.max
        documents = index.documents
        scores = {
            number: score
            for number, score in scores.items()
            if (day := documents[number].date) and earliest <= day <= latest
        }
    return scores


def rank(match: tuple[Document, float]) -> tuple[float, int, str]:
    """Return the sort key of a match: the best score, the newest date and the lowest id first."""
    document, score = match
    return -score, -document.date.toordinal() if document.date else 0, document.id


class Matches(list[tuple[Document, float]]):
    """The best matches of a query with their scores, and the number of all matches."""

    total = 0


def search(index: Index, query: Query, limit: int | None = None) -> Matches:
    """Return the documents that match the query with their scores, the best first."""
    scores = apply_filters(index, query, score_documents(index, query.terms))
    total = len(scores)
    if limit is not None and total > limit:
        # Rounding is slow, so it is done only for scores that can be among the best afterwards.
        lowest = sorted(scores.values(), reverse=True)[limit - 1] - 2e-6
        scores = {number: score for number, score in scores.items() if score >= lowest}
    documents = index.documents
    matches = [(documents[number], round(score, 6)) for number, score in scores.items()]
    matches.sort(key=rank)
    result = Matches(matches[:limit])
    result.total = total
    return result


def find_best_window(terms: list[str | None], wanted: set[str]) -> int:
    """Return the first word of the excerpt with the most different, then the most, wanted terms."""
    best_start, best_quality = 0, (0, 0)
    positions = [position for position, term in enumerate(terms) if term in wanted]
    last_start = max(0, len(terms) - EXCERPT_WORDS)
    for position in positions:
        start = max(0, min(position - LEAD_WORDS, last_start))
        found = [terms[other] for other in positions if start <= other < start + EXCERPT_WORDS]
        quality = (len(set(found)), len(found))
        if quality > best_quality:
            best_start, best_quality = start, quality
    return best_start


def make_excerpt(text: str, wanted: set[str]) -> str:
    """Return the best part of the text on one line, with the wanted words in square brackets."""
    chunks = text.split(" ")
    terms = look_up_terms(chunks)
    if not terms:
        return "(no words)"
    start = find_best_window(terms, wanted)
    stop = min(start + EXCERPT_WORDS, len(terms))
    if TERMS.irregular.isdisjoint(chunks):  # Each chunk has one word.
        words = [find_words(chunk)[0] for chunk in chunks[start:stop]]
        rest = " ".join(chunks[start:stop])
    else:
        words = find_words(text)
        rest = text
        for word in words[:start]:
            rest = rest[rest.index(word) + len(word) :]
        words = words[start:stop]
    pieces: list[str] = []
    position = rest.index(words[0])
    for word, term in zip(words, terms[start:stop], strict=True):
        word_start = rest.index(word, position)
        pieces.append(rest[position:word_start])
        pieces.append(f"[{word}]" if term in wanted else word)
        position = word_start + len(word)
    return ("… " if start > 0 else "") + "".join(pieces) + (" …" if stop < len(terms) else "")


def describe_match(document: Document, wanted: set[str]) -> tuple[str, str]:
    """Return what the report says about a match after its score, and the excerpt."""
    title, author = document.title or "(untitled)", document.author or "(unknown)"
    day = document.date.isoformat() if document.date else "no date"
    return f"{document.id} | {title} | {author} | {day}", make_excerpt(document.text, wanted)


def answer_queries(index: Index, queries: list[Query], team: Team) -> list[str]:
    """Return the lines of the report for all queries in the first process."""
    # Each member finds the best matches in its part. The first process selects the best of them.
    found: list[Matches] = [search(index, query, RESULTS_PER_QUERY) for query in queries]
    parts = team.gather(
        [(matches.total, [(rank(match), match[1]) for match in matches]) for matches in found]
    )
    selected: list[list[tuple[int, int]]] = [[] for _ in parts]  # query and position, by member
    lines: list[str] = []
    places: list[list[int]] = [[] for _ in parts]  # where the lines of the selected matches go
    for query_number, results in enumerate(zip(*parts, strict=True)):
        query = queries[query_number]
        total = sum(result[0] for result in results)
        lines.append(f"{query.id}: {query.text} ({total} matches)")
        candidates = [
            (key, score, member, position)
            for member, (_, matches) in enumerate(results)
            for position, (key, score) in enumerate(matches)
        ]
        candidates.sort()
        for place, (_, score, member, position) in enumerate(candidates[:RESULTS_PER_QUERY], 1):
            selected[member].append((query_number, position))
            places[member].append(len(lines))
            lines += f"  {place}. {score:.4f} ", "     "

    wanted = [set(query.terms) for query in queries]
    descriptions = team.gather(
        [
            describe_match(found[query_number][position][0], wanted[query_number])
            for query_number, position in team.scatter(selected)
        ]
    )
    for line_numbers, texts in zip(places, descriptions, strict=True):
        for line_number, (description, excerpt) in zip(line_numbers, texts, strict=True):
            lines[line_number] += description
            lines[line_number + 1] += excerpt
    return lines


def most_common(counts: dict[str, int], limit: int) -> list[tuple[str, int]]:
    """Return the highest counts, with equal counts in alphabetical order."""
    if len(counts) > limit:
        lowest = sorted(counts.values(), reverse=True)[limit - 1]
        counts = {key: count for key, count in counts.items() if count >= lowest}
    return sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:limit]


def describe_year(year: str, counts: dict[str | None, int]) -> str:
    counts.pop(None, None)
    common = ", ".join([f"{term} ({n})" for term, n in most_common(counts, 5)])
    return f"  {year}: {sum(counts.values())} terms, most often {common}"


def describe_collection(index: Index, left_out: dict[str, int], team: Team) -> list[str]:
    """Return the statistics in the first process."""
    authors: dict[str, int] = {}
    count_elements(authors, [document.author for document in index.documents if document.author])
    parts = team.gather((left_out, authors, index.year_counts))
    if not parts:
        return []
    all_left_out, all_authors, all_years = zip(*parts, strict=True)
    left_out = add_up(all_left_out)
    years = sorted({year for counts in all_years for year in counts})
    return [
        f"Collection of {index.collection_size} documents",
        f"  left out: {left_out['malformed']} malformed, {left_out['duplicate']} duplicate",
        f"  different terms: {len(index.document_counts)}",
        f"  average length: {index.average_length:.2f}",
        "Years",
        *(
            describe_year(year, add_up([counts[year] for counts in all_years if year in counts]))
            for year in years
        ),
        "Authors",
        *(f"  {name}: {n}" for name, n in most_common(add_up(all_authors), 10)),
        "Terms by number of documents",
        *(f"  {term}: {n}" for term, n in most_common(index.document_counts, 10)),
    ]


def main() -> None:
    gc.disable()  # There are no reference cycles worth collecting.
    folder = sys.argv[1]
    records = list(read_records(os.path.join(folder, "queries.jsonl")))
    queries = [query for query in map(parse_query, records) if query is not None]
    team = Team(PROCESSES)
    try:
        index, left_out = build_index(os.path.join(folder, "documents"), team)
        report = answer_queries(index, queries, team)
        report.append(f"Malformed queries: {len(records) - len(queries)}")
        report += describe_collection(index, left_out, team)
    except BaseException:
        if team.rank:
            sys.excepthook(*sys.exc_info())
            sys.stderr.flush()
            os._exit(1)
        raise
    if team.rank:
        os._exit(0)
    print("\n".join(report), flush=True)
    for child in team.children:
        os.waitpid(child, 0)
    os._exit(0)  # This skips the slow release of all objects.


if __name__ == "__main__":
    main()
