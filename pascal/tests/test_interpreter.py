import subprocess
import sys
from pathlib import Path

import pytest

from interpreter import (
    Interpreter,
    LexicalError,
    PascalRuntimeError,
    PascalSyntaxError,
)
from interpreter.cli import main
from interpreter.lexer import Lexer
from interpreter.nodes import Node
from interpreter.token import Token, TokenType


@pytest.fixture(scope="function")
def interpreter():
    return Interpreter()


def tokenize(code: str) -> list[Token]:
    lexer = Lexer()
    lexer.init(code)
    return list(lexer)


class TestLexer:

    def test_token_str_and_repr(self):
        tok = Token(TokenType.NUMBER, "42", 2, 5)
        assert str(tok) == "Token(NUMBER, '42', 2:5)"
        assert repr(tok) == "Token(NUMBER, '42', 2:5)"

    def test_keywords_case_insensitive(self):
        tokens = tokenize("BEGIN Begin begin END End end.")
        types = [t.type_ for t in tokens]
        assert types == [
            TokenType.BEGIN,
            TokenType.BEGIN,
            TokenType.BEGIN,
            TokenType.END,
            TokenType.END,
            TokenType.END,
            TokenType.DOT,
            TokenType.EOF,
        ]

    def test_identifiers_and_case_sensitivity(self):
        tokens = tokenize("x X _var var_2")
        assert [(t.type_, t.value) for t in tokens[:-1]] == [
            (TokenType.ID, "x"),
            (TokenType.ID, "X"),
            (TokenType.ID, "_var"),
            (TokenType.ID, "var_2"),
        ]

    def test_numbers_and_dots(self):
        tokens = tokenize("12 0.5 12.75 .5 5.")
        assert [(t.type_, t.value) for t in tokens[:-1]] == [
            (TokenType.NUMBER, "12"),
            (TokenType.NUMBER, "0.5"),
            (TokenType.NUMBER, "12.75"),
            (TokenType.DOT, "."),
            (TokenType.NUMBER, "5"),
            (TokenType.NUMBER, "5"),
            (TokenType.DOT, "."),
        ]

    def test_line_and_col_tracking_with_crlf(self):
        tokens = tokenize("BEGIN\r\n\tx := 1\rEND.")
        assert (tokens[0].line, tokens[0].col) == (1, 1)
        assert (tokens[1].line, tokens[1].col) == (2, 2)
        assert (tokens[2].line, tokens[2].col) == (2, 4)
        assert (tokens[3].line, tokens[3].col) == (2, 7)
        assert (tokens[4].line, tokens[4].col) == (3, 1)
        assert (tokens[5].line, tokens[5].col) == (3, 4)
        assert (tokens[6].line, tokens[6].col) == (3, 5)

    def test_colon_without_equals_is_lexical_error(self):
        with pytest.raises(LexicalError) as exc_info:
            tokenize("BEGIN x : 1 END.")
        assert exc_info.value.line == 1
        assert exc_info.value.col == 9
        assert exc_info.value.category == "lexical"

    @pytest.mark.parametrize("bad_char", ["@", "$", "=", "^", "&", "#"])
    def test_invalid_character(self, bad_char):
        with pytest.raises(LexicalError) as exc_info:
            tokenize(f"BEGIN {bad_char} END.")
        assert exc_info.value.line == 1
        assert exc_info.value.col == 7


