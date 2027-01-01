"""Index a folder of documents and answer a file of search queries with BM25.

Usage: python program.py data/ (SPEC.md describes the input, the rules and the output)

The documents are divided among a few forked processes. Each one indexes its part, scores its
documents and writes the excerpts of its results. `work_on_part` is what each process does, and
`main` combines the replies.
"""

import gc
import json
import marshal
import math
import os
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from datetime import date
from heapq import nlargest
from itertools import compress

# Names that only annotations use aren't imported, because annotations are never evaluated.

WORD = re.compile(r"[^\W_]+(?:['’][^\W_]+)*")
STOPWORDS = frozenset(
    """a about all also an and are as at be been but by can could do for from had has have he her
    his if in into is it it's its more no not of on one only or other our she so some such than that
    the their them then there these they this to was we were what when which who will with would
    you your""".split()
)
# The first ending that fits is replaced, if at least MIN_STEM letters stay in front of it.
ENDINGS = {"'s": "", "ies": "y", "ings": "", "ing": "", "ed": "", "ss": "ss", "s": ""}
MIN_STEM = 3
# The endings with their length and the shortest word in which they are replaced.
ENDING_RULES = [
    (ending, len(ending), len(ending) + MIN_STEM, replacement)
    for ending, replacement in ENDINGS.items()
]
ANY_ENDING = tuple(ENDINGS)

K1, B = 1.2, 0.75
TITLE_WEIGHT = 3
RESULTS_PER_QUERY = 5
TERMS_PER_YEAR = 5
EXCERPT_WORDS = 24
LEAD_WORDS = 4

PROCESSES = 4
REQUESTS = 3  # that each process gets, see work_on_part
# The main process also reads the queries and combines the results, so it gets fewer documents.
MAIN_SHARE = 0.25
# Smaller collections aren't worth starting processes for.
MIN_BYTES_TO_SPLIT = 150_000


class Document:
    """A document. Only `text` has single spaces, `raw_text` can have any whitespace."""

    __slots__ = ("id", "title", "author", "date", "raw_text")

    def __init__(self, id: str, title: str, author: str, date: date | None, text: str) -> None:
        self.id = id
        self.title = title
        self.author = author
        self.date = date
        self.raw_text = text

    @property
    def text(self) -> str:
        return " ".join(self.raw_text.split())

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Document):
            return NotImplemented
        return repr(self) == repr(other)

    def __repr__(self) -> str:
        return f"Document{self.id, self.title, self.author, self.date, self.text}"


class Query:
    """A query. The dates are day numbers (date.toordinal), or None."""

    __slots__ = ("id", "text", "terms", "author", "earliest", "latest")

    def __init__(
        self,
        id: str,
        text: str,
        terms: list[str],
        author: str,
        earliest: int | None,
        latest: int | None,
    ) -> None:
        self.id = id
        self.text = text
        self.terms = terms
        self.author = author
        self.earliest = earliest
        self.latest = latest

    def as_tuple(self) -> tuple:
        return self.id, self.text, self.terms, self.author, self.earliest, self.latest


