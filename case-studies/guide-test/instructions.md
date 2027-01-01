# The instructions for the agents

The paragraph in brackets is only for the agents with the guide.

> This repository holds a small Python program: program.py with its tests, a description in SPEC.md, and make_data.py, which writes realistic input. Run `bash setup.sh` first. It installs Python 3.15 and writes the input into data/.
>
> Make program.py as fast as you can. What counts is the time of the whole program on data/, from the start of Python to its end.
>
> [GUIDE.md is a guide to writing fast Python 3.15. Read all of it before you start, and use it. Its links to notes don't work here, so rely on the text of the page.]
>
> Rules:
>
> 1. Work only with the files of this folder. Don't look at other branches or repositories, and don't search the web.
> 2. Run Python with `uv run --no-project -p 3.15+gil python ...` and the tests with `uv run --no-project -p 3.15+gil --with pytest pytest -q`. The program may use only the standard library. Python 3.15t (free-threaded) is installed too, if you want it. If the program should be started in another way, for example with other options, write the command into RUN.txt.
> 3. The output has to stay the same, byte for byte, for data/ and for any other input that SPEC.md allows, and the tests must pass unchanged. Keep the program maintainable: a colleague has to be able to read it.
> 4. Profile first. Apply one change at a time, time the whole program (several runs, take the median), and keep a log in LOG.md with one line for each change: what you did and why, the time before and after, and whether you kept it. Record the changes that didn't help too.
> 5. Run only one timing at a time, and don't start other agents.
> 6. Stop when three changes in a row bring less than 3%, or after 25 changes, and in any case after 30 minutes.
>
> When you are done, commit program.py, LOG.md and RUN.txt (if you wrote one) and push the branch that is checked out. Don't open a pull request. Then reply with the time of the original and of the final program.
