class InterpreterError(Exception):
    category = "error"

    def __init__(self, message: str, line: int, col: int) -> None:
        super().__init__(message)
        self.message = message
        self.line = line
        self.col = col

    def format_error(self, filename: str) -> str:
        return f"{filename}:{self.line}:{self.col}: {self.category}: {self.message}"


class LexicalError(InterpreterError):
    category = "lexical"


class PascalSyntaxError(InterpreterError):
    category = "syntax"


class PascalRuntimeError(InterpreterError):
    category = "runtime"