class Index:
    """Documents by number, and for each term the documents that contain it.

    An index can hold a part of the collection. Its scores then need the statistics of the whole
    collection, which `use_statistics` sets.
    """

    def __init__(self) -> None:
        self.documents: list[Document] = []
        self.token_terms: list[list[TokenTerm]] = []  # for each document, see TokenTerms
        self.days: list[int] = []  # date.toordinal(), or 0 without a date
        self.lengths: list[int] = []
        self.postings: dict[str, dict[int, int]] = defaultdict(dict)
        self.year_counts: dict[str, Counter[str]] = defaultdict(Counter)
        self.author_numbers: dict[str, list[int]] = {}  # the documents by folded author
        self.term_scores: dict[str, dict[int, float]] = {}
        self.length_parts: list[float] = []
        self.size = 0
        self.document_counts: dict[str, int] = {}

    def add(self, document: Document) -> None:
        number = len(self.documents)
        token_terms = list(map(TOKEN_TERMS.__getitem__, document.raw_text.split()))
        terms = flatten_terms(token_terms)
        day = document.date
        self.year_counts[str(day.year) if day else "no date"].update(terms)
        frequencies = Counter(terms)
        title_terms = extract_terms(document.title)
        for term in title_terms:
            frequencies[term] += TITLE_WEIGHT
        postings = self.postings
        for term, frequency in frequencies.items():
            postings[term][number] = frequency
        self.documents.append(document)
        self.token_terms.append(token_terms)
        self.days.append(day.toordinal() if day else 0)
        self.lengths.append(len(terms) + TITLE_WEIGHT * len(title_terms))

    def count_documents(self) -> dict[str, int]:
        """Return for each term the number of documents here that contain it."""
        return dict(zip(self.postings, map(len, self.postings.values())))

    def use_statistics(self, size: int, total_length: int, document_counts: dict[str, int]) -> None:
        """Set the number of documents, their length and the document counts of the terms."""
        self.size = size
        self.document_counts = document_counts
        average_length = total_length / size if size else 0.0
        # The part of the BM25 denominator that depends only on the document.
        self.length_parts = [
            K1 * (1 - B + B * length / average_length) if average_length else 0.0
            for length in self.lengths
        ]
        self.term_scores.clear()

    def scores_of(self, term: str) -> dict[int, float]:
        """Return what a term adds to the BM25 score of each document here that contains it."""
        scores = self.term_scores.get(term)
        if scores is None:
            postings = self.postings.get(term, {})
            count = self.document_counts.get(term, 0)
            rarity = math.log(1 + (self.size - count + 0.5) / (count + 0.5))
            length_parts, gain = self.length_parts, K1 + 1
            scores = self.term_scores[term] = {
                number: rarity * frequency * gain / (frequency + length_parts[number])
                for number, frequency in postings.items()
            }
        return scores

    def numbers_of_author(self, author: str) -> list[int]:
        """Return the documents of an author, given in folded form."""
        if not self.author_numbers:
            exact = defaultdict(list)
            for number, document in enumerate(self.documents):
                exact[document.author].append(number)
            for name, numbers in exact.items():
                self.author_numbers.setdefault(fold(name), []).extend(numbers)
        return self.author_numbers.get(author, [])


def fold(text: str) -> str:
    """Return the text in lower case and without accents."""
    if text.isascii():
        return text.lower()
    decomposed = unicodedata.normalize("NFKD", text.casefold().replace("’", "'"))
    return "".join([char for char in decomposed if not unicodedata.combining(char)])


def stem(word: str) -> str:
    if word.endswith(ANY_ENDING):  # Most words have none of them.
        for ending, size, shortest, replacement in ENDING_RULES:
            if word.endswith(ending) and len(word) >= shortest:
                return word[:-size] + replacement
    return word


def to_term(word: str) -> str | None:
    """Return the form under which a word is indexed, or None for a stop word."""
    folded = fold(word)
    return None if folded in STOPWORDS else stem(folded)


type TokenTerm = str | tuple[str | None, ...] | None


class TokenTerms(dict):
    """Remembers the term of each token, where a token is what stands between two spaces.

    The value is the term if the token holds one word, None if that is a stop word, and "" if the
    token holds no word. The rare other tokens, such as "x-ray", have a tuple with the terms of all
    their words (and None for stop words). The values of tokens without exactly one word are also
    collected in `irregular`, so that the usual texts need no check.
    """

    def __init__(self) -> None:
        self.irregular: set[TokenTerm] = set()

    def __missing__(self, token: str) -> TokenTerm:
        # The two usual cases share the value of a simpler token: "Word." -> "Word" -> "word".
        if token.isalnum():
            lower = token.lower() if token.isascii() else token
            if lower != token:
                value = self[token] = self[lower]
                return value
            value = to_term(token)
        else:
            bare = token.rstrip(".,?!")
            if bare and bare != token:
                value = self[token] = self[bare]
                return value
            words = WORD.findall(token)
            value = to_term(words[0]) if len(words) == 1 else tuple(map(to_term, words)) or ""
        if value == "" and WORD.search(token):  # a word of nothing but accents
            value = ("",)
        if value == "" or type(value) is tuple:
            self.irregular.add(value)
        self[token] = value
        return value


TOKEN_TERMS = TokenTerms()


def flatten_terms(token_terms: list[TokenTerm]) -> list[str]:
    """Return the terms of a text from the values that TOKEN_TERMS has for its tokens."""
    # Nearly all of this runs in C. The filter removes stop words and tokens without a word.
    terms = list(filter(None, token_terms))
    if TOKEN_TERMS.irregular and not TOKEN_TERMS.irregular.isdisjoint(terms):
        nested = [term if type(term) is tuple else (term,) for term in terms]
        terms = [term for group in nested for term in group if term is not None]
    return terms


