"""Index a folder of documents and answer a file of search queries with BM25.

Usage: python program.py data/ (SPEC.md describes the input, the rules and the output)

How the work is split: main() forks a few processes, and each runs the same code on its own part of
the bytes of the documents. Where a step needs results of the other parts, all of them call
Team.combine(). The first process puts the report together and prints it.
"""

# Modules that take long to import are avoided: re, json, typing, dataclasses and pathlib.
import gc
import marshal
import math
import os
import sys
import unicodedata
from _json import make_scanner  # The C scanner of json, without the import of json and re.
from collections import Counter, defaultdict, namedtuple
from datetime import date
from itertools import compress
from operator import add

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
TERMS_PER_YEAR = 5
TABLE_ROWS = 10

MAX_PROCESSES = 4
BYTES_PER_PROCESS = 250_000  # With less to read, another process costs more than it saves.
PIPE_BYTES = 1 << 20  # Lets a process write its results without waiting for the reader.

# date is a datetime.date or None, the others are strings.
Document = namedtuple("Document", "id title author date text")
# terms is a list without repetitions, earliest and latest are day numbers (date.toordinal) or None.
Query = namedtuple("Query", "id text terms author earliest latest")


class Team:
    """The processes that share the work. By itself, a Team() is one process that does it all."""

    def __init__(self) -> None:
        self.number, self.size = 0, 1
        self.links: list[tuple[int, int]] = []  # Pipes to read from and to write to
        self.children: list[int] = []

    def fork(self, size: int) -> None:
        """Go on in several processes. The first has links to all others, they have one to it."""
        for number in range(1, size):
            from_child, to_parent = open_pipe()
            from_parent, to_child = open_pipe()
            child = os.fork()
            if child == 0:
                for link in self.links:
                    os.close(link[0])
                    os.close(link[1])
                os.close(from_child)
                os.close(to_child)
                self.number, self.links, self.children = number, [(from_parent, to_parent)], []
                break
            os.close(to_parent)
            os.close(from_parent)
            self.links.append((from_child, to_child))
            self.children.append(child)
        self.size = size

    def collect(self, value):
        """Return the values of all processes in the first one, and None in the others."""
        if self.number:
            send(self.links[0][1], marshal.dumps(value))
            return None
        return [value, *(receive(source) for source, _ in self.links)]

    def combine(self, value, merge):
        """Return merge(values of all processes) in every process. They must all call this."""
        values = self.collect(value)
        if values is None:
            return receive(self.links[0][0])
        merged = merge(values)
        if self.links:
            message = marshal.dumps(merged)
            for _, target in self.links:
                send(target, message)
        return merged


def open_pipe() -> tuple[int, int]:
    source, target = os.pipe()
    try:
        from fcntl import F_SETPIPE_SZ, fcntl

        fcntl(target, F_SETPIPE_SZ, PIPE_BYTES)
    except (ImportError, OSError):
        pass  # It works with a small pipe too.
    return source, target


def send(target: int, message: bytes) -> None:
    rest = memoryview(len(message).to_bytes(8) + message)
    while rest:
        rest = rest[os.write(target, rest) :]


def receive(source: int):
    return marshal.loads(read_exactly(source, int.from_bytes(read_exactly(source, 8))))


def read_exactly(source: int, size: int) -> bytes:
    chunks = []
    while size:
        chunk = os.read(source, size)
        if not chunk:
            raise EOFError("another process of the program has failed")
        chunks.append(chunk)
        size -= len(chunk)
    return b"".join(chunks)


