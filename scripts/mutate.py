"""Small, transparent mutation operators for one Python function (AST based).

Operators follow the classic set from the mutation-testing literature: arithmetic operator
replacement, relational operator replacement, logical connector replacement, negation removal,
constant replacement and return-value replacement. One mutation per mutant.
"""
import ast, copy, random

ARITH = {ast.Add: ast.Sub, ast.Sub: ast.Add, ast.Mult: ast.Add, ast.Div: ast.Mult,
         ast.FloorDiv: ast.Mult, ast.Mod: ast.Mult, ast.Pow: ast.Mult}
CMP = {ast.Eq: ast.NotEq, ast.NotEq: ast.Eq, ast.Lt: ast.LtE, ast.LtE: ast.Lt, ast.Gt: ast.GtE,
       ast.GtE: ast.Gt, ast.Is: ast.IsNot, ast.IsNot: ast.Is, ast.In: ast.NotIn, ast.NotIn: ast.In}
BOOL = {ast.And: ast.Or, ast.Or: ast.And}


class Mutator(ast.NodeTransformer):
    """Walks the tree in a fixed order; applies the mutation whose running index equals `target`.
    With target = -1 it only counts sites (self.i ends as the number of sites)."""

    def __init__(self, target):
        self.target, self.i, self.kind = target, 0, None

    def _hit(self, kind):
        hit = self.i == self.target
        if hit:
            self.kind = kind
        self.i += 1
        return hit

    def visit_JoinedStr(self, node):
        return node

    def visit_Expr(self, node):
        if isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
            return node  # docstrings and bare strings
        return self.generic_visit(node)

    def visit_BinOp(self, node):
        self.generic_visit(node)
        if type(node.op) in ARITH and self._hit("arith"):
            node.op = ARITH[type(node.op)]()
        return node

    def visit_AugAssign(self, node):
        self.generic_visit(node)
        if type(node.op) in (ast.Add, ast.Sub) and self._hit("aug"):
            node.op = ARITH[type(node.op)]()
        return node

    def visit_Compare(self, node):
        self.generic_visit(node)
        for i, op in enumerate(node.ops):
            if type(op) in CMP and self._hit("cmp"):
                node.ops[i] = CMP[type(op)]()
        return node

    def visit_BoolOp(self, node):
        self.generic_visit(node)
        if type(node.op) in BOOL and self._hit("bool"):
            node.op = BOOL[type(node.op)]()
        return node

    def visit_UnaryOp(self, node):
        self.generic_visit(node)
        if isinstance(node.op, ast.Not) and self._hit("not"):
            return node.operand
        return node

    def visit_Constant(self, node):
        v = node.value
        if isinstance(v, bool):
            if self._hit("const"):
                return ast.copy_location(ast.Constant(value=not v), node)
        elif isinstance(v, (int, float)):
            if self._hit("const"):
                return ast.copy_location(ast.Constant(value=v + 1), node)
        elif isinstance(v, str):
            if self._hit("const"):
                return ast.copy_location(ast.Constant(value="" if v else "x"), node)
        return node

    def visit_Return(self, node):
        self.generic_visit(node)
        if node.value is not None and not (isinstance(node.value, ast.Constant) and node.value.value is None) \
                and self._hit("ret"):
            node.value = ast.Constant(value=None)
        return node


def count_sites(tree) -> int:
    m = Mutator(-1)
    m.visit(copy.deepcopy(tree))
    return m.i


def mutants(function_source: str, max_mutants: int = 30, seed: int = 0):
    """Return [(kind, mutated_source)], distinct from the original, at most max_mutants."""
    tree = ast.parse(function_source)
    original = ast.unparse(tree)
    out, seen = [], {original}
    for i in range(count_sites(tree)):
        m = Mutator(i)
        t = m.visit(copy.deepcopy(tree))
        try:
            ast.fix_missing_locations(t)
            src = ast.unparse(t)
            compile(src, "<mutant>", "exec")
        except Exception:
            continue
        if src in seen:
            continue
        seen.add(src)
        out.append((m.kind, src))
    if len(out) > max_mutants:
        rng = random.Random(seed)
        out = sorted(rng.sample(out, max_mutants), key=lambda x: x[1])
    return out