def extract_terms(text: str) -> list[str]:
    return flatten_terms(list(map(TOKEN_TERMS.__getitem__, text.split())))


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


def parse_day(value: object) -> int | None:
    day = parse_date(value)
    return day.toordinal() if day else None


def parse_document(record: dict[str, Any]) -> Document | None:
    get = record.get
    text = compose(get("text"))
    document = Document(
        clean(get("id")),
        clean(get("title")),
        clean(get("author")),
        parse_date(get("date")),
        text,
    )
    return document if document.id and text and not text.isspace() else None


def parse_query(record: dict[str, Any]) -> Query | None:
    text = clean(record.get("text"))
    query = Query(
        id=clean(record.get("id")),
        text=text,
        terms=list(dict.fromkeys(extract_terms(text))),
        author=fold(clean(record.get("author"))),
        earliest=parse_day(record.get("from")),
        latest=parse_day(record.get("to")),
    )
    return query if query.id and query.text else None


def read_records(
    path: str | os.PathLike[str], start: int = 0, stop: int | None = None
) -> Iterator[dict[str, Any]]:
    """Yield the object on each line of a file, or an empty one if the line holds no object.

    With start and stop, read only the lines that begin in this range of bytes.
    """
    with open(path, "rb") as file:
        if start:
            file.seek(start - 1)
            file.readline()  # The end of a line that belongs to the range before.
        if stop is None:
            content = file.read()
        else:
            content = file.read(max(0, stop - file.tell()))
            if content and not content.endswith(b"\n"):
                content += file.readline()
    text = content.decode("utf-8")
    if "\r" in text:  # These end lines too, as in files opened as text.
        text = text.replace("\r\n", "\n").replace("\r", "\n")
    for line in text.split("\n"):
        if not line or line.isspace():
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            record = None
        yield record if isinstance(record, dict) else {}


def list_files(folder: str | os.PathLike[str]) -> list[tuple[str, int]]:
    """Return the paths and sizes of the document files in the order of their names."""
    names = sorted(name for name in os.listdir(folder) if name.endswith(".jsonl"))
    paths = [os.path.join(folder, name) for name in names]
    return [(path, os.stat(path).st_size) for path in paths]


def read_documents(
    files: list[tuple[str, int]], start: float, stop: float
) -> tuple[list[Document], Counter[str]]:
    """Read the documents in a range of bytes, counted through all files, without duplicates."""
    documents: dict[str, Document] = {}
    left_out: Counter[str] = Counter()
    offset = 0
    for path, size in files:
        first, last = max(0, int(start) - offset), min(size, int(stop) - offset)
        offset += size
        if first >= last:
            continue
        for record in read_records(path, first, last):
            document = parse_document(record)
            if document is None:
                left_out["malformed"] += 1
            elif document.id in documents:
                left_out["duplicate"] += 1
            else:
                documents[document.id] = document
    return list(documents.values()), left_out


def index_documents(documents: list[Document]) -> Index:
    index = Index()
    for document in documents:
        index.add(document)
    index.use_statistics(len(documents), sum(index.lengths), index.count_documents())
    return index


def build_index(folder: str | os.PathLike[str]) -> tuple[Index, Counter[str]]:
    """Index all documents of a folder and count the records that were left out."""
    files = list_files(folder)
    documents, left_out = read_documents(files, 0, sum(size for _, size in files))
    return index_documents(documents), left_out


def score_matches(index: Index, query: Query) -> dict[int, float]:
    """Return the BM25 score of each document that has one of the terms and passes the filters."""
    scores: dict[int, float] = {}
    by_author = index.numbers_of_author(query.author) if query.author else None
    for term in query.terms:
        term_scores = index.scores_of(term)
        if by_author is not None:  # usually only a few documents
            for number in by_author:
                if number in term_scores:
                    scores[number] = scores.get(number, 0.0) + term_scores[number]
            continue
        # Copy the larger dict, which is fast, and loop only over the smaller one.
        if len(scores) < len(term_scores):
            scores, term_scores = term_scores, scores
        scores = scores.copy()
        get = scores.get
        for number, score in term_scores.items():
            scores[number] = get(number, 0.0) + score
    days = index.days
    if query.earliest:
        scores = {n: score for n, score in scores.items() if days[n] >= query.earliest}
    if query.latest:
        scores = {n: score for n, score in scores.items() if 0 < days[n] <= query.latest}
    return scores


