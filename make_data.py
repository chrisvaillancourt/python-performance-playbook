"""Write a realistic collection of documents and queries for program.py.

Usage: python make_data.py FOLDER [--seed N] [--size N]

SIZE is the number of documents. The same seed and size give the same files.
"""

import argparse
import json
import random
import unicodedata
from datetime import date, timedelta
from itertools import accumulate
from pathlib import Path

BASES = """
    account air animal answer area art autumn bank battery beach bicycle bird board boat book
    border bridge budget build camera capital carbon cell center chain change child church city
    class climate cloud club coast coffee college color company concert control cook council
    country court crop culture current customer dance data debt deliver design desert develop
    digital doctor draft drive earth economy editor educate election electric energy engine
    equal estate evening event exhibit expert export factory family farm fashion festival field
    film finance fire fish flight flood flower food forest form fund future game garden gas
    glass gold govern grain green ground group grow guard guide harbor harvest health heat
    history hospital hotel house hunt ice image import income industry insect invest island job
    journal judge kitchen lab lake land language law lead learn letter library light limit line
    local machine market measure media memory metal milk mine minister model money motor
    mountain museum music nation nature network news north novel nurse ocean office oil open
    opera orchard order paint paper park part pass patient pay people phone photo plan plant
    plastic poem police policy port post power press price print prison produce profit program
    project protect protest public publish quality rail rain record reform region rent repair
    report research reserve rice risk river road rock school science sea season seed sell senate
    series service shelter ship shop signal silver singer snow social soil solar song south
    space speed sport spring square staff station steel stone storage storm story stream street
    strike student studio summer supply surgeon system teach team tax theater ticket tide timber
    tour tower town trade traffic train transport travel treat tree tunnel union valley value
    vehicle village vine visit vote wage walk wall war waste watch water weather west wheat
    wheel wild wind window winter wood word work worker world write yard youth
""".split()
PREFIXES = ["re", "over", "under", "micro", "inter", "non"]
SUFFIXES = ["s", "ing", "ed", "er", "ers", "ation", "less", "like"]
ACCENTED = ["café", "cafés", "naïve", "façade", "résumé", "Zürich", "São Paulo", "Málaga", "Kraków"]
GLUE = """
    the the the the the the of of of of and and and and to to to in in in a a a is is that that
    for for it was on with as be by at from are this have or not an they which one were all we
    when there can more if their would who so its about into than them only other
""".split()
FIRST_NAMES = """
    Amélie Anna Björn Carlos Chloé Daniel Elif François Grace Hiroshi Ines Jürgen Karolína
    Łukasz Maria Noël Olga Peter Siobhán Tomás Wei Zoë
""".split()
LAST_NAMES = """
    Andersson Brown Çelik Dvořák Fernández García Häkkinen Ivanova Johnson Kowalski Lefèvre
    Müller Nguyen O’Connor Okafor Petrov Rossi Sørensen Tanaka Weiß
""".split()
FIRST_DAY = date(2016, 1, 1)
DAYS = 9 * 365
DOCUMENTS_PER_FILE = 500


class Writer:
    """Makes up texts in which a few words are common and most are rare."""

    def __init__(self, rng: random.Random) -> None:
        self.rng = rng
        bases = rng.sample(BASES, len(BASES))
        forms = [base + suffix for suffix in SUFFIXES for base in bases if rng.random() < 0.7]
        rare = [
            prefix + form for prefix in PREFIXES for form in bases + forms if rng.random() < 0.3
        ]
        rng.shuffle(forms)
        rng.shuffle(rare)
        self.vocabulary = bases + forms + rare
        self.weights = list(accumulate(1 / (rank + 15) for rank in range(len(self.vocabulary))))
        self.authors = [
            f"{first} {last}" for first in FIRST_NAMES for last in LAST_NAMES if rng.random() < 0.4
        ]
        rng.shuffle(self.authors)

    def words(self, count: int) -> list[str]:
        return self.rng.choices(self.vocabulary, cum_weights=self.weights, k=count)

    def sentence(self, topic: list[str]) -> str:
        words: list[str] = []
        for word in self.words(self.rng.randint(4, 12)):
            if self.rng.random() < 0.7:
                words.append(self.rng.choice(GLUE))
            chance = self.rng.random()
            if chance < 0.15:
                word = self.rng.choice(topic)
            elif chance < 0.17:
                word = self.rng.choice(ACCENTED)
            elif chance < 0.18:
                word += self.rng.choice(["'s", "’s"])
            elif chance < 0.19:
                word = str(self.rng.randint(2, 2030))
            words.append(word + ("," if self.rng.random() < 0.06 else ""))
        text = " ".join(words).rstrip(",")
        return text[0].upper() + text[1:] + self.rng.choice("......?!")

    def text(self, topic: list[str]) -> str:
        length = max(1, round(self.rng.lognormvariate(2.5, 0.6)))
        sentences = [self.sentence(topic) for _ in range(length)]
        breaks = [self.rng.choice([" ", " ", " ", "\n\n"]) for _ in sentences]
        return "".join(s + b for s, b in zip(sentences, breaks, strict=True)).rstrip()

    def title(self, topic: list[str]) -> str:
        words = [self.rng.choice(topic), *self.words(self.rng.randint(1, 4))]
        if self.rng.random() < 0.4:
            words.insert(1, self.rng.choice(["of", "and", "in the", "for", "without"]))
        return " ".join(words).capitalize()

    def author(self) -> str:
        return self.authors[int(len(self.authors) * self.rng.random() ** 2)]


