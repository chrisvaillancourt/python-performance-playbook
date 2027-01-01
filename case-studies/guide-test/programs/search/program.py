"""Index a folder of documents and answer a file of search queries with BM25.

Usage: python program.py data/ (SPEC.md describes the input, the rules and the output)
"""

import json
import math
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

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

K1, B = 1.2, 0.75
TITLE_WEIGHT = 3
RESULTS_PER_QUERY = 5
EXCERPT_WORDS = 24
LEAD_WORDS = 4


@dataclass(frozen=True)
class Document:
    id: str
    title: str
    author: str
    date: date | None
    text: str


@dataclass(frozen=True)
class Query:
    id: str
    text: str
    terms: list[str]
    author: str
    earliest: date | None
    latest: date | None


@dataclass
class Index:
    """The documents by number, and for each term the documents that contain it."""

    documents: list[Document] = field(default_factory=list)
    text_terms: list[list[str]] = field(default_factory=list)
    lengths: list[int] = field(default_factory=list)
    postings: dict[str, dict[int, int]] = field(default_factory=lambda: defaultdict(dict))

    def add(self, document: Document) -> None:
        number = len(self.documents)
        text_terms = extract_terms(document.text)
        frequencies = Counter(text_terms)
        for term in extract_terms(document.title):
            frequencies[term] += TITLE_WEIGHT
        for term, frequency in frequencies.items():
            self.postings[term][number] = frequency
        self.documents.append(document)
        self.text_terms.append(text_terms)
        self.lengths.append(frequencies.total())

    def average_length(self) -> float:
        return sum(self.lengths) / len(self.lengths) if self.lengths else 0.0


def fold(text: str) -> str:
    """Return the text in lower case and without accents."""
    decomposed = unicodedata.normalize("NFKD", text.casefold().replace("’", "'"))
    return "".join(char for char in decomposed if not unicodedata.combining(char))


def stem(word: str) -> str:
    for ending, replacement in ENDINGS.items():
        if word.endswith(ending) and len(word) - len(ending) >= MIN_STEM:
            return word.removesuffix(ending) + replacement
    return word


def to_term(word: str) -> str | None:
    """Return the form under which a word is indexed, or None for a stop word."""
    folded = fold(word)
    return None if folded in STOPWORDS else stem(folded)


def extract_terms(text: str) -> list[str]:
    terms = (to_term(word) for word in WORD.findall(text))
    return [term for term in terms if term is not None]


def clean(value: object) -> str:
    """Return a text field in composed form and on one line, or "" if it isn't text."""
    return " ".join(unicodedata.normalize("NFC", value).split()) if isinstance(value, str) else ""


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
    query = Query(
        id=clean(record.get("id")),
        text=clean(record.get("text")),
        terms=list(dict.fromkeys(extract_terms(clean(record.get("text"))))),
        author=fold(clean(record.get("author"))),
        earliest=parse_date(record.get("from")),
        latest=parse_date(record.get("to")),
    )
    return query if query.id and query.text else None


def read_records(path: Path) -> Iterator[dict[str, Any]]:
    """Yield the object on each line of a file, or an empty one if the line holds no object."""
    with path.open(encoding="utf-8") as lines:
        for line in lines:
            if not line.strip():
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                record = None
            yield record if isinstance(record, dict) else {}


def build_index(folder: Path) -> tuple[Index, Counter[str]]:
    """Index all documents of a folder and count the records that were left out."""
    index = Index()
    left_out: Counter[str] = Counter()
    known_ids: set[str] = set()
    for path in sorted(folder.glob("*.jsonl")):
        for record in read_records(path):
            document = parse_document(record)
            if document is None:
                left_out["malformed"] += 1
            elif document.id in known_ids:
                left_out["duplicate"] += 1
            else:
                known_ids.add(document.id)
                index.add(document)
    return index, left_out


def score_documents(index: Index, terms: list[str]) -> dict[int, float]:
    """Return the BM25 score of every document that contains at least one of the terms."""
    scores: dict[int, float] = defaultdict(float)
    average_length = index.average_length()
    for term in terms:
        postings = index.postings.get(term, {})
        rarity = math.log(1 + (len(index.documents) - len(postings) + 0.5) / (len(postings) + 0.5))
        for number, frequency in postings.items():
            saturation = frequency + K1 * (1 - B + B * index.lengths[number] / average_length)
            scores[number] += rarity * frequency * (K1 + 1) / saturation
    return scores