class Index:
    """The documents by number, and for each term the documents that contain it.

    In a team, this is the index of one part. Only the fields of the collection are about all parts.
    """

    def __init__(self) -> None:
        self.documents: list[Document] = []
        self.days: list[int] = []  # The date of each document as a day number, 0 if it has none
        self.lengths: list[int] = []
        self.frequencies: list[Counter[str]] = []  # How often each term is in each document
        self.document_counts: Counter[str] = Counter()  # In how many documents each term is
        self.text_terms: list[list[str | None]] = []  # Without the title, with None for stop words
        self.year_terms: dict[str, list[str | None]] = defaultdict(list)  # The same for each year
        # About the whole collection
        self.size = 0
        self.average_length = 0.0
        # For each term, what it adds to the BM25 score of the documents that contain it
        self.term_scores: dict[str, dict[int, float]] = {}
        # The numbers of the documents of each author, in the spelling that fold() returns
        self.numbers_by_author: dict[str, set[int]] = defaultdict(set)

    def add(self, document: Document, text_terms: list[str | None]) -> None:
        """Add a document. The text_terms are the result of extract_all_terms for its text."""
        frequencies = Counter(text_terms)
        length = len(text_terms) - frequencies.pop(None, 0)
        title_terms = extract_terms(document.title)
        for term in title_terms:
            frequencies[term] += TITLE_WEIGHT
        self.frequencies.append(frequencies)
        self.document_counts.update(frequencies.keys())
        self.documents.append(document)
        self.days.append(document.date.toordinal() if document.date else 0)
        self.year_terms[str(document.date.year) if document.date else "no date"] += text_terms
        self.text_terms.append(text_terms)
        self.lengths.append(length + TITLE_WEIGHT * len(title_terms))

    def compute_scores(self, team: Team, wanted: frozenset[str] | None) -> None:
        """Set what depends on the whole collection, and the scores of the wanted terms or of all."""
        counts = self.document_counts
        if wanted is None:
            wanted = frozenset(counts)

        def merge(parts):
            size = sum([part[0] for part in parts])
            length = sum([part[1] for part in parts])
            return size, length / size if size else 0.0, add_counts([part[2] for part in parts])

        own_counts = {term: counts[term] for term in wanted.intersection(counts)}
        self.size, self.average_length, collection_counts = team.combine(
            (len(self.documents), sum(self.lengths), own_counts), merge
        )
        rarities = {
            term: math.log(1 + (self.size - found + 0.5) / (found + 0.5))
            for term, found in collection_counts.items()
        }
        scores = self.term_scores = {term: {} for term in collection_counts}
        numbers_by_spelling = defaultdict(set)
        for number, document in enumerate(self.documents):
            numbers_by_spelling[document.author].add(number)
        for author, numbers in numbers_by_spelling.items():
            self.numbers_by_author[fold(author)] |= numbers
        average = self.average_length or 1.0  # It is 0 if there are only stop words.
        for number, frequencies in enumerate(self.frequencies):
            length_factor = K1 * (1 - B + B * self.lengths[number] / average)
            for term in wanted.intersection(frequencies):
                frequency = frequencies[term]
                scores[term][number] = (
                    rarities[term] * frequency * (K1 + 1) / (frequency + length_factor)
                )


def add_counts(tables: list[dict[str, int]]) -> dict[str, int]:
    total = dict(tables[0])
    for table in tables[1:]:
        for key, count in table.items():
            total[key] = total.get(key, 0) + count
    return total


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
    """Return start and end of each run of letters and digits, with single apostrophes inside."""
    words = []
    start = None
    for position, char in enumerate(text):
        if char.isalnum():
            if start is None:
                start = position
        elif start is not None:
            inside = char in "'’" and text[position - 1].isalnum()
            if not (inside and text[position + 1 : position + 2].isalnum()):
                words.append((start, position))
                start = None
    if start is not None:
        words.append((start, len(text)))
    return words