def rank_matches(
    index: Index, scores: dict[int, float], limit: int | None = None
) -> list[tuple[float, int, str, int]]:
    """Return (-score, -day, id, number) of the best matches in their order."""
    matches = scores.items()
    if limit is not None and len(scores) > limit:
        # Only these can be among the best after rounding to 6 decimals.
        lowest = nlargest(limit, scores.values())[-1] - 0.000002
        matches = [(n, score) for n, score in matches if score >= lowest]
    days, documents = index.days, index.documents
    ranked = [(-round(score, 6), -days[n], documents[n].id, n) for n, score in matches]
    ranked.sort()
    return ranked[:limit]


def search(index: Index, query: Query) -> list[tuple[Document, float]]:
    """Return all documents that match the query with their scores, the best first."""
    ranked = rank_matches(index, score_matches(index, query))
    return [(index.documents[number], -score) for score, _, _, number in ranked]


def find_best_window(terms: list[str | None], wanted: set[str]) -> int:
    """Return the first word of the excerpt with the most different, then the most, wanted terms."""
    positions = list(compress(range(len(terms)), map(wanted.__contains__, terms)))
    last_start = max(0, len(terms) - EXCERPT_WORDS)
    best_start, best_quality = 0, (0, 0)
    first = end = 0  # The matches in the window are positions[first:end].
    for position in positions:
        start = max(0, min(position - LEAD_WORDS, last_start))
        while positions[first] < start:
            first += 1
        while end < len(positions) and positions[end] < start + EXCERPT_WORDS:
            end += 1
        quality = (len({terms[found] for found in positions[first:end]}), end - first)
        if quality > best_quality:
            best_start, best_quality = start, quality
    return best_start


def make_excerpt(
    text: str, wanted: set[str], terms: list[TokenTerm] | None = None
) -> str:
    """Return the best part of the text on one line, with the wanted words in square brackets.

    If the values that TOKEN_TERMS has for the tokens of the text are known, they can be given.
    """
    if terms is None:
        terms = list(map(TOKEN_TERMS.__getitem__, text.split()))
    tokens = None
    if TOKEN_TERMS.irregular and not TOKEN_TERMS.irregular.isdisjoint(terms):
        # Some tokens don't hold exactly one word. Cut the text so that each piece does.
        text = " ".join(text.split())
        ends = [word.end() for word in WORD.finditer(text)]
        if not ends:
            return "(no words)"
        tokens = [text[start:end] for start, end in zip([0, *ends], ends)]
        terms = [to_term(WORD.search(token).group()) for token in tokens]
    start = find_best_window(terms, wanted)
    stop = min(start + EXCERPT_WORDS, len(terms))
    # Without irregular tokens, split the text only as far as necessary.
    pieces = (tokens or text.split(None, stop))[start:stop]
    # Leave out the punctuation at either end, the later end first.
    if not pieces[-1].isalnum():
        pieces[-1] = pieces[-1][: WORD.search(pieces[-1]).end()]
    if not pieces[0].isalnum():
        pieces[0] = pieces[0][WORD.search(pieces[0]).start() :]
    for place, term in enumerate(terms[start:stop]):
        if term in wanted:
            piece = pieces[place]
            pieces[place] = f"[{piece}]" if piece.isalnum() else WORD.sub(r"[\g<0>]", piece)
    return ("… " if start > 0 else "") + ("" if tokens else " ").join(pieces) + (" …" if stop < len(terms) else "")


def describe_match(index: Index, number: int, wanted: set[str]) -> tuple[str, str]:
    """Return the lines of the report for a result, without the rank and score."""
    document = index.documents[number]
    title, author = document.title or "(untitled)", document.author or "(unknown)"
    day = document.date.isoformat() if document.date else "no date"
    return (
        f"{document.id} | {title} | {author} | {day}",
        f"     {make_excerpt(document.raw_text, wanted, index.token_terms[number])}",
    )


def most_common(counts: dict[str, int], limit: int) -> list[tuple[str, int]]:
    """Return the highest counts, with equal counts in alphabetical order."""
    if len(counts) > limit:
        lowest = nlargest(limit, counts.values())[-1]
        counts = {name: n for name, n in counts.items() if n >= lowest}
    return sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:limit]


