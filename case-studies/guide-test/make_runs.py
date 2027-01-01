"""Make one Git branch with a single commit for each run of the test, in random order.

python make_runs.py FOLDER    writes FOLDER/run-01 to run-20 and FOLDER/key.json

Each folder is then pushed to a branch of its own, and an agent starts from that branch with the
message "Read INSTRUCTIONS.md and do what it says." Don't show key.json to anyone before the end.
"""

import json
import random
import shutil
import subprocess
import sys
from pathlib import Path

TEST = Path(__file__).resolve().parent
GUIDE = TEST.parent.parent / "GUIDE.md"
FILES = ["program.py", "make_data.py", "test_program.py", "SPEC.md"]


def instructions(with_guide: bool) -> str:
    text = (TEST / "instructions.md").read_text("utf-8")
    lines = [line[1:].removeprefix(" ") for line in text.splitlines() if line.startswith(">")]
    paragraphs = []
    for paragraph in "\n".join(lines).split("\n\n"):
        if paragraph.startswith("["):
            if with_guide:
                paragraphs.append(paragraph.strip()[1:-1])
        else:
            paragraphs.append(paragraph)
    return "\n\n".join(paragraphs) + "\n"


def main() -> None:
    root = Path(sys.argv[1])
    root.mkdir(parents=True)
    runs = [(program, guide) for program in ("search", "warehouse") for guide in (True, False)] * 5
    random.shuffle(runs)
    key = {}
    for number, (program, guide) in enumerate(runs, 1):
        name = f"run-{number:02}"
        folder = root / name
        folder.mkdir()
        for file in FILES:
            shutil.copy(TEST / "programs" / program / file, folder)
        shutil.copy(TEST / "setup.sh", folder)
        (folder / "INSTRUCTIONS.md").write_text(instructions(guide), "utf-8")
        (folder / ".gitignore").write_text("data/\n__pycache__/\n.pytest_cache/\n")
        if guide:
            shutil.copy(GUIDE, folder)
        for command in (
            ["init", "-q", "-b", name],
            ["add", "-A"],
            ["commit", "-q", "-m", "Add the program"],
        ):
            subprocess.run(["git", *command], cwd=folder, check=True)
        key[name] = {"program": program, "guide": guide}
    (root / "key.json").write_text(json.dumps(key, indent=1))


if __name__ == "__main__":
    main()
