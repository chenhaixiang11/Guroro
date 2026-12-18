"""数学工具：一元二次方程（因式分解与求根公式）与基础四则运算。"""

import ast
import re
from math import isfinite, isqrt

_QUADRATIC = re.compile(r"([+-]?\d*)x(?:\^2|²)(?:([+-]\d*)x)?([+-]\d+)=0")
_EXPRESSION = re.compile(r"[\d(][\d+\-*/().\s]*")
MAX_EXPRESSION_LENGTH = 100

_ALLOWED_NODES = (
    ast.Expression,
    ast.BinOp,
    ast.UnaryOp,
    ast.Constant,
    ast.Add,
    ast.Sub,
    ast.Mult,
    ast.Div,
    ast.USub,
    ast.UAdd,
)


def _coef(token: str, default: int = 1) -> int:
    if token in ("", "+"):
        return default
    if token == "-":
        return -default
    return int(token)


def _factor_term(root: int) -> str:
    return f"(x-{root})" if root >= 0 else f"(x+{-root})"


def _solve_quadratic(expression: str, a: int, b: int, c: int) -> dict:
    if a == 0:
        answer = f"{expression} 的 x² 系数为 0，不是一元二次方程，换一个 a≠0 的方程我来解。"
        return {"answer": answer, "kind": "quadratic", "delta": None, "roots": []}
    delta = b * b - 4 * a * c
    if delta < 0:
        answer = f"方程 {expression} 的判别式 Δ={delta} 小于 0，没有实数根。"
        return {"answer": answer, "kind": "quadratic", "delta": delta, "roots": []}

    root_delta = isqrt(delta)
    if root_delta * root_delta == delta and (-b + root_delta) % (2 * a) == 0 and (
        -b - root_delta
    ) % (2 * a) == 0:
        x1 = (-b + root_delta) // (2 * a)
        x2 = (-b - root_delta) // (2 * a)
        if x1 == x2:
            factored = f"{_factor_term(x1)}²=0" if a == 1 else f"{a}{_factor_term(x1)}²=0"
            answer = f"方程 {expression} 因式分解为 {factored}，所以 x={x1}（两个相等的实根）。"
        else:
            first, second = sorted((x1, x2))
            factored = f"{_factor_term(first)}{_factor_term(second)}=0"
            if a != 1:
                factored = f"{a}{factored}"
            answer = (
                f"方程 {expression} 因式分解为 {factored}，所以 x={first} 或 x={second}。"
            )
        return {
            "answer": answer,
            "kind": "quadratic",
            "delta": delta,
            "roots": [x1, x2],
        }

    answer = (
        f"方程 {expression} 的判别式 Δ={delta}，"
        f"用求根公式得 x=({-b}±√{delta})/{2 * a}。"
    )
    return {"answer": answer, "kind": "quadratic", "delta": delta, "roots": []}


def _calc(expression: str) -> dict:
    if len(expression) > MAX_EXPRESSION_LENGTH:
        raise ValueError("算式太长")
    node = ast.parse(expression, mode="eval")
    for sub_node in ast.walk(node):
        if not isinstance(sub_node, _ALLOWED_NODES):
            raise ValueError("只支持加减乘除、括号与数字")
    value = eval(compile(node, "<math>", "eval"), {"__builtins__": {}}, {})
    if isinstance(value, float) and not isfinite(value):
        raise ValueError("结果超出可计算范围")
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return {
        "answer": f"{expression} = {value}",
        "kind": "arithmetic",
        "value": value,
    }


def run(message: str) -> dict:
    compact = message.replace(" ", "")
    match = _QUADRATIC.search(compact)
    if match:
        a = _coef(match.group(1))
        b = _coef(match.group(2), default=0) if match.group(2) else 0
        c = int(match.group(3))
        result = _solve_quadratic(match.group(0), a, b, c)
        return {"params": {"equation": match.group(0)}, "result": result, "answer": result["answer"]}

    expression_match = _EXPRESSION.search(message)
    if expression_match:
        expression = expression_match.group(0).strip()
        if re.search(r"[+\-*/]", expression) and re.search(r"\d", expression):
            try:
                result = _calc(expression)
            except (ValueError, SyntaxError, ZeroDivisionError, OverflowError) as exc:
                result = {"answer": f"这个算式我算不出来：{exc}", "kind": "arithmetic"}
            return {
                "params": {"expression": expression},
                "result": result,
                "answer": result["answer"],
            }

    hint = "给我一个一元二次方程（例如 x²-5x+6=0）或四则算式，我来一步步算。"
    return {
        "params": {"message": message},
        "result": {"answer": hint, "kind": "hint"},
        # 未命中确定性计算时不直接回复，交给聊天模型自然作答
        "answer": "",
    }
