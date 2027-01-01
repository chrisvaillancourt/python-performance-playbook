"""Index a folder of documents and answer a file of search queries with BM25.

Usage: python program.py data/ (SPEC.md describes the input, the rules and the output)

The work is split by documents. A team of forked processes runs the same code, each on its own
share of the documents, and the processes exchange the few numbers that concern the collection
as a whole. Process 0 puts the results together.
"""

import gc
import marshal
import os
import sys

# The accelerators behind json and collections. Importing those packages takes longer than
# parsing the documents, mostly because they load re and enum.
from _collections import _count_elements as count_elements
from _json import make_scanner
from datetime import date
from itertools import compress
from math import log
from unicodedata import combining, normalize

# Only needed for unusual input.
lazy import json
lazy import re

TYPE_CHECKING = False
if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path
    from typing import Any

WORD = r"[^\W_]+(?:['’][^\W_]+)*"
# Characters that often stand next to a word. Others are found one by one.
PUNCTUATION = " .,;:!?\"'()[]{}<>*/_-–—…“”„‘’«»"
STOPWORDS = frozenset(
    """a about all also an and are as at be been but by can could do for from had has have he her
    his if in into is it it's its more no not of on one only or other our she so some such than that
    the their them then there these they this to was we were what when which who will with would
    you your""".split()
)
# The first ending that fits is replaced, if at least MIN_STEM letters stay in front of it.
ENDINGS = {"'s": "", "ies": "y", "ings": "", "ing": "", "ed": "", "ss": "ss", "s": ""}
ENDINGS_BY_LAST_LETTER = {
    letter: [(ending, new) for ending, new in ENDINGS.items() if ending[-1] == letter]
    for letter in {ending[-1] for ending in ENDINGS}
}
MIN_STEM = 3

K1, B = 1.2, 0.75
TITLE_WEIGHT = 3
RESULTS_PER_QUERY = 5
EXCERPT_WORDS = 24
LEAD_WORDS = 4
# Scores that differ by more than this can't be equal after rounding to 6 decimals.
SCORE_MARGIN = 2e-6

PROCESSES = 4


class Document:
    __slots__ = ("id", "title", "author", "date", "text")

    def __init__(self, id: str, title: str, author: str, date: date | None, text: str) -> None:
        self.id = id
        self.title = title
        self.author = author
        self.date = date
        self.text = text

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Document) and all(
            getattr(self, name) == getattr(other, name) for name in self.__slots__
        )


class Query:
    __slots__ = ("id", "text", "terms", "author", "earliest", "latest")


class Matches(list):
    """The best matches of a query, as documents with scores. `total` counts the others too."""

    total = 0


class Team:
    """Processes that run the same code. Number 0 is the original process, the others are forks.

    All of them have to call gather() and broadcast() in the same order.
    """

    def __init__(self, size: int = 1) -> None:
        self.size = size
        self.number = 0
        self.links = []  # (file to read from, file to write to) for each process to talk to
        for number in range(1, size):
            from_parent, to_child = os.pipe()
            from_child, to_parent = os.pipe()
            if os.fork() == 0:
                self.number = number
                # Without copies of the other ends, processes notice when another one has died.
                for file in (to_child, from_child, *(f for link in self.links for f in link)):
                    os.close(file)
                self.links = [(from_parent, to_parent)]
                return
            os.close(from_parent)
            os.close(to_parent)
            self.links.append((from_child, to_child))

    def gather(self, value: Any) -> list[Any]:
        """Return the values of all processes in process 0, and nothing in the others."""
        if self.number == 0:
            return [value, *(receive(source) for source, _ in self.links)]
        send(self.links[0][1], marshal.dumps(value))
        return []

    def broadcast(self, value: Any = None) -> Any:
        """Return the value of process 0 in all processes."""
        if self.number:
            return receive(self.links[0][0])
        if self.links:
            message = marshal.dumps(value)
            for _, target in self.links:
                send(target, message)
        return value


def send(target: int, message: bytes) -> None:
    rest = memoryview(len(message).to_bytes(8) + message)
    while rest:
        rest = rest[os.write(target, rest) :]


