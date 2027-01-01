"""Index a folder of documents and answer a file of search queries with BM25.

Usage: python program.py data/ (SPEC.md describes the input, the rules and the output)

How it gets fast: several processes each index a share of the documents (see Team), every
different piece of text between two spaces is turned into a term only once (see TermTable), and
a search leaves out documents that can't be among the best. Most of a short run is the start of
Python, so modules that are slow to import (re, json, dataclasses, pathlib) aren't used.
"""

import gc
import marshal
import os
import sys
import unicodedata
from _bisect import bisect_left, bisect_right
from _collections import _count_elements, defaultdict  # What Counter uses, without its import.
from _json import make_scanner  # The C parser behind json.loads, without importing re.
from datetime import date
from itertools import compress
from math import log

lazy from collections.abc import Iterator
lazy from pathlib import Path
lazy from typing import Any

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

ROUNDING = 2e-6  # More than rounding to 6 decimals can change the difference of two scores.
MAX_PROCESSES = 4
BYTES_PER_PROCESS = 200_000  # With less to read than this, another process doesn't pay off.
COUNTS_SENT = 60  # So many of the highest counts are sent at first, see merge_highest.


class Team:
    """Processes that run the same code, each on its own share of the documents.

    Process 0 is the one that was started. The others are forked from it and end with leave().
    All of them have to call gather and broadcast in the same order.
    """

    def __init__(self, size: int) -> None:
        self.size = size
        self.number = 0
        self.children: list[int] = []
        self.channels: list[tuple[int, int]] = []  # to read from and to write to
        for number in range(1, size):
            from_child, to_parent = os.pipe()
            from_parent, to_child = os.pipe()
            child = os.fork()
            if child == 0:
                self.number = number
                self.children = []
                # Without the ends of the others, a process that fails closes its pipes for all.
                for descriptor in (from_child, to_child, *sum(self.channels, ())):
                    os.close(descriptor)
                self.channels = [(from_parent, to_parent)]
                return
            os.close(to_parent)
            os.close(from_parent)
            self.children.append(child)
            self.channels.append((from_child, to_child))

    def gather(self, value: Any) -> list[Any]:
        """Return the values of all processes in process 0, and an empty list in the others."""
        if self.number:
            send(self.channels[0][1], value)
            return []
        return [value, *(receive(source) for source, _ in self.channels)]

    def broadcast(self, value: Any) -> Any:
        """Return the value of process 0 in every process."""
        if self.number:
            return receive(self.channels[0][0])
        for _, target in self.channels:
            send(target, value)
        return value

    def leave(self) -> None:
        """End this process if it is a child, and wait for the children if it isn't."""
        if self.number:
            os._exit(0)
        for child in self.children:
            os.waitpid(child, 0)


def send(target: int, value: Any) -> None:
    content = marshal.dumps(value)
    message = memoryview(len(content).to_bytes(8) + content)
    while message:
        message = message[os.write(target, message) :]


def receive(source: int) -> Any:
    return marshal.loads(read_bytes(source, int.from_bytes(read_bytes(source, 8))))


def read_bytes(source: int, size: int) -> bytes:
    parts = []
    while size:
        part = os.read(source, size)
        if not part:
            raise EOFError("another process of the team has failed")
        parts.append(part)
        size -= len(part)
    return b"".join(parts)


class Document:
    __slots__ = ("id", "title", "author", "date", "text")

    def __init__(self, id: str, title: str, author: str, date: date | None, text: str) -> None:
        self.id = id
        self.title = title
        self.author = author
        self.date = date
        self.text = text

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Document):
            return NotImplemented
        return all(getattr(self, name) == getattr(other, name) for name in self.__slots__)

    def __hash__(self) -> int:
        return hash(self.id)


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


def date_rank(document: Document) -> int:
    """Return a number that is lower for newer documents, and highest without a date."""
    return -document.date.toordinal() if document.date else 0


