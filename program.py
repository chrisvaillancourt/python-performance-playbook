"""Index a folder of documents and answer a file of search queries with BM25.

Usage: python program.py data/ (SPEC.md describes the input, the rules and the output)

How it is made fast: several processes (a Team) each index a share of the documents and search
only that share. They exchange what depends on the whole collection: duplicate ids, the numbers
that BM25 needs, and the best matches. Modules that are slow to import (re, json, collections,
dataclasses, typing, pathlib) are avoided or imported only when an unusual input needs them.
"""

import gc
import marshal
import os
import sys
from _collections import _count_elements as count_into  # the C loop inside collections.Counter
from _json import make_scanner  # the C parser inside json, without the import of json and re
from datetime import date
from math import log
from unicodedata import combining, normalize

WORD = r"[^\W_]+(?:['’][^\W_]+)*"
PUNCTUATION = "!\"#$%&'()*+,-./:;<=>?@[\\]^_`{|}~’“”…"
STOPWORDS = frozenset(
    """a about all also an and are as at be been but by can could do for from had has have he her
    his if in into is it it's its more no not of on one only or other our she so some such than that
    the their them then there these they this to was we were what when which who will with would
    you your""".split()
)
# The first ending that fits is replaced, if at least MIN_STEM letters stay in front of it.
ENDINGS = {"'s": "", "ies": "y", "ings": "", "ing": "", "ed": "", "ss": "ss", "s": ""}
MIN_STEM = 3
ANY_ENDING = tuple(ENDINGS)
# (ending, replacement, length of the shortest word to which it applies)
ENDING_RULES = [(ending, new, len(ending) + MIN_STEM) for ending, new in ENDINGS.items()]

K1, B = 1.2, 0.75
TITLE_WEIGHT = 3
RESULTS_PER_QUERY = 5
EXCERPT_WORDS = 24
LEAD_WORDS = 4

MAX_PROCESSES = 4
BYTES_PER_PROCESS = 100_000  # a smaller share isn't worth another process


class Document:
    __slots__ = ("author", "date", "id", "text", "title", "token_terms")

    def __init__(self, id: str, title: str, author: str, date: date | None, text: str) -> None:
        self.id = id
        self.title = title
        self.author = author
        self.date = date
        self.text = text
        self.token_terms: list = []  # the entry of TOKEN_TERMS for each token of the text

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Document) and all(
            getattr(self, name) == getattr(other, name)
            for name in ("id", "title", "author", "date", "text")
        )

    __hash__ = None


class Query:
    __slots__ = ("author", "earliest", "id", "latest", "terms", "text")

    def __init__(
        self, id: str, text: str, author: str, earliest: date | None, latest: date | None
    ) -> None:
        self.id = id
        self.text = text
        self.terms = list(dict.fromkeys(extract_terms(text)))
        self.author = author
        self.earliest = earliest
        self.latest = latest


class Team:
    """Processes that run the same code on different shares of the documents.

    Member 0 is the original process. The others are forked from it and end with `leave`.
    """

    def __init__(self, size: int) -> None:
        self.size = size
        self.member = 0
        self.children: list[tuple[int, int, int]] = []  # process, and pipes from and to it
        for member in range(1, size):
            from_child, to_parent = os.pipe()
            from_parent, to_child = os.pipe()
            process = os.fork()
            if process == 0:
                self.member = member
                self.children = []
                self.from_parent, self.to_parent = from_parent, to_parent
                # Without these ends a child would not notice that the parent has died.
                os.close(from_child)
                os.close(to_child)
                return
            os.close(to_parent)
            os.close(from_parent)
            self.children.append((process, from_child, to_child))

    def exchange(self, value, combine):
        """Return combine([value of member 0, value of member 1, ...]) in every member."""
        if self.member:
            send(self.to_parent, marshal.dumps(value))
            return marshal.loads(receive(self.from_parent))
        values = [value]
        values += [marshal.loads(receive(from_child)) for _, from_child, _ in self.children]
        combined = combine(values)
        if self.children:
            message = marshal.dumps(combined)
            for _, _, to_child in self.children:
                send(to_child, message)
        return combined

    def collect(self, value) -> list:
        """Return the values of all members in member 0, and end the other members."""
        if self.member:
            send(self.to_parent, marshal.dumps(value))
            os._exit(0)
        return [value, *(marshal.loads(receive(pipe)) for _, pipe, _ in self.children)]

    def wait(self) -> None:
        for process, _, _ in self.children:
            os.waitpid(process, 0)


