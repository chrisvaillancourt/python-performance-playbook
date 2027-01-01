"""Index a folder of documents and answer a file of search queries with BM25.

Usage: python program.py data/ (SPEC.md describes the input, the rules and the output)

How it works: the program forks into one process per CPU. All of them run `make_report` on their
own share of the documents and swap the numbers that depend on the whole collection with
`Team.gather`. Each process answers all queries for its share, and the first one prints the report.
"""

import gc
import marshal
import os
import sys
import unicodedata
from _collections import _count_elements as count_into  # The C loop of collections.Counter.
from _json import make_scanner  # The parser of the json module, which takes long to import.
from datetime import date
from itertools import compress, count
from math import log

lazy import re  # Rarely needed and slow to import.

lazy from collections.abc import Collection, Iterator
lazy from pathlib import Path
lazy from typing import Any, Self

STOPWORDS = frozenset(
    """a about all also an and are as at be been but by can could do for from had has have he her
    his if in into is it it's its more no not of on one only or other our she so some such than that
    the their them then there these they this to was we were what when which who will with would
    you your""".split()
)
# The first ending that fits is replaced, if at least MIN_STEM letters stay in front of it.
ENDINGS = {"'s": "", "ies": "y", "ings": "", "ing": "", "ed": "", "ss": "ss", "s": ""}
ENDINGS_BY_LAST_LETTER = {
    last: [(old, new, len(old)) for old, new in ENDINGS.items() if old[-1] == last]
    for last in {ending[-1] for ending in ENDINGS}
}
MIN_STEM = 3

K1, B = 1.2, 0.75
TITLE_WEIGHT = 3
RESULTS_PER_QUERY = 5
EXCERPT_WORDS = 24
LEAD_WORDS = 4
LEADERS = 40  # So many of its highest counts does each process propose for a table.


class Team:
    """The processes that share the work. A team of one, the default, needs no other process."""

    def __init__(self, size: int = 1) -> None:
        self.size = size
        self.number = 0
        # The first process has a reader and a writer for each other process, which have one each.
        self.links: list[tuple[Any, Any]] = []
        for number in range(1, size):
            from_child, to_parent = os.pipe()
            from_parent, to_child = os.pipe()
            if os.fork() == 0:
                self.number = number
                self.links = [(open(from_parent, "rb"), open(to_parent, "wb"))]
                os.close(from_child)
                os.close(to_child)
                return
            self.links.append((open(from_child, "rb"), open(to_child, "wb")))
            os.close(from_parent)
            os.close(to_parent)

    @staticmethod
    def _send(writer: Any, message: bytes) -> None:
        writer.write(len(message).to_bytes(8))
        writer.write(message)
        writer.flush()

    @staticmethod
    def _receive(reader: Any) -> bytes:
        size = reader.read(8)
        if len(size) < 8:
            sys.exit("Another process of the program has failed.")
        return reader.read(int.from_bytes(size))

    def gather(self, value: Any, *, everywhere: bool = True) -> list[Any]:
        """Return the values of all processes in order. All of them have to call this together.

        If it isn't needed everywhere, only the first process gets a result.
        """
        if self.size == 1:
            return [value]
        if self.number:
            [(reader, writer)] = self.links
            self._send(writer, marshal.dumps(value))
            return marshal.loads(self._receive(reader)) if everywhere else []
        values = [value, *(marshal.loads(self._receive(reader)) for reader, _ in self.links)]
        if everywhere:
            message = marshal.dumps(values)
            for _, writer in self.links:
                self._send(writer, message)
        return values

    def finish(self) -> None:
        """End the other processes, and wait for them in the first one."""
        if self.number:
            os._exit(0)
        for _ in self.links:
            os.wait()


class Document:
    """A document. Its title and text are cleaned when they are used, which most never are."""

    __slots__ = ("author", "date", "id", "raw_text", "raw_title")

    def __init__(self, id: str, title: str, author: str, date: date | None, text: str) -> None:
        self.id = id
        self.raw_title = title
        self.author = author
        self.date = date
        self.raw_text = text

    @property
    def title(self) -> str:
        return clean(self.raw_title)

    @property
    def text(self) -> str:
        return clean(self.raw_text)

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Document):
            return NotImplemented
        return (self.id, self.title, self.author, self.date, self.text) == (
            (other.id, other.title, other.author, other.date, other.text)
        )

    def __hash__(self) -> int:
        return hash(self.id)

    def __repr__(self) -> str:
        return f"Document{(self.id, self.title, self.author, self.date, self.text)}"