def receive(source: int) -> Any:
    missing = int.from_bytes(read_part(source, 8))  # the length of the message
    parts = []
    while missing:
        parts.append(read_part(source, missing))
        missing -= len(parts[-1])
    return marshal.loads(b"".join(parts))


def read_part(source: int, limit: int) -> bytes:
    part = os.read(source, limit)
    if not part:
        sys.exit("another process of the program has failed")
    return part


class Index:
    """The documents by number, with their terms.

    The index may hold only a share of a collection. The weights depend on the whole collection,
    so that weigh_terms() has to be called with its figures before a search.
    """

    def __init__(self) -> None:
        self.documents: list[Document] = []
        # For each word of the text its term, or None for a stop word. None for an irregular text.
        self.text_terms: list[list[str | None] | None] = []
        self.frequencies: list[dict[str, int]] = []
        self.lengths: list[int] = []
        self.document_counts: dict[str, int] = {}
        self.terms_by_year: dict[str, list[str | None]] = {}
        self.authors: dict[str, set[int]] = {}  # the documents by folded name
        self.weights: dict[str, dict[int, float]] = {}

    def add(self, document: Document) -> None:
        terms, regular = find_terms(document.text)
        frequencies: dict[str | None, int] = {None: 0}
        count_elements(frequencies, terms)
        length = len(terms) - frequencies.pop(None)
        for term in extract_terms(document.title):
            frequencies[term] = frequencies.get(term, 0) + TITLE_WEIGHT
            length += TITLE_WEIGHT
        count_elements(self.document_counts, frequencies)
        year = str(document.date.year) if document.date else "no date"
        if year in self.terms_by_year:
            self.terms_by_year[year] += terms
        else:
            self.terms_by_year[year] = terms.copy()
        self.documents.append(document)
        self.text_terms.append(terms if regular else None)
        self.frequencies.append(frequencies)
        self.lengths.append(length)

    def weigh_terms(
        self, terms: set[str], size: int, average_length: float, document_counts: dict[str, int]
    ) -> None:
        """Compute what each of the terms adds to the score of each document that contains it."""
        rarities = {}
        for term in terms:
            count = document_counts.get(term, 0)
            rarities[term] = log(1 + (size - count + 0.5) / (count + 0.5))
            self.weights[term] = {}
        # Most frequencies are 1, so prepare as much as possible for these.
        rarities_times_k = {term: rarity * (K1 + 1) for term, rarity in rarities.items()}
        all_weights = self.weights
        for number, frequencies in enumerate(self.frequencies):
            if found := terms.intersection(frequencies):
                norm = K1 * (1 - B + B * self.lengths[number] / average_length)
                norm_plus_1 = 1 + norm
                for term in found:
                    if (frequency := frequencies[term]) == 1:
                        all_weights[term][number] = rarities_times_k[term] / norm_plus_1
                    else:
                        all_weights[term][number] = (
                            rarities[term] * frequency * (K1 + 1) / (frequency + norm)
                        )

    def find_author(self, name: str) -> set[int]:
        """Return the documents of an author, whose name has to be folded."""
        if not self.authors:
            folded: dict[str, str] = {}
            for number, document in enumerate(self.documents):
                author = document.author
                if author not in folded:
                    folded[author] = fold(author)
                self.authors.setdefault(folded[author], set()).add(number)
        return self.authors.get(name, set())


def fold(text: str) -> str:
    """Return the text in lower case and without accents."""
    if text.isascii():
        return text.lower()
    decomposed = normalize("NFKD", text.casefold().replace("’", "'"))
    return "".join([char for char in decomposed if not combining(char)])


def stem(word: str) -> str:
    for ending, replacement in ENDINGS_BY_LAST_LETTER.get(word[-1:], ()):
        if word.endswith(ending) and len(word) - len(ending) >= MIN_STEM:
            return word.removesuffix(ending) + replacement
    return word


def to_term(word: str) -> str | None:
    """Return the form under which a word is indexed, or None for a stop word."""
    folded = fold(word)
    return None if folded in STOPWORDS else stem(folded)


