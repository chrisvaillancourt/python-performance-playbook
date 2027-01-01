"""Index a folder of documents and answer a file of search queries with BM25.

Usage: python program.py data/ (SPEC.md describes the input, the rules and the output)

The work is split over several processes. Each of them reads its own part of the documents, indexes
it and answers all queries for it. In between they exchange what depends on the whole collection:
repeated ids, the number of documents with each term and the average length. See Team.
"""

import gc
import json
import marshal
import math
import os
import re
import sys
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict, namedtuple
from collections.abc import Callable, Iterable, Iterator
from datetime import date
from itertools import accumulate, chain, islice
from unicodedata import combining, normalize

WORD = re.compile(r"[^\W_]+(?:['’][^\W_]+)*")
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
MAX_PROCESSES = 4

# Named tuples, because importing dataclasses takes longer than reading the input.
Document = namedtuple("Document", "id title author date text")
Query = namedtuple("Query", "id text terms author earliest latest")


class Team:
    """The processes that share the work. Number 0 is the main process, and the others are forked.

    Every member runs the same code, so that all of them call `gather` and `share` in step.
    """

    def __init__(self, size: int = 1) -> None:
        self.size = size
        self.number = 0
        self.links: list[tuple[int, int]] = []  # file descriptors to read from and to write to
        self.children: list[int] = []
        for number in range(1, size):
            from_child, to_main = os.pipe()
            from_main, to_child = os.pipe()
            child = os.fork()
            if child == 0:
                self.number = number
                self.links = [(from_main, to_main)]
                self.children = []
                # Without the main process, reading and writing must fail and not wait forever.
                os.close(from_child)
                os.close(to_child)
                break
            os.close(from_main)
            os.close(to_main)
            self.links.append((from_child, to_child))
            self.children.append(child)

    def gather(self, value: object) -> list | None:
        """Return the values of all members in the main process, and None in the others."""
        if self.number:
            send(self.links[0][1], marshal.dumps(value))
            return None
        return [value, *(receive(source) for source, _ in self.links)]

    def share(self, value: object) -> object:
        """Return the value of the main process in every member."""
        if self.number:
            return receive(self.links[0][0])
        if self.links:
            data = marshal.dumps(value)
            for _, target in self.links:
                send(target, data)
        return value

    def combine(self, value: object, merge: Callable[[list], object]) -> object:
        """Merge the values of all members in the main process, and return the result in each."""
        values = self.gather(value)
        return self.share(None if values is None else merge(values))

    def wait(self) -> None:
        for child in self.children:
            os.waitpid(child, 0)


def send(target: int, data: bytes) -> None:
    rest = memoryview(len(data).to_bytes(8, "little") + data)
    while rest:
        rest = rest[os.write(target, rest) :]


def receive(source: int) -> object:
    return marshal.loads(read_exactly(source, int.from_bytes(read_exactly(source, 8), "little")))


def read_exactly(source: int, size: int) -> bytes:
    data = os.read(source, size)
    while len(data) < size:
        piece = os.read(source, size - len(data))
        if not piece:
            raise EOFError("another process of the program has failed")
        data += piece
    return data


class Index:
    """One member's part of the documents by number, and the statistics of the whole collection."""

    def __init__(self) -> None:
        self.documents: list[Document] = []
        self.text_terms: list[list[str | None]] = []  # None for stop words
        self.lengths: list[int] = []
        # For each term the documents of this part that contain it, with the number of occurrences
        self.postings: dict[str, dict[int, int]] = defaultdict(dict)
        # Of the whole collection
        self.size = 0
        self.average_length = 0.0
        self.document_counts: dict[str, int] = {}
        # Made for the searches
        self.length_factors: list[float] = []
        self.days: list[int] = []
        self.term_scores: dict[str, dict[int, float]] = {}

    def add(self, document: Document) -> None:
        number = len(self.documents)
        text_terms = list_terms(document.text)
        frequencies = Counter(text_terms)
        length = len(text_terms) - frequencies.pop(None, 0)
        for term in extract_terms(document.title):
            frequencies[term] += TITLE_WEIGHT
            length += TITLE_WEIGHT
        postings = self.postings
        for term, frequency in frequencies.items():
            postings[term][number] = frequency
        self.documents.append(document)
        self.text_terms.append(text_terms)
        self.lengths.append(length)

    def finish(self, team: Team) -> None:
        """Exchange the statistics, and prepare what the searches need for every document."""
        counts = dict(zip(self.postings, map(len, self.postings.values())))
        own = (len(self.documents), sum(self.lengths), counts)
        self.size, total_length, self.document_counts = team.combine(own, merge_statistics)
        self.average_length = average = total_length / self.size if self.size else 0.0
        self.length_factors = [K1 * (1 - B + B * n / average) for n in self.lengths if average]
        self.days = [day.toordinal() if day else 0 for _, _, _, day, _ in self.documents]


