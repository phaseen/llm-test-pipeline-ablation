#!/usr/bin/env python3
"""Select the units (public functions of open-source libraries) the pipeline writes tests for.

Selection is deterministic: eligible functions are sorted, grouped by module, shuffled with a
fixed seed and drawn round-robin across modules. The model never sees the library's tests, and
doctest examples are removed from the docstring it sees.

Usage:
  python scripts/subjects.py --n 12 --out data/units_pilot.json
"""
import argparse, ast, copy, importlib, json, random, re
from pathlib import Path

MODULES = ["toolz.itertoolz", "toolz.dicttoolz", "more_itertools.recipes", "more_itertools.more",
           "boltons.iterutils", "boltons.strutils", "boltons.mathutils"]
# code that makes a unit non-deterministic or touches the outside world
BAD = re.compile(r"\b(random|time|os|sys|open|print|input|socket|subprocess|warnings|logging|threading)\b")
SEED = 20261127


def strip_doctests(doc: str) -> str:
    """Drop every block that starts with '>>>' and runs to the next blank line."""
    out, skip = [], False
    for line in doc.splitlines():
        s = line.strip()
        if s.startswith(">>>"):
            skip = True
            continue
        if skip:
            if s == "":
                skip = False
                out.append(line)
            continue
        out.append(line)
    return "\n".join(out).strip()


def code_without_docstring(node: ast.FunctionDef) -> str:
    n = copy.deepcopy(node)
    if n.body and isinstance(n.body[0], ast.Expr) and isinstance(getattr(n.body[0], "value", None), ast.Constant) \
            and isinstance(n.body[0].value.value, str):
        n.body = n.body[1:] or [ast.Pass()]
    return ast.unparse(n)


def shown_source(node: ast.FunctionDef, stripped_doc: str) -> str:
    n = copy.deepcopy(node)
    n.decorator_list = []
    n.body[0] = ast.Expr(value=ast.Constant(value=stripped_doc))
    return ast.unparse(ast.fix_missing_locations(n))


def candidates(modname: str):
    mod = importlib.import_module(modname)
    path = Path(mod.__file__).resolve()
    src = path.read_text()
    tree = ast.parse(src)
    out = []
    for node in tree.body:
        if not isinstance(node, ast.FunctionDef) or node.name.startswith("_") or node.decorator_list:
            continue
        doc = ast.get_docstring(node)
        if not doc:
            continue
        stripped = strip_doctests(doc)
        if len(stripped) < 60:
            continue
        n_lines = node.end_lineno - node.lineno + 1
        if not 6 <= n_lines <= 40:
            continue
        if BAD.search(code_without_docstring(node)):
            continue
        if any(isinstance(x, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Global, ast.Nonlocal,
                              ast.Lambda)) for x in ast.walk(node) if x is not node):
            continue
        fn = getattr(mod, node.name, None)
        if fn is None or getattr(fn, "__module__", None) != modname:
            continue
        has_doc = isinstance(node.body[0], ast.Expr)
        body_start = node.body[1].lineno if has_doc and len(node.body) > 1 else node.body[0].lineno
        out.append({
            "id": f"{modname}.{node.name}", "module": modname, "name": node.name, "file": str(path).split("site-packages/", 1)[-1],
            "lineno": node.lineno, "end_lineno": node.end_lineno, "body_start": body_start,
            "n_lines": n_lines, "docstring": stripped, "shown_source": shown_source(node, stripped),
            "original_source": ast.get_source_segment(src, node),
        })
    return out


def select(modules, n, seed=SEED):
    rng = random.Random(seed)
    groups = []
    for m in modules:
        c = sorted(candidates(m), key=lambda u: u["id"])
        rng.shuffle(c)
        groups.append(c)
    chosen = []
    while len(chosen) < n and any(groups):
        for g in groups:
            if g and len(chosen) < n:
                chosen.append(g.pop())
    return chosen


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=12)
    ap.add_argument("--modules", nargs="*", default=MODULES)
    ap.add_argument("--seed", type=int, default=SEED)
    ap.add_argument("--out", default="data/units_pilot.json")
    a = ap.parse_args()
    units = select(a.modules, a.n, a.seed)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(units, indent=1))
    print(f"wrote {len(units)} units to {a.out}")
    for u in units:
        print(" ", u["id"], f"({u['n_lines']} lines)")


if __name__ == "__main__":
    main()
