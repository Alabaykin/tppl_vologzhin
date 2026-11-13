import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Token:
    type: str
    value: str
    line: int
    column: int

    def __str__(self) -> str:
        return f"({self.type}, {self.value}, {self.line}:{self.column})"


class LexicalError(ValueError):
    def __init__(self, message: str, line: int, column: int):
        super().__init__(message)
        self.line = line
        self.column = column


class Tokenizer:
    KEYWORDS = {"if", "else", "while", "return", "for", "def"}
    PATTERN = re.compile(
        r"(?P<SPACE>[ \t]+)"
        r"|(?P<NEWLINE>\r\n|\r|\n)"
        r"|(?P<COMMENT>\#[^\r\n]*)"
        r"|(?P<FLOAT>[0-9]+\.[0-9]+)"
        r"|(?P<INT>[0-9]+)"
        r'|(?P<STRING>"(?:[^"\\\r\n]|\\[^\r\n])*")'
        r"|(?P<IDENT>[^\W\d]\w*)"
        r"|(?P<OP>==|<=|>=|[+*/=<>-])"
        r"|(?P<SEP>[(){},;])"
    )

    def __init__(self, source: str):
        self.source = source

    def tokenize(self) -> list[Token]:
        tokens: list[Token] = []
        position = 0
        line = 1
        column = 1

        while position < len(self.source):
            match = self.PATTERN.match(self.source, position)
            if match is None:
                char = self.source[position]
                message = (
                    "unterminated string literal"
                    if char == '"'
                    else f"unexpected character {char!r}"
                )
                raise LexicalError(message, line, column)

            token_type = match.lastgroup
            value = match.group()
            if token_type == "NEWLINE":
                line += 1
                column = 1
            else:
                if token_type not in {"SPACE", "COMMENT"}:
                    if token_type == "IDENT" and value in self.KEYWORDS:
                        token_type = "KEYWORD"
                    tokens.append(Token(token_type, value, line, column))
                column += len(value)
            position = match.end()

        return tokens
