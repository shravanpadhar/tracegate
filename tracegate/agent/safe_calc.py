"""Arithmetic over a whitelisted AST. No eval."""
import ast
import math
import operator

_BIN = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}
_UNARY = {ast.UAdd: operator.pos, ast.USub: operator.neg}


class CalcError(ValueError):
    pass


def safe_calc(expression: str) -> float:
    if not isinstance(expression, str) or len(expression) > 200:
        raise CalcError("expression must be a string of at most 200 characters")
    try:
        tree = ast.parse(expression.replace("×", "*").replace("÷", "/").replace("−", "-"), mode="eval")
        result = _eval(tree.body)
    except CalcError:
        raise
    except (SyntaxError, ZeroDivisionError, OverflowError, RecursionError, ValueError, TypeError) as exc:
        raise CalcError(f"cannot evaluate: {type(exc).__name__}") from exc
    if not math.isfinite(result):
        raise CalcError("result is not finite")
    return round(float(result), 6)


def _eval(node: ast.AST) -> float:
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _BIN:
        return _BIN[type(node.op)](_eval(node.left), _eval(node.right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY:
        return _UNARY[type(node.op)](_eval(node.operand))
    if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "round"
            and not node.keywords and 1 <= len(node.args) <= 2):
        args = [_eval(a) for a in node.args]
        return round(args[0], int(args[1])) if len(args) == 2 else round(args[0])
    raise CalcError("only numbers, + - * /, parentheses and round() are allowed")