class TestExamplesAndSemantics:

    def test_example_1_empty_program(self, interpreter):
        assert interpreter.eval("BEGIN\nEND.") == {}

    def test_extra_semicolons_empty_statements(self, interpreter):
        assert interpreter.eval("BEGIN ; ; END.") == {}
        assert interpreter.eval("BEGIN x := 1; ; END.") == {"x": 1}

    def test_example_2_arithmetic(self, interpreter):
        code = (
            "BEGIN\n"
            "  x := 2 + 3 * (2 + 3);\n"
            "  y := 2 / 2 - 2 + 3 * ((1 + 1) + (1 + 1));\n"
            "END.\n"
        )
        result = interpreter.eval(code)
        assert result == {"x": 17, "y": 11.0}
        assert type(result["x"]) is int
        assert type(result["y"]) is float

    def test_example_3_nested_block(self, interpreter):
        code = (
            "BEGIN\n"
            "  y := 2;\n"
            "  BEGIN\n"
            "    a := 3;\n"
            "    a := a;\n"
            "    b := 10 + a + 10 * y / 4;\n"
            "    c := a - b\n"
            "  END;\n"
            "  x := 11;\n"
            "END.\n"
        )
        result = interpreter.eval(code)
        assert result == {"x": 11, "y": 2}
        assert type(result["x"]) is int
        assert type(result["y"]) is int

    def test_example_4_unary_and_float_division(self, interpreter):
        code = (
            "BEGIN\n"
            "  a := -7 / 2;\n"
            "  b := +3 * -2;\n"
            "END.\n"
        )
        result = interpreter.eval(code)
        assert result == {"a": -3.5, "b": -6}
        assert type(result["a"]) is float
        assert type(result["b"]) is int

    def test_example_5_float_literals(self, interpreter):
        code = (
            "BEGIN\n"
            "  a := 1.5;\n"
            "  b := a * 2;\n"
            "  c := 1 / 4;\n"
            "  d := a + 1;\n"
            "  e := 4 / 2\n"
            "END.\n"
        )
        result = interpreter.eval(code)
        assert result == {"a": 1.5, "b": 3.0, "c": 0.25, "d": 2.5, "e": 2.0}
        for val in result.values():
            assert type(val) is float

    def test_example_6_outer_scope_assignment(self, interpreter):
        code = (
            "BEGIN\n"
            "  x := 1;\n"
            "  BEGIN\n"
            "    x := x + 1;\n"
            "    y := 10\n"
            "  END;\n"
            "  z := x\n"
            "END.\n"
        )
        result = interpreter.eval(code)
        assert result == {"x": 2, "z": 2}

    def test_three_level_nesting_and_case_sensitive_vars(self, interpreter):
        code = (
            "begin\n"
            "  x := 1;\n"
            "  X := 100;\n"
            "  Begin\n"
            "    y := 2;\n"
            "    BEGIN\n"
            "      x := x + y;\n"
            "      z := 99\n"
            "    end\n"
            "  End\n"
            "END.\n"
        )
        assert interpreter.eval(code) == {"x": 3, "X": 100}

    def test_left_associativity_and_chained_unary(self, interpreter):
        code = (
            "BEGIN\n"
            "  a := 10 - 2 - 3;\n"
            "  b := 10 / 2 / 5;\n"
            "  c := --5;\n"
            "  d := +-5\n"
            "END."
        )
        result = interpreter.eval(code)
        assert result == {"a": 5, "b": 1.0, "c": 5, "d": -5}
        assert type(result["a"]) is int
        assert type(result["b"]) is float