class Index:
    """The documents of this process, and for each term those that contain it.

    Documents are numbered in the order in which equal scores are shown: the newest first. So a
    lower number wins a tie, and the documents between two dates have consecutive numbers.
    """

    def __init__(self, documents: list[Document]) -> None:
        documents.sort(key=lambda document: (date_rank(document), document.id))
        self.documents = documents
        self.date_ranks = list(map(date_rank, documents))
        self.lengths: list[int] = []
        # For each term the number of each document with it, and how often it occurs there.
        self.postings: dict[str, dict[int, int]] = defaultdict(dict)
        self.year_counts: dict[str, dict[str, int]] = defaultdict(dict)
        self.numbers_by_author: dict[str, list[int]] = defaultdict(list)
        self.numbers_by_folded_author: dict[str, list[int]] = defaultdict(list)
        self.weights: dict[str, TermWeights] = {}
        for number, document in enumerate(documents):
            self.add(number, document)
        # These three are about the whole collection, see use_totals.
        self.document_counts: dict[str, int] = {}
        self.document_count = 0
        self.average_length = 0.0

    def add(self, number: int, document: Document) -> None:
        text_terms = extract_terms(document.text)
        title_terms = extract_terms(document.title)
        frequencies: dict[str, int] = {}
        _count_elements(frequencies, text_terms)
        for term in title_terms:
            frequencies[term] = frequencies.get(term, 0) + TITLE_WEIGHT
        postings = self.postings
        for term, frequency in frequencies.items():
            postings[term][number] = frequency
        self.lengths.append(len(text_terms) + TITLE_WEIGHT * len(title_terms))
        year = str(document.date.year) if document.date else "no date"
        _count_elements(self.year_counts[year], text_terms)
        self.numbers_by_author[document.author].append(number)

    def use_totals(self, count: int, length: int, document_counts: dict[str, int]) -> None:
        """Set what the scores need to know about the documents of all processes."""
        self.document_count = count
        self.document_counts = document_counts
        self.average_length = average = length / count if count else 0.0
        if average:
            self.length_parts = [K1 * (1 - B + B * length / average) for length in self.lengths]

    def get_weights(self, term: str) -> TermWeights | None:
        """Return what the term adds to the scores, or None if no document here has it."""
        weights = self.weights.get(term)
        if weights is None and term in self.postings:
            count = self.document_counts[term]
            rarity = log(1 + (self.document_count - count + 0.5) / (count + 0.5))
            weights = TermWeights(self.postings[term], rarity, self.length_parts)
            self.weights[term] = weights
        return weights

    def find_dates(self, earliest: date | None, latest: date | None) -> tuple[int, int]:
        """Return the first number of the documents between two dates, and the one after them."""
        ranks = self.date_ranks
        if not earliest and not latest:
            return 0, len(ranks)
        # A date has a negative rank, so a limit of -1 leaves out the documents without one.
        highest = -earliest.toordinal() if earliest else -1
        start = bisect_left(ranks, -latest.toordinal()) if latest else 0
        return start, max(start, bisect_right(ranks, highest))

    def find_author(self, folded_name: str) -> list[int]:
        """Return the numbers of the documents by an author, whose name went through fold."""
        if not self.numbers_by_folded_author:
            for name, numbers in self.numbers_by_author.items():
                self.numbers_by_folded_author[fold(name)] += numbers
        return self.numbers_by_folded_author.get(folded_name, [])


class TermWeights:
    """What one term adds to the BM25 score of each document that contains it."""

    __slots__ = ("by_number", "highest", "members")

    def __init__(
        self, postings: dict[int, int], rarity: float, length_parts: list[float]
    ) -> None:
        self.by_number = {
            number: rarity * frequency * (K1 + 1) / (frequency + length_parts[number])
            for number, frequency in postings.items()
        }
        self.highest = max(self.by_number.values())
        self.members = pack_numbers(postings, len(length_parts))


def pack_numbers(numbers: Any, size: int) -> int:
    """Return a set of document numbers as an integer with one byte for each document.

    Python combines such integers with | and & and counts them with bit_count in C.
    """
    flags = bytearray(size)
    for number in numbers:
        flags[number] = 1
    return int.from_bytes(flags, "little")