def work_on_part(
    files: list[tuple[str, int]], start: float, stop: float
) -> Generator[Any, Any, None]:
    """Index and search the documents in a range of bytes.

    This yields its replies to the main process, which sends the next request each time. All
    of them consist of built-in types, so that marshal can write them.
    """
    documents, left_out = read_documents(files, start, stop)
    # The main process finds the documents whose id was in an earlier part.
    duplicates = yield [document.id for document in documents], dict(left_out)
    if duplicates:
        documents = [document for document in documents if document.id not in duplicates]
    index = index_documents(documents)
    years = index.year_counts

    size, total_length, document_counts, query_fields, year_minimums = yield (
        len(documents),
        sum(index.lengths),
        index.document_counts,
        dict(Counter(document.author for document in documents if document.author)),
        {
            year: (counts.total(), dict(most_common(counts, TERMS_PER_YEAR)))
            for year, counts in years.items()
        },
    )
    index.use_statistics(size, total_length, document_counts)
    queries = [Query(*fields) for fields in query_fields]
    results = []
    for query in queries:
        scores = score_matches(index, query)
        results.append((len(scores), rank_matches(index, scores, RESULTS_PER_QUERY)))

    chosen, year_candidates = yield (
        results,
        {
            year: [term for term, n in counts.items() if n >= year_minimums[year]]
            for year, counts in years.items()
        },
    )
    yield (
        [
            describe_match(index, number, set(queries[query_number].terms))
            for query_number, number in chosen
        ],
        {
            year: {term: counts[term] for term in year_candidates[year] if term in counts}
            for year, counts in years.items()
        },
    )


def write_message(pipe: int, message: object) -> None:
    content = marshal.dumps(message)
    content = memoryview(len(content).to_bytes(8) + content)
    while content:
        content = content[os.write(pipe, content) :]


def read_message(pipe: BinaryIO) -> Any:
    return marshal.loads(pipe.read(int.from_bytes(pipe.read(8))))


class Team:
    """This process and the forked ones, each with its part of the documents."""

    def __init__(self, folder: str) -> None:
        files = list_files(folder)
        total = sum(size for _, size in files)
        helpers = PROCESSES - 1 if total >= MIN_BYTES_TO_SPLIT else 0
        main_stop = total * MAIN_SHARE if helpers else total
        self.own_part = work_on_part(files, 0, main_stop)
        self.pipes: list[tuple[BinaryIO, int]] = []
        for number in range(helpers):
            # The last part ends at exactly `total`, whatever the rounding.
            left = helpers - number
            start = total - (total - main_stop) * left / helpers
            stop = total - (total - main_stop) * (left - 1) / helpers
            request_end, requests = os.pipe()
            replies, reply_end = os.pipe()
            # Forking is safe because there are no threads, and much faster than multiprocessing.
            if os.fork() == 0:
                status = 1
                try:
                    os.close(requests)
                    with open(request_end, "rb") as pipe:
                        self.serve(work_on_part(files, start, stop), pipe, reply_end)
                    status = 0
                except Exception:
                    sys.excepthook(*sys.exc_info())
                finally:
                    os._exit(status)
            os.close(request_end)
            os.close(reply_end)
            self.pipes.append((open(replies, "rb"), requests))

    @staticmethod
    def serve(part: Generator[Any, Any, None], requests: BinaryIO, replies: int) -> None:
        write_message(replies, next(part))
        for _ in range(REQUESTS):
            write_message(replies, part.send(read_message(requests)))

    def first_replies(self) -> list[Any]:
        return [next(self.own_part), *(read_message(replies) for replies, _ in self.pipes)]

    def ask(self, requests: list[Any]) -> list[Any]:
        """Send each process its request, and return the replies in the order of the parts."""
        for (_, pipe), request in zip(self.pipes, requests[1:], strict=True):
            write_message(pipe, request)
        own_reply = self.own_part.send(requests[0])
        return [own_reply, *(read_message(replies) for replies, _ in self.pipes)]


def add_up(parts: Iterable[dict[str, int]]) -> dict[str, int]:
    first, *others = parts
    totals = dict(first)
    for counts in others:
        for name, n in counts.items():
            totals[name] = totals.get(name, 0) + n
    return totals