class Query:
    __slots__ = ("author", "earliest", "id", "latest", "terms", "text")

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


class Index:
    """This process's share of the documents by number, and for each term those that contain it."""

    def __init__(self, team: Team) -> None:
        self.team = team
        self.documents: list[Document] = []
        self.lengths: list[int] = []
        self.postings: dict[str, dict[int, int]] = {}
        # How often the texts of a year use a term. None stands for the stop words.
        self.year_counts: dict[str, dict[str | None, int]] = {}
        self.numbers_by_author: dict[str, list[int]] = {}  # By exact spelling.
        self.authors_by_fold: dict[str, list[str]] = {}
        # These two describe the documents of the whole team.
        self.size = 0
        self.average_length = 0.0
        # For each term that was searched: what it adds to the scores of the documents.
        self.term_scores: dict[str, dict[int, float]] = {}

    def add(self, document: Document) -> None:
        number = len(self.documents)
        _, text_terms, _ = split_text(document.raw_text)
        year = str(document.date.year) if document.date else "no date"
        count_into(self.year_counts.setdefault(year, {}), text_terms)
        frequencies: dict[str | None, int] = {}
        count_into(frequencies, text_terms)
        stop_words = frequencies.pop(None, 0)
        title_terms = extract_terms(document.raw_title)
        for term in title_terms:
            frequencies[term] = frequencies.get(term, 0) + TITLE_WEIGHT
        postings = self.postings
        for term, frequency in frequencies.items():
            if term in postings:
                postings[term][number] = frequency
            else:
                postings[term] = {number: frequency}
        self.documents.append(document)
        self.lengths.append(len(text_terms) - stop_words + TITLE_WEIGHT * len(title_terms))
        if document.author in self.numbers_by_author:
            self.numbers_by_author[document.author].append(number)
        else:
            self.numbers_by_author[document.author] = [number]
            self.authors_by_fold.setdefault(fold(document.author), []).append(document.author)

    def complete(self) -> None:
        """Work out what depends on all documents, after the last one was added."""
        shares = self.team.gather((len(self.documents), sum(self.lengths)))
        self.size = sum(size for size, _ in shares)
        self.average_length = sum(length for _, length in shares) / self.size if self.size else 0.0

    def prepare(self, terms: list[str]) -> None:
        """Work out the scores that the terms give. It's faster to do that for many at once."""
        found = [self.postings.get(term, {}) for term in terms]
        totals = map(sum, zip(*self.team.gather([len(postings) for postings in found])))
        average = self.average_length
        parts = [K1 * (1 - B + B * length / average) for length in self.lengths]
        for term, postings, total in zip(terms, found, totals, strict=True):
            rarity = log(1 + (self.size - total + 0.5) / (total + 0.5))
            self.term_scores[term] = {
                number: rarity * frequency * (K1 + 1) / (frequency + parts[number])
                for number, frequency in postings.items()
            }


class Matches(list[tuple[Document, float]]):
    """The best matches with their scores. `total` also counts those that were cut off."""

    total = 0


def fold(text: str) -> str:
    """Return the text in lower case and without accents."""
    if text.isascii():
        return text.lower()
    decomposed = unicodedata.normalize("NFKD", text.casefold().replace("’", "'"))
    return "".join([char for char in decomposed if not unicodedata.combining(char)])


def stem(word: str) -> str:
    for ending, replacement, size in ENDINGS_BY_LAST_LETTER.get(word[-1:], ()):
        if word.endswith(ending) and len(word) - size >= MIN_STEM:
            return word[:-size] + replacement
    return word


def to_term(word: str) -> str | None:
    """Return the form under which a word is indexed, or None for a stop word."""
    folded = fold(word)
    return None if folded in STOPWORDS else stem(folded)


def word_pattern() -> re.Pattern[str]:
    return re.compile(r"[^\W_]+(?:['’][^\W_]+)*")


def trim_start(chunk: str) -> str:
    """Return the chunk without what is in front of its first letter or digit."""
    for position, char in enumerate(chunk):
        if char.isalnum():
            return chunk[position:]
    return ""


