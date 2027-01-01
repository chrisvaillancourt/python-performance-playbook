"""Index a folder of documents and answer a file of search queries with BM25.

Usage: python program.py data/ (SPEC.md describes the input, the rules and the output)

The documents are divided among one process per CPU. All of them run `make_report` on their own
part, and combine what they found in the calls of `Team.share`. LOG.md says what made it fast.
"""

import gc
import marshal
import os
import sys
from bisect import bisect_left, bisect_right

# The C functions behind collections.Counter and json.loads. The modules themselves would import
# re, enum and functools, which takes longer than reading all documents.
from _collections import _count_elements as count_into
from _json import make_scanner
from datetime import date
from itertools import compress
from math import log
from unicodedata import combining, normalize

lazy import re

STOPWORDS = frozenset(
    """a about all also an and are as at be been but by can could do for from had has have he her
    his if in into is it it's its more no not of on one only or other our she so some such than that
    the their them then there these they this to was we were what when which who will with would
    you your""".split()
)
# The first ending that fits is replaced, if at least MIN_STEM letters stay in front of it.
ENDINGS = {"'s": "", "ies": "y", "ings": "", "ing": "", "ed": "", "ss": "ss", "s": ""}
ANY_ENDING = tuple(ENDINGS)
MIN_STEM = 3
# Frequent characters around words. Others are found too, but more slowly.
PUNCTUATION = ".,;:!?\"'()[]{}<>*/_-–—…“”„‘’«»"

K1, B = 1.2, 0.75
TITLE_WEIGHT = 3
RESULTS_PER_QUERY = 5
EXCERPT_WORDS = 24
LEAD_WORDS = 4
TERMS_PER_YEAR = 5
TABLE_ROWS = 10


class Document:
    """A document. Its text is kept as chunks, the parts between whitespace."""

    __slots__ = ("author", "chunks", "date", "id", "title")

    def __init__(self, id: str, title: str, author: str, date: date | None, text: str) -> None:
        self.id = id
        self.title = title
        self.author = author
        self.date = date
        self.chunks = text.split()

    @property
    def text(self) -> str:
        return " ".join(self.chunks)

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Document) and all(
            getattr(self, name) == getattr(other, name) for name in self.__slots__
        )

    def __repr__(self) -> str:
        fields = (self.id, self.title, self.author, self.date, self.text)
        return f"Document{fields!r}"


class Query:
    __slots__ = ("author", "earliest", "id", "latest", "terms", "text")

    def __init__(self, record: dict) -> None:
        self.id = clean(record.get("id"))
        self.text = clean(record.get("text"))
        self.terms = list(dict.fromkeys(extract_terms(self.text)))
        self.author = fold(clean(record.get("author")))
        self.earliest = parse_date(record.get("from"))
        self.latest = parse_date(record.get("to"))


class Team:
    """The processes that share the work. Number 0 is the one that was started by the user."""

    def __init__(self, size: int = 1) -> None:
        self.size = size
        self.number = 0
        self.links = []  # for number 0 the (input, output) of all others, for them that of 0
        self.children = []
        for number in range(1, size):
            from_child, to_parent = os.pipe()
            from_parent, to_child = os.pipe()
            child = os.fork()
            if child == 0:
                self.number = number
                self.children = []
                self.links = [(open(from_parent, "rb"), open(to_parent, "wb"))]
                os.close(from_child)
                os.close(to_child)
                return
            self.children.append(child)
            self.links.append((open(from_child, "rb"), open(to_child, "wb")))
            os.close(to_parent)
            os.close(from_parent)

    def share(self, found, combine):
        """Return combine([what each process found]) in all processes."""
        if self.number == 0:
            result = combine([found, *(receive(link) for link, _ in self.links)])
            if self.links:
                message = pack(result)
                for _, link in self.links:
                    link.write(message)
                    link.flush()
            return result
        self.send(found)
        return receive(self.links[0][0])

    def collect(self, found) -> list:
        """Return what each process found in number 0, and nothing in the others."""
        if self.number == 0:
            return [found, *(receive(link) for link, _ in self.links)]
        self.send(found)
        return []

    def send(self, found) -> None:
        link = self.links[0][1]
        link.write(pack(found))
        link.flush()


