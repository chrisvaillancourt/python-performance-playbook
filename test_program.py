"""Tests for program.py. The expected values were worked out by hand from SPEC.md."""

import json
import os
import subprocess
import sys
from datetime import date
from pathlib import Path

import program
import pytest

PROGRAM = Path(program.__file__)


def write_lines(path: Path, *lines: object) -> None:
    """Write strings as they are and everything else as JSON, one per line."""
    path.parent.mkdir(parents=True, exist_ok=True)
    texts = [x if isinstance(x, str) else json.dumps(x, ensure_ascii=False) for x in lines]
    path.write_text("".join(text + "\n" for text in texts), encoding="utf-8")


def doc(doc_id: str, text: str, **fields: object) -> dict[str, object]:
    return {"id": doc_id, "text": text, **fields}


def index_of(folder: Path, *records: object) -> program.Index:
    write_lines(folder / "documents" / "a.jsonl", *records)
    return program.build_index(folder / "documents")[0]


def find(index: program.Index, text: str, **filters: object) -> list[tuple[str, float]]:
    query = program.parse_query({"id": "q", "text": text, **filters})
    assert query is not None
    return [(document.id, score) for document, score in program.search(index, query)]


def run(folder: Path, hash_seed: str = "0") -> str:
    environment = os.environ | {"PYTHONHASHSEED": hash_seed, "PYTHONUTF8": "1"}
    command = [sys.executable, str(PROGRAM), str(folder)]
    result = subprocess.run(command, capture_output=True, env=environment, check=True)
    return result.stdout.decode("utf-8").replace("\r\n", "\n")


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Crème BRÛLÉE", "creme brulee"),
        ("Weiß", "weiss"),
        ("O’Connor", "o'connor"),
        ("Łukasz ﬁn", "łukasz fin"),
        ("cafe\u0301", "cafe"),
    ],
)
def test_fold(text: str, expected: str) -> None:
    assert program.fold(text) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("The cats’ naïve HOPES, and the dog’s", ["cat", "naive", "hope", "dog"]),
        ("story stories storied", ["story", "story", "stori"]),
        ("building buildings builds build", ["build"] * 4),
        ("glass glasses passed need needs", ["glass", "glasse", "pass", "need", "need"]),
        ("king kings sing red bus gas ties", ["king", "king", "sing", "red", "bus", "gas", "tie"]),
        ("isn't don’t snake_case 3 x-ray Zürich", "isn't don't snake case 3 x ray zurich".split()),
        ("It's only what they would have with you", []),
    ],
)
def test_extract_terms(text: str, expected: list[str]) -> None:
    assert program.extract_terms(text) == expected


def test_parse_document_cleans_the_fields() -> None:
    record = {
        "id": " d1 ",
        "title": "  Two\u00a0 words ",
        "author": "Zoe\u0308",
        "date": " 2020-02-29 ",
        "text": "One\u2028line\n\nonly.",
        "language": "en",
    }
    expected = program.Document("d1", "Two words", "Zo\u00eb", date(2020, 2, 29), "One line only.")
    assert program.parse_document(record) == expected
    bare = program.Document("d2", "", "", None, "x")
    for day in (None, "", "2021-02-30", "12.05.2019", "2020", 20200229):
        record = {"id": "d2", "title": None, "author": 7, "date": day, "text": "x"}
        assert program.parse_document(record) == bare


def test_parse_document_rejects_records_without_id_or_text() -> None:
    for record in (
        {},
        {"id": "d"},
        {"text": "x"},
        doc(" ", "x"),
        doc("d", " \n"),
        {"id": 5, "text": "x"},
    ):
        assert program.parse_document(record) is None


def test_read_records_keeps_the_place_of_broken_lines(tmp_path: Path) -> None:
    path = tmp_path / "x.jsonl"
    write_lines(
        path, {"a": "x\u2028y\u0085z"}, "", "  ", "[1]", "null", '{"a": ', '"text"', {"a": 2}
    )
    expected = [{"a": "x\u2028y\u0085z"}, {}, {}, {}, {}, {"a": 2}]
    assert list(program.read_records(path)) == expected


def test_scores_follow_bm25(tmp_path: Path) -> None:
    index = index_of(
        tmp_path,
        doc("short", "apple pear"),
        doc("twice", "apple apple plum fig"),
        doc("other", "plum plum fig fig pear pear"),
    )
    # 3 documents of 2, 4 and 6 terms, 2 of them with an apple: ln(1.6) = 0.4700036
    # short: 1 * 2.2 / (1 + 1.2 * (0.25 + 0.75 * 2 / 4)) = 1.2571429
    # twice: 2 * 2.2 / (2 + 1.2 * (0.25 + 0.75 * 4 / 4)) = 1.3750000
    assert find(index, "apples") == [("twice", 0.646255), ("short", 0.590862)]
    assert find(index, "Apple APPLES apple’s the") == find(index, "apples")
    assert find(index, "cherry") == []


