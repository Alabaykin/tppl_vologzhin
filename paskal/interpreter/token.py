from enum import Enum, auto


class TokenType(Enum):
    NUMBER = auto()
    OPERATOR = auto()
    LPAREN = auto()
    RPAREN = auto()
    EOF = auto()


class Token:

    def __init__(self, type_: TokenType, value: str, pos: int = 0):
        self.type_ = type_
        self.value = value
        self.pos = pos

    def __str__(self):
        return f"Token({self.type_.name}, {self.value!r}, pos={self.pos})"

    def __repr__(self):
        return self.__str__()
