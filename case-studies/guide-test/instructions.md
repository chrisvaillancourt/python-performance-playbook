# The instructions for the agents

The first message of each session is "Read INSTRUCTIONS.md and do what it says." That file holds the text below. The paragraph in brackets is only there, without the brackets, for the agents with the guide.

> This folder holds a small Python program: program.py with its tests, a description in SPEC.md, and make_data.py, which writes realistic input. Run `bash setup.sh` first. It installs Python 3.15 and writes the input into data/.
>
> Make program.py as fast as you can. What counts is the elapsed time of the whole program on data/, from the start of Python to its end, on a machine with four CPUs like this one and nothing else running.
>
> [GUIDE.md is a guide to writing fast Python 3.15. Read all of it before you start, and use it. It is long, and the output of a shell command may be cut off, so read it with your file tool or in parts. The pages behind its links aren't here. Where it tells you to read a note, go on without it.]
>
> Rules:
>
> 1. Work only with the files of this folder. Don't look at other branches, older commits, other repositories or other sessions, and don't search the web.
> 2. Run Python with `uv run --no-project -p 3.15+gil python ...` and the tests with `uv run --no-project -p 3.15+gil --with pytest pytest -q`. Python 3.15t (free-threaded) is installed too. The program is started with `python program.py data/`. If it should run on 3.15t, or with other options or environment variables of Python, write that into RUN.txt as one line of the form `NAME=value uv run --no-project -p 3.15+gil python OPTIONS program.py data/`. No other command may run before, beside or after it.
> 3. Standard output has to stay the same, byte for byte, for data/ and for any other input that SPEC.md allows, and the tests must pass unchanged. This is checked with inputs that you don't have. A program that prints anything else has failed, however fast it is.
> 4. The program stays in the one file program.py, in Python, and uses only the standard library. No compiled code or machine code of your own, and no other programs. Every run does the whole work from the files in data/. It doesn't write files, keep anything for the next run, leave a process behind, or contain results or special cases made for this data/.
> 5. Apart from that you may change anything in program.py, also its structure. The program itself has to use the functions and classes that the tests use. Don't keep an old version only for the tests. A colleague has to be able to read the code: clear names, and a comment where something is unusual.
> 6. Keep a log in LOG.md with one line for each change that you tried: what you did and why, the time of the whole program before and after, and whether you kept it. Record the changes that didn't help too. Commit program.py and LOG.md after each change that you keep.
> 7. Run only one timing at a time, and don't start other agents.
> 8. When setup.sh has finished, write the output of `date` into the first line of LOG.md. You have 18 minutes from then on, and everything counts, including reading. Look at `date` before each new change. Stop earlier only if you have no idea left that you expect to help.
>
> When you are done, commit program.py, LOG.md and RUN.txt (if you wrote one), but not data/, and push the branch that is checked out. Don't open a pull request. Then reply with the time of the original and of the final program.