def pack(message) -> bytes:
    data = marshal.dumps(message)
    return len(data).to_bytes(8) + data


def receive(link):
    return marshal.loads(link.read(int.from_bytes(link.read(8))))


ALONE = Team()


class Index:
    """The documents of one process by number, and what is known about their terms."""

    def __init__(self) -> None:
        self.documents: list[Document] = []
        self.frequencies: list[dict[str, int]] = []  # of the terms in each document
        self.lengths: list[int] = []
        self.document_counts: dict[str, int] = {}  # the number of documents with each term
        self.year_counts: dict[str, dict[str | None, int]] = {}  # None counts the stop words
        self.term_scores: dict[str, dict[int, float]] = {}  # only for terms of queries
        self.numbers_by_author: dict[str, set[int]] = {}  # the keys are folded
        self.numbers_by_date: list[int] = []
        self.sorted_dates: list[date] = []
        # For all processes together:
        self.size = 0
        self.average_length = 0.0

    def add(self, document: Document) -> None:
        number = len(self.documents)
        terms = look_up_terms(document.chunks)
        frequencies: dict[str | None, int] = {}
        count_into(frequencies, terms)
        length = len(terms) - frequencies.pop(None, 0)
        for term in extract_terms(document.title):
            frequencies[term] = frequencies.get(term, 0) + TITLE_WEIGHT
            length += TITLE_WEIGHT
        count_into(self.document_counts, frequencies)
        year = str(document.date.year) if document.date else "no date"
        count_into(self.year_counts.setdefault(year, {}), terms)
        self.documents.append(document)
        self.frequencies.append(frequencies)
        self.lengths.append(length)

    def finish(self, team: Team) -> None:
        """Prepare the filters and the average length after the last document."""
        authors: dict[str, set[int]] = {}
        for number, document in enumerate(self.documents):
            authors.setdefault(document.author, set()).add(number)
        for author, numbers in authors.items():
            self.numbers_by_author.setdefault(fold(author), set()).update(numbers)
        dates = [(doc.date, number) for number, doc in enumerate(self.documents) if doc.date]
        dates.sort()
        self.numbers_by_date = [number for _, number in dates]
        self.sorted_dates = [day for day, _ in dates]
        self.size, length = team.share(
            (len(self.documents), sum(self.lengths)),
            lambda found: tuple(map(sum, zip(*found))),
        )
        self.average_length = length / self.size if self.size else 0.0

    def score_terms(self, terms: set[str], team: Team = ALONE) -> None:
        """Calculate what each of the terms adds to the scores of the documents."""
        in_order = sorted(terms)  # a set can have another order in each process
        counts = team.share(
            [self.document_counts.get(term, 0) for term in in_order],
            lambda found: list(map(sum, zip(*found))),
        )
        rarities = {
            term: log(1 + (self.size - count + 0.5) / (count + 0.5))
            for term, count in zip(in_order, counts)
        }
        self.term_scores |= {term: {} for term in in_order}
        term_scores = self.term_scores
        for number, frequencies in enumerate(self.frequencies):
            damping = K1 * (1 - B + B * self.lengths[number] / self.average_length)
            for term in frequencies.keys() & terms:
                frequency = frequencies[term]
                term_scores[term][number] = (
                    rarities[term] * frequency * (K1 + 1) / (frequency + damping)
                )


def fold(text: str) -> str:
    """Return the text in lower case and without accents."""
    if text.isascii():
        return text.lower()
    decomposed = normalize("NFKD", text.casefold().replace("’", "'"))
    return "".join([char for char in decomposed if not combining(char)])


def stem(word: str) -> str:
    if word.endswith(ANY_ENDING):
        for ending, replacement in ENDINGS.items():
            if word.endswith(ending) and len(word) - len(ending) >= MIN_STEM:
                return word.removesuffix(ending) + replacement
    return word


def to_term(word: str) -> str | None:
    """Return the form under which a word is indexed, or None for a stop word."""
    folded = fold(word)
    return None if folded in STOPWORDS else stem(folded)