class TokenTerms(dict):
    """The term of each token, which is what stands between two spaces, such as “harbors,”.

    It is None for a stop word. Tokens that don't hold exactly one word are also in `irregular`,
    and have a tuple with the terms of all their words.
    """

    def __init__(self) -> None:
        self.irregular: set[str] = set()

    def __missing__(self, token: str) -> str | tuple[str | None, ...] | None:
        word = token.strip(".,!?")
        if word.isalnum():
            # Many tokens differ only in case and punctuation, which doesn't change the term.
            word = word.casefold()
            if word in WORD_TERMS:
                term = WORD_TERMS[word]
            else:
                term = WORD_TERMS[word] = to_term(word)
        else:
            terms = tuple([to_term(token[start:end]) for start, end in find_words(token)])
            if len(terms) == 1:
                term = terms[0]
            else:
                term = terms
                self.irregular.add(token)
        self[token] = term
        return term


TOKEN_TERMS = TokenTerms()
WORD_TERMS: dict[str, str | None] = {}  # The results of to_term for words in lower case


def has_irregular(tokens: list[str]) -> bool:
    """Tell if some tokens don't hold exactly one word. Their terms must be looked up before."""
    return bool(TOKEN_TERMS.irregular) and not TOKEN_TERMS.irregular.isdisjoint(tokens)


def extract_all_terms(tokens: list[str]) -> list[str | None]:
    """Return the term of each word in the tokens, with None for stop words."""
    terms = list(map(TOKEN_TERMS.__getitem__, tokens))
    if has_irregular(tokens):
        return [
            term for entry in terms for term in (entry if isinstance(entry, tuple) else (entry,))
        ]
    return terms


def extract_terms(text: str) -> list[str]:
    return [term for term in extract_all_terms(text.split()) if term is not None]


def clean(value: object) -> str:
    """Return a text field in composed form and on one line, or "" if it isn't text."""
    return " ".join(unicodedata.normalize("NFC", value).split()) if isinstance(value, str) else ""


def parse_date(value: object) -> date | None:
    try:
        return date.fromisoformat(clean(value))
    except ValueError:
        return None


def parse_document(record: dict, tokens: list[str] | None = None) -> Document | None:
    """Return the document in a record, or None if it is malformed.

    The words of its text are added to tokens, if that is given, to save splitting it again.
    """
    text = record.get("text")
    text_tokens = unicodedata.normalize("NFC", text).split() if isinstance(text, str) else []
    if tokens is not None:
        tokens += text_tokens
    document = Document(
        id=clean(record.get("id")),
        title=clean(record.get("title")),
        author=clean(record.get("author")),
        date=parse_date(record.get("date")),
        text=" ".join(text_tokens),
    )
    return document if document.id and document.text else None


def parse_query(record: dict) -> Query | None:
    text = clean(record.get("text"))
    earliest, latest = parse_date(record.get("from")), parse_date(record.get("to"))
    query = Query(
        id=clean(record.get("id")),
        text=text,
        terms=list(dict.fromkeys(extract_terms(text))),
        author=fold(clean(record.get("author"))),
        earliest=earliest and earliest.toordinal(),
        latest=latest and latest.toordinal(),
    )
    return query if query.id and query.text else None


class ScannerOptions:
    """What json.JSONDecoder() passes to its scanner."""

    strict = True
    object_hook = object_pairs_hook = array_hook = None
    parse_float = parse_constant = float
    parse_int = int


scan_json = make_scanner(ScannerOptions)