def fold(text: str) -> str:
    """Return the text in lower case and without accents."""
    if text.isascii():
        return text.lower()
    decomposed = unicodedata.normalize("NFKD", text.casefold().replace("’", "'"))
    return "".join([char for char in decomposed if not unicodedata.combining(char)])


def stem(word: str) -> str:
    if word[-1:] not in LAST_LETTERS:
        return word
    for ending, replacement in ENDINGS.items():
        if word.endswith(ending) and len(word) - len(ending) >= MIN_STEM:
            return word.removesuffix(ending) + replacement
    return word


def to_term(word: str) -> str | None:
    """Return the form under which a word is indexed, or None for a stop word."""
    folded = fold(word)
    return None if folded in STOPWORDS else stem(folded)


def find_words(text: str) -> list[tuple[int, int]]:
    """Return where each run of letters and digits, with single apostrophes inside, is."""
    if text.isalnum():
        return [(0, len(text))]
    if text[:-1].isalnum():  # Mostly a word with a comma or a full stop.
        return [(0, len(text) - 1)]
    words = []
    start = -1
    for position, char in enumerate(text):
        if char.isalnum():
            if start < 0:
                start = position
        elif start >= 0 and not (char in "'’" and text[position + 1 : position + 2].isalnum()):
            words.append((start, position))
            start = -1
    if start >= 0:
        words.append((start, len(text)))
    return words


# Turns capital ASCII letters in UTF-8 into small ones, and all ASCII characters that can't be in
# a word into spaces. Other characters consist of bytes from 128, which stay as they are.
SPACED = bytes(
    ord(chr(byte).lower() if chr(byte).isalnum() or chr(byte) == "'" else " ") for byte in range(128)
) + bytes(range(128, 256))


def encode(text: str) -> bytes:
    return text.encode("utf-8", "surrogatepass")  # JSON can hold half of a surrogate pair.


def decode(content: bytes) -> str:
    return content.decode("utf-8", "surrogatepass")


class TermTable(dict[bytes, "str | None | tuple[str | None, ...]"]):
    """The term of each token, which is a piece of text between two spaces, see SPACED.

    The value is the term of the only word in the token, or None if that is a stop word. Tokens
    with no word or several, which need characters such as a dash, have a tuple with the result
    of to_term for each word. The rare word of which folding leaves nothing is in a tuple too, so
    that only stop words and tokens without a word are false.
    """

    def __init__(self) -> None:
        self.tuples: set[tuple[str | None, ...]] = set()

    def __missing__(self, token: bytes) -> str | None | tuple[str | None, ...]:
        if token.isalnum():  # This is about ASCII only. SPACED has folded these words already.
            word = token.decode()
            self[token] = term = None if word in STOPWORDS else stem(word)
            return term
        text = decode(token)
        terms = tuple([to_term(text[start:stop]) for start, stop in find_words(text)])
        if len(terms) == 1 and terms[0] != "":
            self[token] = terms[0]
            return terms[0]
        self.tuples.add(terms)
        self[token] = terms
        return terms

    def has_tuples(self, terms: list[Any]) -> bool:
        return bool(self.tuples) and not self.tuples.isdisjoint(terms)


TERMS = TermTable()
# The result of look_up_terms for each text, because excerpts need it again.
KNOWN_TEXTS: dict[str, list[Any]] = {}


def look_up_terms(text: str) -> list[Any]:
    """Return what TermTable has for each token of the text."""
    terms = KNOWN_TEXTS.get(text)
    if terms is None:
        tokens = encode(text).translate(SPACED).split()
        KNOWN_TEXTS[text] = terms = list(map(TERMS.__getitem__, tokens))
    return terms


def split_tuples(terms: list[Any]) -> list[str | None]:
    """Return a list with one term or None for each word."""
    parts = [term if isinstance(term, tuple) else (term,) for term in terms]
    return [term for part in parts for term in part]