def merge_statistics(parts: list[tuple[int, int, dict[str, int]]]) -> tuple[int, int, dict]:
    sizes, lengths, counts = zip(*parts)
    return sum(sizes), sum(lengths), add_counts(counts)


def add_counts(parts: Iterable[dict[str, int]]) -> dict[str, int]:
    total: dict[str, int] = {}
    for part in parts:
        if total:
            get = total.get
            total |= {key: count + get(key, 0) for key, count in part.items()}
        else:
            total = dict(part)
    return total


def fold(text: str) -> str:
    """Return the text in lower case and without accents."""
    if text.isascii():
        return text.lower()
    decomposed = normalize("NFKD", text.casefold().replace("’", "'"))
    return "".join([char for char in decomposed if not combining(char)])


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


class WordTerms(dict):
    """The term of each word seen so far, or None for a stop word."""

    def __missing__(self, word: str) -> str | None:
        term = self[word] = to_term(word)
        return term


class ChunkTerms(dict):
    """The terms in each chunk of text seen so far, where a chunk is what stands between spaces.

    Most chunks are one word, perhaps with a comma, and the same ones come again and again.
    """

    def __missing__(self, chunk: str) -> tuple[str | None, ...]:
        word = chunk.rstrip(",.?!")
        # What is alphanumeric for `str` is the same as [^\W_] in WORD.
        words = [word] if word.isalnum() else WORD.findall(chunk)
        terms = self[chunk] = tuple([WORD_TERMS[word] for word in words])
        return terms


WORD_TERMS = WordTerms()
CHUNK_TERMS = ChunkTerms()


def list_terms(text: str) -> list[str | None]:
    """Return the term of every word, or None in the place of a stop word."""
    return list(chain.from_iterable(map(CHUNK_TERMS.__getitem__, text.split())))


def extract_terms(text: str) -> list[str]:
    return [term for term in list_terms(text) if term is not None]


def clean(value: object) -> str:
    """Return a text field in composed form and on one line, or "" if it isn't text."""
    return " ".join(normalize("NFC", value).split()) if isinstance(value, str) else ""


def parse_date(value: object) -> date | None:
    try:
        return date.fromisoformat(clean(value))
    except ValueError:
        return None


def parse_document(record: dict) -> Document | None:
    get = record.get
    doc_id, text = clean(get("id")), clean(get("text"))
    if not doc_id or not text:
        return None
    return Document(
        doc_id, clean(get("title")), clean(get("author")), parse_date(get("date")), text
    )


def parse_query(record: dict) -> Query | None:
    query = Query(
        id=clean(record.get("id")),
        text=clean(record.get("text")),
        terms=list(dict.fromkeys(extract_terms(clean(record.get("text"))))),
        author=fold(clean(record.get("author"))),
        earliest=parse_date(record.get("from")),
        latest=parse_date(record.get("to")),
    )
    return query if query.id and query.text else None


def read_records(
    path: str | os.PathLike[str], start: int = 0, stop: int | None = None
) -> Iterator[dict]:
    """Yield the object on each line of a file, or an empty one if the line holds no object.

    With `start` and `stop`, only the lines that begin at these bytes or between them are read.
    """
    with open(path, "rb") as file:
        data = file.read()
    # A line belongs to the part in which it begins, that is, in which the line break before it is.
    first = data.find(b"\n", start - 1) + 1 or len(data) if start else 0
    end = data.find(b"\n", stop - 1) + 1 or len(data) if stop else len(data)
    text = data[first:end].decode("utf-8")
    if "\r" in text:
        text = text.replace("\r\n", "\n").replace("\r", "\n")
    for line in text.split("\n"):
        if not line or line.isspace():
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            record = None
        yield record if isinstance(record, dict) else {}