def trim_end(chunk: str) -> str:
    """Return the chunk without what is behind its last letter or digit."""
    stop = len(chunk)
    while stop and not chunk[stop - 1].isalnum():
        stop -= 1
    return chunk[:stop]


PUNCTUATION = frozenset(",.;:?!")  # These often follow a word.


class ChunkTerms(dict[str, "str | None | tuple[str | None, ...]"]):
    """Remembers the term of each chunk, which is what stands between two spaces.

    Nearly all chunks are one word with punctuation around it. They have a term, or None for a stop
    word. The others have a tuple with the terms of all their words, which is also put in `tuples`.
    """

    def __init__(self) -> None:
        self.tuples: set[tuple[str | None, ...]] = set()

    def __missing__(self, chunk: str) -> str | None | tuple[str | None, ...]:
        term: str | None | tuple[str | None, ...]
        if chunk[-1:] in PUNCTUATION:
            term = self[chunk[:-1]]
        elif chunk.isalnum() and chunk.isascii():
            word = chunk.lower()
            if word != chunk:
                term = self[word]
            else:
                term = None if word in STOPWORDS else stem(word)
        else:
            composed = unicodedata.normalize("NFC", chunk)
            word = trim_end(trim_start(composed))
            if word != chunk and word:
                term = self[word]
            elif word and all([part.isalnum() for part in word.replace("’", "'").split("'")]):
                term = to_term(word)
            else:
                term = tuple([to_term(word) for word in word_pattern().findall(composed)])
                self.tuples.add(term)
        self[chunk] = term
        return term


CHUNK_TERMS = ChunkTerms()


def to_terms(chunks: list[str]) -> tuple[list[str | None], bool]:
    """Return the terms of all words, with None for stop words, and if each chunk is one word."""
    terms: list[Any] = list(map(CHUNK_TERMS.__getitem__, chunks))
    if not CHUNK_TERMS.tuples or CHUNK_TERMS.tuples.isdisjoint(terms):
        return terms, True
    flat: list[str | None] = []
    for term in terms:
        if isinstance(term, tuple):
            flat += term
        else:
            flat.append(term)
    return flat, False


# For each text: its chunks, and what `to_terms` returns for them.
SPLIT_TEXTS: dict[str, tuple[list[str], list[str | None], bool]] = {}


def split_text(text: str) -> tuple[list[str], list[str | None], bool]:
    """Return the chunks of a text and what `to_terms` returns for them, and remember that."""
    if text not in SPLIT_TEXTS:
        chunks = text.split()
        SPLIT_TEXTS[text] = (chunks, *to_terms(chunks))
    return SPLIT_TEXTS[text]


def extract_terms(text: str) -> list[str]:
    return [term for term in to_terms(text.split())[0] if term is not None]


def clean(value: object) -> str:
    """Return a text field in composed form and on one line, or "" if it isn't text."""
    if not isinstance(value, str):
        return ""
    return " ".join((value if value.isascii() else unicodedata.normalize("NFC", value)).split())


def parse_date(value: object) -> date | None:
    if not isinstance(value, str):
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        pass
    try:
        return date.fromisoformat(clean(value))
    except ValueError:
        return None


def parse_document(record: dict[str, Any]) -> Document | None:
    id, text, title = clean(record.get("id")), record.get("text"), record.get("title")
    if not id or not isinstance(text, str) or not text or text.isspace():
        return None
    return Document(
        id,
        title if isinstance(title, str) else "",
        clean(record.get("author")),
        parse_date(record.get("date")),
        text,
    )


def parse_query(record: dict[str, Any]) -> Query | None:
    query = Query(
        id=clean(record.get("id")),
        text=(text := clean(record.get("text"))),
        terms=list(dict.fromkeys(extract_terms(text))),
        author=fold(clean(record.get("author"))),
        earliest=parse_date(record.get("from")),
        latest=parse_date(record.get("to")),
    )
    return query if query.id and query.text else None


class ScannerOptions:
    """The defaults of json.JSONDecoder."""

    strict = True
    object_hook = object_pairs_hook = array_hook = None
    parse_float = float
    parse_int = int
    parse_constant = float  # It gets "NaN", "Infinity" or "-Infinity".