def send(pipe: int, message: bytes) -> None:
    message = len(message).to_bytes(8) + message
    sent = os.write(pipe, message)
    while sent < len(message):
        sent += os.write(pipe, memoryview(message)[sent:])


def receive(pipe: int) -> bytes:
    message = os.read(pipe, 1 << 16)
    if not message:
        raise EOFError("another process of the team has failed")
    size = 8 + int.from_bytes(message[:8])
    parts = [message]
    missing = size - len(message)
    while missing:
        part = os.read(pipe, missing)
        if not part:
            raise EOFError("another process of the team has failed")
        parts.append(part)
        missing -= len(part)
    return b"".join(parts)[8:]


class Index:
    """The documents by number, and for each term the documents that contain it.

    The index may hold only a share of a collection. The numbers that BM25 needs always describe
    the whole collection.
    """

    def __init__(self, wanted: set[str] | None = None) -> None:
        self.wanted = wanted  # the only terms that will be searched for, or None for any
        self.documents: list[Document] = []
        self.lengths: list[int] = []
        self.days: list[int] = []  # ordinal dates, or 0 without a date
        self.postings: dict[str, dict[int, int]] = {}
        self.local_counts: dict[str, int] = {}  # the number of documents here with each term
        self.year_counts: dict[str, dict] = {}  # how often each entry of TOKEN_TERMS occurs
        # The whole collection:
        self.document_count = 0
        self.total_length = 0
        self.document_counts: dict[str, int] = {}  # the number of documents with a wanted term
        self.term_count = 0
        self.common_terms: list[tuple[str, int]] = []  # those in most documents
        # Filled by search:
        self.term_scores: dict[str, tuple[float, dict[int, float]]] = {}
        self.length_factors: list[float] = []
        self.by_author: dict[str, set[int]] = {}  # the documents of each folded name

    def add(self, document: Document) -> None:
        number = len(self.documents)
        day = document.date
        year = str(day.year) if day else "no date"
        if year not in self.year_counts:
            self.year_counts[year] = {}
        count_into(self.year_counts[year], document.token_terms)
        frequencies: dict[str, int] = {}
        count_into(frequencies, document.token_terms)
        resolve_counts(frequencies)
        for term in extract_terms(document.title):
            frequencies[term] = frequencies.get(term, 0) + TITLE_WEIGHT
        count_into(self.local_counts, frequencies)
        postings, wanted = self.postings, self.wanted
        for term, frequency in frequencies.items():
            if wanted is None or term in wanted:
                if term in postings:
                    postings[term][number] = frequency
                else:
                    postings[term] = {number: frequency}
        self.documents.append(document)
        self.lengths.append(sum(frequencies.values()))
        self.days.append(day.toordinal() if day else 0)

    def average_length(self) -> float:
        return self.total_length / self.document_count if self.document_count else 0.0


def fold(text: str) -> str:
    """Return the text in lower case and without accents."""
    if text.isascii():
        return text.lower()
    decomposed = normalize("NFKD", text.casefold().replace("’", "'"))
    if decomposed.isascii():
        return decomposed
    return "".join([char for char in decomposed if not combining(char)])


def stem(word: str) -> str:
    length = len(word)
    for ending, replacement, shortest in ENDING_RULES:
        if length >= shortest and word.endswith(ending):
            return word.removesuffix(ending) + replacement
    return word