def choose_parts(folder: str | os.PathLike[str], team: Team) -> Iterator[tuple[str, int, int]]:
    """Yield the files for this member of the team, with the first byte and the end of its part."""
    names = sorted(name for name in os.listdir(folder) if name.endswith(".jsonl"))
    paths = [os.path.join(folder, name) for name in names]
    sizes = [os.path.getsize(path) for path in paths]
    first = sum(sizes) * team.number // team.size
    end = sum(sizes) * (team.number + 1) // team.size
    position = 0
    for path, size in zip(paths, sizes):
        start, stop = max(first - position, 0), min(end - position, size)
        if start < stop:
            yield path, start, stop
        position += size


def find_repeated(parts: list[list[str]]) -> dict[str, int]:
    """Return the ids that several members have, with the number of the first of these members."""
    first_member: dict[str, int] = {}
    repeated: dict[str, int] = {}
    for number, ids in enumerate(parts):
        for doc_id in first_member.keys() & ids:
            repeated[doc_id] = first_member[doc_id]
        first_member = dict.fromkeys(ids, number) | first_member
    return repeated


def build_index(
    folder: str | os.PathLike[str], team: Team | None = None
) -> tuple[Index, Counter[str]]:
    """Index this member's part of a folder and count the records that were left out of it."""
    team = team or Team()
    left_out: Counter[str] = Counter()
    documents: dict[str, Document] = {}
    for path, start, stop in choose_parts(folder, team):
        for record in read_records(path, start, stop):
            document = parse_document(record)
            if document is None:
                left_out["malformed"] += 1
            elif documents.setdefault(document.id, document) is not document:
                left_out["duplicate"] += 1
    repeated = team.combine(list(documents), find_repeated)
    index = Index()
    for doc_id, document in documents.items():
        if repeated.get(doc_id, team.number) == team.number:
            index.add(document)
        else:
            left_out["duplicate"] += 1
    index.finish(team)
    return index, left_out


def score_term(index: Index, term: str) -> dict[int, float]:
    """Return what a term adds to the BM25 score of every document that contains it."""
    found = index.term_scores.get(term)
    if found is None:
        count = index.document_counts.get(term, 0)
        rarity = math.log(1 + (index.size - count + 0.5) / (count + 0.5))
        factors = index.length_factors
        found = index.term_scores[term] = {
            number: rarity * frequency * (K1 + 1) / (frequency + factors[number])
            for number, frequency in index.postings.get(term, {}).items()
        }
    return found


def score_documents(index: Index, terms: list[str]) -> dict[int, float]:
    """Return the BM25 score of every document that contains at least one of the terms."""
    if not terms:
        return {}
    scores = score_term(index, terms[0])
    for term in terms[1:]:
        # The sums are made in the order of the terms, because another order can round differently.
        get = scores.get
        scores = scores | {
            number: get(number, 0.0) + score for number, score in score_term(index, term).items()
        }
    return scores


def apply_filters(index: Index, query: Query, scores: dict[int, float]) -> dict[int, float]:
    if query.earliest or query.latest:
        days = index.days  # A document without a date has day 0, which is before every date.
        earliest = (query.earliest or date.min).toordinal()
        latest = (query.latest or date.max).toordinal()
        scores = {n: score for n, score in scores.items() if earliest <= days[n] <= latest}
    if query.author:
        documents, folded = index.documents, FOLDED_AUTHORS
        scores = {n: x for n, x in scores.items() if folded[documents[n].author] == query.author}
    return scores


class FoldedTexts(dict):
    def __missing__(self, text: str) -> str:
        folded = self[text] = fold(text)
        return folded


FOLDED_AUTHORS = FoldedTexts()


def find_best(
    index: Index, query: Query, limit: int | None = None
) -> tuple[int, list[tuple[float, int, str, int]]]:
    """Return how many documents match, and the sort key and number of each of the best ones."""
    scores = apply_filters(index, query, score_documents(index, query.terms))
    best: Iterable[tuple[int, float]] = scores.items()
    if limit and len(scores) > limit:
        # Rounding is slow, so leave out first what can't get among the best by rounding.
        lowest = sorted(scores.values())[-limit] - 2e-6
        best = [(number, score) for number, score in best if score >= lowest]
    days, documents = index.days, index.documents
    keys = [(-round(score, 6), -days[n], documents[n].id, n) for n, score in best]
    return len(scores), sorted(keys)[:limit]