def test_title_words_count_three_times(tmp_path: Path) -> None:
    index = index_of(
        tmp_path, doc("text", "fish river bank"), doc("title", "river bank", title="Fish")
    )
    # 2 documents of 3 and 3 + 2 terms: ln(1.2) = 0.1823216
    # title: 3 * 2.2 / (3 + 1.2 * (0.25 + 0.75 * 5 / 4)) = 1.4915254
    # text: 1 * 2.2 / (1 + 1.2 * (0.25 + 0.75 * 3 / 4)) = 1.1139241
    assert find(index, "fish") == [("title", 0.271937), ("text", 0.203092)]


def test_equal_scores_are_ordered_by_date_and_id(tmp_path: Path) -> None:
    dates = {"b": "2020-01-01", "c": None, "a": "2020-01-01", "e": "2021-01-01", "d": None}
    index = index_of(tmp_path, *(doc(name, "same text", date=day) for name, day in dates.items()))
    assert [name for name, _ in find(index, "text")] == ["e", "a", "b", "c", "d"]


def test_filters(tmp_path: Path) -> None:
    index = index_of(
        tmp_path,
        doc("d1", "tea", author="José Weiß", date="2020-01-01"),
        doc("d2", "tea", author="JOSE WEISS", date="2020-01-02"),
        doc("d3", "tea", author="José", date="2020-01-03"),
        doc("d4", "tea"),
    )

    def names(**filters: object) -> str:
        return " ".join(name for name, _ in find(index, "tea", **filters))

    assert names() == "d3 d2 d1 d4"
    assert names(author=" josé  weiß") == "d2 d1"
    assert names(**{"from": "2020-01-02"}) == "d3 d2"
    assert names(to="2020-01-02") == "d2 d1"
    assert names(author="José Weiß", to="2020-01-01", **{"from": "2020-01-01"}) == "d1"
    assert names(author="", to="someday", **{"from": None}) == "d3 d2 d1 d4"
    # The filters leave the scores alone.
    assert dict(find(index, "tea", author="josé")) == {"d3": dict(find(index, "tea"))["d3"]}


def test_excerpt_shows_the_best_window() -> None:
    w = [f"w{number}" for number in range(100)]

    def excerpt(wanted: set[str], changes: dict[int, str]) -> str:
        return program.make_excerpt(" ".join((dict(enumerate(w)) | changes).values()), wanted)

    # The window begins 4 words before a match and has 24 words.
    both = {"tea", "milk"}
    expected = ["…", *w[46:50], "([teas])", *w[51:69], "[MILK]", "…"]
    assert excerpt(both, {50: "(teas)", 69: "MILK"}) == " ".join(expected)
    # Three matches of one term are worth less than two terms, which 50 and 70 don't have together.
    # The last window is moved to the left, so that it has 24 words too.
    changes = {10: "Tea,", 12: "Tea,", 14: "Tea,", 50: "tea", 70: "milk", 86: "milk", 90: "tea's"}
    expected = ["…", *w[76:86], "[milk]", *w[87:90], "[tea's]", *w[91:100]]
    assert excerpt(both, changes) == " ".join(expected)
    expected = ["…", *w[6:10], "[Tea],", "w11", "[Tea],", "w13", "[Tea],", *w[15:30], "…"]
    assert excerpt({"tea"}, changes) == " ".join(expected)
    assert excerpt({"tea"}, {5: "tea"}).startswith("… w1 w2 w3 w4 [tea] w6")
    # The first of two equally good windows wins.
    assert excerpt({"tea"}, {30: "tea", 60: "tea"}).startswith("… w26 w27 w28 w29 [tea] w31")


def test_excerpt_of_short_texts() -> None:
    assert program.make_excerpt("“No tea - no milk!” (Really.)", {"tea", "mil"}) == (
        "No [tea] - no milk!” (Really"
    )
    assert program.make_excerpt("?! …", {"tea"}) == "(no words)"
    words = [f"w{number}" for number in range(25)]
    assert program.make_excerpt(" ".join(words[:24]), {"tea"}) == " ".join(words[:24])
    assert program.make_excerpt(" ".join(words), {"tea"}) == " ".join(words[:24]) + " …"


def test_program_shows_five_results_and_takes_the_first_of_two_documents_with_one_id(
    tmp_path: Path,
) -> None:
    folder = tmp_path / "documents"
    write_lines(folder / "b.jsonl", *(doc(f"d{number}", "late tea") for number in range(7, 0, -1)))
    write_lines(folder / "a.jsonl", doc("d3", "early tea"))
    write_lines(folder / "notes.txt", doc("d0", "ignored tea"))
    write_lines(tmp_path / "queries.jsonl", {"id": "q", "text": "tea"})
    # 7 documents of 2 terms with one tea each: ln(1 + 0.5 / 7.5) = 0.0645385
    assert run(tmp_path).splitlines()[:12] == [
        "q: tea (7 matches)",
        "  1. 0.0645 d1 | (untitled) | (unknown) | no date",
        "     late [tea]",
        "  2. 0.0645 d2 | (untitled) | (unknown) | no date",
        "     late [tea]",
        "  3. 0.0645 d3 | (untitled) | (unknown) | no date",
        "     early [tea]",
        "  4. 0.0645 d4 | (untitled) | (unknown) | no date",
        "     late [tea]",
        "  5. 0.0645 d5 | (untitled) | (unknown) | no date",
        "     late [tea]",
        "Malformed queries: 0",
    ]