class WordTerms(dict):
    """The form under which each word is indexed, or None for a stop word."""

    def __missing__(self, word: str) -> str | None:
        folded = word.lower() if word.isascii() else fold(word)
        if folded in STOPWORDS:
            term = None
        else:
            term = stem(folded) if folded.endswith(ANY_ENDING) else folded
        self[word] = term
        return term


class TokenTerms(dict):
    """The term of each token, which is what stands between two spaces.

    Nearly every token is one word with punctuation around it. Its entry is the term of the word,
    or None for a stop word. The entry of any other token is a tuple with the terms of its words.
    These tuples are collected in `irregular`.
    """

    def __init__(self) -> None:
        self.irregular: set[tuple[str | None, ...]] = set()

    def __missing__(self, token: str) -> str | tuple[str | None, ...] | None:
        word = token.strip(PUNCTUATION)
        # The common words are recognized without a regular expression.
        if word.isalnum() or all(map(str.isalnum, word.replace("’", "'").split("'"))):
            terms = WORD_TERMS[word]
        else:
            words = find_words(token)
            terms = tuple([WORD_TERMS[word.group()] for word in words])
            if len(terms) == 1:
                terms = terms[0]
            else:
                self.irregular.add(terms)
        self[token] = terms
        return terms


WORD_TERMS = WordTerms()
TOKEN_TERMS = TokenTerms()


def find_words(text: str) -> list:
    """Return the matches of WORD."""
    import re  # It is slow to import and seldom needed.

    return list(re.finditer(WORD, text))


def resolve_counts(counts: dict) -> None:
    """Turn counts of entries of TOKEN_TERMS into counts of terms."""
    counts.pop(None, None)
    if TOKEN_TERMS.irregular:
        for terms in TOKEN_TERMS.irregular & counts.keys():
            count = counts.pop(terms)
            for term in terms:
                if term is not None:
                    counts[term] = counts.get(term, 0) + count


def extract_terms(text: str) -> list[str]:
    terms: list[str] = []
    for entry in map(TOKEN_TERMS.__getitem__, text.split()):
        if isinstance(entry, tuple):
            terms += [term for term in entry if term is not None]
        elif entry is not None:
            terms.append(entry)
    return terms


def split_field(value: object) -> list[str]:
    """Return the tokens of a text field in composed form, or none if it isn't text."""
    if not isinstance(value, str):
        return []
    return (value if value.isascii() else normalize("NFC", value)).split()


def clean(value: object) -> str:
    """Return a text field in composed form and on one line, or "" if it isn't text."""
    return " ".join(split_field(value))


def parse_date(value: object) -> date | None:
    try:
        return date.fromisoformat(clean(value))
    except ValueError:
        return None


def parse_document(record: dict) -> Document | None:
    get = record.get
    id, tokens = clean(get("id")), split_field(get("text"))
    if not id or not tokens:
        return None
    title, author, day = clean(get("title")), clean(get("author")), parse_date(get("date"))
    document = Document(id, title, author, day, " ".join(tokens))
    document.token_terms = list(map(TOKEN_TERMS.__getitem__, tokens))
    return document


def parse_query(record: dict) -> Query | None:
    id, text = clean(record.get("id")), clean(record.get("text"))
    if not id or not text:
        return None
    author = fold(clean(record.get("author")))
    return Query(id, text, author, parse_date(record.get("from")), parse_date(record.get("to")))


class JsonOptions:
    """What json.loads passes to its parser."""

    strict = True
    object_hook = None
    object_pairs_hook = None
    array_hook = None
    parse_float = float
    parse_int = int
    parse_constant = float
    memo: dict = {}


scan_json = make_scanner(JsonOptions)


def parse_records(content: bytes) -> list[dict]:
    """Return the object on each line, or an empty one if the line holds no object."""
    text = content.decode()
    if "\r" in text:
        text = text.replace("\r\n", "\n").replace("\r", "\n")
    records = []
    for line in text.split("\n"):
        if not line or line.isspace():
            continue
        line = line.strip(" \t")
        record = {}
        if line[0] == "{" and line[-1] == "}":
            try:
                value, end = scan_json(line, 0)
                if end == len(line):
                    record = value
            except (StopIteration, ValueError):  # the two errors of the parser
                pass
        records.append(record)
    return records