def search(index: Index, query: Query) -> list[tuple[Document, float]]:
    """Return all documents that match the query with their scores, the best first."""
    return [(index.documents[key[-1]], -key[0]) for key in find_best(index, query)[1]]


def find_best_window(length: int, positions: list[int], found: list[str]) -> int:
    """Return the first word of the excerpt with the most different, then the most, wanted terms.

    `positions` and `found` are the places and the terms of the wanted words, and `length` counts
    all words.
    """
    best_start, best_quality = 0, (0, 0)
    last_start = max(0, length - EXCERPT_WORDS)
    first = end = 0  # the wanted words that are in the window
    for position in positions:
        start = min(max(0, position - LEAD_WORDS), last_start)
        while positions[first] < start:
            first += 1
        while end < len(positions) and positions[end] < start + EXCERPT_WORDS:
            end += 1
        quality = (len(set(found[first:end])), end - first)
        if quality > best_quality:
            best_start, best_quality = start, quality
    return best_start


def make_excerpt(text: str, wanted: set[str], terms: list[str | None] | None = None) -> str:
    """Return the best part of the text on one line, with the wanted words in square brackets.

    `terms` is the result of `list_terms(text)`, if it is known already.
    """
    if terms is None:
        terms = list_terms(text)
    if not terms:
        return "(no words)"
    positions = [position for position, term in enumerate(terms) if term in wanted]
    start = find_best_window(len(terms), positions, [terms[position] for position in positions])
    stop = min(start + EXCERPT_WORDS, len(terms))
    # Look for the words only in the chunks that hold the excerpt, and not in the whole text.
    chunks = text.split()
    words_until = list(accumulate([len(CHUNK_TERMS[chunk]) for chunk in chunks]))
    first_chunk = bisect_right(words_until, start)
    last_chunk = bisect_left(words_until, stop)
    skipped = start - (words_until[first_chunk - 1] if first_chunk else 0)
    part = " ".join(chunks[first_chunk : last_chunk + 1])
    words = list(islice(WORD.finditer(part), skipped, skipped + stop - start))
    pieces: list[str] = []
    position = words[0].start()
    for word, term in zip(words, terms[start:stop]):
        if term in wanted:
            begin, end = word.span()
            pieces.append(f"{part[position:begin]}[{part[begin:end]}]")
            position = end
    pieces.append(part[position : words[-1].end()])
    return ("… " if start > 0 else "") + "".join(pieces) + (" …" if stop < len(terms) else "")


def describe_match(index: Index, number: int, score: float, wanted: set[str]) -> str:
    """Return the two lines of the report for one result, without its rank."""
    document = index.documents[number]
    title, author = document.title or "(untitled)", document.author or "(unknown)"
    day = document.date.isoformat() if document.date else "no date"
    return (
        f"{score:.4f} {document.id} | {title} | {author} | {day}\n"
        f"     {make_excerpt(document.text, wanted, index.text_terms[number])}"
    )


def merge_best(parts: list[list[tuple[int, list]]]) -> list[tuple[int, list]]:
    """Return for each query the number of matches and the best ones of all members.

    A match is a sort key, followed by its number there and the number of the member.
    """
    merged = []
    for found in zip(*parts):
        best = [(*key, member) for member, (_, keys) in enumerate(found) for key in keys]
        merged.append((sum([count for count, _ in found]), sorted(best)[:RESULTS_PER_QUERY]))
    return merged


def answer_all(index: Index, queries: list[Query], team: Team) -> list[str]:
    """Return the lines of the report for all queries in the main process."""
    found = team.combine(
        [find_best(index, query, RESULTS_PER_QUERY) for query in queries], merge_best
    )
    own: list[str] = []
    for query, (_, best) in zip(queries, found):
        wanted = set(query.terms)
        for score, _, _, number, member in best:
            if member == team.number:
                own.append(describe_match(index, number, -score, wanted))
    parts = team.gather(own)
    if parts is None:
        return []
    descriptions = [iter(part) for part in parts]
    lines = []
    for query, (count, best) in zip(queries, found):
        lines.append(f"{query.id}: {query.text} ({count} matches)")
        for rank, match in enumerate(best, start=1):
            lines.append(f"  {rank}. {next(descriptions[match[-1]])}")
    return lines


