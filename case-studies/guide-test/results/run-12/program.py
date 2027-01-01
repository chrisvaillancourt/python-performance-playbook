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
from functools import reduce
from itertools import accumulate, chain, islice
from operator import attrgetter, or_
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
# The same endings by their last letter, so that most words need only one lookup.
ENDINGS_BY_LETTER = {
    letter: [(ending, new) for ending, new in ENDINGS.items() if ending[-1] == letter]
    for letter in {ending[-1] for ending in ENDINGS}
}
MIN_STEM = 3

K1, B = 1.2, 0.75
K1_PLUS_1 = K1 + 1
TITLE_WEIGHT = 3
RESULTS_PER_QUERY = 5
EXCERPT_WORDS = 24
LEAD_WORDS = 4
# Scores are compared after rounding to 6 decimals, which moves each by up to 5e-7. So documents
# are only left out if their score is lower by more than this.
ROUNDING = 2e-6
MAX_PROCESSES = 4

# Named tuples, because importing dataclasses takes longer than reading the input.
Document = namedtuple("Document", "id title author date text")
Query = namedtuple("Query", "id text terms author earliest latest")
# What one term adds to the score of each document by number, the highest of these values, and the
# documents as bits of an integer.
TermScores = namedtuple("TermScores", "scores highest members")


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
        self.chunk_terms: list[list[tuple[str | None, ...]]] = []  # the same for each chunk
        self.frequencies: list[dict[str, int]] = []  # of the terms, with those of the title
        self.lengths: list[int] = []
        # For each term the documents of this part that contain it, with the number of occurrences
        self.postings: dict[str, dict[int, int]] = defaultdict(dict)
        # Of the whole collection
        self.size = 0
        self.average_length = 0.0
        self.document_counts: dict[str, int] = {}
        # Made for the searches
        self.length_factors: list[float] = []
        self.numbers: dict[str, int] = {}  # of the documents by id
        self.term_scores: dict[str, TermScores] = {}
        # Sets of documents as integers, in which bit n stands for document n
        self.bits: list[int] = []  # the integer with only bit n, for each document n
        self.by_day: list[int] = []  # the sorted days of all documents
        self.before: list[int] = []  # for each place in by_day, the documents before it
        self.by_author: dict[str, int] = defaultdict(int)

    def add(self, document: Document, chunks: list[str]) -> None:
        """Add a document, where `chunks` are the parts of its text between spaces."""
        chunk_terms = list(map(CHUNK_TERMS.__getitem__, chunks))
        text_terms = list(chain.from_iterable(chunk_terms))
        frequencies = Counter(text_terms)
        length = len(text_terms) - frequencies.pop(None, 0)
        for term in extract_terms(document.title):
            frequencies[term] += TITLE_WEIGHT
            length += TITLE_WEIGHT
        self.frequencies.append(frequencies)
        self.documents.append(document)
        self.chunk_terms.append(chunk_terms)
        self.text_terms.append(text_terms)
        self.lengths.append(length)

    def remove(self, number: int) -> None:
        """Take a document out again, before `finish`. The later ones move up by one number."""
        columns = self.documents, self.chunk_terms, self.text_terms, self.frequencies, self.lengths
        for column in columns:
            del column[number]

    def finish(self, team: Team, terms: list[str] | None = None) -> None:
        """Exchange the statistics, and prepare what the searches need.

        The number of documents is found for the given terms, or for those of this part.
        """
        # This is faster in a loop of its own than in `add`, which needs the CPU's cache for texts.
        postings = self.postings
        for number, frequencies in enumerate(self.frequencies):
            for term, frequency in frequencies.items():
                postings[term][number] = frequency
        terms = list(self.postings) if terms is None else terms
        counts = [len(self.postings.get(term, ())) for term in terms]
        own = [len(self.documents), sum(self.lengths), *counts]
        self.size, length, *counts = team.combine(own, lambda parts: list(map(sum, zip(*parts))))
        self.document_counts = dict(zip(terms, counts))
        self.average_length = average = length / self.size if self.size else 0.0
        self.length_factors = [K1 * (1 - B + B * n / average) for n in self.lengths if average]
        # A document without a date has day 0, which is before every date.
        days = [day.toordinal() if day else 0 for _, _, _, day, _ in self.documents]
        self.bits = [1 << number for number in range(len(self.documents))]
        by_day = sorted(zip(days, range(len(days))))
        self.by_day = [day for day, _ in by_day]
        self.before = list(accumulate([self.bits[number] for _, number in by_day], or_, initial=0))
        self.numbers = {document.id: n for n, document in enumerate(self.documents)}
        authors: dict[str, int] = defaultdict(int)
        for number, document in enumerate(self.documents):
            authors[document.author] |= 1 << number
        for author, members in authors.items():
            self.by_author[fold(author)] |= members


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
    for ending, replacement in ENDINGS_BY_LETTER.get(word[-1:], ()):
        if word.endswith(ending) and len(word) - len(ending) >= MIN_STEM:
            return word.removesuffix(ending) + replacement
    return word


