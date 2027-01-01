"""Write a small search input with values that SPEC.md allows and make_data.py never produces."""

import json
import sys
from pathlib import Path


def line(**fields):
    return json.dumps(fields, ensure_ascii=False) + "\n"


folder = Path(sys.argv[1]) / "unusual values"
docs = folder / "documents"
docs.mkdir(parents=True, exist_ok=True)
(docs / "a.jsonl").write_text(
    line(id="d1", title="Tea", author="ΟΔΟΣ", date="20200229", text="Tea in が and ガ, ½ cup, שָׁלוֹם")
    + line(id="d2", title="Tea", author="Weiß", date="2020-W10-1", text="tea " * 30 + "milk")
    + line(id="d3", title="No text here")
    + line(id="d4", title="", author="İpek", date="2020-03-01", text="Ǆ tea x²"),
    encoding="utf-8",
    newline="\n",
)
(docs / "b.jsonl").write_text(
    line(id="d3", title="Valid now", date="0999-12-31", text="milk tea")
    + line(id="d1", title="Later", date="2024-01-01", text="other tea")
    + line(id="d5", text="か カ tea"),
    encoding="utf-8",
    newline="\n",
)
queries = [
    dict(id="q1", text="tea"),
    dict(id="q2", text="か カ שלום"),
    {"id": "q3", "text": "tea", "from": "20200301", "to": "2020-W10-7"},
    dict(id="q4", text="tea", author="οδοσ"),
    dict(id="q5", text="TEA milk", author="WEISS"),
    {"id": "q6", "text": "tea", "from": "2021-02-30"},
    dict(id="q7", text="the"),
    dict(id="q8", text="ǆ x2 12"),
]
(folder / "queries.jsonl").write_text(
    "".join(line(**q) for q in queries), encoding="utf-8", newline="\n"
)