def test_tables_show_ten_rows(tmp_path: Path) -> None:
    names = [f"n{number:02d}" for number in range(12, 0, -1)]
    documents = [doc(name, f"{name} tea", author=name.upper()) for name in names]
    write_lines(tmp_path / "documents" / "a.jsonl", *documents, doc("last", "tea", author="N12"))
    write_lines(tmp_path / "queries.jsonl")
    authors = ["  N12: 2", *(f"  N{number:02d}: 1" for number in range(1, 10))]
    terms = ["  tea: 13", *(f"  n{number:02d}: 1" for number in range(1, 10))]
    assert run(tmp_path).splitlines() == [
        "Malformed queries: 0",
        "Collection of 13 documents",
        "  left out: 0 malformed, 0 duplicate",
        "  different terms: 13",
        "  average length: 1.92",  # 25 / 13
        "Years",
        "  no date: 25 terms, most often tea (13), n01 (1), n02 (1), n03 (1), n04 (1)",
        "Authors",
        *authors,
        "Terms by number of documents",
        *terms,
    ]


def test_empty_collection(tmp_path: Path) -> None:
    write_lines(tmp_path / "documents" / "a.jsonl", "", "[]")
    write_lines(tmp_path / "queries.jsonl", {"id": "q", "text": "tea"})
    assert run(tmp_path).splitlines() == [
        "q: tea (0 matches)",
        "Malformed queries: 0",
        "Collection of 0 documents",
        "  left out: 1 malformed, 0 duplicate",
        "  different terms: 0",
        "  average length: 0.00",
        "Years",
        "Authors",
        "Terms by number of documents",
    ]


def test_whole_program(tmp_path: Path) -> None:
    write_lines(
        tmp_path / "documents" / "a.jsonl",
        {
            "id": "d1",
            "title": "Harbor bridges",
            "author": "Zoë Weiß",
            "date": "2020-05-01",
            "text": "The old harbor bridge was closed. Ships wait\u2028outside the harbor.",
        },
        "[1, 2]",
        doc("d2", "Cafés near the bridge sell ice.", title=None, author=None, date="2020-13-01"),
        {"id": "d9", "title": "No text"},
        '{"id": "d8", "text": "Cut o',
    )
    write_lines(
        tmp_path / "documents" / "b.jsonl",
        doc("d1", "Ice ice ice.", title="Later copy"),
        {
            "id": "d3",
            "title": "Ice report",
            "author": "ZOË WEISS",
            "date": "2021-01-15",
            "text": "Ice covers the river and the harbor!",
        },
    )
    write_lines(
        tmp_path / "queries.jsonl",
        {"id": "q1", "text": "harbor  bridges"},
        {"id": "q2", "text": "the ICE", "author": "zoe weiss", "from": "2021-01-15"},
        "oops",
        {"id": "q3", "text": "and the"},
        {"id": "q4"},
    )
    expected = """\
q1: harbor bridges (3 matches)
  1. 1.5211 d1 | Harbor bridges | Zoë Weiß | 2020-05-01
     The old [harbor] [bridge] was closed. Ships wait outside the [harbor]
  2. 0.5857 d2 | (untitled) | (unknown) | no date
     Cafés near the [bridge] sell ice
  3. 0.4635 d3 | Ice report | ZOË WEISS | 2021-01-15
     Ice covers the river and the [harbor]
q2: the ICE (1 matches)
  1. 0.7907 d3 | Ice report | ZOË WEISS | 2021-01-15
     [Ice] covers the river and the harbor
q3: and the (0 matches)
Malformed queries: 2
Collection of 3 documents
  left out: 3 malformed, 1 duplicate
  different terms: 14
  average length: 9.67
Years
  2020: 8 terms, most often harbor (2), bridge (1), clos (1), old (1), outside (1)
  2021: 4 terms, most often cover (1), harbor (1), ice (1), river (1)
  no date: 5 terms, most often bridge (1), cafe (1), ice (1), near (1), sell (1)
Authors
  ZOË WEISS: 1
  Zoë Weiß: 1
Terms by number of documents
  bridge: 2
  harbor: 2
  ice: 2
  cafe: 1
  clos: 1
  cover: 1
  near: 1
  old: 1
  outside: 1
  report: 1
"""
    assert run(tmp_path) == expected
    assert run(tmp_path, hash_seed="12345") == expected