def extract_terms(text: str) -> list[str]:
    terms = look_up_terms(text)
    if TERMS.has_tuples(terms):
        return [term for term in split_tuples(terms) if term is not None]
    return list(filter(None, terms))


def clean(value: object) -> str:
    """Return a text field in composed form and on one line, or "" if it isn't text."""
    if not isinstance(value, str):
        return ""
    text = unicodedata.normalize("NFC", value)
    if "\n" in text:
        text = text.replace("\n", " ")
    while "  " in text:
        text = text.replace("  ", " ")
    # The space is the only whitespace that counts as printable.
    return text.strip(" ") if text.isprintable() else " ".join(text.split())


def parse_date(value: object) -> date | None:
    try:
        return date.fromisoformat(clean(value))
    except ValueError:
        return None


def parse_document(record: dict[str, Any]) -> Document | None:
    document = Document(
        id=clean(record.get("id")),
        title=clean(record.get("title")),
        author=clean(record.get("author")),
        date=parse_date(record.get("date")),
        text=clean(record.get("text")),
    )
    return document if document.id and document.text else None


def parse_query(record: dict[str, Any]) -> Query | None:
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


class JsonOptions:
    """What json.JSONDecoder passes to the C parser by default."""

    strict = True
    object_hook = object_pairs_hook = array_hook = None
    parse_float = parse_constant = float
    parse_int = int


parse_json = make_scanner(JsonOptions)


def read_records(
    path: Path | str, start: int = 0, stop: int | None = None
) -> Iterator[dict[str, Any]]:
    """Yield the object on each line of a file, or an empty one if the line holds no object.

    With start and stop, only the lines that begin between these two bytes are read.
    """
    with open(path, "rb") as file:
        content = file.read()
    first = find_line(content, start)
    text = content[first : len(content) if stop is None else find_line(content, stop)].decode()
    if "\r" in text:
        text = text.replace("\r\n", "\n").replace("\r", "\n")
    for line in text.split("\n"):
        if not line or line.isspace():
            continue
        line = line.strip(" \t\r\n")  # What JSON allows around a value.
        record = None
        if line[0] == "{" and line[-1] == "}":
            try:
                record, end = parse_json(line, 0)
            except (StopIteration, ValueError):
                pass
            else:
                if end != len(line):
                    record = None
        yield {} if record is None else record


def find_line(content: bytes, position: int) -> int:
    """Return where the first line begins that doesn't begin before the position."""
    if position <= 0:
        return 0
    return content.find(b"\n", position - 1) + 1 or len(content)


def list_files(folder: Path | str) -> list[tuple[str, int]]:
    """Return the path and the size of each file with documents, in the order of the names."""
    try:
        names = sorted(name for name in os.listdir(folder) if name.endswith(".jsonl"))
    except OSError:
        return []
    paths = [os.path.join(folder, name) for name in names]
    return [(path, os.stat(path).st_size) for path in paths]


def read_share(folder: Path | str, team: Team) -> Iterator[dict[str, Any]]:
    """Yield the records in this process's share of the bytes of all files."""
    files = list_files(folder)
    total = sum(size for _, size in files)
    start = total * team.number // team.size
    stop = total * (team.number + 1) // team.size
    for path, size in files:
        if start < size and stop > 0:
            yield from read_records(path, start, stop)
        start -= size
        stop -= size


def add_counts(tables: list[dict[str, int]]) -> dict[str, int]:
    """Return the sum of several tables of counts."""
    totals = dict(tables[0]) if tables else {}
    for table in tables[1:]:
        for key, count in table.items():
            totals[key] = totals.get(key, 0) + count
    return totals


