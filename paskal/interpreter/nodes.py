from typing import override

from .token import Token

class Node:
    pass


class Number(Node):

    def __init__(self, token: Token) -> None:
        self.token = token


    @override
    def __str__(self) -> str:
        return f"Number ({self.token})"


class BinOp(Node):

    def __init__(self, left: Node, op: Token, right: Node) -> None:
        self.left = left
        self.op = op
        self.right = right

    @override
    def __str__(self) -> str:
        return f"BinOp{self.op.value} ({self.left}, {self.right})"


class UnaryOp(Node):

    def __init__(self, op: Token, operand: Node) -> None:
        self.op = op
        self.operand = operand


    @override
    def __str__(self) -> str:
        return f"UnaryOp{self.op.value} ({self.operand})"