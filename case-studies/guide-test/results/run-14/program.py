"""Index a folder of documents and answer a file of search queries with BM25.

Usage: python program.py data/ (SPEC.md describes the input, the rules and the output)

How it works: the program forks into one process per CPU. All of them run `make_report` on their
own share of the documents and swap the numbers that depend on the whole collection with
`Team.gather`. Each process answers all queries for its share, and the first one prints the report.
"""

from __future__ import annotations  # Compiles faster.

import gc
import marshal
import posix  # The functions of os, without the time that its import takes.
import sys
import unicodedata
from _collections import _count_elements as count_into  # The C loop of collections.Counter.
from _collections import defaultdict, deque  # Importing collections takes longer.
from _json import make_scanner  # The parser of the json module, which takes long to import.
from datetime import date
from itertools import chain, compress, count, repeat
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
LEADERS = 330  # So many of its most frequent terms does each process propose for the statistics.


class Team:
    """The processes that share the work. A team of one, the default, needs no other process."""

    def __init__(self, size: int = 1) -> None:
        self.size = size
        self.number = 0
        # The first process has a reader and a writer for each other process, which have one each.
        self.links: list[tuple[Any, Any]] = []
        for number in range(1, size):
            from_child, to_parent = posix.pipe()
            from_parent, to_child = posix.pipe()
            if posix.fork() == 0:
                self.number = number
                self.links = [(open(from_parent, "rb"), open(to_parent, "wb"))]
                posix.close(from_child)
                posix.close(to_child)
                return
            self.links.append((open(from_child, "rb"), open(to_child, "wb")))
            posix.close(from_parent)
            posix.close(to_parent)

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
            posix._exit(0)
        for _ in self.links:
            posix.wait()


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

    def chunks(self) -> list[str]:
        """Return the parts of the text between spaces. They are kept for the excerpts."""
        if self.raw_text not in CHUNKS:
            CHUNKS[self.raw_text] = self.raw_text.split()
        return CHUNKS[self.raw_text]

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
        # For each chunk the number of a document for each time that it contains the chunk.
        self.chunk_occurrences: dict[str, list[int]] = defaultdict(list)
        # For each term the number of a document for each time that it counts there. The text comes
        # first, and `text_counts` tells how many numbers that are. Then follow the titles.
        self.occurrences: dict[str, list[int]] = {}
        self.text_counts: dict[str, int] = {}
        self.years: list[str] = []
        self.days: list[int] = []  # The dates as ordinal numbers, which start at 1, or else 0.
        self.year_totals: dict[str, int] = {}
        self.numbers_by_author: dict[str, list[int]] = {}  # By exact spelling.
        self.authors_by_fold: dict[str, list[str]] = {}
        # These two describe the documents of the whole team.
        self.size = 0
        self.average_length = 0.0
        # For each term that was searched: what it adds to the scores of the documents.
        self.term_scores: dict[str, dict[int, float]] = {}

    def add(self, document: Document) -> None:
        number = len(self.documents)
        chunks = document.chunks()
        # This is `for chunk in chunks: self.chunk_occurrences[chunk].append(number)` in C.
        lists = map(self.chunk_occurrences.__getitem__, chunks)
        deque(map(list.append, lists, repeat(number)), maxlen=0)
        self.documents.append(document)
        self.lengths.append(len(chunks))  # `complete` corrects this.
        self.years.append(str(document.date.year) if document.date else "no date")
        self.days.append(document.date.toordinal() if document.date else 0)
        if document.author in self.numbers_by_author:
            self.numbers_by_author[document.author].append(number)
        else:
            self.numbers_by_author[document.author] = [number]
            self.authors_by_fold.setdefault(fold(document.author), []).append(document.author)

    def complete(self) -> None:
        """Work out what depends on all documents, after the last one was added."""
        lengths = self.lengths
        CHUNK_TERMS.learn(list(self.chunk_occurrences))
        by_term: dict[Any, list[int]] = defaultdict(list)  # None stands for the stop words.
        terms_of_chunks = map(CHUNK_TERMS.__getitem__, self.chunk_occurrences)
        for term, numbers in zip(terms_of_chunks, self.chunk_occurrences.values(), strict=True):
            by_term[term] += numbers
        for terms in CHUNK_TERMS.tuples & by_term.keys():
            numbers = by_term.pop(terms)
            for term in terms:
                by_term[term] += numbers
            for number in numbers:
                lengths[number] += len(terms) - 1
        stop_words: dict[int, int] = {}
        count_into(stop_words, by_term.pop(None, ()))
        for number, amount in stop_words.items():
            lengths[number] -= amount
        self.occurrences = by_term
        self.text_counts = {term: len(numbers) for term, numbers in by_term.items()}
        for year, length in zip(self.years, lengths, strict=True):
            self.year_totals[year] = self.year_totals.get(year, 0) + length
        for number, document in enumerate(self.documents):
            title_terms = extract_terms(document.raw_title)
            lengths[number] += TITLE_WEIGHT * len(title_terms)
            for term in title_terms:
                by_term[term] += [number] * TITLE_WEIGHT
        shares = self.team.gather((len(self.documents), sum(lengths)))
        self.size = sum(size for size, _ in shares)
        self.average_length = sum(length for _, length in shares) / self.size if self.size else 0.0

    def prepare(self, terms: list[str]) -> None:
        """Work out the scores that the terms give. It's faster to do that for many at once."""
        found: list[dict[int, int]] = []  # For each term its frequency in the documents.
        for term in terms:
            frequencies: dict[int, int] = {}
            count_into(frequencies, self.occurrences.get(term, ()))
            found.append(frequencies)
        totals = map(sum, zip(*self.team.gather([len(frequencies) for frequencies in found])))
        average = self.average_length
        factor = K1 + 1
        parts = [K1 * (1 - B + B * length / average) for length in self.lengths]
        for term, frequencies, total in zip(terms, found, totals, strict=True):
            rarity = log(1 + (self.size - total + 0.5) / (total + 0.5))
            self.term_scores[term] = {
                number: rarity * frequency * factor / (frequency + parts[number])
                for number, frequency in frequencies.items()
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


PUNCTUATION = ",.;:?!"  # These often follow a word.


class ChunkTerms(dict[str, "str | None | tuple[str | None, ...]"]):
    """Remembers the term of each chunk, which is what stands between two spaces.

    Nearly all chunks are one word with punctuation around it. They have a term, or None for a stop
    word. The others have a tuple with the terms of all their words, which is also put in `tuples`.
    """

    def __init__(self) -> None:
        self.tuples: set[tuple[str | None, ...]] = set()

    def __missing__(self, chunk: str) -> str | None | tuple[str | None, ...]:
        term: str | None | tuple[str | None, ...]
        if chunk.isalnum() and chunk.isascii():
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


    def learn(self, chunks: list[str]) -> None:
        """Find the terms of many chunks, which is faster than one at a time.

        Chunks contain no line breaks, so `lower` can treat all of them at once. Those that aren't
        ASCII are left to `__missing__`.
        """
        chunks = list(filter(str.isascii, chunks))
        words = map(str.rstrip, "\n".join(chunks).lower().split("\n"), repeat(PUNCTUATION))
        terms = list(map(self.__getitem__, words))
        self.update(zip(chunks, terms))  # No `strict`: without chunks there is still one word.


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


CHUNKS: dict[str, list[str]] = {}  # The chunks of each text that was indexed.
SPLIT_TEXTS: dict[str, tuple[list[str], list[str | None], bool]] = {}


def split_text(text: str) -> tuple[list[str], list[str | None], bool]:
    """Return the chunks of a text and what `to_terms` returns for them, and remember that."""
    if text not in SPLIT_TEXTS:
        chunks = CHUNKS[text] if text in CHUNKS else text.split()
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
        names = sorted(name for name in posix.listdir(folder) if name.endswith(".jsonl"))
    except FileNotFoundError:
        return
    paths = [f"{folder}/{name}" for name in names]
    sizes = [posix.stat(path).st_size for path in paths]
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
    parts = [index.term_scores[term] for term in terms]
    # Copying is faster than adding, so the larger one of the first two is copied. Any other change
    # of the order could change the last digit of a sum.
    parts[:2] = sorted(parts[:2], key=len, reverse=True)
    scores = parts[0].copy()
    for part in parts[1:]:
        for number, score in part.items():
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
        earliest = (query.earliest or date.min).toordinal()
        latest = (query.latest or date.max).toordinal()
        days = index.days
        scores = {
            number: score
            for number, score in scores.items()
            if earliest <= days[number] <= latest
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
        if not (query.author or query.earliest or query.latest):
            # Look only at the rarest term that is in enough documents. As other terms only add to
            # a score, the best documents have at least the scores that this term gives alone.
            found = [index.term_scores[term] for term in query.terms]
            rarest = min([part for part in found if len(part) >= limit], key=len, default=scores)
        else:
            rarest = scores
        sure = sorted(rarest.values())[-limit]
        # Scores that differ by less than this can be equal after rounding.
        lowest = sure - 2e-6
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
            if len(found) == len(positions):
                break  # No other window can have more.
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
        own_keys = shares[team.number][1]
        if not own_keys:
            continue
        best = sorted(chain(*[keys for _, keys in shares]))[:RESULTS_PER_QUERY]
        # The ids are unique, so equal keys are the same document.
        for (document, score), key in zip(found[number], own_keys, strict=True):
            if key > best[-1]:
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


def most_common(counts: dict[str, int], limit: int) -> list[tuple[str, int]]:
    """Return the highest counts, with equal counts in alphabetical order."""
    return sorted(
        [item for item in counts.items() if item[1]], key=lambda item: (-item[1], item[0])
    )[:limit]


def count_terms(index: Index, year: str | None) -> dict[str, int]:
    """Return how often the texts of a year use each term, or its documents if there's no year."""
    if year is None:
        return {term: len(set(numbers)) for term, numbers in index.occurrences.items()}
    counts: dict[Any, int] = {}
    for document, its_year in zip(index.documents, index.years, strict=True):
        if its_year == year:
            count_into(counts, split_text(document.raw_text)[1])
    counts.pop(None, None)
    return counts


def find_common_terms(index: Index, years: list[str]) -> dict[str | None, list[tuple[str, int]]]:
    """Return the 5 most common terms of each year, and under None the 10 in most documents.

    Counting everything is slow, so first only the terms that occur most often are counted.
    The other terms can't have higher counts than their number of occurrences in all years. If that
    doesn't show that they don't matter, which happens for years with few documents, everything is
    counted for that year.
    """
    team = index.team
    text_counts = index.text_counts
    proposed = sorted(text_counts, key=text_counts.__getitem__, reverse=True)
    in_texts = text_counts[proposed[LEADERS]] if len(proposed) > LEADERS else 0
    del proposed[LEADERS:]
    others = index.occurrences.keys() - set(proposed)
    in_all = max([len(index.occurrences[term]) for term in others], default=0)
    proposals = team.gather((proposed, in_texts, in_all))
    highest_in_texts = sum(highest for _, highest, _ in proposals)
    highest_in_all = sum(highest for _, _, highest in proposals)
    candidates = set().union(*[terms for terms, _, _ in proposals])

    counts: dict[str | None, dict[str, int]] = {name: {} for name in (None, *years)}
    for term in candidates:
        numbers = index.occurrences.get(term, [])
        counts[None][term] = len(set(numbers))
        by_year: dict[str, int] = {}
        text_numbers = numbers[: index.text_counts.get(term, 0)]
        count_into(by_year, map(index.years.__getitem__, text_numbers))
        for year, n in by_year.items():
            counts[year][term] = n

    def add_up() -> dict[str | None, list[tuple[str, int]]]:
        shares = team.gather(counts)
        return {
            name: most_common(add_counts([share[name] for share in shares]), 5 if name else 10)
            for name in counts
        }

    common = add_up()
    unclear: list[str | None] = []
    for name, leaders in common.items():
        highest_other = highest_in_texts if name else highest_in_all
        if highest_other and (len(leaders) < (5 if name else 10) or leaders[-1][1] <= highest_other):
            unclear.append(name)
    if unclear:
        counts = {name: count_terms(index, name) for name in unclear}
        common |= add_up()
    return common


def add_counts(shares: list[dict[str, int]]) -> dict[str, int]:
    total = shares[0].copy()
    for share in shares[1:]:
        for key, n in share.items():
            total[key] = total.get(key, 0) + n
    return total


def describe_collection(index: Index, left_out: dict[str, int]) -> list[str]:
    """Return the last part of the report. Only the first process gets it."""
    team = index.team
    authors = {name: len(numbers) for name, numbers in index.numbers_by_author.items() if name}
    left_out, year_totals, authors = (
        add_counts(list(shares))
        for shares in zip(*team.gather((left_out, index.year_totals, authors)), strict=True)
    )
    common_terms = find_common_terms(index, sorted(year_totals))
    # One long string is faster to send than many short ones.
    shares = team.gather("\n".join(index.occurrences), everywhere=False)
    terms = set().union(*[share.split("\n") for share in shares if share])
    if team.number:
        return []
    years: list[str] = []
    for year, total in sorted(year_totals.items()):
        used = ", ".join([f"{term} ({n})" for term, n in common_terms[year][:5]])
        years.append(f"  {year}: {total} terms, most often {used}")
    return [
        f"Collection of {index.size} documents",
        f"  left out: {left_out['malformed']} malformed, {left_out['duplicate']} duplicate",
        f"  different terms: {len(terms)}",
        f"  average length: {index.average_length:.2f}",
        "Years",
        *years,
        "Authors",
        *(f"  {name}: {n}" for name, n in most_common(authors, 10)),
        "Terms by number of documents",
        *(f"  {term}: {n}" for term, n in common_terms[None]),
    ]


def make_report(folder: str, team: Team) -> list[str]:
    """Return the lines of the report. Only the first process gets them."""
    index, left_out = build_index(f"{folder}/documents", team)
    # The queries come last, because most of their words are in CHUNK_TERMS by now.
    parsed = [parse_query(record) for record in read_records(f"{folder}/queries.jsonl")]
    queries = [query for query in parsed if query is not None]
    return [
        *answer_queries(index, queries),
        f"Malformed queries: {len(parsed) - len(queries)}",
        *describe_collection(index, left_out),
    ]


def main() -> None:
    gc.disable()  # The program makes many objects, but hardly any garbage.
    team = Team(len(posix.sched_getaffinity(0)))
    report = make_report(sys.argv[1], team)
    team.finish()
    print("\n".join(report), flush=True)
    posix._exit(0)  # Skips freeing all objects one by one.


if __name__ == "__main__":
    main()