def word_pattern():
    """Return the pattern of a word. Most texts don't need it, and re takes long to import."""
    return re.compile(r"[^\W_]+(?:['’][^\W_]+)*")


def find_words(chunk: str) -> list[str]:
    """Return the runs of letters and digits, with single apostrophes inside."""
    word = chunk.strip(PUNCTUATION)
    if word.isalnum() or all([part.isalnum() for part in word.replace("’", "'").split("'")]):
        return [word]
    return word_pattern().findall(chunk)


class ChunkTerms(dict):
    """Remembers the term of each chunk, with None for a stop word.

    Chunks that don't have exactly one word, like "-" and "x-ray", are collected in `irregular`.
    Their value is a tuple with the terms of all their words.
    """

    def __init__(self) -> None:
        self.irregular: set[str] = set()
        self.word_terms: dict[str, str | None] = {}

    def __missing__(self, chunk: str) -> str | tuple[str | None, ...] | None:
        words = find_words(chunk)
        if len(words) == 1:
            word = words[0].lower()  # folding gives the same with and without it
            if word in self.word_terms:
                term = self.word_terms[word]
            else:
                term = self.word_terms[word] = to_term(words[0])
        else:
            term = tuple(map(to_term, words))
            self.irregular.add(chunk)
        self[chunk] = term
        return term

    def has_irregular(self, chunks: list[str]) -> bool:
        """Tell if there are irregular ones among chunks that were looked up before."""
        return bool(self.irregular) and not self.irregular.isdisjoint(chunks)


CHUNK_TERMS = ChunkTerms()


def look_up_terms(chunks: list[str]) -> list[str | None]:
    """Return the terms of all words in the chunks, with None for the stop words."""
    terms = list(map(CHUNK_TERMS.__getitem__, chunks))
    if CHUNK_TERMS.has_irregular(chunks):
        in_tuples = (term if isinstance(term, tuple) else (term,) for term in terms)
        return [term for terms_of_chunk in in_tuples for term in terms_of_chunk]
    return terms


def extract_terms(text: str) -> list[str]:
    return [term for term in look_up_terms(text.split()) if term is not None]


def compose(value: object) -> str:
    """Return a text field in composed form, or "" if it isn't text."""
    return normalize("NFC", value) if isinstance(value, str) else ""


def clean(value: object) -> str:
    """Return a text field in composed form and on one line, or "" if it isn't text."""
    return " ".join(compose(value).split())


def parse_date(value: object) -> date | None:
    try:
        return date.fromisoformat(clean(value)) if value else None
    except ValueError:
        return None


def parse_document(record: dict) -> Document | None:
    document = Document(
        clean(record.get("id")),
        clean(record.get("title")),
        clean(record.get("author")),
        parse_date(record.get("date")),
        compose(record.get("text")),
    )
    return document if document.id and document.chunks else None


def parse_query(record: dict) -> Query | None:
    query = Query(record)
    return query if query.id and query.text else None


class ScannerOptions:
    """What json.loads uses."""

    strict = True
    object_hook = object_pairs_hook = array_hook = None
    parse_float = parse_constant = float
    parse_int = int


scan_json = make_scanner(ScannerOptions)


def read_lines(path: str, start: int, stop: int | None) -> str:
    """Return the lines that begin in a range of bytes."""
    with open(path, "rb") as file:
        if start > 0:
            file.seek(start - 1)
            file.readline()
        if stop is None:
            data = file.read()
        else:
            data = file.read(max(0, stop - file.tell()))
            if data and not data.endswith(b"\n"):
                data += file.readline()
    text = data.decode("utf-8")
    return text.replace("\r\n", "\n").replace("\r", "\n") if "\r" in text else text


def read_records(path: str | os.PathLike, start: int = 0, stop: int | None = None) -> list[dict]:
    """Return the object on each line of a file, or an empty one if the line holds no object.

    With start and stop only the lines are read that begin in this range of bytes.
    """
    records = []
    for line in read_lines(path, start, stop).split("\n"):
        line = line.strip(" \t")
        if not line or line.isspace():
            continue
        try:
            record, end = scan_json(line, 0)
        except (StopIteration, ValueError):  # JSONDecodeError is a ValueError
            record, end = None, 0
        records.append(record if isinstance(record, dict) and end == len(line) else {})
    return records