def strip_word(token: str) -> str:
    """Remove everything before the first and after the last letter or digit."""
    token = token.strip(PUNCTUATION)
    while token and not token[0].isalnum():
        token = token[1:]
    while token and not token[-1].isalnum():
        token = token[:-1]
    return token


class TokenTerms(dict):
    """The terms of the tokens seen so far. Tokens are the parts of a text between spaces.

    Nearly all tokens are one word with punctuation around it, and have its term or None for a
    stop word. The others, which are `irregular`, have a tuple with one entry per word.
    """

    def __init__(self) -> None:
        self.irregular: set[tuple[str | None, ...]] = set()

    def __missing__(self, token: str) -> str | None | tuple[str | None, ...]:
        word = token.strip(PUNCTUATION)
        if word != token and word:
            self[token] = term = self[word]
            return term
        word = strip_word(word)
        if word.isalnum() or all(map(str.isalnum, word.replace("’", "'").split("'"))):
            term = to_term(word)
        else:
            # Don't load re for an empty token, such as an empty title.
            term = tuple(map(to_term, re.findall(WORD, word))) if word else ()
            self.irregular.add(term)
        self[token] = term
        return term


TOKEN_TERMS = TokenTerms()


def find_terms(text: str) -> tuple[list[str | None], bool]:
    """Return the term of each word, None for stop words, and if each token is one word."""
    terms = list(map(TOKEN_TERMS.__getitem__, text.split(" ")))
    if TOKEN_TERMS.irregular.isdisjoint(terms):
        return terms, True
    flat: list[str | None] = []
    for term in terms:
        if isinstance(term, tuple):
            flat += term
        else:
            flat.append(term)
    return flat, False


def extract_terms(text: str) -> list[str]:
    return [term for term in find_terms(text)[0] if term is not None]


def clean(value: object) -> str:
    """Return a text field in composed form and on one line, or "" if it isn't text."""
    if not isinstance(value, str):
        return ""
    if not value.isascii():
        value = normalize("NFC", value)
    # Splitting and joining a long text is slow, and seldom necessary after this.
    if "\n" in value:
        value = value.replace("\n", " ").replace("  ", " ")
    # The space is the only white space that counts as printable.
    if value.isprintable() and "  " not in value:
        return value.strip(" ")
    return " ".join(value.split())


def parse_date(value: object) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(clean(value))
    except ValueError:
        return None


def parse_document(record: dict[str, Any]) -> Document | None:
    get = record.get
    document = Document(
        clean(get("id")),
        clean(get("title")),
        clean(get("author")),
        parse_date(get("date")),
        clean(get("text")),
    )
    return document if document.id and document.text else None


def parse_query(record: dict[str, Any]) -> Query | None:
    query = Query()
    query.id = clean(record.get("id"))
    query.text = clean(record.get("text"))
    query.terms = list(dict.fromkeys(extract_terms(query.text)))
    query.author = fold(clean(record.get("author")))
    query.earliest = parse_date(record.get("from"))
    query.latest = parse_date(record.get("to"))
    return query if query.id and query.text else None


class ScannerOptions:
    """What json.JSONDecoder passes to the scanner by default."""

    strict = True
    object_hook = object_pairs_hook = array_hook = None
    parse_float = float
    parse_int = int
    parse_constant = float


scan_json = make_scanner(ScannerOptions)


def parse_line(line: str) -> dict[str, Any]:
    """Return the object on a line, or an empty one if the line holds no object."""
    line = line.strip(" \t\r\n")
    # Errors are slow, because the scanner imports json for them. Most broken lines are cut off.
    if not (line.startswith("{") and line.endswith("}")):
        return {}
    try:
        record, end = scan_json(line, 0)
    except (StopIteration, json.JSONDecodeError):
        return {}
    return record if end == len(line) else {}


