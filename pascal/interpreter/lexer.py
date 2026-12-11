from .errors import LexicalError
from .token import Token, TokenType

OPERATORS = "+-*/"
KEYWORDS = {
    "begin": TokenType.BEGIN,
    "end": TokenType.END,
    "mod": TokenType.MOD,
    "print": TokenType.PRINT
}
SINGLE_CHAR_TOKENS = {
    ";": TokenType.SEMI,
    "(": TokenType.LPAREN,
    ")": TokenType.RPAREN,
    ".": TokenType.DOT,
}


def _is_digit(char: str) -> bool:
    return "0" <= char <= "9"


def _is_ident_start(char: str) -> bool:
    return ("a" <= char <= "z") or ("A" <= char <= "Z") or char == "_"


def _is_ident_part(char: str) -> bool:
    return _is_ident_start(char) or _is_digit(char)


class Lexer:

    def __init__(self) -> None:
        self._pos = 0
        self._line = 1
        self._col = 1
        self._text = ""
        self._current_char: str | None = None
        self._eof_emitted = False

    def init(self, text: str) -> None:
        self._text = text.replace("\r\n", "\n").replace("\r", "\n")
        self._pos = 0
        self._line = 1
        self._col = 1
        self._current_char = self._text[0] if self._text else None
        self._eof_emitted = False

    def __iter__(self) -> "Lexer":
        return self

    def __next__(self) -> Token:
        if self._eof_emitted:
            raise StopIteration
        token = self.next()
        if token.type_ == TokenType.EOF:
            self._eof_emitted = True
        return token

    def peek(self) -> str | None:
        next_pos = self._pos + 1
        if next_pos >= len(self._text):
            return None
        return self._text[next_pos]

    def forward(self) -> None:
        if self._current_char == "\n":
            self._line += 1
            self._col = 1
        else:
            self._col += 1

        self._pos += 1
        if self._pos >= len(self._text):
            self._current_char = None
        else:
            self._current_char = self._text[self._pos]

    def skip(self) -> None:
        while self._current_char in (" ", "\t", "\n"):
            self.forward()

    def number(self) -> str:
        start = self._pos
        while self._current_char is not None and _is_digit(self._current_char):
            self.forward()

        next_char = self.peek()
        if self._current_char == "." and next_char is not None and _is_digit(next_char):
            self.forward()
            while self._current_char is not None and _is_digit(self._current_char):
                self.forward()

        return self._text[start:self._pos]

    def identifier(self) -> Token:
        line = self._line
        col = self._col
        start = self._pos

        while self._current_char is not None and _is_ident_part(self._current_char):
            self.forward()

        value = self._text[start:self._pos]
        token_type = KEYWORDS.get(value.lower(), TokenType.ID)
        return Token(token_type, value, line, col)

    def next(self) -> Token:
        self.skip()
        if self._current_char is None:
            return Token(TokenType.EOF, "", self._line, self._col)

        line = self._line
        col = self._col
        char = self._current_char

        if _is_digit(char):
            return Token(TokenType.NUMBER, self.number(), line, col)

        if _is_ident_start(char):
            return self.identifier()

        if char in OPERATORS:
            self.forward()
            return Token(TokenType.OPERATOR, char, line, col)

        if char == ":":
            if self.peek() == "=":
                self.forward()
                self.forward()
                return Token(TokenType.ASSIGN, ":=", line, col)
            raise LexicalError("unexpected character ':'", line, col)

        if char in SINGLE_CHAR_TOKENS:
            self.forward()
            return Token(SINGLE_CHAR_TOKENS[char], char, line, col)

        raise LexicalError(f"unexpected character {char!r}", line, col)