def read_part(folder: str | os.PathLike, team: Team) -> list[dict]:
    """Return the records of one process. The parts have about the same number of bytes."""
    names = sorted(name for name in os.listdir(folder) if name.endswith(".jsonl"))
    paths = [os.path.join(folder, name) for name in names]
    sizes = [os.path.getsize(path) for path in paths]
    first = sum(sizes) * team.number // team.size
    last = sum(sizes) * (team.number + 1) // team.size
    records = []
    for path, size in zip(paths, sizes):
        if first < size and last > 0:
            records += read_records(path, max(first, 0), min(last, size))
        first -= size
        last -= size
    return records


def find_duplicates(ids_of_parts: list[list[str]]) -> list[list[int]]:
    """Return for each part the places of the ids that were there before."""
    known: set[str] = set()
    duplicates = []
    for ids in ids_of_parts:
        duplicates.append([place for place, id in enumerate(ids) if id in known or known.add(id)])
    return duplicates


def build_index(folder: str | os.PathLike, team: Team = ALONE) -> tuple[Index, dict[str, int]]:
    """Index the documents of one process and count its records that were left out."""
    index = Index()
    parsed = [parse_document(record) for record in read_part(folder, team)]
    documents = [document for document in parsed if document is not None]
    duplicates = team.share([document.id for document in documents], find_duplicates)[team.number]
    left_out = {"malformed": len(parsed) - len(documents), "duplicate": len(duplicates)}
    for place in reversed(duplicates):
        del documents[place]
    for document in documents:
        index.add(document)
    index.finish(team)
    return index, left_out


def score_documents(index: Index, query: Query) -> dict[int, float]:
    """Return the BM25 score of every document that matches the query."""
    missing = {term for term in query.terms if term not in index.term_scores}
    if missing:
        index.score_terms(missing)
    scores: dict[int, float] = {}
    for term in query.terms:
        added = index.term_scores[term]
        # Nearly all of the work is done by | and &, without a loop in Python.
        total = scores | added
        for number in scores.keys() & added.keys():
            total[number] = scores[number] + added[number]
        scores = total
    if query.author:
        passing = scores.keys() & index.numbers_by_author.get(query.author, set())
        scores = {number: scores[number] for number in passing}
    if query.earliest or query.latest:
        days = index.sorted_dates
        start = bisect_left(days, query.earliest) if query.earliest else 0
        stop = bisect_right(days, query.latest) if query.latest else len(days)
        passing = scores.keys() & set(index.numbers_by_date[start:stop])
        scores = {number: scores[number] for number in passing}
    return scores


def rank(document: Document, score: float) -> tuple[float, int, str]:
    """Return the sort key of a result."""
    return -score, -document.date.toordinal() if document.date else 0, document.id


def search(
    index: Index,
    query: Query,
    limit: int | None = None,
    scores: dict[int, float] | None = None,
) -> list[tuple[Document, float]]:
    """Return the documents that match the query with their scores, the best first.

    `scores` is the result of `score_documents`, if the caller has it already.
    """
    if scores is None:
        scores = score_documents(index, query)
    found = scores.items()
    if limit is not None and len(scores) > limit:
        # Rounding can only make scores equal that differ by less than this margin.
        lowest = sorted(scores.values())[-limit] - 2e-6
        found = [item for item in found if item[1] >= lowest]
    matches = [(index.documents[number], round(score, 6)) for number, score in found]
    matches.sort(key=lambda match: rank(*match))
    return matches[:limit]


def find_best_window(places: list[int], terms: list[str], length: int) -> int:
    """Return the first word of the excerpt with the most different, then the most, wanted terms.

    `places` and `terms` belong to the wanted words, `length` is the number of all words.
    """
    best_start, best_quality = 0, (0, 0)
    for place in places:
        start = max(0, min(place - LEAD_WORDS, length - EXCERPT_WORDS))
        found = terms[bisect_left(places, start) : bisect_left(places, start + EXCERPT_WORDS)]
        quality = (len(set(found)), len(found))
        if quality > best_quality:
            best_start, best_quality = start, quality
    return best_start


