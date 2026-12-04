from .nodes import BinOp, UnaryOp, Node, Number
from .parser import Parser


class NodeVisitor():

    def visit(self, node: Node):
        method_name = f"visit_{type(node).__name__.lower()}"
        visitor = getattr(self, method_name, None)

        if visitor is None:
            raise ValueError(f"no visitor for {type(node).__name__}")

        return visitor(node)

    
class Interpreter(NodeVisitor):

    def __init__(self) -> None:
        self.parser = Parser()


    def visit_number(self, node: Number) -> float:
        return float(node.token.value)


    def visit_binop(self, node: BinOp) -> float:
        left = self.visit(node.left)
        right = self.visit(node.right)

        match node.op.value:
            case "+":
                return left + right
            case "-":
                return left - right
            case "*":
                return left * right
            case "/":
                return left / right
            case "^":
                return left ** right
            case _:
                raise ValueError(f"invalid operator {node.op.value!r}")


    def visit_unaryop(self, node: UnaryOp) -> float:
        value = self.visit(node.operand)

        if node.op.value == "-":
            return -value

        if node.op.value == "+":
            return value

        raise ValueError(f"invalid unary operator {node.op.value!r}")


    def eval(self, code: str) -> float:
        return self.visit(self.parser.parse(code))


    