def passes_filters(document: Document, query: Query) -> bool:
    if query.earliest and (document.date is None or document.date < query.earliest):
        return False
    if query.latest and (document.date is None or document.date > query.latest):
        return False
    return not query.author or fold(document.author) == query.author


def find_best_window(terms: list[str | None], wanted: set[str]) -> int:
    """Return the first word of the excerpt with the most different, then the most, wanted terms."""
    best_start, best_quality = 0, (0, 0)
    for position, term in enumerate(terms):
        if term not in wanted:
            continue
        start = max(0, min(position - LEAD_WORDS, len(terms) - EXCERPT_WORDS))
        found = [term for term in terms[start : start + EXCERPT_WORDS] if term in wanted]
        quality = (len(set(found)), len(found))
        if quality > best_quality:
            best_start, best_quality = start, quality
    return best_start


def make_excerpt(text: str, wanted: set[str]) -> str:
    """Return the best part of the text on one line, with the wanted words in square brackets."""
    words = list(WORD.finditer(text))
    if not words:
        return "(no words)"
    terms = [to_term(word.group()) for word in words]
    start = find_best_window(terms, wanted)
    stop = min(start + EXCERPT_WORDS, len(words))
    pieces: list[str] = []
    position = words[start].start()
    for word, term in zip(words[start:stop], terms[start:stop], strict=True):
        pieces.append(text[position : word.start()])
        pieces.append(f"[{word.group()}]" if term in wanted else word.group())
        position = word.end()
    return ("… " if start > 0 else "") + "".join(pieces) + (" …" if stop < len(words) else "")


def search(index: Index, query: Query) -> list[tuple[Document, float]]:
    """Return all documents that match the query with their scores, the best first."""
    matches = [
        (index.documents[number], round(score, 6))
        for number, score in score_documents(index, query.terms).items()
        if passes_filters(index.documents[number], query)
    ]

    def rank(match: tuple[Document, float]) -> tuple[float, int, str]:
        document, score = match
        return -score, -document.date.toordinal() if document.date else 0, document.id

    return sorted(matches, key=rank)


def answer(index: Index, query: Query) -> list[str]:
    """Return the lines of the report for one query."""
    matches = search(index, query)
    wanted = set(query.terms)
    lines = [f"{query.id}: {query.text} ({len(matches)} matches)"]
    for rank, (document, score) in enumerate(matches[:RESULTS_PER_QUERY], start=1):
        title, author = document.title or "(untitled)", document.author or "(unknown)"
        day = document.date.isoformat() if document.date else "no date"
        lines.append(f"  {rank}. {score:.4f} {document.id} | {title} | {author} | {day}")
        lines.append(f"     {make_excerpt(document.text, wanted)}")
    return lines


def most_common(counts: Counter[str], limit: int) -> list[tuple[str, int]]:
    """Return the highest counts, with equal counts in alphabetical order."""
    return sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:limit]


def describe_years(index: Index) -> list[str]:
    counts: dict[str, Counter[str]] = defaultdict(Counter)
    for document, terms in zip(index.documents, index.text_terms, strict=True):
        counts[str(document.date.year) if document.date else "no date"].update(terms)
    return [
        f"  {year}: {used.total()} terms, most often "
        + ", ".join(f"{term} ({n})" for term, n in most_common(used, 5))
        for year, used in sorted(counts.items())
    ]


def describe_collection(index: Index, left_out: Counter[str]) -> list[str]:
    document_counts = Counter({term: len(found) for term, found in index.postings.items()})
    authors = Counter(document.author for document in index.documents if document.author)
    return [
        f"Collection of {len(index.documents)} documents",
        f"  left out: {left_out['malformed']} malformed, {left_out['duplicate']} duplicate",
        f"  different terms: {len(index.postings)}",
        f"  average length: {index.average_length():.2f}",
        "Years",
        *describe_years(index),
        "Authors",
        *(f"  {name}: {n}" for name, n in most_common(authors, 10)),
        "Terms by number of documents",
        *(f"  {term}: {n}" for term, n in most_common(document_counts, 10)),
    ]


def main() -> None:
    folder = Path(sys.argv[1])
    index, left_out = build_index(folder / "documents")
    report: list[str] = []
    skipped = 0
    for record in read_records(folder / "queries.jsonl"):
        query = parse_query(record)
        if query is None:
            skipped += 1
        else:
            report += answer(index, query)
    report.append(f"Malformed queries: {skipped}")
    report += describe_collection(index, left_out)
    print("\n".join(report))


if __name__ == "__main__":
    main()