def read_records(path, start: int = 0, stop: int | None = None):
    """Yield the object on each line of a file, or an empty one if the line holds no object.

    With start and stop, read only the lines that begin between these two bytes.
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
    if b"\r" in data:  # It ends a line too.
        data = data.replace(b"\r\n", b"\n").replace(b"\r", b"\n")
    for raw_line in data.split(b"\n"):
        line = raw_line.decode("utf-8")
        if not line or line.isspace():
            continue
        line = line.strip(" \t")
        record = None
        # Most broken lines are found by their ends, because the scanner imports json for an error.
        if line[0] == "{" and line[-1] == "}":
            try:
                record, end = scan_json(line, 0)
                if end != len(line):
                    record = None
            except (StopIteration, ValueError):
                pass
        yield record if record is not None else {}


def read_part(paths: list[str], team: Team):
    """Yield the records in this process's part of the files, which are cut into equal parts."""
    sizes = [os.stat(path).st_size for path in paths]
    total = sum(sizes)
    start, stop = (total * number // team.size for number in (team.number, team.number + 1))
    for path, size in zip(paths, sizes, strict=True):
        if start < size and stop > 0:
            yield from read_records(path, max(0, start), min(size, stop))
        start -= size
        stop -= size


def list_documents(folder) -> list[str]:
    try:
        names = os.listdir(folder)
    except FileNotFoundError:
        return []
    return [os.path.join(folder, name) for name in sorted(names) if name.endswith(".jsonl")]


def find_duplicates(ids_by_part: list[list[str]]) -> list[list[int]]:
    """Return for each part the numbers of the documents whose id occurred before."""
    known: set[str] = set()
    duplicates = []
    for ids in ids_by_part:
        repeated = []
        if len(set(ids)) < len(ids) or not known.isdisjoint(ids):
            for number, document_id in enumerate(ids):
                if document_id in known:
                    repeated.append(number)
                known.add(document_id)
        known.update(ids)
        duplicates.append(repeated)
    return duplicates


def build_index(
    folder, team: Team | None = None, wanted: frozenset[str] | None = None
) -> tuple[Index, Counter[str]]:
    """Index the documents of a folder and count the records that were left out.

    In a team, both are about the part of this process. Only the wanted terms can be searched then, or all if that is None.
    """
    team = team or Team()
    documents = []
    text_terms = []
    malformed = 0
    for record in read_part(list_documents(folder), team):
        tokens: list[str] = []
        document = parse_document(record, tokens)
        if document is None:
            malformed += 1
        else:
            documents.append(document)
            # Done here, so that the tokens don't stay in memory.
            text_terms.append(extract_all_terms(tokens))
    duplicates = team.combine([document.id for document in documents], find_duplicates)
    repeated = frozenset(duplicates[team.number])
    index = Index()
    for number, (document, terms) in enumerate(zip(documents, text_terms, strict=True)):
        if number not in repeated:
            index.add(document, terms)
    index.compute_scores(team, wanted)
    left_out = Counter(malformed=malformed, duplicate=len(repeated))
    return index, left_out


def match_documents(index: Index, query: Query) -> dict[int, float]:
    """Return the BM25 scores of the documents that have one of the terms and pass the filters."""
    scores: dict[int, float] = {}
    for term in query.terms:
        added = index.term_scores.get(term, {})
        if scores:
            both = scores.keys() & added.keys()
            sums = map(add, map(scores.__getitem__, both), map(added.__getitem__, both))
            scores = scores | added
            scores.update(zip(both, sums, strict=True))
        else:
            scores = added
    if query.author:
        by_author = index.numbers_by_author.get(query.author, frozenset())
        scores = {number: scores[number] for number in scores.keys() & by_author}
    if query.earliest or query.latest:
        days = index.days
        earliest = query.earliest or 1  # Documents without a date have the day 0.
        latest = query.latest or date.max.toordinal()
        scores = {n: score for n, score in scores.items() if earliest <= days[n] <= latest}
    return scores


def find_nth_highest(values, n: int):
    """Return the nth highest of at least n values that aren't negative."""
    # Sorting only the values near the highest one is usually enough, and faster.
    near = max(values) * 0.6
    high = [value for value in values if value >= near]
    return sorted(high if len(high) >= n else values, reverse=True)[n - 1]


def search(
    index: Index, query: Query, limit: int | None = None, scores: dict[int, float] | None = None
) -> list[tuple[Document, float]]:
    """Return the documents that match the query with their scores, the best first.

    The result of match_documents can be passed as scores, if it is there already.
    """
    if scores is None:
        scores = match_documents(index, query)
    matches = scores.items()
    if limit is not None and len(scores) > limit:
        # Leave out what can't be among the best, also when rounding makes scores equal.
        least = find_nth_highest(scores.values(), limit) - 2e-6
        matches = [match for match in matches if match[1] >= least]
    documents, days = index.documents, index.days
    ranked = sorted(
        [(-round(score, 6), -days[number], documents[number].id, number) for number, score in matches]
    )
    return [(documents[number], -score) for score, _, _, number in ranked[:limit]]


def find_best_window(terms: list[str | None], hits: list[int]) -> int:
    """Return the first word of the excerpt with the most different, then the most, wanted terms.

    The hits are the positions of all wanted terms.
    """
    best_start, best_quality = 0, (0, 0)
    last_start = max(0, len(terms) - EXCERPT_WORDS)
    hit_terms = [terms[position] for position in hits]
    first = end = 0  # The window holds the hits from first up to, but without, end.
    for position in hits:
        start = min(max(0, position - LEAD_WORDS), last_start)
        while hits[first] < start:
            first += 1
        while end < len(hits) and hits[end] < start + EXCERPT_WORDS:
            end += 1
        if end - first >= best_quality[0]:  # Otherwise it can't have as many different terms.
            quality = (len(set(hit_terms[first:end])), end - first)
            if quality > best_quality:
                best_start, best_quality = start, quality
    return best_start


def make_excerpt(text: str, wanted: set[str], terms: list[str | None] | None = None) -> str:
    """Return the best part of a cleaned text, with the wanted words in square brackets.

    The result of extract_all_terms can be passed as terms, if it is there already.
    """
    if terms is None:
        terms = extract_all_terms(text.split(" "))
    if not terms:
        return "(no words)"
    hits = list(compress(range(len(terms)), map(wanted.__contains__, terms)))
    start = find_best_window(terms, hits)
    stop = min(start + EXCERPT_WORDS, len(terms))
    shown_hits = [hit - start for hit in hits if start <= hit < stop]
    if TOKEN_TERMS.irregular and has_irregular(text.split(" ")):
        words = find_words(text)[start:stop]
        pieces: list[str] = []
        position = words[0][0]
        for hit in shown_hits:
            word_start, word_end = words[hit]
            pieces += text[position:word_start], "[", text[word_start:word_end], "]"
            position = word_end
        pieces.append(text[position : words[-1][1]])
        excerpt = "".join(pieces)
    else:  # Each token holds one word, so only the tokens that change have to be looked at.
        tokens = text.split(" ", stop)[start:stop]
        shown = tokens.copy()
        for hit in shown_hits:
            token = shown[hit]
            if token.isalnum():
                shown[hit] = f"[{token}]"
            else:
                [(word_start, word_end)] = find_words(token)
                shown[hit] = f"{token[:word_start]}[{token[word_start:word_end]}]{token[word_end:]}"
        # Cut off the punctuation at the ends, but not the brackets.
        excerpt = " ".join(shown)
        first_token, last_token = tokens[0], tokens[-1]
        if not first_token.isalnum():
            excerpt = excerpt[find_words(first_token)[0][0] :]
        if not last_token.isalnum():
            excerpt = excerpt[: len(excerpt) - len(last_token) + find_words(last_token)[0][1]]
    return ("… " if start > 0 else "") + excerpt + (" …" if stop < len(terms) else "")


def read_queries(path: str, team: Team) -> tuple[list[Query], int]:
    """Return all queries and the number of malformed ones. Each process parses some of them."""
    parsed = [parse_query(record) for record in read_part([path], team)]
    queries = [tuple(query) for query in parsed if query is not None]

    def merge(parts):
        return [query for part in parts for query in part[0]], sum(part[1] for part in parts)

    queries, skipped = team.combine((queries, len(parsed) - len(queries)), merge)
    return [Query(*fields) for fields in queries], skipped


def most_common(counts: dict[str, int], limit: int) -> list[tuple[str, int]]:
    """Return the highest counts, with equal counts in alphabetical order."""
    return sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:limit]


