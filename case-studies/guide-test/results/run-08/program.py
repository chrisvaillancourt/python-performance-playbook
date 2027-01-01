"""Index a folder of documents and answer a file of search queries with BM25.

Usage: python program.py data/ (SPEC.md describes the input, the rules and the output)

How it is made fast:
- The documents are divided among a few forked processes (see Team). Each one indexes its part and
  answers all queries for it; the first process puts the partial results together.
- Texts are simplified with a byte table and split at whitespace. What a chunk like `bridges` or
  `“café”` means as a term is worked out once and then looked up in TERMS.
- Modules that are slow to import (re, json, dataclasses, typing, pathlib) are avoided.
"""

import gc
import marshal
import math
import os
import sys
import unicodedata

# These are the C parts of `bisect`, `collections.Counter`, `json` and `operator`, without the slow
# imports around them.
from _bisect import bisect_left
from _collections import _count_elements as count_elements
from _json import make_scanner
from _operator import itemgetter
from datetime import date
from itertools import groupby

lazy from collections.abc import Iterator, Sequence
lazy from pathlib import Path

STOPWORDS = frozenset(
    """a about all also an and are as at be been but by can could do for from had has have he her
    his if in into is it it's its more no not of on one only or other our she so some such than that
    the their them then there these they this to was we were what when which who will with would
    you your""".split()
)
# The first ending that fits is replaced, if at least MIN_STEM letters stay in front of it.
ENDINGS = {"'s": "", "ies": "y", "ings": "", "ing": "", "ed": "", "ss": "ss", "s": ""}
# The same by last letter, because most words can be told apart from all endings by that.
ENDINGS_BY_LETTER = {
    letter: [item for item in ENDINGS.items() if item[0][-1] == letter]
    for letter in {ending[-1] for ending in ENDINGS}
}
MIN_STEM = 3

K1, B = 1.2, 0.75
TITLE_WEIGHT = 3
RESULTS_PER_QUERY = 5
EXCERPT_WORDS = 24
LEAD_WORDS = 4
PROCESSES = 4
# This table for bytes.translate changes ASCII letters to lower case and all other ASCII characters
# that can't be part of a word to spaces. The bytes of other characters in UTF-8 stay as they are.
SIMPLER_BYTES = bytes(
    ord(chr(byte).lower()) if chr(byte).isalnum() or chr(byte) == "'" else ord(" ")
    for byte in range(128)
) + bytes(range(128, 256))


