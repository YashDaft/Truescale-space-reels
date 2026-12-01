"""Works out a fact from a formula such as "earth_sun_km / speed_of_light_km_s".

A formula may only use + - * /, brackets and the names of facts defined
before it. Typed numbers are not allowed, so every number in a worked-out
fact comes from a source fact.
"""

import ast
import operator
import re

OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
}


# A word in a formula: a fact key or a number. Fact keys can start with a digit
# ("433_eros_diameter"), which Python can't parse as a name.
WORD = re.compile(r"[A-Za-z0-9_]+")


class FormulaError(ValueError):
    pass


def evaluate(formula: str, values: dict[str, float]) -> float:
    """Calculates `formula` using the fact values in `values`."""
    # Swap each fact name for a safe one (_f0, _f1...) before parsing; plain numbers stay
    real_names: dict[str, str] = {}

    def swap(match: re.Match) -> str:
        word = match.group(0)
        if word.isdigit():
            return word
        safe = f"_f{len(real_names)}"
        real_names.setdefault(word, safe)
        return real_names[word]

    safe_formula = WORD.sub(swap, formula)
    lookup = {safe: real for real, safe in real_names.items()}
    try:
        tree = ast.parse(safe_formula, mode="eval")
    except SyntaxError:
        raise FormulaError(f'"{formula}" is not a valid formula') from None
    return _calculate(tree.body, values, lookup)


def _calculate(node: ast.AST, values: dict[str, float], lookup: dict[str, str]) -> float:
    if isinstance(node, ast.BinOp) and type(node.op) in OPERATORS:
        left = _calculate(node.left, values, lookup)
        right = _calculate(node.right, values, lookup)
        if isinstance(node.op, ast.Div) and right == 0:
            raise FormulaError("the formula divides by zero")
        return OPERATORS[type(node.op)](left, right)

    if isinstance(node, ast.Name):
        name = lookup.get(node.id, node.id)
        if name not in values:
            raise FormulaError(f'"{name}" is not a fact defined before this one')
        return values[name]

    if isinstance(node, ast.Constant):
        raise FormulaError(f"the number {node.value!r} is typed into the formula. Use a fact instead")

    raise FormulaError("a formula may only use + - * /, brackets and fact names")
