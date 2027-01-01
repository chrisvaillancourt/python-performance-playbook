# concurrency/sharing-objects (matrix.py)

## Finished 2026-12-30 07:21 UTC

| The object | `items[0]`, a list | `d[key]` | `items[0]`, a tuple | `self.value` | `module.value` | global | closure | local |
|---|---|---|---|---|---|---|---|---|
| `None`, `True`, integers up to 1,024 | 4.0 | 4.0 | 4.0 | 4.0 | 4.0 | 3.7 | 3.9 | 3.9 |
| larger `int` | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | 4.0 |
| `float` | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | 3.9 |
| `str` made at run time | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | 3.9 |
| tuple of plain values | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | 3.7 |
| `list`, `dict` | 0.2 | 0.2 | 0.2 | 0.2 | 3.9 | 3.7 | 0.2 | 3.8 |
| instance | 0.2 | 0.2 | 0.2 | 0.2 | 4.0 | 3.7 | 0.2 | 3.9 |
| enum member | 0.2 | 0.2 | 0.2 | 0.2 | 2.4 | 3.9 | 0.2 | 3.9 |
| function, class, module | 0.2 | 0.2 | 4.0 | 4.0 | 4.0 | 3.8 | 3.7 | 3.8 |
| function made in a function | 0.2 | 0.2 | 0.2 | 0.2 | 3.9 | 3.5 | 0.2 | 3.8 |

## Finished 2026-12-30 10:43 UTC. This is the table in the note

| The object | `items[0]`, a list | `d[key]` | `items[0]`, a tuple | `self.value` | `module.value` | global | closure | local |
|---|---|---|---|---|---|---|---|---|
| `None` | 2.2 | 2.1 | 2.4 | 2.5 | 2.3 | 2.2 | 1.9 | 1.9 |
| `int` up to 1,024 | 2.2 | 1.9 | 2.4 | 2.4 | 2.4 | 2.3 | 2.0 | 1.9 |
| larger `int` | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | 2.0 |
| `float` | 0.2 | 0.3 | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | 2.0 |
| `str` made at run time | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | 2.0 |
| tuple of plain values | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | 3.2 |
| `frozenset` of plain values | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | 0.1 | 2.0 |
| `list` | 0.2 | 0.2 | 0.2 | 0.1 | 2.5 | 2.2 | 0.2 | 1.9 |
| `dict` | 0.2 | 0.2 | 0.2 | 0.2 | 2.5 | 2.6 | 0.2 | 2.3 |
| instance | 0.2 | 0.2 | 0.2 | 0.2 | 2.9 | 2.2 | 0.2 | 2.2 |
| enum member | 0.2 | 0.2 | 0.2 | 0.2 | 2.4 | 2.3 | 0.2 | 2.0 |
| function | 0.2 | 0.2 | 2.6 | 2.6 | 2.5 | 2.2 | 2.4 | 2.6 |
| class | 0.2 | 0.2 | 2.3 | 2.4 | 2.4 | 2.3 | 2.0 | 2.0 |
| module | 0.2 | 0.2 | 4.0 | 3.9 | 2.4 | 2.2 | 3.5 | 3.8 |
| function made in a function | 0.2 | 0.2 | 0.2 | 0.2 | 3.9 | 3.7 | 0.2 | 2.0 |

## Finished 2026-12-30 11:17 UTC

| The object | `items[0]`, a list | `d[key]` | `items[0]`, a tuple | `self.value` | `module.value` | global | closure | local |
|---|---|---|---|---|---|---|---|---|
| `None` | 1.9 | 1.9 | 2.0 | 2.4 | 2.4 | 1.8 | 3.5 | 2.9 |
| `int` up to 1,024 | 2.6 | 1.7 | 4.0 | 2.6 | 2.4 | 3.1 | 3.2 | 3.7 |
| larger `int` | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | 2.1 |
| `float` | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | 2.0 |
| `str` made at run time | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | 2.0 |
| tuple of plain values | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | 2.0 |
| `frozenset` of plain values | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | 2.0 |
| `list` | 0.2 | 0.2 | 0.2 | 0.2 | 2.8 | 2.2 | 0.2 | 2.3 |
| `dict` | 0.2 | 0.2 | 0.2 | 0.2 | 2.4 | 3.6 | 0.2 | 2.0 |
| instance | 0.2 | 0.2 | 0.2 | 0.2 | 3.8 | 2.2 | 0.2 | 2.0 |
| enum member | 0.2 | 0.2 | 0.2 | 0.2 | 2.4 | 2.3 | 0.2 | 2.0 |
| function | 0.2 | 0.2 | 2.4 | 2.4 | 2.4 | 2.1 | 1.8 | 1.9 |
| class | 0.2 | 0.2 | 3.4 | 2.4 | 2.6 | 2.2 | 1.9 | 2.5 |
| module | 0.2 | 0.1 | 2.7 | 2.5 | 2.4 | 2.2 | 1.9 | 2.0 |
| function made in a function | 0.2 | 0.2 | 0.2 | 0.2 | 2.4 | 2.2 | 0.2 | 2.0 |