class TopCounts:
    """Finds the highest sums of counts that are spread over the team, without sending them all.

    The three steps are methods, so that each can go along with other data. A table is a Counter of
    this process, and limits tells how many entries of each table are needed.
    1. Each process sends its highest counts. Their sums give a minimum for the last needed entry.
    2. An entry above that minimum has its share of it in at least one process, which names it.
    3. Each process sends its counts for all entries that were named.
    """

    def __init__(self, tables: dict[str, Counter[str]], limits: dict[str, int]) -> None:
        self.tables, self.limits = tables, limits

    def highest(self) -> dict[str, dict[str, int]]:
        highest = {}
        for name, table in self.tables.items():
            limit = self.limits[name]
            least = find_nth_highest(table.values(), limit) if len(table) >= limit else 0
            highest[name] = {key: count for key, count in table.items() if count >= least}
        return highest

    def find_minimums(self, parts: list[dict[str, dict[str, int]]]) -> dict[str, int]:
        minimums = {}
        for name, tables in group_tables(parts).items():
            sums = sorted(add_counts(tables).values(), reverse=True)
            limit = self.limits[name]
            minimums[name] = sums[limit - 1] if len(sums) >= limit else 0
        return minimums

    def name_candidates(self, minimums: dict[str, int], team_size: int) -> dict[str, list[str]]:
        return {
            name: [key for key, count in table.items() if count * team_size >= minimums[name]]
            for name, table in self.tables.items()
        }

    def count_candidates(self, candidates: dict[str, list[str]]) -> dict[str, dict[str, int]]:
        return {
            name: {key: table[key] for key in candidates[name] if key in table}
            for name, table in self.tables.items()
        }


