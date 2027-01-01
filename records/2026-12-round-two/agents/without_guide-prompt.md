The folder PROGRAM holds a small Python program:

- report.py turns a day of web server logs, a customer list and orders into a Markdown report.
- test_report.py and make_data.py: its tests, and a generator for realistic input. The input in program/data was made with `python make_data.py data` (200,000 log lines, 30,000 orders).

Make report.py as fast as you can. Rules:

1. Work only in PROGRAM. Don't look at other folders on this machine (in particular not at any other copy of this program, and not at the repository in HOME, which holds notes on this very task), and don't search the web.
2. Run Python with `uv run --no-project -p 3.15+gil python ...` and the tests with `uv run --no-project -p 3.15+gil --with pytest pytest -q`. Only the standard library may be used by the program. Python 3.15t (free-threaded) is installed too, if you want it. The machine has 4 cores.
3. The output for the data must stay byte for byte the same, and the tests must pass unchanged. Keep the program maintainable: a colleague has to be able to read it.
4. Profile first. Apply one change at a time, time the whole program (several runs, take the median), and keep a log in LOG.md in that folder with one line per change: what you did, why, the time before and after, and whether you kept it. Record the changes that didn't help too. The machine is a shared virtual machine and can be noisy: compare versions by letting them take turns.
5. Run only one timing at a time, and don't start subagents.
6. Stop when three changes in a row bring less than 3%, or after about 25 changes, and in any case after about 20 minutes.

When you are done, reply with the time of the original and the final program, how you measured them, and the log as a table.