def to_term(word: str) -> str | None:
    """Return the form under which a word is indexed, or None for a stop word."""
    folded = fold(word)
    return None if folded in STOPWORDS else stem(folded)


class ChunkTerms(dict):
    """The terms in each chunk of text seen so far, where a chunk is what stands between spaces.

    Most chunks are one word, perhaps with a comma, and the same ones come again and again.
    """

    def __missing__(self, chunk: str) -> tuple[str | None, ...]:
        word = chunk.rstrip(",.?!")
        if word != chunk:
            terms = self[word]
        elif word.isalnum():  # For `str` these are the same characters as [^\W_] in WORD.
            terms = (to_term(word),)
        else:
            terms = tuple(map(to_term, WORD.findall(chunk)))
        self[chunk] = terms
        return terms


CHUNK_TERMS = ChunkTerms()


def extract_terms(text: str) -> list[str]:
    terms = chain.from_iterable(map(CHUNK_TERMS.__getitem__, text.split()))
    return [term for term in terms if term is not None]


def split(value: object) -> list[str]:
    """Return the chunks between whitespace of a text field in composed form."""
    return normalize("NFC", value).split() if isinstance(value, str) else []


def clean(value: object) -> str:
    """Return a text field in composed form and on one line, or "" if it isn't text."""
    return " ".join(split(value))


def parse_date(value: object) -> date | None:
    try:
        return date.fromisoformat(clean(value))
    except ValueError:
        return None


def parse_document(record: dict, chunks: list[str] | None = None) -> Document | None:
    """Return the document of a record. `chunks` is its text after `split`, if that is known."""
    get = record.get
    doc_id, text = clean(get("id")), " ".join(split(get("text")) if chunks is None else chunks)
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
    folder: str | os.PathLike[str], team: Team | None = None, terms: list[str] | None = None
) -> tuple[Index, Counter[str]]:
    """Index this member's part of a folder and count the records that were left out of it.

    With more than one member, `terms` are the terms that will be searched.
    """
    team = team or Team()
    left_out: Counter[str] = Counter()
    index = Index()
    numbers: dict[str, int] = {}  # of the documents by id
    for path, start, stop in choose_parts(folder, team):
        for record in read_records(path, start, stop):
            chunks = split(record.get("text"))
            document = parse_document(record, chunks)
            if document is None:
                left_out["malformed"] += 1
            elif document.id in numbers:
                left_out["duplicate"] += 1
            else:
                numbers[document.id] = len(numbers)
                index.add(document, chunks)
    # Few documents are repeated in another part, so it is faster to remove them afterwards
    # than to wait for the ids of all parts before indexing.
    first_members = team.combine(list(numbers), find_repeated)
    repeated = [
        number
        for doc_id, number in numbers.items()
        if first_members.get(doc_id, team.number) != team.number
    ]
    for number in reversed(repeated):
        index.remove(number)
    left_out["duplicate"] += len(repeated)
    index.finish(team, terms)
    return index, left_out


def score_term(index: Index, term: str) -> TermScores:
    """Return what a term adds to the BM25 score of every document that contains it."""
    found = index.term_scores.get(term)
    if found is None:
        count = index.document_counts.get(term, 0)
        rarity = math.log(1 + (index.size - count + 0.5) / (count + 0.5))
        factors = index.length_factors
        scores = {
            number: rarity * frequency * K1_PLUS_1 / (frequency + factors[number])
            for number, frequency in index.postings.get(term, {}).items()
        }
        found = index.term_scores[term] = TermScores(
            scores=scores,
            highest=max(scores.values(), default=0.0),
            members=sum(map(index.bits.__getitem__, scores)),
        )
    return found


def find_allowed(index: Index, query: Query) -> int | None:
    """Return the documents that pass the filters as bits, or None if the query has no filters."""
    allowed = None
    if query.earliest or query.latest:
        first = bisect_left(index.by_day, (query.earliest or date.min).toordinal())
        end = bisect_right(index.by_day, (query.latest or date.max).toordinal())
        allowed = index.before[end] & ~index.before[first]
    if query.author:
        by_author = index.by_author.get(query.author, 0)
        allowed = by_author if allowed is None else allowed & by_author
    return allowed