class Document:
    __slots__ = ("id", "title", "author", "date", "raw_text")

    def __init__(self, id: str, title: str, author: str, date: date | None, text: str) -> None:
        self.id = id
        self.title = title
        self.author = author
        self.date = date
        self.raw_text = text  # may contain any whitespace, which doesn't matter for indexing

    @property
    def text(self) -> str:
        """The text on one line."""
        return " ".join(self.raw_text.split())

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Document) and all(
            getattr(self, name) == getattr(other, name)
            for name in ("id", "title", "author", "date", "text")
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
    """The documents of one team member by number, and for each term those that contain it.

    The documents are numbered in the order in which equal scores are listed: newest date first,
    those without a date last, then by id. So a range of dates is also a range of numbers.
    """

    def __init__(self, documents: list[Document], wanted: set[str] | None) -> None:
        """Index the documents, with postings only for the wanted terms if there are any given."""
        self.documents = documents = sorted(documents, key=tie_breaker)
        self.days = [tie_breaker(document)[0] for document in documents]
        self.lengths: list[int] = []
        self.text_terms: list[Sequence[str | None]] = []  # with None for stop words
        self.term_scores: dict[str, dict[int, float]] = {}  # filled by score_term
        self.length_norms: list[float] = []  # filled by score_term
        self.numbers_by_author: dict[str, set[int]] = {}  # by folded name
        self.year_counts: dict[str, dict[str, int]] = {}  # without titles
        self.document_counts: dict[str, int] = {}  # by term
        # The rest describes the whole collection and not only the part of this member.
        self.collection_size = 0
        self.average_length = 0.0
        self.collection_counts: dict[str, int] = {}  # like document_counts, for the wanted terms

        if wanted is None:
            wanted = set()
            for document in documents:
                wanted.update(extract_terms(document.title), extract_terms(document.raw_text))
        postings = self.postings = {term: {} for term in wanted}
        for number, document in enumerate(documents):
            all_terms = look_up_terms(simplify(document.raw_text).split())
            self.text_terms.append(all_terms)
            terms = drop_stop_words(all_terms)
            year = str(document.date.year) if document.date else "no date"
            count_elements(self.year_counts.setdefault(year, {}), terms)
            frequencies: dict[str, int] = {}
            count_elements(frequencies, terms)
            length = len(terms)
            for term in extract_terms(document.title):
                frequencies[term] = frequencies.get(term, 0) + TITLE_WEIGHT
                length += TITLE_WEIGHT
            self.lengths.append(length)
            count_elements(self.document_counts, frequencies)
            for term, frequency in frequencies.items():
                if term in postings:
                    postings[term][number] = frequency
            self.numbers_by_author.setdefault(fold(document.author), set()).add(number)


def tie_breaker(document: Document) -> tuple[int, str]:
    """Return the sort key for documents with equal scores."""
    return -document.date.toordinal() if document.date else 0, document.id


def fold(text: str) -> str:
    """Return the text in lower case and without accents."""
    folded = text.casefold().replace("’", "'")
    if folded.isascii():
        return folded
    decomposed = unicodedata.normalize("NFKD", folded)
    return "".join([char for char in decomposed if not unicodedata.combining(char)])


def stem(word: str) -> str:
    for ending, replacement in ENDINGS_BY_LETTER.get(word[-1:], ()):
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
    """The term for each chunk of a simplified text, worked out when it is first needed.

    Nearly all chunks contain one word, like `word` or `“word”`, and have its term or None for a
    stop word. The others, like `a…b` or `'`, have a tuple with the terms of all their words and are
    also listed in `irregular`. So are words with an empty term, which mustn't be taken for None.
    """

    def __init__(self) -> None:
        self.irregular: set[str] = set()

    def __missing__(self, chunk: str) -> str | None | tuple[str | None, ...]:
        if chunk.isalnum() and chunk.isascii():  # a word that is already folded
            value = None if chunk in STOPWORDS else sys.intern(stem(chunk))
        else:
            terms = tuple(map(to_term, find_words(chunk)))
            if len(terms) != 1 or terms[0] == "":
                value = terms
                self.irregular.add(chunk)
            else:
                # Identical strings are compared faster.
                value = sys.intern(terms[0]) if terms[0] else None
        self[chunk] = value
        return value


TERMS = TermTable()


def simplify(text: str) -> str:
    """Return a text of the same length with the same words, but with fewer different chunks."""
    # JSON can contain lone surrogates, which need the error handler.
    encoded = text.encode("utf-8", "surrogatepass").translate(SIMPLER_BYTES)
    return encoded.decode("utf-8", "surrogatepass")


def look_up_terms(chunks: list[str]) -> Sequence[str | None]:
    """Return the term of each word in the chunks, with None for stop words.

    The result is a tuple only if each chunk has exactly one word.
    """
    # An itemgetter is the fastest way to look up many keys, but returns no tuple for a single one.
    terms = itemgetter(*chunks)(TERMS) if len(chunks) > 1 else [TERMS[chunk] for chunk in chunks]
    if TERMS.irregular and not TERMS.irregular.isdisjoint(chunks):
        flat: list[str | None] = []
        for term in terms:
            if isinstance(term, tuple):
                flat += term
            else:
                flat.append(term)
        return flat
    return terms


def drop_stop_words(terms: Sequence[str | None]) -> list[str]:
    if not isinstance(terms, tuple):  # There can be empty terms, which have to stay.
        return [term for term in terms if term is not None]
    return list(filter(None, terms))


def extract_terms(text: str) -> list[str]:
    return drop_stop_words(look_up_terms(simplify(text).split()))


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
    return document if document.id and document.raw_text.strip() else None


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
    if b"\r" in block:
        block = block.replace(b"\r\n", b"\n").replace(b"\r", b"\n")
    for encoded in block.split(b"\n"):  # Decoding line by line leaves most of them pure ASCII.
        # The other kinds of whitespace aren't allowed around JSON.
        line = encoded.decode().strip(" \t")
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


def build_index(
    folder: Path | str, team: Team = Team(), wanted: set[str] | None = None
) -> tuple[Index, dict[str, int]]:
    """Index this member's part of a folder and count the records that were left out of it.

    If the wanted terms are given, the index can be searched only for these.
    """
    parsed = [parse_document(record) for record in read_part(folder, team)]
    documents = [document for document in parsed if document is not None]
    left_out = {"malformed": len(parsed) - len(documents)}
    repeated = team.scatter(find_repeated(team.gather([document.id for document in documents])))
    left_out["duplicate"] = len(repeated)
    for position in reversed(repeated):
        del documents[position]
    index = Index(documents, wanted)

    own_counts = {term: len(found) for term, found in index.postings.items()}
    parts = team.gather((len(documents), sum(index.lengths), own_counts))
    totals = None
    if parts:
        sizes, lengths, counts = zip(*parts, strict=True)
        size = sum(sizes)
        totals = size, sum(lengths) / size if size else 0.0, add_up(counts)
    index.collection_size, index.average_length, index.collection_counts = team.share(totals)
    return index, left_out


def score_term(index: Index, term: str) -> dict[int, float]:
    """Return what a term adds to the BM25 score of each document that contains it."""
    scores = index.term_scores.get(term)
    if scores is None:
        count = index.collection_counts.get(term, 0)
        rarity = math.log(1 + (index.collection_size - count + 0.5) / (count + 0.5))
        if not index.length_norms:
            # If all documents are without terms, there are no scores, but nothing may divide by 0.
            average_length = index.average_length or 1.0
            index.length_norms = [
                K1 * (1 - B + B * length / average_length) for length in index.lengths
            ]
        norms, factor = index.length_norms, K1 + 1
        scores = index.term_scores[term] = {
            number: rarity * frequency * factor / (frequency + norms[number])
            for number, frequency in index.postings.get(term, {}).items()
        }
    return scores


def score_documents(index: Index, query: Query) -> tuple[dict[int, float], set[int]]:
    """Return the BM25 score of every document by the author that contains one of the terms.

    The second value is the set of the documents that contain several of them.
    """
    total: dict[int, float] = {}
    several: set[int] = set()
    by_author = index.numbers_by_author.get(query.author, set())
    for term in query.terms:
        scores = score_term(index, term)
        if query.author:  # Filtering by author first leaves little to add up.
            scores = {number: scores[number] for number in by_author & scores.keys()}
        # Few documents have several of the terms, so most scores can be taken over as they are.
        both = total.keys() & scores.keys()
        sums = [(number, total[number] + scores[number]) for number in both]
        total = total | scores if total else scores
        if sums:
            total.update(sums)
            several |= both
    return total, several


def apply_date_filters(index: Index, query: Query, scores: dict[int, float]) -> dict[int, float]:
    """Return the scores of the documents in the range of dates of the query."""
    if query.earliest or query.latest:
        # See Index: the days are negative and ascending, and 0 if there is no date.
        first = bisect_left(index.days, -(query.latest or date.max).toordinal())
        stop = bisect_left(index.days, 1 - (query.earliest or date.min).toordinal())
        scores = {number: score for number, score in scores.items() if first <= number < stop}
    return scores


class Matches(list[tuple[Document, float]]):
    """The best matches of a query with their scores, and more about them."""

    total = 0  # the number of all matches, also of those left out
    numbers: list[int] = []  # the numbers of the documents in the index


def search(index: Index, query: Query, limit: int | None = None) -> Matches:
    """Return the documents that match the query with their scores, the best first."""
    scores, several = score_documents(index, query)
    scores = apply_date_filters(index, query, scores)
    total = len(scores)
    if limit is not None and total > limit:
        # Rounding is slow, so it is done only for scores that can be among the best afterwards.
        # The documents with several terms are few and good, so they give a close lower bound.
        sample = [scores[number] for number in several if number in scores]
        if len(sample) < limit:
            sample = scores.values()
        lowest = sorted(sample, reverse=True)[limit - 1] - 2e-6
        scores = {number: score for number, score in scores.items() if score >= lowest}
    ranked = sorted([(-round(score, 6), number) for number, score in scores.items()])
    matches = Matches([(index.documents[number], -score) for score, number in ranked[:limit]])
    matches.total = total
    matches.numbers = [number for _, number in ranked[:limit]]
    return matches


def find_best_window(terms: Sequence[str | None], wanted: set[str]) -> int:
    """Return the first word of the excerpt with the most different, then the most, wanted terms."""
    best_start, best_quality = 0, (0, 0)
    positions = [position for position, term in enumerate(terms) if term in wanted]
    last_start = max(0, len(terms) - EXCERPT_WORDS)
    different = len({terms[position] for position in positions})
    for position in positions:
        start = max(0, min(position - LEAD_WORDS, last_start))
        first = bisect_left(positions, start)
        count = bisect_left(positions, start + EXCERPT_WORDS, first) - first
        if count <= best_quality[1] and best_quality[0] == different:
            continue  # This can't be better.
        quality = (len({terms[other] for other in positions[first : first + count]}), count)
        if quality > best_quality:
            best_start, best_quality = start, quality
    return best_start


def make_excerpt(text: str, wanted: set[str], terms: Sequence[str | None] | None = None) -> str:
    """Return the best part of the text on one line, with the wanted words in square brackets.

    The terms of all words, with None for stop words, can be given if they are already known.
    The text may contain any whitespace. Only that in the excerpt is put into order.
    """
    simple = simplify(text)
    if terms is None:
        terms = look_up_terms(simple.split())
    if not terms:
        return "(no words)"
    start = find_best_window(terms, wanted)
    stop = min(start + EXCERPT_WORDS, len(terms))
    # Places in the simplified text are the same as in the text.
    if isinstance(terms, tuple):  # Each chunk has one word.
        rest = simple.split(None, start)[start]
        position = len(simple) - len(rest)
        chunks = rest.split(None, EXCERPT_WORDS)
    else:
        simple, position = text, 0
        words = find_words(text)
        for word in words[:start]:
            position = text.index(word, position) + len(word)
        chunks = words[start:stop]
    pieces: list[str] = []
    done = None  # The text up to here is in the pieces. It begins with the first word.
    for number, chunk in zip(range(start, stop), chunks):
        is_wanted = terms[number] in wanted
        position = simple.index(chunk, position)
        if is_wanted or done is None or number == stop - 1:
            word = find_words(chunk)[0]
            word_start = position + chunk.index(word)
            word_stop = word_start + len(word)
            if done is not None:
                pieces.append(text[done:word_start])
            word = text[word_start:word_stop]
            pieces.append(f"[{word}]" if is_wanted else word)
            done = word_stop
        position += len(chunk)
    excerpt = " ".join("".join(pieces).split())
    return ("… " if start > 0 else "") + excerpt + (" …" if stop < len(terms) else "")


def describe_match(index: Index, number: int, wanted: set[str]) -> tuple[str, str]:
    """Return what the report says about a match after its score, and the excerpt."""
    document = index.documents[number]
    title, author = document.title or "(untitled)", document.author or "(unknown)"
    day = document.date.isoformat() if document.date else "no date"
    excerpt = make_excerpt(document.raw_text, wanted, index.text_terms[number])
    return f"{document.id} | {title} | {author} | {day}", excerpt


def answer_queries(index: Index, queries: list[Query], team: Team) -> list[str]:
    """Return the lines of the report for all queries in the first process."""
    # Each member finds the best matches in its part. The first process selects the best of them.
    found: list[Matches] = [search(index, query, RESULTS_PER_QUERY) for query in queries]
    parts = team.gather(
        [
            (
                matches.total,
                [
                    (-score, *tie_breaker(document), team.rank, position)
                    for position, (document, score) in enumerate(matches)
                ],
            )
            for matches in found
        ]
    )
    selected: list[list[tuple[int, int]]] = [[] for _ in parts]  # query and position, by member
    lines: list[str] = []
    places: list[list[int]] = [[] for _ in parts]  # where the lines of the selected matches go
    for query_number, results in enumerate(zip(*parts, strict=True)):
        query = queries[query_number]
        total = sum(result[0] for result in results)
        lines.append(f"{query.id}: {query.text} ({total} matches)")
        candidates = sorted([match for _, matches in results for match in matches])
        for place, match in enumerate(candidates[:RESULTS_PER_QUERY], 1):
            score, _, _, member, position = match
            selected[member].append((query_number, position))
            places[member].append(len(lines))
            lines += f"  {place}. {-score:.4f} ", "     "

    wanted = [set(query.terms) for query in queries]
    descriptions = team.gather(
        [
            describe_match(index, found[query_number].numbers[position], wanted[query_number])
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
    return sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:limit]


def most_common_of_all(
    tables: dict[str, dict[str, int]], limit: int, team: Team
) -> dict[str, list[tuple[str, int]]]:
    """Add up the tables of all members and return the highest counts of each table.

    The tables are large, so only the keys that can be among the highest are sent. Any member's
    count number LIMIT is a lower bound for that of the sum, and a key that reaches the bound in the
    sum has at least its share of it in one of the members.
    """
    bounds = {}
    for name, counts in tables.items():
        highest = sorted(counts.values(), reverse=True)[:limit]
        bounds[name] = highest[-1] if len(highest) == limit else 0
    parts = team.gather(bounds)
    names = {name for part in parts for name in part}
    bounds = team.share({name: max(part.get(name, 0) for part in parts) for name in names})
    candidates = {
        name: [key for key, count in counts.items() if count * team.size >= bounds[name]]
        for name, counts in tables.items()
    }
    parts = team.gather(candidates)
    candidates = team.share(
        {name: list({key for part in parts for key in part.get(name, ())}) for name in names}
    )
    parts = team.gather(
        {
            name: {key: counts[key] for key in candidates[name] if key in counts}
            for name, counts in tables.items()
        }
    )
    return {
        name: most_common(add_up([part[name] for part in parts if name in part]), limit)
        for name in (candidates if parts else ())
    }


def describe_collection(index: Index, left_out: dict[str, int], team: Team) -> list[str]:
    """Return the statistics in the first process."""
    authors: dict[str, int] = {}
    count_elements(authors, [document.author for document in index.documents if document.author])
    year_totals = {year: sum(counts.values()) for year, counts in index.year_counts.items()}
    common_by_year = most_common_of_all(index.year_counts, 5, team)
    common_terms = most_common_of_all({"all": index.document_counts}, 10, team)
    parts = team.gather((left_out, authors, year_totals, list(index.document_counts)))
    if not parts:
        return []
    all_left_out, all_authors, all_totals, all_terms = zip(*parts, strict=True)
    left_out = add_up(all_left_out)
    years = [
        f"  {year}: {total} terms, most often "
        + ", ".join([f"{term} ({n})" for term, n in common_by_year[year]])
        for year, total in sorted(add_up(all_totals).items())
    ]
    return [
        f"Collection of {index.collection_size} documents",
        f"  left out: {left_out['malformed']} malformed, {left_out['duplicate']} duplicate",
        f"  different terms: {len(set().union(*all_terms))}",
        f"  average length: {index.average_length:.2f}",
        "Years",
        *years,
        "Authors",
        *(f"  {name}: {n}" for name, n in most_common(add_up(all_authors), 10)),
        "Terms by number of documents",
        *(f"  {term}: {n}" for term, n in common_terms["all"]),
    ]


def main() -> None:
    gc.disable()  # There are no reference cycles worth collecting.
    folder = sys.argv[1]
    records = list(read_records(os.path.join(folder, "queries.jsonl")))
    queries = [query for query in map(parse_query, records) if query is not None]
    wanted = {term for query in queries for term in query.terms}
    team = Team(PROCESSES)
    try:
        index, left_out = build_index(os.path.join(folder, "documents"), team, wanted)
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
