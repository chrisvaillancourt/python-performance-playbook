"""Write the tables of GUIDE.md and README.md from the guide.toml beside each note.

    uv run scripts/guide.py            # update both files
    uv run scripts/guide.py --check    # only say whether they are up to date

A table that is made here stands between `<!-- table: NAME -->` and `<!-- end -->`. Edit the text
around it and its header by hand, and its rows in techniques/<topic>/<name>/guide.toml:

    [index]                       # the row in README.md
    topic = "Collections"
    title = "Membership tests"
    when = "You use `in` more than once on the same items"
    order = 20

    [[rows]]                      # any number of rows in GUIDE.md
    table = "Collections and algorithms"
    order = 10                    # where the row stands. Leave gaps, so that others fit in between
    cells = ["Test `x in items` often", "Build [a set](README.md)", "30.8× at 100 items", ""]

Links are relative to the note. If one of the tables conflicts in a merge, don't pick a side: run
this script, which replaces the conflicted rows, and then resolve any markers left in the text.
"""

import posixpath
import re
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INDEX = "Techniques"
# Everything between the header and the end is replaced, so also the markers of a merge conflict.
TABLE = re.compile(
    r"(<!-- table: (.+?) -->\n\n(\|.*\|)\n\|[-|]+\|\n)(?:(?!<!-- end -->).*\n)*?(\n<!-- end -->)"
)
# A piece of code without a link in it, or the target of a link.
LINK = re.compile(r"`[^`]*`|\]\(([^):#]+)((?:#[^)]*)?)\)")
BREAKS_TABLE = re.compile(r"(?<!\\)\||\n")
Rows = dict[str, list[tuple[int, str, list[str]]]]


def from_root(cell: str, folder: str) -> str:
    """Turn the links of a cell, which start at the note, into links that start at the root.

    Code such as `handlers[name](x)` looks like a link, but stays as it is.
    """

    def change(match: re.Match[str]) -> str:
        if match[1] is None:
            return match[0]
        return f"]({posixpath.normpath(posixpath.join(folder, match[1]))}{match[2]})"

    return LINK.sub(change, cell)


def load_rows() -> Rows:
    """Return the rows of each table with their order and the folder that they come from."""
    tables: Rows = {}
    for file in sorted(ROOT.glob("techniques/*/*/guide.toml")):
        folder = file.parent.relative_to(ROOT).as_posix()
        content = tomllib.loads(file.read_text("utf-8"))
        index = content["index"]
        title = f"[{index['title']}]({folder}/README.md)"
        cells = [index["topic"], title, from_root(index["when"], folder)]
        tables.setdefault(INDEX, []).append((index["order"], folder, cells))
        for row in content.get("rows", []):
            cells = [from_root(cell, folder) for cell in row["cells"]]
            tables.setdefault(row["table"], []).append((row["order"], folder, cells))
    return tables


def fill(page: str, tables: Rows) -> tuple[str, set[str]]:
    """Return the page with new rows, and the names of the tables in it."""
    found = set()

    def rows(match: re.Match[str]) -> str:
        name, columns = match[2], match[3].count("|") - 1
        found.add(name)
        lines = []
        for _, folder, cells in sorted(tables.get(name, [])):
            if any(BREAKS_TABLE.search(cell) for cell in cells):
                raise SystemExit(f"{folder}/guide.toml: a cell has a line break or a bare `|`")
            if len(cells) != columns:
                raise SystemExit(f"{folder}/guide.toml: a row of {name!r} needs {columns} cells")
            lines.append(f"| {' | '.join(cells)} |".replace("|  |", "| |") + "\n")
        return f"{match[1]}{''.join(lines)}{match[4]}"

    return TABLE.sub(rows, page), found


def main() -> None:
    tables, known = load_rows(), set()
    old, outdated = [], []
    for name in ("GUIDE.md", "README.md"):
        file = ROOT / name
        page = file.read_text("utf-8")
        new, found = fill(page, tables)
        known |= found
        if new != page:
            outdated.append(name)
            old.append((file, new))
    if missing := tables.keys() - known:
        sys.exit(f"no table in GUIDE.md or README.md is called {', '.join(sorted(missing))}")
    if "--check" in sys.argv:
        if outdated:
            sys.exit(f"{' and '.join(outdated)}: out of date. Run `uv run scripts/guide.py`")
        return
    for file, new in old:
        file.write_text(new, "utf-8")
    print(f"updated {', '.join(outdated) or 'nothing'}")


if __name__ == "__main__":
    main()
