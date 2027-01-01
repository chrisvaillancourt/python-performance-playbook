The folder PROGRAM holds a small Python program and a guide:

- report.py turns a day of web server logs, a customer list and orders into a Markdown report.
- test_report.py and make_data.py: its tests, and a generator for realistic input. The input in program/data was made with `python make_data.py data` (200,000 log lines, 30,000 orders).
- GUIDE.md: a guide to writing fast Python 3.15.

Make report.py as fast as you can, using GUIDE.md. Rules:

1. Work only in PROGRAM. Don't look at other folders on this machine (in particular not at any other copy of this program or guide), and don't search the web. The links in the guide to notes won't work, so rely on the guide's own text.
2. Run Python with `uv run --no-project -p 3.15+gil python ...` and the tests with `uv run --no-project -p 3.15+gil --with pytest pytest -q`. Only the standard library may be used by the program. Python 3.15t (free-threaded) is installed too, if the guide leads you there. The machine has 4 cores.
3. The output for the data must stay byte for byte the same, and the tests must pass unchanged. Keep the program maintainable: a colleague has to be able to read it.
4. Profile first. Apply one change at a time, time the whole program (several runs, take the median), and keep a log in LOG.md in that folder with one line per change: what you did, which line of the guide led you there, the time before and after, and whether you kept it. Record the changes that didn't help too.
5. Run only one timing at a time, and don't start subagents.
6. Stop when three changes in a row bring less than 3%, or after about 25 changes, and in any case after about 20 minutes.

When you are done, reply with:
- the time of the original and the final program, and how you measured them
- the log as a table
- which advice in the guide misled you, was wrong here or cost you time, quoting the line
- what you had to know that the guide didn't say
- which changes you made that no line of the guide led to
