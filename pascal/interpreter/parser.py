from .errors import PascalSyntaxError
from .lexer import Lexer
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
from .token import Token, TokenType


class Parser:

    def __init__(self) -> None:
        self._lexer = Lexer()
        self._tokens: list[Token] = []
        self._pos = 0
        self._current_token = Token(TokenType.EOF, "", 1, 1)

    def _tokenize(self, code: str) -> list[Token]:
        self._lexer.init(code)
        return list(self._lexer)

    def _advance(self) -> None:
        if self._pos < len(self._tokens) - 1:
            self._pos += 1
            self._current_token = self._tokens[self._pos]

    def check_token(self, type_: TokenType, expected: str | None = None) -> None:
        if self._current_token.type_ != type_:
            label = expected or type_.name
            raise PascalSyntaxError(
                f"expected {label}",
                self._current_token.line,
                self._current_token.col,
            )
        self._advance()

    def program(self) -> Program:
        block = self.complex_statement()
        self.check_token(TokenType.DOT, "'.'")
        return Program(block)

    def complex_statement(self) -> ComplexStatement:
        self.check_token(TokenType.BEGIN, "'BEGIN'")
        statements = self.statement_list()
        if self._current_token.type_ in (TokenType.BEGIN, TokenType.ID, TokenType.PRINT):
            raise PascalSyntaxError(
                "expected ';'",
                self._current_token.line,
                self._current_token.col,
            )
        self.check_token(TokenType.END, "'END'")
        return ComplexStatement(statements)

    def statement_list(self) -> list[Node]:
        statements = [self.statement()]

        while self._current_token.type_ == TokenType.SEMI:
            self.check_token(TokenType.SEMI, "';'")
            statements.append(self.statement())

        return statements

    def statement(self) -> Node:
        if self._current_token.type_ == TokenType.BEGIN:
            return self.complex_statement()

        if self._current_token.type_ == TokenType.ID:
            return self.assignment()

        if self._current_token.type_ == TokenType.PRINT:
            return self.print_statement()
        return self.empty()

    def print_statement(self) -> Print:
        token = self._current_token
        self.check_token(TokenType.PRINT, "'print'")
        expr = self.expr()
        return Print(token, expr)

    def assignment(self) -> Assign:
        var = self.variable()
        op = self._current_token
        self.check_token(TokenType.ASSIGN, "':='")
        expr = self.expr()
        return Assign(var, op, expr)

    def variable(self) -> Var:
        token = self._current_token
        self.check_token(TokenType.ID, "identifier")
        return Var(token)

    def empty(self) -> Empty:
        return Empty()

    def factor(self) -> Node:
        token = self._current_token

        if token.type_ == TokenType.OPERATOR and token.value in ("+", "-"):
            self.check_token(TokenType.OPERATOR)
            return UnaryOp(token, self.factor())

        if token.type_ == TokenType.NUMBER:
            self.check_token(TokenType.NUMBER)
            return Number(token)

        if token.type_ == TokenType.LPAREN:
            self.check_token(TokenType.LPAREN)
            result = self.expr()
            self.check_token(TokenType.RPAREN, "')'")
            return result

        if token.type_ == TokenType.ID:
            return self.variable()

        if token.type_ == TokenType.EOF:
            raise PascalSyntaxError("unexpected end of file", token.line, token.col)

        raise PascalSyntaxError(f"unexpected token {token.value!r}", token.line, token.col)

    def term(self) -> Node:
        result = self.factor()

        while (
            self._current_token.type_ == TokenType.OPERATOR
            and self._current_token.value in ("*", "/") or self._current_token.type_ == TokenType.MOD
        ):
            token = self._current_token
            self.check_token(token.type_)
            result = BinOp(result, token, self.factor())

        return result

    def expr(self) -> Node:
        result = self.term()

        while (
            self._current_token.type_ == TokenType.OPERATOR
            and self._current_token.value in ("+", "-")
        ):
            token = self._current_token
            self.check_token(TokenType.OPERATOR)
            result = BinOp(result, token, self.term())

        return result

    def parse(self, code: str) -> Program:
        self._tokens = self._tokenize(code)
        self._pos = 0
        self._current_token = self._tokens[0]

        result = self.program()

        if self._current_token.type_ != TokenType.EOF:
            raise PascalSyntaxError(
                f"unexpected token {self._current_token.value!r}",
                self._current_token.line,
                self._current_token.col,
            )

        return result