def read_records(path: Path | str, start: int = 0, stop: int | None = None) -> Iterator[dict]:
    """Yield the object on each line of a file, or an empty one if the line holds no object.

    Only the lines that begin between the two positions in the file are read.
    """
    with open(path, "rb", buffering=0) as file:
        if start:
            # A line begins at `start` if the byte before it ends one.
            file.seek(start - 1)
        data = file.read() if stop is None else file.read(stop - max(start - 1, 0))
        if stop is not None and not data.endswith(b"\n"):
            while more := file.read(1 << 13):
                end = more.find(b"\n")
                data += more if end < 0 else more[:end]
                if end >= 0:
                    break
    if start:
        data = data.partition(b"\n")[2]
    if b"\r" in data:
        data = data.replace(b"\r\n", b"\n").replace(b"\r", b"\n")
    for line in data.split(b"\n"):
        text = line.decode()
        if text and not text.isspace():
            yield parse_line(text)


def read_share(folder: Path | str, number: int, size: int) -> Iterator[dict]:
    """Yield the records of one of `size` shares of a folder, which have about equal length."""
    folder = os.fspath(folder)
    names = sorted(name for name in os.listdir(folder) if name.endswith(".jsonl"))
    paths = [f"{folder}/{name}" for name in names]
    lengths = [os.stat(path).st_size for path in paths]
    first, last = (sum(lengths) * n // size for n in (number, number + 1))
    for path, length in zip(paths, lengths):
        if first < length and last > 0:
            yield from read_records(path, max(first, 0), last if last < length else None)
        first -= length
        last -= length


def build_index(folder: Path | str, team: Team | None = None) -> tuple[Index, dict[str, int]]:
    """Index the documents of a folder and count the records that were left out.

    With a team, each process indexes and counts its own share.
    """
    team = team or Team()
    documents: dict[str, Document] = {}
    left_out = {"malformed": 0, "duplicate": 0}
    for record in read_share(folder, team.number, team.size):
        document = parse_document(record)
        if document is None:
            left_out["malformed"] += 1
        elif document.id in documents:
            left_out["duplicate"] += 1
        else:
            documents[document.id] = document

    # Of the documents with the same id in several shares, the one in the first share counts.
    known_ids: set[str] = set()
    repeated = []
    for ids in team.gather(list(documents)):
        repeated.append(list(known_ids.intersection(ids)))
        known_ids.update(ids)
    for id in team.broadcast(repeated)[team.number]:
        del documents[id]
        left_out["duplicate"] += 1

    index = Index()
    for document in documents.values():
        index.add(document)
    if team.size == 1:
        size = len(index.documents)
        average_length = sum(index.lengths) / size if size else 0.0
        counts = index.document_counts
        index.weigh_terms(set(counts), size, average_length, counts)
    return index, left_out


def score_documents(index: Index, query: Query) -> dict[int, float]:
    """Return the BM25 score of every document that has one of the terms and passes the filters."""
    found = [index.weights[term] for term in query.terms if term in index.weights]
    if not found:
        return {}
    scores = found[0]
    for weights in found[1:]:
        # Merge the dictionaries at once, and then correct the few documents that are in both.
        merged = scores | weights
        for number in scores.keys() & weights.keys():
            merged[number] = scores[number] + weights[number]
        scores = merged
    if query.author:
        scores = {number: scores[number] for number in index.find_author(query.author) & scores.keys()}
    if query.earliest or query.latest:
        earliest, latest = query.earliest or date.min, query.latest or date.max
        documents = index.documents
        scores = {
            number: score
            for number, score in scores.items()
            if (day := documents[number].date) and earliest <= day <= latest
        }
    return scores


def search(index: Index, query: Query, limit: int | None = None) -> Matches:
    """Return the documents that match the query with their scores, the best first."""
    scores = score_documents(index, query)
    candidates = scores.items()
    if limit is not None and len(scores) > limit:
        # Rounding is slow, so leave out first what stays behind the limit in any case.
        enough = sorted(scores.values())[-limit] - SCORE_MARGIN
        candidates = [item for item in candidates if item[1] >= enough]

    def rank(match: tuple[Document, float]) -> tuple[float, int, str]:
        document, score = match
        return -score, -document.date.toordinal() if document.date else 0, document.id

    documents = index.documents
    matches = Matches((documents[number], round(score, 6)) for number, score in candidates)
    matches.sort(key=rank)
    if limit is not None:
        del matches[limit:]
    matches.total = len(scores)
    return matches


def find_best_window(terms: list[str | None], wanted: set[str]) -> int:
    """Return the first word of the excerpt with the most different, then the most, wanted terms."""
    positions = list(compress(range(len(terms)), map(wanted.__contains__, terms)))
    best_start, best_quality = 0, (0, 0)
    for position in positions:
        start = max(0, min(position - LEAD_WORDS, len(terms) - EXCERPT_WORDS))
        found = [terms[p] for p in positions if start <= p < start + EXCERPT_WORDS]
        quality = (len(set(found)), len(found))
        if quality > best_quality:
            best_start, best_quality = start, quality
    return best_start


def make_excerpt(text: str, wanted: set[str], terms: list[str | None] | None = None) -> str:
    """Return the best part of the text on one line, with the wanted words in square brackets.

    The terms of a regular text can be given if they are known.
    """
    regular = True
    if terms is None:
        terms, regular = find_terms(text)
        if not terms:
            return "(no words)"
    start = find_best_window(terms, wanted)
    stop = min(start + EXCERPT_WORDS, len(terms))
    # Cut the text into pieces with one word each.
    if regular:
        separator = " "
        pieces = text.split(" ", stop)[start:stop]
    else:
        separator = ""
        begins = [word.start() for word in re.finditer(WORD, text)] + [len(text)]
        pieces = [text[begins[n] : begins[n + 1]] for n in range(start, stop)]
    first, last = strip_word(pieces[0]), strip_word(pieces[-1])
    pieces[0] = pieces[0][pieces[0].index(first) :]
    pieces[-1] = pieces[-1][: pieces[-1].index(last) + len(last)]
    for n, term in enumerate(terms[start:stop]):
        if term in wanted:
            word = strip_word(pieces[n])
            pieces[n] = pieces[n].replace(word, f"[{word}]", 1)
    return ("… " if start > 0 else "") + separator.join(pieces) + (" …" if stop < len(terms) else "")


def describe_match(index: Index, number: int, rank: int, score: float, wanted: set[str]) -> str:
    """Return the two lines of the report for a result."""
    document = index.documents[number]
    title, author = document.title or "(untitled)", document.author or "(unknown)"
    day = document.date.isoformat() if document.date else "no date"
    excerpt = make_excerpt(document.text, wanted, index.text_terms[number])
    return f"  {rank}. {score:.4f} {document.id} | {title} | {author} | {day}\n     {excerpt}"


def answer_queries(team: Team, index: Index, queries: list[Query]) -> list[str]:
    """Return the lines of the report for the queries in process 0."""
    numbers = {document.id: number for number, document in enumerate(index.documents)}
    found = []
    for query in queries:
        matches = search(index, query, RESULTS_PER_QUERY)
        results = [
            (-score, -day.toordinal() if (day := document.date) else 0, document.id, team.number)
            for document, score in matches
        ]
        found.append((matches.total, results))

    # Choose the best of all shares. Each process describes those that it has.
    totals = []
    chosen = []
    for shares in zip(*team.gather(found)):
        totals.append(sum(total for total, _ in shares))
        results = [result for _, results in shares for result in results]
        results.sort()
        chosen.append(results[:RESULTS_PER_QUERY])
    chosen = team.broadcast(chosen)
    described = [
        describe_match(index, numbers[id], rank, -negative_score, set(query.terms))
        for query, results in zip(queries, chosen)
        for rank, (negative_score, _, id, owner) in enumerate(results, start=1)
        if owner == team.number
    ]
    descriptions = [iter(share) for share in team.gather(described)]
    lines = []
    for query, total, results in zip(queries, totals, chosen):
        lines.append(f"{query.id}: {query.text} ({total} matches)")
        lines += [next(descriptions[owner]) for _, _, _, owner in results]
    return lines


def add_up(counts: list[dict[str, int]]) -> dict[str, int]:
    total: dict[str, int] = {}
    for share in counts:
        for key, n in share.items():
            total[key] = total.get(key, 0) + n
    return total


def most_common(counts: dict[str, int], limit: int) -> list[tuple[str, int]]:
    """Return the highest counts, with equal counts in alphabetical order."""
    return sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:limit]