def group_tables(parts: list[dict[str, dict]]) -> dict[str, list[dict]]:
    """Turn a dict of tables for each part into a list of tables for each name."""
    grouped = defaultdict(list)
    for part in parts:
        for name, table in part.items():
            grouped[name].append(table)
    return dict(grouped)


def merge_candidates(parts: list[dict[str, list[str]]]) -> dict[str, list[str]]:
    return {name: list(set().union(*lists)) for name, lists in group_tables(parts).items()}


def choose_results(parts: list[list[tuple[int, list[tuple]]]]) -> list[tuple[int, list[tuple]]]:
    """Return for each query the number of matches and the best results of all parts."""
    return [
        (
            sum([count for count, _ in found]),
            sorted([key for _, keys in found for key in keys])[:RESULTS_PER_QUERY],
        )
        for found in zip(*parts, strict=True)
    ]


def describe_result(rank: int, document: Document, score: float, excerpt: str) -> str:
    """Return the two lines of the report for one result."""
    title, author = document.title or "(untitled)", document.author or "(unknown)"
    day = document.date.isoformat() if document.date else "no date"
    return (
        f"  {rank}. {score:.4f} {document.id} | {title} | {author} | {day}\n"
        f"     {excerpt}"
    )


DOCUMENTS = "documents"  # The name of the table of document counts. The others are years.