def make_excerpt(text: str | list[str], wanted: set[str]) -> str:
    """Return the best part of a text, or of its chunks, with the wanted words in brackets."""
    # Each piece holds one word and the punctuation around it.
    pieces, separator = text.split() if isinstance(text, str) else text, " "
    terms = list(map(CHUNK_TERMS.__getitem__, pieces))
    if CHUNK_TERMS.has_irregular(pieces):
        text = " ".join(pieces)
        starts = [word.start() for word in word_pattern().finditer(text)]
        if not starts:
            return "(no words)"
        pieces = [text[i:j] for i, j in zip(starts, [*starts[1:], len(text)])]
        separator = ""
        terms = list(map(CHUNK_TERMS.__getitem__, pieces))
    places = list(compress(range(len(terms)), map(wanted.__contains__, terms)))
    start = find_best_window(places, [terms[place] for place in places], len(terms))
    shown = pieces[start : start + EXCERPT_WORDS]
    stop = start + len(shown)
    last_word = find_words(shown[-1])[0]
    shown[-1] = shown[-1].partition(last_word)[0] + last_word
    first_word = find_words(shown[0])[0]
    shown[0] = first_word + shown[0].partition(first_word)[2]
    for place in places[bisect_left(places, start) : bisect_left(places, stop)]:
        word = find_words(shown[place - start])[0]
        before, word, after = shown[place - start].partition(word)
        shown[place - start] = f"{before}[{word}]{after}"
    return ("… " if start > 0 else "") + separator.join(shown) + (" …" if stop < len(terms) else "")


def describe_result(document: Document, score: float, wanted: set[str]) -> str:
    """Return the lines of the report for one result, without its rank."""
    title, author = document.title or "(untitled)", document.author or "(unknown)"
    day = document.date.isoformat() if document.date else "no date"
    excerpt = make_excerpt(document.chunks, wanted)
    return f"{score:.4f} {document.id} | {title} | {author} | {day}\n     {excerpt}"


def choose_best(found: list[list[tuple[int, list]]]) -> list[tuple[int, list]]:
    """Combine the number of matches and the ranks of the best ones for each query."""
    return [
        (
            sum([count for count, _ in parts]),
            sorted([key for _, keys in parts for key in keys])[:RESULTS_PER_QUERY],
        )
        for parts in zip(*found)
    ]


def answer(index: Index, queries: list[Query], team: Team) -> list[str]:
    """Return the lines of the report for all queries."""
    index.score_terms({term for query in queries for term in query.terms}, team)
    found = []
    own_results = []
    for query in queries:
        scores = score_documents(index, query)
        matches = search(index, query, RESULTS_PER_QUERY, scores)
        found.append((len(scores), [rank(*match) for match in matches]))
        own_results.append({match[0].id: match for match in matches})
    chosen = team.share(found, choose_best)
    descriptions = {}
    for place, (query, own, (_, keys)) in enumerate(zip(queries, own_results, chosen)):
        wanted = set(query.terms)
        for _, _, id in keys:
            if id in own:
                descriptions[place, id] = describe_result(*own[id], wanted)
    all_descriptions = {}
    for part in team.collect(descriptions):
        all_descriptions |= part
    if team.number > 0:
        return []
    lines = []
    for place, (query, (count, keys)) in enumerate(zip(queries, chosen)):
        lines.append(f"{query.id}: {query.text} ({count} matches)")
        for number, (_, _, id) in enumerate(keys, start=1):
            lines.append(f"  {number}. {all_descriptions[place, id]}")
    return lines


def most_common(counts: dict[str, int], limit: int) -> list[tuple[str, int]]:
    """Return the highest counts, with equal counts in alphabetical order."""
    return sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:limit]


def add_counts(parts: list[dict[str, int]]) -> dict[str, int]:
    total: dict[str, int] = {}
    for counts in parts:
        for key, count in counts.items():
            total[key] = total.get(key, 0) + count
    return total


