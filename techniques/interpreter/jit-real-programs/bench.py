# /// script
# dependencies = [
#     "chess>=2.1",
#     "docutils>=0.23",
#     "html5lib>=1.1",
#     "lark>=1.3",
#     "markdown-it-py>=4.4",
#     "networkx>=3.7",
#     "pyaes>=1.6",
#     "pycparser>=3.12",
#     "pygments>=2.21",
#     "segno>=1.6",
#     "simpy>=4.1",
#     "sqlglot>=30.41",
#     "sympy>=1.14",
#     "tinycss2>=1.5",
# ]
# ///
"""Fourteen pure Python libraries doing their usual work, after five seconds of warm-up.

markdown-it-py appears twice, with a varied document and with nothing but paragraphs.
"""

import sys
import time
from collections.abc import Callable
from functools import cache, partial
from importlib.machinery import ExtensionFileLoader

BUILDS = ["gil", "jit"]
WARM_UP = 5  # Seconds. The JIT keeps compiling long after the first timings pyperf would take.

MARKDOWN = """
# Release notes

Some *emphasis*, **strong text**, `code` and a [link](https://example.com/page?id=1 "title").

- first item with `inline code`
  1. nested *one*
  2. nested two

> A quote with <b>html</b> and an ![image](a.png).

| Name | Value |
|------|------:|
| a    | 1     |

```python
def f(x):
    return x + 1
```
"""
REST = """
Title
=====

Some *emphasis*, **strong** and ``literal`` text with a `link <https://example.com>`_.

* first item

  - nested

.. note:: Take care of this.

=====  =====
Name   Value
=====  =====
a      1
=====  =====
"""
SQL = """
SELECT c.name, COUNT(*) AS orders, SUM(o.total * (1 - o.discount)) AS revenue
FROM customer AS c JOIN orders AS o ON o.customer_id = c.id LEFT JOIN region r ON r.id = c.region
WHERE o.placed >= CAST('2026-01-01' AS DATE) AND r.name IN ('EU', 'US') AND NOT o.cancelled
GROUP BY c.name HAVING COUNT(*) > 3 ORDER BY revenue DESC LIMIT 20;
WITH recent AS (
    SELECT id, user_id, ROW_NUMBER() OVER (PARTITION BY user_id ORDER BY at DESC) AS n FROM event
)
SELECT u.id, CASE WHEN n = 1 THEN 'last' ELSE 'older' END AS kind
FROM recent JOIN u ON u.id = recent.user_id
"""
PYTHON = '''
class Account:
    """Keeps a balance."""

    def __init__(self, owner: str, balance: float = 0.0) -> None:
        self.owner, self._balance = owner, balance

    def deposit(self, amount: float) -> None:
        if amount <= 0:
            raise ValueError(f"{amount!r} is not positive")
        self._balance += amount  # no currency conversion
'''
C_CODE = """
typedef struct node { int value; struct node *next; } node_t;
static int sum(const node_t *head, int limit) {
    int total = 0;
    for (const node_t *n = head; n != 0 && limit > 0; n = n->next, limit--) {
        if (n->value % 2 == 0) { total += n->value * 3 - (limit << 2); } else { total -= 1; }
    }
    return total;
}
"""
JSON_GRAMMAR = """
?value: object | array | string | SIGNED_NUMBER -> number | "true" -> true | "false" -> false
array: "[" [value ("," value)*] "]"
object: "{" [pair ("," pair)*] "}"
pair: string ":" value
string: ESCAPED_STRING
%import common.ESCAPED_STRING
%import common.SIGNED_NUMBER
%import common.WS
%ignore WS
"""


def chess_moves() -> Callable[[], object]:
    import chess

    board = chess.Board("r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1")

    def count_positions(depth: int) -> int:
        if depth == 0:
            return 1
        positions = 0
        for move in board.legal_moves:
            board.push(move)
            positions += count_positions(depth - 1)
            board.pop()
        return positions

    return partial(count_positions, 2)


def docutils_page() -> Callable[[], object]:
    from docutils.core import publish_string

    settings = {"embed_stylesheet": False, "stylesheet_path": None}
    return lambda: len(publish_string(REST * 3, writer="html5", settings_overrides=settings))


def html5lib_parse() -> Callable[[], object]:
    import html5lib

    items = [
        f'<div class="item" id="i{i}"><h2>Item {i} &amp; more</h2><p>Price: <b>{i}.99</b><br>'
        f'<a href="/items/{i}?ref=list">details</a><p>unclosed<ul><li>one<li>two</ul></div>'
        for i in range(25)
    ]
    page = f"<!DOCTYPE html><html><head><title>Shop</title></head><body>{''.join(items)}</body>"
    return lambda: len(html5lib.parse(page)[1])


def lark_parse() -> Callable[[], object]:
    from lark import Lark

    record = '{"id": 17, "name": "user", "tags": ["a", "b"], "ok": true}'
    text = f"[{', '.join([record] * 40)}]"
    parser = Lark(JSON_GRAMMAR, start="value", parser="lalr")
    return lambda: len(parser.parse(text).children)


def markdown_render() -> Callable[[], object]:
    from markdown_it import MarkdownIt

    markdown = MarkdownIt("commonmark").enable("table")
    return lambda: len(markdown.render(MARKDOWN * 4))