def write_report(folder: str, team: Team) -> str | None:
    """Do the work of one process. Return the report in the first one."""
    queries, skipped = read_queries(os.path.join(folder, "queries.jsonl"), team)
    wanted = frozenset([term for query in queries for term in query.terms])
    index, left_out = build_index(os.path.join(folder, "documents"), team, wanted)

    tables = {year: Counter(terms) for year, terms in index.year_terms.items()}
    for table in tables.values():
        del table[None]  # The stop words. A Counter ignores this if there are none.
    top = TopCounts(
        tables | {DOCUMENTS: index.document_counts},
        defaultdict(lambda: TERMS_PER_YEAR, {DOCUMENTS: TABLE_ROWS}),
    )

    # Answer the queries from this part, and choose the best results of all parts.
    found = []
    keys = []
    for query in queries:
        scores = match_documents(index, query)
        matches = search(index, query, RESULTS_PER_QUERY, scores)
        found.append(matches)
        keys.append(
            (
                len(scores),
                [
                    (-score, -document.date.toordinal() if document.date else 0, document.id)
                    + (team.number, place)
                    for place, (document, score) in enumerate(matches)
                ],
            )
        )
    chosen, minimums = team.combine(
        (keys, top.highest()),
        lambda parts: (
            choose_results([part[0] for part in parts]),
            top.find_minimums([part[1] for part in parts]),
        ),
    )

    # Describe the chosen results that are in this part.
    results = []
    terms_by_id = {
        document.id: terms
        for document, terms in zip(index.documents, index.text_terms, strict=True)
    }
    for query, matches, (_, best) in zip(queries, found, chosen, strict=True):
        query_terms = set(query.terms)
        for rank, (_, _, _, part, place) in enumerate(best, start=1):
            if part == team.number:
                document, score = matches[place]
                excerpt = make_excerpt(document.text, query_terms, terms_by_id[document.id])
                results.append(describe_result(rank, document, score, excerpt))
    candidates = team.combine(top.name_candidates(minimums, team.size), merge_candidates)

    parts = team.collect(
        (
            results,
            dict(left_out),
            list(index.document_counts),
            dict(Counter([document.author for document in index.documents if document.author])),
            {year: table.total() for year, table in tables.items()},
            top.count_candidates(candidates),
        )
    )
    if parts is None:
        return None
    results_by_part, left_out_by_part, terms, authors, year_lengths, top_counts = zip(
        *parts, strict=True
    )
    next_results = [iter(results) for results in results_by_part]
    report: list[str] = []
    for query, (count, best) in zip(queries, chosen, strict=True):
        report.append(f"{query.id}: {query.text} ({count} matches)")
        report += [next(next_results[part]) for _, _, _, part, _ in best]
    left_out = add_counts(left_out_by_part)
    top_tables = {name: add_counts(found) for name, found in group_tables(top_counts).items()}
    report += [
        f"Malformed queries: {skipped}",
        f"Collection of {index.size} documents",
        f"  left out: {left_out['malformed']} malformed, {left_out['duplicate']} duplicate",
        f"  different terms: {len(set().union(*terms))}",
        f"  average length: {index.average_length:.2f}",
        "Years",
    ]
    for year, length in sorted(add_counts(year_lengths).items()):
        used = ", ".join(
            [f"{term} ({n})" for term, n in most_common(top_tables[year], TERMS_PER_YEAR)]
        )
        report.append(f"  {year}: {length} terms, most often {used}")
    report.append("Authors")
    report += [f"  {name}: {n}" for name, n in most_common(add_counts(authors), TABLE_ROWS)]
    report.append("Terms by number of documents")
    report += [f"  {term}: {n}" for term, n in most_common(top_tables[DOCUMENTS], TABLE_ROWS)]
    return "\n".join(report)


def choose_team_size(folder: str) -> int:
    if not hasattr(os, "fork"):
        return 1
    size = sum(os.stat(path).st_size for path in list_documents(os.path.join(folder, "documents")))
    return min(MAX_PROCESSES, os.process_cpu_count() or 1, 1 + size // BYTES_PER_PROCESS)


def main() -> None:
    gc.disable()  # The program ends soon, and makes no cycles worth collecting.
    team = Team()
    team.fork(choose_team_size(sys.argv[1]))
    if team.number == 0:
        print(write_report(sys.argv[1], team))
        sys.stdout.flush()
        for child in team.children:
            os.waitpid(child, 0)
        os._exit(0)  # Saves the time to free all objects.
    status = 1
    try:
        write_report(sys.argv[1], team)
        status = 0
    finally:
        os._exit(status)  # A child must not go on with what the parent does after main().


if __name__ == "__main__":
    main()