class Matches(list):
    """The best documents for a query with their scores, and the number of all that match."""

    def __init__(self, best: Iterable[tuple[Document, float]], count: int) -> None:
        super().__init__(best)
        self.count = count


def sort_key(match: tuple[Document, float]) -> tuple[float, int, str]:
    """Return the sort key of a match, by which the best one comes first."""
    document, score = match
    return -score, -document.date.toordinal() if document.date else 0, document.id


def search(index: Index, query: Query, limit: int | None = None) -> Matches:
    """Return the documents that match the query with their scores, the best first.

    With a limit, documents that can't get among the best are counted, but not scored. For this
    the documents are scored term by term, beginning with the term that can add the most.
    """
    terms = [score_term(index, term) for term in query.terms]
    matching = reduce(or_, [term.members for term in terms], 0)
    allowed = find_allowed(index, query)
    if allowed is not None:
        matching &= allowed
    terms_in_order = terms
    found: dict[int, float] = {}
    lowest = 0.0  # A document with a lower score isn't among the best.
    reachable = sum([term.highest for term in terms])
    terms = sorted(terms, key=attrgetter("highest"), reverse=True)
    # Begin with the documents in which the first term counts most, to get a high `lowest` early.
    steps = [(term, term.highest, 0.0) for term in terms]
    if limit and terms:
        first_scores = sorted(terms[0].scores.values())
        if len(first_scores) > limit:
            steps.insert(0, (terms[0], 0.0, first_scores[-limit]))
    for term, highest, at_least in steps:
        if reachable < lowest:
            break
        reachable -= highest  # what the terms after this one can add
        needed = max(lowest - reachable, at_least)
        numbers = [n for n, x in term.scores.items() if x >= needed and n not in found]
        if allowed is not None:
            numbers = [n for n in numbers if allowed >> n & 1]
        totals = [0.0] * len(numbers)
        # Add in the order of the query and without `sum`, because both change the last digits.
        for other in terms_in_order:
            get = other.scores.get
            totals = [total + get(n, 0.0) for total, n in zip(totals, numbers)]
        found.update(zip(numbers, totals))
        if limit and len(found) >= limit:
            lowest = sorted(found.values())[-limit] - ROUNDING
    documents = index.documents
    best = [(documents[n], round(score, 6)) for n, score in found.items() if score >= lowest]
    best.sort(key=sort_key)
    return Matches(best[:limit], matching.bit_count())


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


def make_excerpt(
    text: str,
    wanted: set[str],
    chunk_terms: list[tuple[str | None, ...]] | None = None,
    terms: list[str | None] | None = None,
) -> str:
    """Return the best part of the text on one line, with the wanted words in square brackets.

    `chunk_terms` and `terms` are those that Index keeps for the text, if it is indexed.
    """
    if chunk_terms is None or terms is None:
        chunk_terms = list(map(CHUNK_TERMS.__getitem__, text.split()))
        terms = list(chain.from_iterable(chunk_terms))
    if not terms:
        return "(no words)"
    positions = [position for position, term in enumerate(terms) if term in wanted]
    start = find_best_window(len(terms), positions, [terms[position] for position in positions])
    stop = min(start + EXCERPT_WORDS, len(terms))
    # Look for the words only in the chunks that hold the excerpt, and not in the whole text.
    words_until = list(accumulate(map(len, chunk_terms)))
    first_chunk = bisect_right(words_until, start)
    last_chunk = bisect_left(words_until, stop)
    skipped = start - (words_until[first_chunk - 1] if first_chunk else 0)
    part = " ".join(text.split(None, last_chunk + 1)[first_chunk : last_chunk + 1])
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


def describe_match(index: Index, document: Document, score: float, wanted: set[str]) -> str:
    """Return the two lines of the report for one result, without its rank."""
    title, author = document.title or "(untitled)", document.author or "(unknown)"
    day = document.date.isoformat() if document.date else "no date"
    number = index.numbers[document.id]
    excerpt = make_excerpt(
        document.text, wanted, index.chunk_terms[number], index.text_terms[number]
    )
    return f"{score:.4f} {document.id} | {title} | {author} | {day}\n     {excerpt}"


def merge_best(parts: list[list[tuple[int, list]]]) -> list[tuple[int, list]]:
    """Return for each query the number of matches and the best ones of all members.

    A match is a sort key, followed by its place in the list of the member and the member's number.
    """
    merged = []
    for found in zip(*parts):
        best = [(*key, member) for member, (_, keys) in enumerate(found) for key in keys]
        merged.append((sum([count for count, _ in found]), sorted(best)[:RESULTS_PER_QUERY]))
    return merged


