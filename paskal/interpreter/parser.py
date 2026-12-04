from .token import Token, TokenType
from .lexer import Lexer
from .nodes import BinOp, Node, Number, UnaryOp


class Parser():

    def __init__(self) -> None:
        self._lexer = Lexer()
        self._tokens = []
        self._pos = 0
        self._current_token = None


    def _tokenize(self, code: str):
        self._lexer.init(code)
        _tokens = []

        while True:
            token = self._lexer.next()
            _tokens.append(token)

            if token.type_ == TokenType.EOF:
                return _tokens


    def _advance(self):
        if self._pos < len(self._tokens) - 1:
            self._pos += 1
            self._current_token = self._tokens[self._pos]


    def check_token(self, type_: TokenType):
        if self._current_token.type_ != type_:
            raise SyntaxError(f"expected {type_.name}, got {self._current_token.type_.name} "
                              f"at position {self._current_token.pos}"
                             )

        self._advance()


    def factor(self) -> Node:
        token = self._current_token

        if token.type_ ==  TokenType.NUMBER:
            self.check_token(TokenType.NUMBER)
            
            return Number(token)

        if token.type_ == TokenType.OPERATOR and token.value in ("+", "-"):
            self.check_token(TokenType.OPERATOR)
            
            return UnaryOp(token, self.factor())

        if token.type_ == TokenType.LPAREN:
            self.check_token(TokenType.LPAREN)
            result = self.expr()
            self.check_token(TokenType.RPAREN)
            
            return result

        raise SyntaxError(f"invalid factor at position {token.pos}")


    def term(self) -> Node:
        result = self.factor()

        # Нужно вынести в метод
        while (self._current_token.type_ == TokenType.OPERATOR and
            self._current_token.value == "^"):
                token = self._current_token
                self.check_token(TokenType.OPERATOR)
                result = BinOp(result, token, self.factor())

        while (self._current_token.type_ == TokenType.OPERATOR and
            self._current_token.value in ("*", "/")):
                token = self._current_token
                self.check_token(TokenType.OPERATOR)
                result = BinOp(result, token, self.factor())

        return result
    

    def expr(self) -> Node:
        result = self.term()
        
        while (self._current_token.type_ == TokenType.OPERATOR and 
            self._current_token.value in ("+", "-")):
                token = self._current_token
                self.check_token(TokenType.OPERATOR)
                result = BinOp(result, token, self.term())

        return result


    def parse(self, code: str) -> Node:
        self._tokens = self._tokenize(code)
        self._pos = 0
        self._current_token = self._tokens[0]
        
        result = self.expr()

        if self._current_token.type_ != TokenType.EOF:
            raise SyntaxError(f"unexpected token {self._current_token.value!r} "
                              f"at position {self._current_token.pos}"
                              )

        return result


    