def read_records(path) -> list[dict]:
    with open(path, "rb", buffering=0) as file:
        return parse_records(file.read())


def list_files(folder) -> list[str]:
    return [f"{folder}/{name}" for name in sorted(os.listdir(folder)) if name.endswith(".jsonl")]


def read_share(folder, member: int, size: int) -> list[dict]:
    """Return the records of one of `size` shares, which have about the same number of bytes.

    The shares are ranges of all files together. A line belongs to the share in which it begins.
    """
    paths = list_files(folder)
    sizes = [os.stat(path).st_size for path in paths]
    first, last = (sum(sizes) * n // size for n in (member, member + 1))
    records = []
    for path, file_size in zip(paths, sizes):
        start, stop = max(first, 0), min(last, file_size)
        if start < stop:
            with open(path, "rb") as file:
                if start > 0:
                    file.seek(start - 1)
                    file.readline()
                    start = file.tell()
                if start < stop:
                    records += parse_records(file.read(stop - start) + file.readline())
        first -= file_size
        last -= file_size
    return records


def find_duplicates(ids_of_members: list[list[str]]) -> list[list[int]]:
    """Return for each member the numbers of the documents whose id came before."""
    known: set[str] = set()
    duplicates = []
    for ids in ids_of_members:
        if len(set(ids)) == len(ids) and known.isdisjoint(ids):
            duplicates.append([])
            known.update(ids)
            continue
        found = []
        for number, id in enumerate(ids):
            if id in known:
                found.append(number)
            known.add(id)
        duplicates.append(found)
    return duplicates


def add_up(counts_of_members: list[dict[str, int]]) -> dict[str, int]:
    total = dict(counts_of_members[0])
    for counts in counts_of_members[1:]:
        for key, count in counts.items():
            total[key] = total.get(key, 0) + count
    return total


def build_index(
    folder, team: Team | None = None, wanted: set[str] | None = None
) -> tuple[Index, dict[str, int]]:
    """Index the documents of a folder and count the records that were left out.

    Each member of a team indexes its own share of the documents, and counts its own records.
    """
    team = team or Team(1)
    records = read_share(folder, team.member, team.size)
    documents = [doc for doc in map(parse_document, records) if doc is not None]
    duplicates = team.exchange([document.id for document in documents], find_duplicates)
    left_out = {
        "malformed": len(records) - len(documents),
        "duplicate": len(duplicates[team.member]),
    }
    for number in reversed(duplicates[team.member]):
        del documents[number]

    index = Index(wanted)
    for document in documents:
        index.add(document)
    for counts in index.year_counts.values():
        resolve_counts(counts)

    def combine(shares: list[tuple[int, int, dict[str, int]]]) -> tuple:
        document_counts, lengths, term_counts = zip(*shares)
        totals = add_up(term_counts)
        needed = totals
        if wanted is not None:
            needed = {term: totals[term] for term in wanted if term in totals}
        common = most_common(totals, 10)
        return sum(document_counts), sum(lengths), needed, len(totals), common

    (
        index.document_count,
        index.total_length,
        index.document_counts,
        index.term_count,
        index.common_terms,
    ) = team.exchange((len(documents), sum(index.lengths), index.local_counts), combine)
    return index, left_out


def score_term(index: Index, term: str) -> tuple[float, dict[int, float]]:
    """Return what a term adds to the BM25 score of each document that contains it.

    The first value is the highest of these numbers.
    """
    if term not in index.term_scores:
        if not index.length_factors:
            average = index.average_length()
            index.length_factors = [K1 * (1 - B + B * n / average) for n in index.lengths]
        factors = index.length_factors
        found = index.document_counts[term]
        rarity = log(1 + (index.document_count - found + 0.5) / (found + 0.5))
        gain = K1 + 1
        scores = {
            number: rarity * frequency * gain / (frequency + factors[number])
            for number, frequency in index.postings[term].items()
        }
        index.term_scores[term] = max(scores.values()), scores
    return index.term_scores[term]


def apply_filters(index: Index, query: Query, numbers: set[int]) -> set[int]:
    if query.earliest or query.latest:
        days = index.days
        # Documents without a date have day 0 and don't pass.
        first = query.earliest.toordinal() if query.earliest else 1
        last = query.latest.toordinal() if query.latest else date.max.toordinal()
        numbers = {number for number in numbers if first <= days[number] <= last}
    if query.author:
        if not index.by_author:
            by_name: dict[str, list[int]] = {}
            for number, document in enumerate(index.documents):
                by_name.setdefault(document.author, []).append(number)
            for name, found in by_name.items():
                index.by_author.setdefault(fold(name), set()).update(found)
        numbers = numbers & index.by_author.get(query.author, set())
    return numbers


def score_best(
    numbers: set[int], term_scores: list[tuple[float, dict[int, float]]], limit: int
) -> dict[int, float]:
    """Return the scores of some of the documents, among them the best `limit` ones.

    The terms are visited from the one that can add most to a score to the one that can add least.
    A document that none of the visited terms has found can only get there with what the current
    term adds to it and the highest numbers of the terms after that. If this is less than the
    lowest of the best scores so far, the document is left out.
    """
    scores: dict[int, float] = {}
    lowest = 0.0  # of the best `limit` scores so far

    def add_documents(scores_of_term: dict[int, float], minimum: float) -> None:
        nonlocal lowest
        found = [n for n, score in scores_of_term.items() if score >= minimum]
        new = dict.fromkeys([n for n in found if n in numbers and n not in scores], 0.0)
        if not new:
            return
        # The terms are added in the order of the query, because it can change the last digit.
        for _, added in term_scores:
            added_to = added.get
            for number in new:
                new[number] += added_to(number, 0.0)
        scores.update(new)
        if len(scores) >= limit:
            lowest = sorted(scores.values())[-limit]

    ordered = sorted(term_scores, key=lambda item: -item[0])
    highest, scores_of_term = ordered[0]
    add_documents(scores_of_term, highest * 0.75)  # Promising ones first, to get a high `lowest`.
    reachable = sum([highest for highest, _ in ordered])
    for highest, scores_of_term in ordered:
        reachable -= highest
        # The margin is for the rounding of scores.
        minimum = lowest - reachable - 0.00001
        if minimum > highest:
            break
        add_documents(scores_of_term, minimum)
    return scores


def rank_matches(
    index: Index, query: Query, limit: int | None = None
) -> tuple[int, list[tuple[float, int, str, int]]]:
    """Return the number of matches, and the best of them in order.

    A match is (-score, -day, id, number of the document), so that the best one is the smallest.
    """
    term_scores = [score_term(index, term) for term in query.terms if term in index.postings]
    numbers = apply_filters(index, query, set().union(*[scores for _, scores in term_scores]))
    if limit is None:
        limit = len(numbers)
    if not numbers:
        return 0, []
    found = score_best(numbers, term_scores, limit).items()
    if len(found) > limit:
        # Scores that are equal after rounding differ by 0.000001 at most.
        lowest = sorted([score for _, score in found])[-limit] - 0.000002
        found = [item for item in found if item[1] >= lowest]
    documents, days = index.documents, index.days
    matches = [(-round(score, 6), -days[n], documents[n].id, n) for n, score in found]
    matches.sort()
    return len(numbers), matches[:limit]


def search(index: Index, query: Query) -> list[tuple[Document, float]]:
    """Return all documents that match the query with their scores, the best first."""
    _, matches = rank_matches(index, query)
    return [(index.documents[number], -score) for score, _, _, number in matches]


def find_best_window(matches: list[int], terms: list[str | None]) -> int:
    """Return the first word of the excerpt with the most different, then the most, matches."""
    best_start, best_quality = 0, (0, 0)
    last_start = len(terms) - EXCERPT_WORDS
    for position in matches:
        start = max(0, min(position - LEAD_WORDS, last_start))
        stop = start + EXCERPT_WORDS
        found = [terms[match] for match in matches if start <= match < stop]
        quality = (len(set(found)), len(found))
        if quality > best_quality:
            best_start, best_quality = start, quality
    return best_start


def split_token(token: str) -> tuple[str, str, str]:
    """Split a text with one word into what is before the word, the word and the rest."""
    start, stop = 0, len(token)
    while not token[start].isalnum():
        start += 1
    while not token[stop - 1].isalnum():
        stop -= 1
    return token[:start], token[start:stop], token[stop:]


def make_excerpt(text: str, wanted: set[str], token_terms: list | None = None) -> str:
    """Return the best part of the text on one line, with the wanted words in square brackets.

    The entries of TOKEN_TERMS for the text can be given if they are known already.
    """
    # Split the text into pieces with one word each. Nearly always these are the tokens.
    pieces, separator = text.split(" "), " "
    terms = token_terms or list(map(TOKEN_TERMS.__getitem__, pieces))
    if TOKEN_TERMS.irregular and not TOKEN_TERMS.irregular.isdisjoint(terms):
        words = find_words(text)
        if not words:
            return "(no words)"
        starts = [0, *(word.start() for word in words[1:]), len(text)]
        pieces, separator = [text[a:b] for a, b in zip(starts, starts[1:])], ""
        terms = [WORD_TERMS[word.group()] for word in words]

    matches = [position for position, term in enumerate(terms) if term in wanted]
    start = find_best_window(matches, terms)
    stop = min(start + EXCERPT_WORDS, len(pieces))
    excerpt = pieces[start:stop]
    for position in matches:
        if start <= position < stop:
            before, word, after = split_token(pieces[position])
            excerpt[position - start] = f"{before}[{word}]{after}"
    # Cut off the punctuation at either end, but not the brackets.
    before, _, _ = split_token(pieces[start])
    excerpt[0] = excerpt[0][len(before) :]
    _, _, after = split_token(pieces[stop - 1])
    excerpt[-1] = excerpt[-1].removesuffix(after)
    shown = separator.join(excerpt)
    return f"{'… ' if start > 0 else ''}{shown}{' …' if stop < len(pieces) else ''}"


def describe_match(index: Index, match: tuple[float, int, str, int], wanted: set[str]) -> str:
    """Return the two lines of the report for a match, without its rank."""
    score, _, _, number = match
    document = index.documents[number]
    title, author = document.title or "(untitled)", document.author or "(unknown)"
    day = document.date.isoformat() if document.date else "no date"
    return (
        f"{-score:.4f} {document.id} | {title} | {author} | {day}\n"
        f"     {make_excerpt(document.text, wanted, document.token_terms)}"
    )


def merge_matches(results_of_members: list[list]) -> list[tuple[int, list]]:
    """Return for each query the number of matches and the best (*match, member) of all members."""
    merged = []
    for results in zip(*results_of_members):
        matches = [
            (*match, member) for member, (_, found) in enumerate(results) for match in found
        ]
        matches.sort()
        merged.append((sum([count for count, _ in results]), matches[:RESULTS_PER_QUERY]))
    return merged


def most_common(counts: dict[str, int], limit: int) -> list[tuple[str, int]]:
    """Return the highest counts, with equal counts in alphabetical order."""
    lowest = sorted(counts.values())[-limit:][:1]
    found = [item for item in counts.items() if item[1] >= lowest[0]]
    return sorted(found, key=lambda item: (-item[1], item[0]))[:limit]


def describe_years(team: Team, year_counts: dict[str, dict[str, int]]) -> list[str]:
    """Return a line for each year, with the terms that are most common in all shares together.

    Adding up all counts of all members would be slow, so only candidates are added up. A term
    that occurs n times in the collection occurs at least n / team.size times in some share.
    """

    def find_minimums(shares: list[dict[str, dict[str, int]]]) -> dict[str, int]:
        """Return for each year a count that the 5 most common terms reach for certain."""
        minimums = {}
        for year in {year for share in shares for year in share}:
            known = add_up([share[year] for share in shares if year in share])
            minimums[year] = sorted(known.values())[-5] if len(known) >= 5 else 0
        return minimums

    def unite(shares: list[dict[str, list[str]]]) -> dict[str, list[str]]:
        years = {year for share in shares for year in share}
        return {year: list(set().union(*[s.get(year, ()) for s in shares])) for year in years}

    def combine(shares: list[dict[str, tuple[int, dict[str, int]]]]) -> list[str]:
        lines = []
        for year in sorted({year for share in shares for year in share}):
            sizes, counts = zip(*[share[year] for share in shares if year in share])
            common = [f"{term} ({n})" for term, n in most_common(add_up(counts), 5)]
            lines.append(f"  {year}: {sum(sizes)} terms, most often {', '.join(common)}")
        return lines

    highest = {year: dict(most_common(counts, 5)) for year, counts in year_counts.items()}
    minimums = team.exchange(highest, find_minimums)
    possible = {
        year: [term for term, n in counts.items() if n * team.size >= minimums[year]]
        for year, counts in year_counts.items()
    }
    candidates = team.exchange(possible, unite)
    totals = {
        year: (
            sum(counts.values()),
            {term: counts[term] for term in candidates[year] if term in counts},
        )
        for year, counts in year_counts.items()
    }
    return team.exchange(totals, combine)


def main() -> None:
    gc.disable()  # The program makes no reference cycles and ends soon.
    folder = sys.argv[1]
    documents = f"{folder}/documents"
    size = sum([os.stat(path).st_size for path in list_files(documents)])
    team = Team(min(MAX_PROCESSES, 1 + size // BYTES_PER_PROCESS))
    records = read_records(f"{folder}/queries.jsonl")
    queries = [query for query in map(parse_query, records) if query is not None]
    wanted_terms = {term for query in queries for term in query.terms}
    index, left_out = build_index(documents, team, wanted_terms)
    years = describe_years(team, index.year_counts)

    results = team.exchange(
        [rank_matches(index, query, RESULTS_PER_QUERY) for query in queries], merge_matches
    )
    descriptions = []
    for query, (_, matches) in zip(queries, results):
        wanted = set(query.terms)
        for *match, member in matches:
            if member == team.member:
                descriptions.append(describe_match(index, match, wanted))
    authors: dict[str, int] = {}
    count_into(authors, [document.author for document in index.documents if document.author])
    shares = team.collect((descriptions, left_out, authors))

    descriptions_of, left_outs, authors_of = zip(*shares)
    next_description = [iter(descriptions) for descriptions in descriptions_of]
    report = []
    for query, (count, matches) in zip(queries, results):
        report.append(f"{query.id}: {query.text} ({count} matches)")
        for rank, match in enumerate(matches, start=1):
            report.append(f"  {rank}. {next(next_description[match[-1]])}")
    left_out = add_up(left_outs)
    report += [
        f"Malformed queries: {len(records) - len(queries)}",
        f"Collection of {index.document_count} documents",
        f"  left out: {left_out['malformed']} malformed, {left_out['duplicate']} duplicate",
        f"  different terms: {index.term_count}",
        f"  average length: {index.average_length():.2f}",
        "Years",
        *years,
        "Authors",
        *(f"  {name}: {n}" for name, n in most_common(add_up(authors_of), 10)),
        "Terms by number of documents",
        *(f"  {term}: {n}" for term, n in index.common_terms),
    ]
    print("\n".join(report), flush=True)
    team.wait()
    os._exit(0)  # Skip the slow release of all objects.


if __name__ == "__main__":
    main()