def merge_years(parts: list[dict[str, Any]]) -> dict[str, list[Any]]:
    """Return for each year what the parts have for it."""
    merged: dict[str, list[Any]] = defaultdict(list)
    for years in parts:
        for year, value in years.items():
            merged[year].append(value)
    return merged


def main() -> None:
    gc.disable()  # The program is short and makes no cycles worth collecting.
    folder = sys.argv[1]
    team = Team(os.path.join(folder, "documents"))
    parsed = [parse_query(record) for record in read_records(os.path.join(folder, "queries.jsonl"))]
    queries = [query for query in parsed if query is not None]

    # Of several documents with one id, the first one counts.
    left_out: Counter[str] = Counter()
    known_ids: set[str] = set()
    duplicates: list[set[str]] = []
    for ids, part_left_out in team.first_replies():
        duplicates.append(known_ids.intersection(ids))
        known_ids.update(ids)
        left_out.update(part_left_out)
        left_out["duplicate"] += len(duplicates[-1])

    sizes, lengths, document_counts, authors, years = zip(*team.ask(duplicates), strict=True)
    size, total_length = sum(sizes), sum(lengths)
    term_counts = add_up(document_counts)
    query_terms = {term for query in queries for term in query.terms}

    # Adding up all terms of all years would take long. But a term that is among the first in a
    # year reaches the minimum below in at least one part. So ask for those, then for their counts.
    year_parts = merge_years(years)
    year_totals = {year: sum(total for total, _ in parts) for year, parts in year_parts.items()}
    year_minimums = {}
    for year, parts in year_parts.items():
        known = sorted(add_up(top for _, top in parts).values())
        certain = known[-TERMS_PER_YEAR] if len(known) >= TERMS_PER_YEAR else 0
        year_minimums[year] = certain / len(parts)
    request = (
        size,
        total_length,
        {term: term_counts[term] for term in query_terms if term in term_counts},
        [query.as_tuple() for query in queries],
        year_minimums,
    )
    results, year_terms = zip(*team.ask([request] * len(sizes)), strict=True)

    year_candidates = {
        year: list(set().union(*parts)) for year, parts in merge_years(year_terms).items()
    }
    # For each part the results that it has to describe, as the numbers of query and document.
    chosen: list[list[tuple[int, int]]] = [[] for _ in sizes]
    headings: list[str] = []
    ranking: list[list[tuple[float, int]]] = []  # for each query the scores and parts
    for query_number, (query, *found) in enumerate(zip(queries, *results, strict=True)):
        headings.append(f"{query.id}: {query.text} ({sum(n for n, _ in found)} matches)")
        best = sorted([(match, part) for part, (_, top) in enumerate(found) for match in top])
        ranking.append([])
        for (score, _, _, number), part in best[:RESULTS_PER_QUERY]:
            chosen[part].append((query_number, number))
            ranking[-1].append((-score, part))
    requests = [(part_chosen, year_candidates) for part_chosen in chosen]
    descriptions, year_counts = zip(*team.ask(requests), strict=True)

    report: list[str] = []
    next_description = [iter(part) for part in descriptions]
    for heading, matches in zip(headings, ranking, strict=True):
        report.append(heading)
        for rank, (score, part) in enumerate(matches, start=1):
            description, excerpt = next(next_description[part])
            report.append(f"  {rank}. {score:.4f} {description}")
            report.append(excerpt)
    report += [
        f"Malformed queries: {len(parsed) - len(queries)}",
        f"Collection of {size} documents",
        f"  left out: {left_out['malformed']} malformed, {left_out['duplicate']} duplicate",
        f"  different terms: {len(term_counts)}",
        f"  average length: {total_length / size if size else 0.0:.2f}",
        "Years",
    ]
    for year, parts in sorted(merge_years(year_counts).items()):
        top = most_common(add_up(parts), TERMS_PER_YEAR)
        names = ", ".join(f"{term} ({n})" for term, n in top)
        report.append(f"  {year}: {year_totals[year]} terms, most often {names}")
    report.append("Authors")
    report += [f"  {name}: {n}" for name, n in most_common(add_up(authors), 10)]
    report.append("Terms by number of documents")
    report += [f"  {term}: {n}" for term, n in most_common(term_counts, 10)]
    print("\n".join(report), flush=True)
    for _ in team.pipes:
        os.wait()
    os._exit(0)  # Skips freeing every object, which takes a few milliseconds.


if __name__ == "__main__":
    main()