def find_most_common(
    team: Team, counts: dict[str, dict[str, int]], limit: int
) -> dict[str, list[tuple[str, int]]]:
    """Add up the counts of all shares, by name, and return the highest ones in process 0.

    Adding up everything would take long. But a total can only reach `enough` if the count of at
    least one share reaches its part of that, so a few counts are sufficient.
    """
    reached = {
        name: sorted(share.values())[-limit] if len(share) >= limit else 0
        for name, share in counts.items()
    }
    enough: dict[str, int] = {}
    for share in team.gather(reached):
        for name, count in share.items():
            enough[name] = max(count, enough.get(name, 0))
    enough = team.broadcast(enough)
    candidates: dict[str, set[str]] = {name: set() for name in enough}
    for share in team.gather(
        {
            name: [key for key, n in share.items() if n * team.size >= enough[name]]
            for name, share in counts.items()
        }
    ):
        for name, keys in share.items():
            candidates[name].update(keys)
    candidates = team.broadcast(candidates)
    totals: dict[str, list[dict[str, int]]] = {name: [] for name in candidates}
    for share in team.gather(
        {
            name: {key: share[key] for key in candidates[name] if key in share}
            for name, share in counts.items()
        }
    ):
        for name, found in share.items():
            totals[name].append(found)
    return {name: most_common(add_up(shares), limit) for name, shares in totals.items()}


