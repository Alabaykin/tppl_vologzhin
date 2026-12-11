from .token import Token


class Node:
    pass


class Program(Node):

    def __init__(self, block: "ComplexStatement") -> None:
        self.block = block


class ComplexStatement(Node):

    def __init__(self, statements: list[Node]) -> None:
        self.statements = statements


class Assign(Node):

    def __init__(self, variable: "Var", op: Token, expr: Node) -> None:
        self.variable = variable
        self.op = op
        self.expr = expr


class Var(Node):

    def __init__(self, token: Token) -> None:
        self.token = token


class Empty(Node):
    pass


class Number(Node):

    def __init__(self, token: Token) -> None:
        self.token = token


class BinOp(Node):

    def __init__(self, left: Node, op: Token, right: Node) -> None:
        self.left = left
        self.op = op
        self.right = right


class UnaryOp(Node):

    def __init__(self, op: Token, operand: Node) -> None:
        self.op = op
        self.operand = operand

class Print(Node):
    def __init__(self, token:Token, expr: Node) -> None:
        self.token = token
        self.expr = expr