def add_highest_counts(
    tables: dict[str, dict[str, int]], limits: dict[str, int], team: Team
) -> dict[str, dict[str, int]]:
    """Add up the tables of all processes, as far as needed for the highest counts of each.

    The tables are long. A term can only be among the highest `limit` in total if its total is at
    least the lowest of the highest `limit` in any process, so that at least one process has a
    count of this divided by the number of processes. Only such terms are exchanged.
    """
    lowest = {
        name: sorted(counts.values())[-limits[name]]
        for name, counts in tables.items()
        if len(counts) >= limits[name]
    }
    lowest = team.share(
        lowest,
        lambda found: {
            name: max([part.get(name, 0) for part in found]) for name in set().union(*found)
        },
    )
    candidates = {}
    for name, counts in tables.items():
        bound = lowest.get(name, 0) / team.size
        candidates[name] = [term for term, count in counts.items() if count >= bound]
    candidates = team.share(
        candidates,
        lambda found: {
            name: list(set().union(*[part.get(name, ()) for part in found]))
            for name in set().union(*found)
        },
    )
    counted = {}
    for name, terms in candidates.items():
        counts = tables.get(name, {})
        counted[name] = {term: counts[term] for term in terms if term in counts}
    parts = team.collect(counted)
    return {name: add_counts([part.get(name, {}) for part in parts]) for name in candidates}


def describe_collection(index: Index, left_out: dict[str, int], team: Team) -> list[str]:
    years = index.year_counts
    for counts in years.values():
        counts.pop(None, None)
    authors: dict[str, int] = {}
    count_into(authors, [document.author for document in index.documents if document.author])
    all_terms = ""  # a name that no year has
    limits = dict.fromkeys(years, TERMS_PER_YEAR) | {all_terms: TABLE_ROWS}
    highest = add_highest_counts(years | {all_terms: index.document_counts}, limits, team)
    sizes = {year: sum(counts.values()) for year, counts in years.items()}
    parts = team.collect((left_out, sizes, authors, list(index.document_counts)))
    if team.number > 0:
        return []
    left_out, sizes, authors = (add_counts([part[i] for part in parts]) for i in range(3))
    different_terms = set().union(*[part[3] for part in parts])
    return [
        f"Collection of {index.size} documents",
        f"  left out: {left_out['malformed']} malformed, {left_out['duplicate']} duplicate",
        f"  different terms: {len(different_terms)}",
        f"  average length: {index.average_length:.2f}",
        "Years",
        *(
            f"  {year}: {size} terms, most often "
            + ", ".join(f"{term} ({n})" for term, n in most_common(highest[year], TERMS_PER_YEAR))
            for year, size in sorted(sizes.items())
        ),
        "Authors",
        *(f"  {name}: {n}" for name, n in most_common(authors, TABLE_ROWS)),
        "Terms by number of documents",
        *(f"  {term}: {n}" for term, n in most_common(highest[all_terms], TABLE_ROWS)),
    ]


def make_report(folder: str, team: Team) -> list[str]:
    """Return the lines of the report in process 0, and nothing in the others."""
    index, left_out = build_index(os.path.join(folder, "documents"), team)
    parsed = [parse_query(record) for record in read_records(os.path.join(folder, "queries.jsonl"))]
    queries = [query for query in parsed if query is not None]
    report = answer(index, queries, team)
    report.append(f"Malformed queries: {len(parsed) - len(queries)}")
    return report + describe_collection(index, left_out, team)


def main() -> None:
    gc.disable()  # the program makes no reference cycles worth collecting
    team = Team(os.process_cpu_count() or 1)
    status = 1
    try:
        report = make_report(sys.argv[1], team)
        if team.number == 0:
            print("\n".join(report), flush=True)
        status = 0
    except BaseException:
        sys.excepthook(*sys.exc_info())
    finally:
        for child in team.children:
            os.waitpid(child, 0)
        sys.stderr.flush()
        os._exit(status)  # without freeing the memory piece by piece


if __name__ == "__main__":
    main()