def describe_years(team: Team, index: Index) -> list[str]:
    counts: dict[str, dict[str, int]] = {}
    for year, terms in index.terms_by_year.items():
        counts[year] = {None: 0}
        count_elements(counts[year], terms)
        del counts[year][None]
    totals = add_up(team.gather({year: sum(used.values()) for year, used in counts.items()}))
    common = find_most_common(team, counts, 5)
    return [
        f"  {year}: {total} terms, most often "
        + ", ".join(f"{term} ({n})" for term, n in common[year])
        for year, total in sorted(totals.items())
    ]


def describe_terms(team: Team, index: Index) -> tuple[int, list[str]]:
    """Return the number of different terms and the lines about the most common ones."""
    different = len(set().union(*team.gather(list(index.document_counts))))
    common = find_most_common(team, {"all": index.document_counts}, 10)
    return different, [f"  {term}: {n}" for term, n in common.get("all", [])]


def main() -> None:
    # The program makes many objects, no cycles worth collecting, and ends soon.
    gc.disable()
    folder = sys.argv[1]
    team = Team(PROCESSES)
    index, left_out = build_index(f"{folder}/documents", team)

    records = list(read_records(f"{folder}/queries.jsonl"))
    queries = [query for record in records if (query := parse_query(record))]
    wanted = {term for query in queries for term in query.terms}
    counts = {term: index.document_counts.get(term, 0) for term in wanted}
    shares = team.gather((len(index.documents), sum(index.lengths), counts))
    size = sum(share[0] for share in shares)
    average_length = sum(share[1] for share in shares) / size if size else 0.0
    collection = size, average_length, add_up([share[2] for share in shares])
    index.weigh_terms(wanted, *team.broadcast(collection))

    answers = answer_queries(team, index, queries)
    years = describe_years(team, index)
    different_terms, terms = describe_terms(team, index)
    authors: dict[str, int] = {}
    count_elements(authors, [document.author for document in index.documents if document.author])
    authors = add_up(team.gather(authors))
    left_out = add_up(team.gather(left_out))
    if team.number == 0:
        report = [
            *answers,
            f"Malformed queries: {len(records) - len(queries)}",
            f"Collection of {size} documents",
            f"  left out: {left_out['malformed']} malformed, {left_out['duplicate']} duplicate",
            f"  different terms: {different_terms}",
            f"  average length: {average_length:.2f}",
            "Years",
            *years,
            "Authors",
            *(f"  {name}: {n}" for name, n in most_common(authors, 10)),
            "Terms by number of documents",
            *terms,
        ]
        print("\n".join(report), flush=True)
        for _ in range(1, PROCESSES):
            os.wait()
    # Leave without taking the index apart.
    os._exit(0)


if __name__ == "__main__":
    main()