def answer_all(index: Index, queries: list[Query], team: Team) -> list[str]:
    """Return the lines of the report for all queries in the main process."""
    own_matches = [search(index, query, RESULTS_PER_QUERY) for query in queries]
    keys = [
        (matches.count, [(*sort_key(match), place) for place, match in enumerate(matches)])
        for matches in own_matches
    ]
    found = team.combine(keys, merge_best)
    own: list[str] = []
    for query, matches, (_, best) in zip(queries, own_matches, found):
        wanted = set(query.terms)
        for *_, place, member in best:
            if member == team.number:
                own.append(describe_match(index, *matches[place], wanted))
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


def merge_tables(parts: list[dict[str, dict[str, int]]]) -> dict[str, dict[str, int]]:
    names = set().union(*parts)
    return {name: add_counts([part[name] for part in parts if name in part]) for name in names}


def find_most_common(
    tables: dict[str, dict[str, int]], limit: int, team: Team
) -> dict[str, list[tuple[str, int]]]:
    """Return the highest counts of each table in the whole team, without sending all counts.

    If the last of the highest counts is n, then each of them is at least n / team.size in the
    table of one member. So only keys with that many can be among them.
    """

    def add_up(candidates: dict[str, dict[str, int]]) -> dict[str, dict[str, int]]:
        """Return the counts in the whole team of every key that some member proposes."""
        proposed = team.combine(candidates, merge_tables)
        own = {
            name: {key: table.get(key, 0) for key in proposed[name]}
            for name, table in tables.items()
        }
        return team.combine(own, merge_tables)

    first_guess = add_up({name: dict(most_common(table, limit)) for name, table in tables.items()})
    at_least = {
        name: sorted(found.values())[-limit] / team.size if len(found) >= limit else 0
        for name, found in first_guess.items()
    }
    candidates = add_up(
        {
            name: {key: n for key, n in table.items() if n >= at_least[name]}
            for name, table in tables.items()
        }
    )
    return {name: most_common(found, limit) for name, found in candidates.items()}


def describe_collection(index: Index, left_out: Counter[str], team: Team) -> list[str]:
    """Return the lines about the whole collection in the main process."""
    authors = Counter([document.author for document in index.documents if document.author])
    years = count_years(index)
    document_counts = dict(zip(index.postings, map(len, index.postings.values())))
    common = find_most_common(years | {"documents": document_counts}, 10, team)
    year_totals = {year: sum(used.values()) for year, used in years.items()}
    # One long string is sent much faster than many short ones. Terms have no line breaks.
    terms = "\n".join(index.postings)
    parts = team.gather((dict(left_out), dict(authors), year_totals, terms))
    if parts is None:
        return []
    left_out, authors, year_totals = (add_counts([part[i] for part in parts]) for i in range(3))
    different_terms = set().union(*[part[3].split("\n") for part in parts if part[3]])
    return [
        f"Collection of {index.size} documents",
        f"  left out: {left_out.get('malformed', 0)} malformed, "
        f"{left_out.get('duplicate', 0)} duplicate",
        f"  different terms: {len(different_terms)}",
        f"  average length: {index.average_length:.2f}",
        "Years",
        *(
            f"  {year}: {total} terms, most often "
            + ", ".join([f"{term} ({n})" for term, n in common[year][:5]])
            for year, total in sorted(year_totals.items())
        ),
        "Authors",
        *(f"  {name}: {n}" for name, n in most_common(authors, 10)),
        "Terms by number of documents",
        *(f"  {term}: {n}" for term, n in common["documents"]),
    ]


def main() -> None:
    gc.disable()  # The program ends soon, and it makes no reference cycles worth collecting.
    folder = sys.argv[1]
    team = Team(min(MAX_PROCESSES, os.process_cpu_count() or 1))
    parsed = [parse_query(record) for record in read_records(os.path.join(folder, "queries.jsonl"))]
    queries = [query for query in parsed if query is not None]
    terms = list(dict.fromkeys(chain.from_iterable([query.terms for query in queries])))
    index, left_out = build_index(os.path.join(folder, "documents"), team, terms)
    report = answer_all(index, queries, team)
    report.append(f"Malformed queries: {len(parsed) - len(queries)}")
    report += describe_collection(index, left_out, team)
    if team.number == 0:
        print("\n".join(report), flush=True)
        team.wait()
    os._exit(0)  # Freeing the memory object by object would take several milliseconds.


if __name__ == "__main__":
    main()
