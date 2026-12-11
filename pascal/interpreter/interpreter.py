import operator
from typing import Callable

from .errors import PascalRuntimeError
from .nodes import (
    Assign,
    BinOp,
    ComplexStatement,
    Empty,
    Node,
    Number,
    Program,
    UnaryOp,
    Var,
    Print
)
from .parser import Parser
from .scope import Scope
from .token import Token

BinaryOpFn = Callable[[int | float, int | float, Token], int | float]
UnaryOpFn = Callable[[int | float], int | float]


def _safe_div(left: int | float, right: int | float, op: Token) -> float:
    if right == 0:
        raise PascalRuntimeError("division by zero", op.line, op.col)
    return left / right

def _safe_mod(left: int | float, right: int | float, op: Token) -> int:
    if right == 0:
        raise PascalRuntimeError("Division by zero", op.line, op.col)
    return left % right

BINARY_OPS: dict[str, BinaryOpFn] = {
    "+": lambda a, b, _: operator.add(a, b),
    "-": lambda a, b, _: operator.sub(a, b),
    "*": lambda a, b, _: operator.mul(a, b),
    "/": _safe_div,
    "mod": _safe_mod
}

UNARY_OPS: dict[str, UnaryOpFn] = {
    "+": operator.pos,
    "-": operator.neg,
}


class NodeVisitor:

    def visit(self, node: Node):
        method_name = f"visit_{type(node).__name__.lower()}"
        visitor = getattr(self, method_name, None)

        if visitor is None:
            raise ValueError(f"no visitor for {type(node).__name__}")

        return visitor(node)


class Interpreter(NodeVisitor):

    def __init__(self) -> None:
        self.parser = Parser()
        self._current_scope: Scope | None = None

    def visit_program(self, node: Program) -> dict[str, int | float]:
        return self.visit(node.block)

    def visit_complexstatement(self, node: ComplexStatement) -> dict[str, int | float]:
        scope = Scope(parent=self._current_scope)
        self._current_scope = scope
        try:
            for stmt in node.statements:
                self.visit(stmt)
            return dict(scope.values)
        finally:
            self._current_scope = scope.parent

    def visit_empty(self, node: Empty) -> None:
        return None

    def visit_assign(self, node: Assign) -> None:
        assert self._current_scope is not None
        value = self.visit(node.expr)
        self._current_scope.set(node.variable.token.value, value)

    def visit_var(self, node: Var) -> int | float:
        assert self._current_scope is not None
        name = node.token.value
        try:
            return self._current_scope.get(name)
        except KeyError:
            raise PascalRuntimeError(
                f"undefined variable {name!r}",
                node.token.line,
                node.token.col,
            ) from None

    def visit_number(self, node: Number) -> int | float:
        if "." in node.token.value:
            return float(node.token.value)
        return int(node.token.value)

    def visit_binop(self, node: BinOp) -> int | float:
        left = self.visit(node.left)
        right = self.visit(node.right)
        return BINARY_OPS[node.op.value](left, right, node.op)

    def visit_unaryop(self, node: UnaryOp) -> int | float:
        value = self.visit(node.operand)
        return UNARY_OPS[node.op.value](value)
    
    def visit_print(self, node: Print) -> None:
        value = self.visit(node.expr)
        print(value)

    def eval(self, code: str) -> dict[str, int | float]:
        self._current_scope = None
        tree = self.parser.parse(code)
        return self.visit(tree)
