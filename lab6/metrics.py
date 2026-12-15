"""Static metrics for estimating how obfuscated each variant is.

Collen and Thomborson describe an obfuscating transform by its potency (how much
harder the program is to understand) and its resilience. The lab keeps to simple
measurable proxies, computed from the source with the standard tokenize and ast
modules:

* LOC        -- non-empty source lines;
* comments   -- comment and docstring lines (an obfuscator removes them);
* names      -- number of distinct identifiers;
* mean_len   -- mean identifier length (meaningful names are longer);
* readable   -- share of identifiers that are real dictionary-like words
                (contain a vowel and no digit), a rough readability proxy;
* hex        -- numeric literals written in hexadecimal;
* cc         -- cyclomatic complexity of the whole module (decision points + 1);
* cc_exp     -- cyclomatic complexity of the exponentiation routine alone,
                which the control-flow transform inflates.

Potency of a transform is reported as the relative growth of a metric against the
original program.
"""

import ast
import io
import keyword
import tokenize
from pathlib import Path
from typing import Dict, List, NamedTuple

VOWELS = set("aeiouyAEIOUY")
EXP_NAMES = ("fast_exp", "f03")


class Metrics(NamedTuple):
    name: str
    loc: int
    comments: int
    names: int
    mean_len: float
    readable: float
    hexnum: int
    cc: int
    cc_exp: int


def _readable(identifier: str) -> bool:
    """A name counts as readable if it looks like a word: has a vowel, no digit."""
    return any(c in VOWELS for c in identifier) and not any(c.isdigit() for c in identifier)


def _decision_points(node: ast.AST) -> int:
    """Cyclomatic complexity of a subtree: branch nodes plus boolean operators."""
    total = 0
    for child in ast.walk(node):
        if isinstance(child, (ast.If, ast.For, ast.While, ast.comprehension)):
            total += 1
        elif isinstance(child, ast.BoolOp):
            total += len(child.values) - 1
        elif isinstance(child, ast.IfExp):
            total += 1
    return total


def collect(path: Path) -> Metrics:
    source = path.read_text(encoding="utf-8")
    tree = ast.parse(source)

    # tokenize: identifiers, comments, hexadecimal literals
    names: set = set()
    comments = 0
    hexnum = 0
    for token in tokenize.generate_tokens(io.StringIO(source).readline):
        if token.type == tokenize.NAME and not keyword.iskeyword(token.string):
            names.add(token.string)
        elif token.type == tokenize.COMMENT:
            comments += 1
        elif token.type == tokenize.NUMBER and token.string.lower().startswith("0x"):
            hexnum += 1

    # docstrings count as comment lines too
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.ClassDef)):
            doc = ast.get_docstring(node, clean=False)
            if doc:
                comments += doc.count("\n") + 1

    loc = sum(1 for line in source.splitlines() if line.strip())
    mean_len = sum(len(n) for n in names) / len(names) if names else 0.0
    readable = sum(_readable(n) for n in names) / len(names) if names else 0.0

    cc_exp = 0
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name in EXP_NAMES:
            cc_exp = _decision_points(node) + 1

    return Metrics(path.stem.replace("ecp_", ""), loc, comments, len(names),
                   round(mean_len, 1), round(readable, 2), hexnum,
                   _decision_points(tree) + 1, cc_exp)


VARIANTS = ("original", "lexical", "identifiers", "flow", "lab6")


def collect_all(folder: Path) -> List[Metrics]:
    return [collect(folder / f"ecp_{name}.py") for name in VARIANTS]


def table(rows: List[Metrics]) -> List[str]:
    header = ("variant", "LOC", "comm", "names", "len", "read", "hex", "CC", "CCexp")
    widths = (12, 4, 4, 5, 4, 4, 3, 3, 5)
    fmt = "  ".join("%-*s" if i == 0 else "%*s" for i in range(len(header)))
    lines = [fmt % tuple(v for pair in zip(widths, header) for v in pair)]
    lines.append("-" * len(lines[0]))
    for row in rows:
        lines.append(fmt % (widths[0], row.name, widths[1], row.loc, widths[2], row.comments,
                            widths[3], row.names, widths[4], row.mean_len, widths[5], row.readable,
                            widths[6], row.hexnum, widths[7], row.cc, widths[8], row.cc_exp))
    return lines
