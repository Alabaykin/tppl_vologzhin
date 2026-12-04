from .token import Token, TokenType

OPERATORS = "+-*/^"


class Lexer:

    def __init__(self):
        self._pos = 0
        self._text = ""
        self._current_char = None

    def init(self, text: str):
        self._text = text
        self._pos = 0
        self._current_char = self._text[0] if self._text else None

    def forward(self):
        self._pos += 1
        if self._pos >= len(self._text):
            self._current_char = None
        else:
            self._current_char = self._text[self._pos]

    def skip(self):
        while (self._current_char is not None and
               self._current_char.isspace()):
            self.forward()

    def number(self):
        start = self._pos
        digits = 0
        while self._current_char is not None and self._current_char.isdigit():
            digits += 1
            self.forward()
        if self._current_char == ".":
            self.forward()
            while (self._current_char is not None and
                   self._current_char.isdigit()):
                digits += 1
                self.forward()
        if digits == 0:
            raise SyntaxError(f"invalid number at position {start}")
        return self._text[start:self._pos]

    def next(self):
        self.skip()
        if self._current_char is None:
            return Token(TokenType.EOF, "", self._pos)

        pos = self._pos
        char = self._current_char

        if char.isdigit() or char == ".":
            return Token(TokenType.NUMBER, self.number(), pos)
        if char in OPERATORS:
            self.forward()
            return Token(TokenType.OPERATOR, char, pos)
        if char == "(":
            self.forward()
            return Token(TokenType.LPAREN, char, pos)
        if char == ")":
            self.forward()
            return Token(TokenType.RPAREN, char, pos)

        raise SyntaxError(f"bad token {char!r} at position {pos}")