class TestErrors:

    def test_example_7_undefined_variable(self, interpreter):
        code = "BEGIN\n    x := y + 1\nEND.\n"
        with pytest.raises(PascalRuntimeError) as exc_info:
            interpreter.eval(code)
        assert exc_info.value.format_error("input.txt") == (
            "input.txt:2:10: runtime: undefined variable 'y'"
        )

    def test_example_8_division_by_zero(self, interpreter):
        code = "BEGIN\n    x := 1 / 0\nEND.\n"
        with pytest.raises(PascalRuntimeError) as exc_info:
            interpreter.eval(code)
        assert exc_info.value.format_error("input.txt") == (
            "input.txt:2:12: runtime: division by zero"
        )

    def test_division_by_float_zero(self, interpreter):
        code = "BEGIN x := 1 / (1.5 - 1.5) END."
        with pytest.raises(PascalRuntimeError) as exc_info:
            interpreter.eval(code)
        assert exc_info.value.message == "division by zero"

    def test_inner_variable_out_of_scope(self, interpreter):
        code = "BEGIN BEGIN a := 1 END; b := a END."
        with pytest.raises(PascalRuntimeError) as exc_info:
            interpreter.eval(code)
        assert exc_info.value.message == "undefined variable 'a'"

    def test_example_9_missing_semicolon(self, interpreter):
        code = "BEGIN\n    x := 1\n    y := 2\nEND.\n"
        with pytest.raises(PascalSyntaxError) as exc_info:
            interpreter.eval(code)
        assert exc_info.value.format_error("input.txt") == (
            "input.txt:3:5: syntax: expected ';'"
        )

    def test_missing_semicolon_before_begin(self, interpreter):
        code = "BEGIN x := 1 BEGIN END END."
        with pytest.raises(PascalSyntaxError) as exc_info:
            interpreter.eval(code)
        assert exc_info.value.message == "expected ';'"
        assert exc_info.value.col == 14

    @pytest.mark.parametrize(
        "code, expected_msg",
        [
            ("", "expected 'BEGIN'"),
            ("BEGIN END", "expected '.'"),
            ("BEGIN x := 1", "expected 'END'"),
            ("BEGIN END. extra", "unexpected token 'extra'"),
            ("BEGIN x 1 END.", "expected ':='"),
            ("BEGIN x := (1 + 2 END.", "expected ')'"),
            ("BEGIN x := 1 + END.", "unexpected token 'END'"),
            ("BEGIN x := 1 +", "unexpected end of file"),
            ("BEGIN x := .5 END.", "unexpected token '.'"),
            ("BEGIN x := 5. END.", "expected 'END'"),
            ("BEGIN x := 1e3 END.", "expected ';'"),
        ],
    )
    def test_syntax_errors(self, interpreter, code, expected_msg):
        with pytest.raises(PascalSyntaxError) as exc_info:
            interpreter.eval(code)
        assert exc_info.value.message == expected_msg

    def test_reusable_after_error(self, interpreter):
        with pytest.raises(PascalRuntimeError):
            interpreter.eval("BEGIN x := y END.")
        assert interpreter.eval("BEGIN x := 42 END.") == {"x": 42}

    def test_unknown_ast_node_raises_value_error(self, interpreter):
        class UnknownNode(Node):
            pass

        with pytest.raises(ValueError, match="no visitor for UnknownNode"):
            interpreter.visit(UnknownNode())


class TestCLI:

    def test_cli_success(self, tmp_path, capsys):
        program = tmp_path / "prog.pas"
        program.write_text("BEGIN\n  y := 1 / 2;\n  x := 3\nEND.\n", encoding="utf-8")

        exit_code = main([str(program)])
        captured = capsys.readouterr()

        assert exit_code == 0
        assert captured.out == '{"x": 3, "y": 0.5}\n'
        assert captured.err == ""

    def test_cli_interpreter_error(self, tmp_path, capsys):
        program = tmp_path / "err.pas"
        program.write_text("BEGIN\n    x := 1 / 0\nEND.\n", encoding="utf-8")

        exit_code = main([str(program)])
        captured = capsys.readouterr()

        assert exit_code == 1
        assert captured.out == ""
        assert captured.err == f"{program}:2:12: runtime: division by zero\n"

    def test_cli_missing_args(self, capsys):
        exit_code = main([])
        captured = capsys.readouterr()

        assert exit_code == 1
        assert captured.out == ""
        assert "usage:" in captured.err

    def test_cli_file_not_found(self, tmp_path, capsys):
        missing = tmp_path / "missing.pas"
        exit_code = main([str(missing)])
        captured = capsys.readouterr()

        assert exit_code == 1
        assert captured.out == ""
        assert str(missing) in captured.err

    def test_main_entrypoint_subprocess(self, tmp_path):
        program = tmp_path / "ok.pas"
        program.write_text("BEGIN a := 2 + 3 END.", encoding="utf-8")
        main_py = Path(__file__).resolve().parent.parent / "main.py"

        proc = subprocess.run(
            [sys.executable, str(main_py), str(program)],
            capture_output=True,
            text=True,
            check=False,
        )

        assert proc.returncode == 0
        assert proc.stdout == '{"a": 5}\n'
        assert proc.stderr == ""
