from enum import Enum, auto


class TokenType(Enum):
    BEGIN = auto()
    END = auto()
    PRINT = auto()
    ID = auto()
    NUMBER = auto()
    OPERATOR = auto()
    MOD = auto()
    ASSIGN = auto()
    SEMI = auto()
    LPAREN = auto()
    RPAREN = auto()
    DOT = auto()
    EOF = auto()


class Token:

    def __init__(self, type_: TokenType, value: str, line: int = 1, col: int = 1) -> None:
        self.type_ = type_
        self.value = value
        self.line = line
        self.col = col

    def __str__(self) -> str:
        return f"Token({self.type_.name}, {self.value!r}, {self.line}:{self.col})"

    def __repr__(self) -> str:
        return self.__str__()