def build_index(folder: Path | str, team: Team | None = None) -> tuple[Index, dict[str, int]]:
    """Index this process's share of a folder and count the records that were left out."""
    team = team or Team(1)
    records = list(map(parse_document, read_share(folder, team)))
    valid = [document for document in records if document is not None]
    all_ids = team.broadcast(team.gather([document.id for document in valid]))
    # Of several documents with one id, the first counts, also if another process has it.
    known_ids = {known for ids in all_ids[: team.number] for known in ids}
    documents = []
    for document in valid:
        if document.id not in known_ids:
            known_ids.add(document.id)
            documents.append(document)
    index = Index(documents)
    counts = {term: len(found) for term, found in index.postings.items()}
    shares = team.gather((len(documents), sum(index.lengths), counts))
    index.use_totals(
        *team.broadcast(
            (
                sum(count for count, _, _ in shares),
                sum(length for _, length, _ in shares),
                add_counts([counts for _, _, counts in shares]),
            )
        )
    )
    left_out = {
        "malformed": len(records) - len(valid),
        "duplicate": len(valid) - len(documents),
    }
    return index, add_counts(team.gather(left_out))


def count_matches(index: Index, query: Query) -> int:
    """Return how many documents have one of the terms and pass the filters."""
    members = 0
    for term in query.terms:
        if weights := index.get_weights(term):
            members |= weights.members
    start, stop = index.find_dates(query.earliest, query.latest)
    if query.author:
        members &= pack_numbers(index.find_author(query.author), len(index.documents))
    return (members >> 8 * start & (1 << 8 * (stop - start)) - 1).bit_count()


def search(index: Index, query: Query, limit: int | None = None) -> list[tuple[Document, float]]:
    """Return the documents that match the query with their scores, the best first.

    With a limit, only so many are returned.
    """
    weights = [found for term in query.terms if (found := index.get_weights(term))]
    start, stop = index.find_dates(query.earliest, query.latest)
    filtered = stop - start < len(index.documents)
    authors = set(index.find_author(query.author)) if query.author else None
    scores: dict[int, float] = {}
    lowest = 0.0  # A document with a lower score can't be among the best.
    remaining = sum(term.highest for term in weights)
    # Begin with the terms that can add most. Once the documents that have none of these can't
    # reach the best ones any more, the other terms need no search.
    for term in sorted(weights, key=lambda term: term.highest, reverse=True):
        if remaining + ROUNDING < lowest:
            break
        remaining -= term.highest
        numbers = term.by_number.keys()
        if authors is not None:
            numbers = numbers & authors
        if filtered:
            numbers = [number for number in numbers if start <= number < stop]
        if scores:
            numbers = [number for number in numbers if number not in scores]
        # Add in the order of the query, because the order can change the last digits.
        totals = [other.by_number.get for other in weights]
        sums = [totals[0](number, 0.0) for number in numbers]
        for get_weight in totals[1:]:
            sums = [score + get_weight(number, 0.0) for score, number in zip(sums, numbers)]
        scores.update(zip(numbers, sums))
        if limit is not None and len(scores) > limit:
            lowest = sorted(scores.values(), reverse=True)[limit - 1] - ROUNDING
    best = [(-round(score, 6), number) for number, score in scores.items() if score >= lowest]
    best.sort()
    return [(index.documents[number], -score) for score, number in best[:limit]]


def find_best_window(terms: list[str | None], wanted: set[str]) -> tuple[int, list[int]]:
    """Return the first word of the excerpt with the most different, then the most, wanted terms,
    and the positions of all wanted terms."""
    hits = list(compress(range(len(terms)), map(wanted.__contains__, terms)))
    last_start = max(0, len(terms) - EXCERPT_WORDS)
    best_start, best_quality = 0, (0, 0)
    first = after = 0  # The hits in the window are hits[first:after].
    for position in hits:
        start = max(0, min(position - LEAD_WORDS, last_start))
        while hits[first] < start:
            first += 1
        while after < len(hits) and hits[after] < start + EXCERPT_WORDS:
            after += 1
        quality = (len({terms[hit] for hit in hits[first:after]}), after - first)
        if quality > best_quality:
            best_start, best_quality = start, quality
    return best_start, hits