def make_document(writer: Writer, number: int) -> dict[str, object]:
    topic = writer.words(4)
    day = FIRST_DAY + timedelta(days=writer.rng.randrange(DAYS))
    return {
        "id": f"doc-{number:05d}",
        "title": writer.title(topic),
        "author": writer.author(),
        "date": day.isoformat(),
        "text": writer.text(topic),
    }


def make_messy(rng: random.Random, record: dict[str, object]) -> dict[str, object]:
    """Return the record with one of the defects that real collections have."""
    title, author, text = str(record["title"]), str(record["author"]), str(record["text"])
    defects: list[dict[str, object]] = [
        {"title": None},
        {"title": f"  {title}\u00a0 "},
        {"author": None},
        {"author": ""},
        {"author": author.upper()},
        {"date": None},
        {"date": rng.choice(["", "unknown", "2021-02-30", "12.05.2019", "2020"])},
        {"text": unicodedata.normalize("NFD", text)},
        {"text": text.replace(" ", "\u00a0", 3)},
        {"text": text.replace(". ", ".\u2028", 2)},
        {"language": "en", "tags": []},
    ]
    return record | rng.choice(defects)


def make_lines(writer: Writer, size: int) -> list[str]:
    rng = writer.rng
    records: list[dict[str, object]] = []
    lines: list[str] = []
    for number in range(size):
        record = make_document(writer, number)
        chance = rng.random()
        if records and chance < 0.01:  # published again under another id
            record |= {key: rng.choice(records)[key] for key in ("title", "text")}
        elif records and chance < 0.02:  # exported twice
            record["id"] = rng.choice(records)["id"]
        elif chance < 0.10:
            record = make_messy(rng, record)
        records.append(record)
        line = json.dumps(record, ensure_ascii=rng.random() < 0.3)
        lines.append(line)
        if rng.random() < 0.004:
            broken = [
                line[: len(line) // 2],
                "[]",
                '{"id": "doc-x"}',
                '{"text": "No id."}',
                "null",
                "",
            ]
            lines.append(rng.choice(broken))
    return lines


def make_query(writer: Writer, number: int) -> dict[str, object]:
    rng = writer.rng
    words = writer.words(rng.choice([1, 2, 2, 3, 3, 4, 5]))
    if rng.random() < 0.2:
        words.insert(rng.randrange(len(words) + 1), rng.choice(GLUE))
    if rng.random() < 0.05:
        words.append(rng.choice(ACCENTED).upper())
    query: dict[str, object] = {"id": f"q{number:03d}", "text": " ".join(words)}
    if rng.random() < 0.15:
        query["author"] = rng.choice([str.lower, str.upper, str])(writer.author())
    if rng.random() < 0.25:
        query["from"] = (FIRST_DAY + timedelta(days=rng.randrange(DAYS))).isoformat()
    if rng.random() < 0.15:
        query["to"] = (FIRST_DAY + timedelta(days=rng.randrange(DAYS))).isoformat()
    return query


def write_lines(path: Path, lines: list[str]) -> None:
    path.write_text("".join(line + "\n" for line in lines), encoding="utf-8", newline="\n")


def main() -> None:
    parser = argparse.ArgumentParser(description="Write documents and queries.")
    parser.add_argument("folder", type=Path)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--size", type=int, default=3200, help="number of documents")
    options = parser.parse_args()

    writer = Writer(random.Random(options.seed))
    documents = options.folder / "documents"
    documents.mkdir(parents=True, exist_ok=True)
    for old in documents.glob("*.jsonl"):
        old.unlink()
    lines = make_lines(writer, options.size)
    for start in range(0, len(lines), DOCUMENTS_PER_FILE):
        name = f"part-{start // DOCUMENTS_PER_FILE:03d}.jsonl"
        write_lines(documents / name, lines[start : start + DOCUMENTS_PER_FILE])

    queries = [json.dumps(make_query(writer, n), ensure_ascii=False) for n in range(1, 451)]
    queries[20:20] = ['{"id": "q-broken", "text": ', '{"id": "q-empty", "text": ""}']
    write_lines(options.folder / "queries.jsonl", queries)


if __name__ == "__main__":
    main()