def markdown_paragraphs() -> Callable[[], object]:
    from markdown_it import MarkdownIt

    markdown = MarkdownIt("commonmark").enable("table")
    sentence = "Some *emphasis*, **strong text**, `code` and a [link](https://example.com). "
    return lambda: len(markdown.render(f"{sentence * 10}\n\n" * 5))


def networkx_centrality() -> Callable[[], object]:
    import networkx

    graph = networkx.gnm_random_graph(60, 200, seed=1)
    return lambda: round(sum(networkx.betweenness_centrality(graph).values()), 6)


def pyaes_encrypt() -> Callable[[], object]:
    import pyaes

    data = bytes(range(256)) * 4
    return lambda: len(pyaes.AESModeOfOperationCTR(b"0123456789abcdef").encrypt(data))


def pycparser_parse() -> Callable[[], object]:
    from pycparser.c_parser import CParser

    functions = [f"int f{i}(int a) {{ return (a + {i}) * f0(a, {i}); }}\n" for i in range(20)]
    code = C_CODE + "".join(functions)
    return lambda: len(CParser().parse(code).ext)


def pygments_highlight() -> Callable[[], object]:
    from pygments import highlight
    from pygments.formatters.html import HtmlFormatter
    from pygments.lexers.python import PythonLexer

    return lambda: len(highlight(PYTHON * 10, PythonLexer(), HtmlFormatter()))


def segno_code() -> Callable[[], object]:
    import segno

    return lambda: segno.make("https://example.com/orders/12345?ref=mail").symbol_size()


def simpy_queue() -> Callable[[], object]:
    import simpy

    def customer(world, counter, served, number):
        yield world.timeout(number * 0.7)
        with counter.request() as turn:
            yield turn
            yield world.timeout(1 + number % 3)
        served.append(world.now)

    def simulate() -> int:
        world, served = simpy.Environment(), []
        counter = simpy.Resource(world, capacity=2)
        for number in range(400):
            world.process(customer(world, counter, served, number))
        world.run()
        return len(served)

    return simulate


def sqlglot_translate() -> Callable[[], object]:
    import sqlglot

    return lambda: len(sqlglot.transpile(SQL, read="postgres", write="snowflake", pretty=True)[0])


def sympy_algebra() -> Callable[[], object]:
    import sympy
    from sympy.core.cache import clear_cache

    x, y = sympy.symbols("x y")

    def simplify() -> int:
        clear_cache()  # Otherwise every run after the first is a cache hit.
        expression = sympy.expand((x + y + 1) ** 5)
        return len(str(sympy.diff(expression, x))) + len(str(sympy.factor(x**4 - 1)))

    return simplify


def tinycss2_parse() -> Callable[[], object]:
    import tinycss2

    rules = [
        f".item{i} > a:hover {{ color: rgb({i}, 10%, 20); margin: 0 {i}px; content: url(a.png) }}"
        for i in range(80)
    ]
    css = "\n".join(rules)
    return lambda: len(
        [
            tinycss2.parse_blocks_contents(rule.content)
            for rule in tinycss2.parse_stylesheet(css)
            if rule.type == "qualified-rule"
        ]
    )


LIBRARIES = {
    "chess: count positions": chess_moves,
    "docutils: page to HTML": docutils_page,
    "html5lib: parse a page": html5lib_parse,
    "lark: parse JSON": lark_parse,
    "markdown-it-py: a varied page": markdown_render,
    "markdown-it-py: only paragraphs": markdown_paragraphs,
    "networkx: centrality": networkx_centrality,
    "pyaes: encrypt 1 KiB": pyaes_encrypt,
    "pycparser: parse C": pycparser_parse,
    "pygments: highlight": pygments_highlight,
    "segno: make a QR code": segno_code,
    "simpy: simulate a queue": simpy_queue,
    "sqlglot: translate SQL": sqlglot_translate,
    "sympy: expand and factor": sympy_algebra,
    "tinycss2: parse CSS": tinycss2_parse,
}


@cache
def job(name: str) -> Callable[[], object]:
    """Import the library and prepare its input, once and only for the job that needs it."""
    return LIBRARIES[name]()


VARIANTS = {name: lambda name=name: job(name)() for name in LIBRARIES}


def compiled_extensions() -> list[str]:
    """Name every loaded extension module that doesn't belong to the standard library."""
    return [
        name
        for name, module in sys.modules.items()
        if isinstance(getattr(module, "__loader__", None), ExtensionFileLoader)
        and "site-packages" in (module.__file__ or "")
        and not name.startswith("psutil")  # pyperf's
    ]


if __name__ == "__main__":
    import pyperf

    def timer(name: str) -> Callable[[int], float]:
        run = VARIANTS[name]

        @cache
        def warm_up() -> None:
            end = time.perf_counter() + WARM_UP
            while time.perf_counter() < end:
                run()
            assert compiled_extensions() == []

        def measure(loops: int) -> float:
            warm_up()
            start = time.perf_counter()
            for _ in range(loops):
                run()
            return time.perf_counter() - start

        return measure

    runner = pyperf.Runner(processes=4, values=5)
    for name in VARIANTS:
        runner.bench_time_func(name, timer(name))