def most_common(counts: dict[str, int], limit: int) -> list[tuple[str, int]]:
    """Return the highest counts, with equal counts in alphabetical order."""
    if len(counts) > limit:
        lowest = sorted(counts.values())[-limit]
        counts = {key: count for key, count in counts.items() if count >= lowest}
    return sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:limit]


def count_years(index: Index) -> dict[str, dict[str, int]]:
    """Return how often each term is used in this member's texts of each year."""
    texts: dict[str, list[list[str | None]]] = defaultdict(list)
    for document, terms in zip(index.documents, index.text_terms):
        texts[str(document.date.year) if document.date else "no date"].append(terms)
    years = {year: dict(Counter(chain.from_iterable(found))) for year, found in texts.items()}
    for counts in years.values():
        counts.pop(None, None)
    return years


def merge_years(parts: list[dict[str, dict[str, int]]]) -> dict[str, dict[str, int]]:
    years = sorted(set().union(*parts))
    return {year: add_counts([part[year] for part in parts if year in part]) for year in years}


def describe_years(index: Index, team: Team) -> list[str]:
    """Return the line for each year, without sending the counts of all terms around.

    If the fifth most common term of a year has n uses, then each of the first five has at least
    n / team.size uses in the texts of one member. So only terms with that many can be among them.
    """
    limit = 5
    years = count_years(index)
    totals = team.combine({year: sum(used.values()) for year, used in years.items()}, add_counts)

    def add_up(candidates: dict[str, dict[str, int]]) -> dict[str, dict[str, int]]:
        """Return the uses in the whole collection of every term that some member proposes."""
        proposed = team.combine(candidates, merge_years)
        own = {
            year: {term: years[year].get(term, 0) for term in terms}
            for year, terms in proposed.items()
            if year in years
        }
        return team.combine(own, merge_years)

    first_guess = add_up({year: dict(most_common(used, limit)) for year, used in years.items()})
    at_least = {
        year: sorted(used.values())[-limit] if len(used) >= limit else 0
        for year, used in first_guess.items()
    }
    candidates = add_up(
        {
            year: {term: n for term, n in used.items() if n * team.size >= at_least[year]}
            for year, used in years.items()
        }
    )
    lines = []
    for year, used in candidates.items():
        common = ", ".join([f"{term} ({n})" for term, n in most_common(used, limit)])
        lines.append(f"  {year}: {totals[year]} terms, most often {common}")
    return lines


def describe_collection(index: Index, left_out: Counter[str], team: Team) -> list[str]:
    """Return the lines about the whole collection in the main process."""
    authors = Counter([document.author for document in index.documents if document.author])
    years = describe_years(index, team)
    parts = team.gather((dict(left_out), dict(authors)))
    if parts is None:
        return []
    left_out_parts, author_parts = zip(*parts)
    all_left_out = Counter(add_counts(left_out_parts))
    return [
        f"Collection of {index.size} documents",
        f"  left out: {all_left_out['malformed']} malformed, {all_left_out['duplicate']} duplicate",
        f"  different terms: {len(index.document_counts)}",
        f"  average length: {index.average_length:.2f}",
        "Years",
        *years,
        "Authors",
        *(f"  {name}: {n}" for name, n in most_common(add_counts(author_parts), 10)),
        "Terms by number of documents",
        *(f"  {term}: {n}" for term, n in most_common(index.document_counts, 10)),
    ]


def main() -> None:
    gc.disable()  # The program ends soon, and it makes no reference cycles worth collecting.
    folder = sys.argv[1]
    team = Team(min(MAX_PROCESSES, os.process_cpu_count() or 1))
    index, left_out = build_index(os.path.join(folder, "documents"), team)
    parsed = [parse_query(record) for record in read_records(os.path.join(folder, "queries.jsonl"))]
    queries = [query for query in parsed if query is not None]
    report = answer_all(index, queries, team)
    report.append(f"Malformed queries: {len(parsed) - len(queries)}")
    report += describe_collection(index, left_out, team)
    if team.number == 0:
        print("\n".join(report), flush=True)
        team.wait()
    os._exit(0)  # Freeing the memory object by object would take several milliseconds.


if __name__ == "__main__":
    main()
