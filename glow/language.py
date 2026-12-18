import re
from dataclasses import dataclass


KEYWORDS = set("leds set all color brightness on off wait repeat ms s".split())
LEXEME = re.compile(
    r"(?P<newline>\r\n|\n|\r)|(?P<space>[^\S\r\n]+)|(?P<comment>//[^\r\n]*)"
    r"|(?P<rgb>#[\w]*)|(?P<integer>[0-9]+)|(?P<word>[A-Za-z_][A-Za-z_0-9]*)"
    r"|(?P<symbol>[;%{}])|(?P<invalid>.)"
)
MAX_WAIT_MS = 2**31 - 1


class GlowError(Exception):
    pass


@dataclass(frozen=True)
class Token:
    kind: str
    text: str
    line: int
    column: int

    def diagnostic(self, message):
        return f"Строка {self.line}, столбец {self.column}: {message}"

    def integer(self):
        try:
            return int(self.text.lstrip("0") or "0")
        except ValueError:
            raise GlowError(self.diagnostic("слишком большое целое число")) from None


def tokenize(source):
    line = column = 1
    for match in LEXEME.finditer(source):
        lexeme = match.group()
        kind = match.lastgroup
        token = Token(kind, lexeme, line, column)
        column += len(lexeme)
        if kind == "newline":
            line += 1
            column = 1
        elif kind == "rgb":
            if not re.fullmatch(r"#[0-9a-fA-F]{6}", lexeme):
                raise GlowError(token.diagnostic("ожидался цвет в формате #RRGGBB"))
            yield token
        elif kind == "integer":
            yield token
        elif kind == "symbol" or (kind == "word" and lexeme in KEYWORDS):
            yield Token(lexeme, lexeme, token.line, token.column)
        elif kind not in {"space", "comment"}:
            raise GlowError(token.diagnostic(f"недопустимая лексема {lexeme!r}"))
    yield Token("EOF", "", line, column)


@dataclass(frozen=True)
class Change:
    target: Token
    property: str
    value: Token


@dataclass(frozen=True)
class Wait:
    duration: Token
    unit: Token

    @property
    def milliseconds(self):
        return self.duration.integer() * (1000 if self.unit.kind == "s" else 1)


@dataclass(frozen=True)
class Repeat:
    count: Token
    body: list


@dataclass(frozen=True)
class Program:
    count: Token
    body: list


class Parser:
    def __init__(self, tokens):
        self.tokens = iter(tokens)
        self.current = next(self.tokens)

    def expect(self, *kinds):
        token = self.current
        if token.kind not in kinds:
            expected = " или ".join(kinds)
            actual = repr(token.text) if token.text else "конец файла"
            raise GlowError(token.diagnostic(f"ожидалось {expected}, получено {actual}"))
        self.current = next(self.tokens)
        return token

    def parse(self):
        self.expect("leds")
        program = Program(self.expect("integer"), [])
        self.expect(";")
        blocks = [program.body]

        while self.current.kind != "EOF":
            if self.current.kind == "}" and len(blocks) > 1:
                self.expect("}")
                blocks.pop()
                continue
            statement = self.statement()
            blocks[-1].append(statement)
            if isinstance(statement, Repeat):
                blocks.append(statement.body)
        if len(blocks) > 1:
            raise GlowError(self.current.diagnostic("незакрытый блок repeat, ожидалось }"))
        return program

    def statement(self):
        command = self.expect("set", "on", "off", "wait", "repeat")
        if command.kind == "repeat":
            count = self.expect("integer")
            self.expect("{")
            return Repeat(count, [])
        if command.kind == "wait":
            statement = Wait(self.expect("integer"), self.expect("ms", "s"))
        else:
            target = self.expect("all", "integer")
            if command.kind in {"on", "off"}:
                statement = Change(target, "enabled", command)
            else:
                property_name = self.expect("color", "brightness").kind
                if property_name == "color":
                    value = self.expect("rgb")
                else:
                    value = self.expect("integer")
                    self.expect("%")
                statement = Change(target, property_name, value)
        self.expect(";")
        return statement


def validate(program):
    errors = []
    count = program.count.integer()
    if count == 0:
        errors.append(program.count.diagnostic("количество светодиодов должно быть положительным"))
    blocks = [iter(program.body)]
    while blocks:
        statement = next(blocks[-1], None)
        if statement is None:
            blocks.pop()
        elif isinstance(statement, Repeat):
            statement.count.integer()
            blocks.append(iter(statement.body))
        elif isinstance(statement, Wait):
            if statement.milliseconds > MAX_WAIT_MS:
                errors.append(statement.duration.diagnostic(f"длительность больше {MAX_WAIT_MS} мс"))
        else:
            target = statement.target
            if target.kind == "integer" and target.integer() >= count:
                errors.append(target.diagnostic(
                    f"индекс светодиода {target.text} вне диапазона 0..{count - 1}"
                ))
            value = statement.value
            if statement.property == "brightness" and value.integer() > 100:
                errors.append(value.diagnostic(f"яркость {value.text}% вне диапазона 0-100%"))
    if errors:
        raise GlowError("\n".join(errors))


def compile_program(source):
    program = Parser(tokenize(source)).parse()
    validate(program)
    return program