def find_tokens(content: bytes, start: int) -> list[tuple[int, int]]:
    """Return where the tokens of an excerpt are that begins with the token number start."""
    spaced = content.translate(SPACED)
    rest = spaced.split(None, start)[start]
    position = len(spaced) - len(rest)
    places = []
    for token in rest.split(None, EXCERPT_WORDS)[:EXCERPT_WORDS]:
        position = spaced.index(token, position)
        places.append((position, position + len(token)))
        position += len(token)
    return places


def trim(content: bytes, place: tuple[int, int]) -> tuple[int, int]:
    """Return where the only word in a token is."""
    start, stop = place
    token = content[start:stop]
    if token.isalnum():
        return place
    text = decode(token)
    first, after = find_words(text)[0]
    return start + len(encode(text[:first])), start + len(encode(text[:after]))


def make_excerpt(text: str, wanted: set[str]) -> str:
    """Return the best part of the text on one line, with the wanted words in square brackets."""
    terms = look_up_terms(text)
    content = encode(text)
    if TERMS.has_tuples(terms):  # Not every token is one word, so look at each character.
        terms = split_tuples(terms)
        start, hits = find_best_window(terms, wanted)
        places = [
            (len(encode(text[:first])), len(encode(text[:after])))
            for first, after in find_words(text)[start : start + EXCERPT_WORDS]
        ]
    elif terms:
        start, hits = find_best_window(terms, wanted)
        places = find_tokens(content, start)
    if not terms:
        return "(no words)"
    stop = start + len(places)
    position = trim(content, places[0])[0]
    pieces = ["… "] if start > 0 else []
    for hit in hits:
        if start <= hit < stop:
            first, after = trim(content, places[hit - start])
            pieces += decode(content[position:first]), "[", decode(content[first:after]), "]"
            position = after
    pieces.append(decode(content[position : trim(content, places[-1])[1]]))
    if stop < len(terms):
        pieces.append(" …")
    return "".join(pieces)


def describe_match(rank: int, document: Document, score: float, wanted: set[str]) -> str:
    title, author = document.title or "(untitled)", document.author or "(unknown)"
    day = document.date.isoformat() if document.date else "no date"
    return (
        f"  {rank}. {score:.4f} {document.id} | {title} | {author} | {day}\n"
        f"     {make_excerpt(document.text, wanted)}"
    )


def answer(index: Index, queries: list[Query], team: Team) -> list[str]:
    """Return the lines of the report for all queries, in process 0."""
    found = [search(index, query, RESULTS_PER_QUERY) for query in queries]
    counts = [count_matches(index, query) for query in queries]
    keys = [
        [
            (-score, date_rank(document), document.id, team.number, place)
            for place, (document, score) in enumerate(matches)
        ]
        for matches in found
    ]
    shares = team.gather((counts, keys))
    # For each process the results that it has to describe: query, rank, place in its own list.
    chosen: list[list[tuple[int, int, int]]] = [[] for _ in shares]
    if shares:
        for number, parts in enumerate(zip(*(keys for _, keys in shares))):
            best = sorted([key for part in parts for key in part])
            for rank, (*_, process, place) in enumerate(best[:RESULTS_PER_QUERY], start=1):
                chosen[process].append((number, rank, place))
    wanted = [set(query.terms) for query in queries]
    descriptions = team.gather(
        [
            describe_match(rank, *found[number][place], wanted[number])
            for number, rank, place in team.broadcast(chosen)[team.number]
        ]
    )
    if not shares:
        return []
    totals = map(sum, zip(*(counts for counts, _ in shares)))
    results: list[list[tuple[int, str]]] = [[] for _ in queries]
    for choices, texts in zip(chosen, descriptions):
        for (number, rank, _), text in zip(choices, texts):
            results[number].append((rank, text))
    lines = []
    for query, total, matches in zip(queries, totals, results):
        lines.append(f"{query.id}: {query.text} ({total} matches)")
        lines += [text for _, text in sorted(matches)]
    return lines