def read_records(path: Path | str, start: int = 0, stop: int | None = None) -> Iterator[Any]:
    """Yield the object on each line of a file, or an empty one if the line holds no object.

    With `start` and `stop`, only the lines that begin between these two bytes are read.
    """
    with open(path, "rb") as file:
        if start:
            file.seek(start - 1)
            file.readline()
        if stop is None:
            data = file.read()
        else:
            data = file.read(max(0, stop - file.tell()))
            if data and not data.endswith(b"\n"):
                data += file.readline()
    if b"\r" in data:
        data = data.replace(b"\r\n", b"\n").replace(b"\r", b"\n")
    scan = make_scanner(ScannerOptions)
    for line in data.decode().split("\n"):
        if not line or line.isspace():
            continue
        line = line.strip(" \t")
        record: Any = None
        # Checking the ends first is faster, because the scanner imports json to raise an error.
        if line[0] == "{" and line[-1] == "}":
            try:
                record, end = scan(line, 0)
            except (StopIteration, ValueError):
                record = None
            else:
                if end != len(line):
                    record = None
        yield {} if record is None else record


def read_share(folder: Path | str, number: int, size: int) -> Iterator[Any]:
    """Yield the records of one of `size` equal shares of the files in a folder."""
    try:
        names = sorted(name for name in os.listdir(folder) if name.endswith(".jsonl"))
    except FileNotFoundError:
        return
    paths = [os.path.join(folder, name) for name in names]
    sizes = [os.path.getsize(path) for path in paths]
    first, last = (sum(sizes) * n // size for n in (number, number + 1))
    for path, file_size in zip(paths, sizes, strict=True):
        if first < file_size and last > 0:
            yield from read_records(path, max(first, 0), min(last, file_size))
        first -= file_size
        last -= file_size


def find_duplicates(ids_by_process: list[list[str]], number: int) -> set[int]:
    """Return the positions in one process's list of the ids that occurred before."""
    known = set().union(*ids_by_process[:number])
    duplicates: set[int] = set()
    for position, document_id in enumerate(ids_by_process[number]):
        if document_id in known:
            duplicates.add(position)
        known.add(document_id)
    return duplicates


def build_index(folder: Path | str, team: Team | None = None) -> tuple[Index, dict[str, int]]:
    """Index this process's share of a folder and count the records of it that were left out."""
    team = team or Team()
    parsed = [parse_document(record) for record in read_share(folder, team.number, team.size)]
    documents = [document for document in parsed if document is not None]
    duplicates = find_duplicates(team.gather([d.id for d in documents]), team.number)
    index = Index(team)
    for position, document in enumerate(documents):
        if position not in duplicates:
            index.add(document)
    index.complete()
    return index, {"malformed": len(parsed) - len(documents), "duplicate": len(duplicates)}


def score_documents(index: Index, terms: list[str]) -> dict[int, float]:
    """Return the BM25 score of every document that contains at least one of the terms."""
    missing = [term for term in terms if term not in index.term_scores]
    if missing:
        index.prepare(missing)
    if not terms:
        return {}
    scores = index.term_scores[terms[0]].copy()
    for term in terms[1:]:
        for number, score in index.term_scores[term].items():
            if number in scores:
                scores[number] += score
            else:
                scores[number] = score
    return scores


def apply_filters(index: Index, query: Query, scores: dict[int, float]) -> dict[int, float]:
    if query.author:
        scores = {
            number: scores[number]
            for author in index.authors_by_fold.get(query.author, ())
            for number in index.numbers_by_author[author]
            if number in scores
        }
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
    """Return the sort key of a match."""
    document, score = match
    return -score, -document.date.toordinal() if document.date else 0, document.id


def search(index: Index, query: Query, limit: int | None = None) -> Matches:
    """Return the documents of the index that match the query with their scores, the best first."""
    scores = apply_filters(index, query, score_documents(index, query.terms))
    total = len(scores)
    if limit is not None and total > limit:
        # Scores that differ by less than this can be equal after rounding.
        lowest = sorted(scores.values())[-limit] - 2e-6
        scores = {number: score for number, score in scores.items() if score >= lowest}
    matches = Matches(
        [(index.documents[number], round(score, 6)) for number, score in scores.items()]
    )
    matches.sort(key=rank)
    if limit is not None:
        del matches[limit:]
    matches.total = total
    return matches


def find_best_window(terms: list[str | None], wanted: set[str]) -> int:
    """Return the first word of the excerpt with the most different, then the most, wanted terms."""
    positions = list(compress(count(), map(wanted.__contains__, terms)))
    best_start, best_quality = 0, (0, 0)
    for position in positions:
        start = max(0, min(position - LEAD_WORDS, len(terms) - EXCERPT_WORDS))
        found = [terms[p] for p in positions if start <= p < start + EXCERPT_WORDS]
        quality = (len(set(found)), len(found))
        if quality > best_quality:
            best_start, best_quality = start, quality
    return best_start


def make_excerpt(text: str, wanted: set[str]) -> str:
    """Return the best part of the text on one line, with the wanted words in square brackets.

    The text needn't be clean.
    """
    chunks, terms, simple = split_text(text)
    if not terms:
        return "(no words)"
    start = find_best_window(terms, wanted)
    stop = min(start + EXCERPT_WORDS, len(terms))
    if simple:
        # Each chunk is one word, so the excerpt can be put together without looking for words.
        pieces = unicodedata.normalize("NFC", " ".join(chunks[start:stop])).split(" ")
        pieces[0] = trim_start(pieces[0])
        pieces[-1] = trim_end(pieces[-1])
        for position, term in enumerate(terms[start:stop]):
            if term in wanted:
                word = trim_end(trim_start(pieces[position]))
                pieces[position] = pieces[position].replace(word, f"[{word}]", 1)
        excerpt = " ".join(pieces)
    else:
        words = list(word_pattern().finditer(text := clean(text)))[start:stop]
        excerpt = ""
        position = words[0].start()
        for word, term in zip(words, terms[start:stop], strict=True):
            excerpt += text[position : word.start()]
            excerpt += f"[{word.group()}]" if term in wanted else word.group()
            position = word.end()
    return ("… " if start > 0 else "") + excerpt + (" …" if stop < len(terms) else "")


def answer_queries(index: Index, queries: list[Query]) -> list[str]:
    """Return the part of the report for each query. Only the first process gets them."""
    team = index.team
    index.prepare(list(dict.fromkeys([term for query in queries for term in query.terms])))
    found = [search(index, query, RESULTS_PER_QUERY) for query in queries]
    keys = [(matches.total, [rank(match) for match in matches]) for matches in found]
    lines: dict[tuple[int, int], str] = {}  # By the number of the query and the rank.
    totals: list[int] = []
    for number, shares in enumerate(zip(*team.gather(keys), strict=True)):
        totals.append(sum([total for total, _ in shares]))
        best = sorted([key for _, own in shares for key in own])[:RESULTS_PER_QUERY]
        # The ids are unique, so equal keys are the same document.
        own_keys = shares[team.number][1]
        for (document, score), key in zip(found[number], own_keys, strict=True):
            if key not in best:
                break
            place = best.index(key) + 1
            lines[number, place] = describe_match(document, score, place, queries[number])
    all_lines: dict[tuple[int, int], str] = {}
    for share in team.gather(lines, everywhere=False):
        all_lines |= share
    if team.number:
        return []
    report: list[str] = []
    for number, (query, total) in enumerate(zip(queries, totals, strict=True)):
        report.append(f"{query.id}: {query.text} ({total} matches)")
        for place in range(1, min(total, RESULTS_PER_QUERY) + 1):
            report.append(all_lines[number, place])
    return report


def describe_match(document: Document, score: float, place: int, query: Query) -> str:
    title, author = document.title or "(untitled)", document.author or "(unknown)"
    day = document.date.isoformat() if document.date else "no date"
    excerpt = make_excerpt(document.raw_text, set(query.terms))
    return f"  {place}. {score:.4f} {document.id} | {title} | {author} | {day}\n     {excerpt}"


def most_common(
    team: Team, tables: dict[str, dict[str, int]], limit: int
) -> dict[str, list[tuple[str, int]]]:
    """Return the highest counts of each table, with equal counts in alphabetical order.

    Each process has its own counts, which have to be added up. Adding up whole tables is slow, so
    the processes first propose only their highest counts. The sums of the other counts are less
    than the sum of the lowest proposed ones, which nearly always shows that they don't matter.
    """
    proposals: dict[str, tuple[list[str], int]] = {}
    for name, counts in tables.items():
        lowest = sorted(counts.values())[-LEADERS] if len(counts) > LEADERS else 0
        proposals[name] = ([key for key, n in counts.items() if n >= lowest], max(lowest - 1, 0))
    all_proposals = team.gather(proposals)
    names = sorted(set().union(*all_proposals))
    candidates: dict[str, list[str]] = {}
    highest_others: dict[str, int] = {}
    for name in names:
        shares = [share[name] for share in all_proposals if name in share]
        # Sorted, because all processes need the same order and the order of sets is random.
        candidates[name] = sorted(set().union(*[keys for keys, _ in shares]))
        highest_others[name] = sum(highest for _, highest in shares)

    def add_up() -> dict[str, list[tuple[str, int]]]:
        own = [[tables.get(name, {}).get(key, 0) for key in candidates[name]] for name in names]
        result: dict[str, list[tuple[str, int]]] = {}
        for name, shares in zip(names, zip(*team.gather(own), strict=True), strict=True):
            sums = zip(candidates[name], map(sum, zip(*shares, strict=True)), strict=True)
            result[name] = sorted(sums, key=lambda item: (-item[1], item[0]))[:limit]
        return result

    result = add_up()
    unclear = [
        name for name in names if highest_others[name] and result[name][-1][1] <= highest_others[name]
    ]
    if unclear:
        for shares in team.gather({name: list(tables.get(name, {})) for name in unclear}):
            for name, keys in shares.items():
                candidates[name] = sorted({*candidates[name], *keys})
        result = add_up()
    return result


def describe_collection(index: Index, left_out: dict[str, int]) -> list[str]:
    """Return the last part of the report. Only the first process gets it."""
    team = index.team
    tables: dict[str, dict[str, int]] = {
        "authors": {name: len(found) for name, found in index.numbers_by_author.items() if name},
        "terms": {term: len(found) for term, found in index.postings.items()},
    }
    year_totals: dict[str, int] = {}
    for year, counts in index.year_counts.items():
        counts.pop(None, None)
        year_totals[year] = sum(counts.values())
        tables[f"year {year}"] = counts
    leaders = most_common(team, tables, 10)
    shares = team.gather((left_out, year_totals, list(index.postings)), everywhere=False)
    if team.number:
        return []
    malformed = sum(counts["malformed"] for counts, _, _ in shares)
    duplicate = sum(counts["duplicate"] for counts, _, _ in shares)
    different_terms = set().union(*[terms for _, _, terms in shares])
    years = []
    for year in sorted(set().union(*[totals for _, totals, _ in shares])):
        total = sum(totals.get(year, 0) for _, totals, _ in shares)
        used = ", ".join(f"{term} ({n})" for term, n in leaders[f"year {year}"][:5])
        years.append(f"  {year}: {total} terms, most often {used}")
    return [
        f"Collection of {index.size} documents",
        f"  left out: {malformed} malformed, {duplicate} duplicate",
        f"  different terms: {len(different_terms)}",
        f"  average length: {index.average_length:.2f}",
        "Years",
        *years,
        "Authors",
        *(f"  {name}: {n}" for name, n in leaders.get("authors", [])),
        "Terms by number of documents",
        *(f"  {term}: {n}" for term, n in leaders.get("terms", [])),
    ]


def make_report(folder: str, team: Team) -> list[str]:
    """Return the lines of the report. Only the first process gets them."""
    index, left_out = build_index(os.path.join(folder, "documents"), team)
    # The queries come last, because most of their words are in CHUNK_TERMS by now.
    parsed = [parse_query(record) for record in read_records(os.path.join(folder, "queries.jsonl"))]
    queries = [query for query in parsed if query is not None]
    return [
        *answer_queries(index, queries),
        f"Malformed queries: {len(parsed) - len(queries)}",
        *describe_collection(index, left_out),
    ]


def main() -> None:
    gc.disable()  # The program makes many objects, but hardly any garbage.
    team = Team(len(os.sched_getaffinity(0)))
    report = make_report(sys.argv[1], team)
    team.finish()
    print("\n".join(report), flush=True)
    os._exit(0)  # Skips freeing all objects one by one.


if __name__ == "__main__":
    main()