def most_common(counts: dict[str, int], limit: int) -> list[tuple[str, int]]:
    """Return the highest counts, with equal counts in alphabetical order."""
    lowest = sorted(counts.values(), reverse=True)[:limit][-1:]
    highest = [item for item in counts.items() if item[1] >= lowest[0]]
    return sorted(highest, key=lambda item: (-item[1], item[0]))[:limit]


def select_highest(counts: dict[str, int]) -> tuple[int, dict[str, int]]:
    """Return the highest counts, and a limit that none of the others exceeds."""
    if len(counts) <= COUNTS_SENT:
        return 0, counts
    limit = sorted(counts.values(), reverse=True)[COUNTS_SENT]
    return limit, {term: count for term, count in counts.items() if count > limit}


def merge_highest(
    shares: list[tuple[int, dict[str, int]]], limit: int
) -> list[tuple[str, int]] | None:
    """Return the highest sums of counts, or None if what select_highest left out could matter."""
    totals = add_counts([counts for _, counts in shares])
    most_left_out = sum(left_out for left_out, _ in shares)
    if not most_left_out:
        return most_common(totals, limit)
    if len(totals) < limit:
        return None
    best = most_common(totals, limit)
    lowest = best[-1][1]
    if most_left_out >= lowest:
        return None
    for term, total in totals.items():
        if total + most_left_out >= lowest:
            missing = sum(left_out for left_out, counts in shares if term not in counts)
            if missing and total + missing >= lowest:
                return None
    return best


def describe_years(index: Index, team: Team) -> list[str]:
    counts = index.year_counts
    shares = team.gather(
        {year: (sum(used.values()), select_highest(used)) for year, used in counts.items()}
    )
    years = sorted({year for share in shares for year in share})
    best = {
        year: merge_highest([share[year][1] for share in shares if year in share], 5)
        for year in years
    }
    # It is rare that the highest counts of each process aren't enough. Then send all of them.
    unclear = team.broadcast([year for year in years if best[year] is None])
    if unclear:
        complete = team.gather([counts.get(year, {}) for year in unclear])
        for year, tables in zip(unclear, zip(*complete)):
            best[year] = most_common(add_counts(tables), 5)
    return [
        f"  {year}: {sum(share[year][0] for share in shares if year in share)} terms, most often "
        + ", ".join([f"{term} ({n})" for term, n in best[year]])
        for year in years
    ]


def describe_collection(index: Index, left_out: dict[str, int], team: Team) -> list[str]:
    """Return the lines about the whole collection, in process 0."""
    years = describe_years(index, team)
    authors = add_counts(
        team.gather({name: len(found) for name, found in index.numbers_by_author.items() if name})
    )
    if team.number:
        return []
    return [
        f"Collection of {index.document_count} documents",
        f"  left out: {left_out['malformed']} malformed, {left_out['duplicate']} duplicate",
        f"  different terms: {len(index.document_counts)}",
        f"  average length: {index.average_length:.2f}",
        "Years",
        *years,
        "Authors",
        *(f"  {name}: {n}" for name, n in most_common(authors, 10)),
        "Terms by number of documents",
        *(f"  {term}: {n}" for term, n in most_common(index.document_counts, 10)),
    ]


def main() -> None:
    gc.disable()  # The program ends before garbage could matter.
    folder = sys.argv[1]
    documents = os.path.join(folder, "documents")
    parsed = list(map(parse_query, read_records(os.path.join(folder, "queries.jsonl"))))
    queries = [query for query in parsed if query is not None]

    size = sum(size for _, size in list_files(documents))
    team = Team(min(MAX_PROCESSES, os.process_cpu_count() or 1, 1 + size // BYTES_PER_PROCESS))
    index, left_out = build_index(documents, team)
    report = answer(index, queries, team)
    report.append(f"Malformed queries: {len(parsed) - len(queries)}")
    report += describe_collection(index, left_out, team)
    team.leave()
    sys.stdout.write("\n".join(report) + "\n")
    sys.stdout.flush()
    os._exit(0)  # Without taking apart all objects first.


if __name__ == "__main__":
    main()
