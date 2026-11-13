import os
import runpy
import subprocess
import sys
from pathlib import Path

import pytest

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

import main
from src import LexicalError, Token, Tokenizer


class TestTokens:
    @pytest.mark.parametrize(
        "source, token_type",
        [
            ("name", "IDENT"),
            ("_", "IDENT"),
            ("_value2", "IDENT"),
            ("переменная1", "IDENT"),
            ("if_value", "IDENT"),
            ("return2", "IDENT"),
            ("IF", "IDENT"),
            ("0", "INT"),
            ("0012", "INT"),
            ("123456789012345678901234567890", "INT"),
            ("0.0", "FLOAT"),
            ("123.456", "FLOAT"),
            ('""', "STRING"),
            ('"hello world"', "STRING"),
            ('"# @ + 42"', "STRING"),
            (r'"a\"b\\c\n"', "STRING"),
        ],
    )
    def test_token_values(self, source, token_type):
        assert Tokenizer(source).tokenize() == [Token(token_type, source, 1, 1)]

    @pytest.mark.parametrize("keyword", ["if", "else", "while", "return", "for", "def"])
    def test_keywords(self, keyword):
        assert Tokenizer(keyword).tokenize() == [Token("KEYWORD", keyword, 1, 1)]

    @pytest.mark.parametrize("operator", ["+", "-", "*", "/", "=", "<", ">", "==", "<=", ">="])
    def test_operators(self, operator):
        assert Tokenizer(operator).tokenize() == [Token("OP", operator, 1, 1)]

    @pytest.mark.parametrize("separator", list("(){},;"))
    def test_separators(self, separator):
        assert Tokenizer(separator).tokenize() == [Token("SEP", separator, 1, 1)]

    def test_longest_operator(self):
        tokens = Tokenizer("===<=>=").tokenize()
        assert [token.value for token in tokens] == ["==", "=", "<=", ">="]
        assert [token.column for token in tokens] == [1, 3, 4, 6]

    def test_digit_cannot_start_identifier(self):
        assert Tokenizer("12abc").tokenize() == [
            Token("INT", "12", 1, 1), Token("IDENT", "abc", 1, 3)
        ]

    def test_sign_is_operator(self):
        assert Tokenizer("-2.5").tokenize() == [
            Token("OP", "-", 1, 1), Token("FLOAT", "2.5", 1, 2)
        ]

    def test_format(self):
        assert str(Token("IDENT", "x", 2, 3)) == "(IDENT, x, 2:3)"


class TestSource:
    @pytest.mark.parametrize("source", ["", " \t", "\n\n", "# comment", " \t# @\n\t"])
    def test_empty_and_ignored_input(self, source):
        assert Tokenizer(source).tokenize() == []

    @pytest.mark.parametrize("newline", ["\n", "\r\n", "\r"])
    def test_positions_and_comments(self, newline):
        source = f"  x\t= 1 # comment @{newline}\treturn x"
        assert Tokenizer(source).tokenize() == [
            Token("IDENT", "x", 1, 3),
            Token("OP", "=", 1, 5),
            Token("INT", "1", 1, 7),
            Token("KEYWORD", "return", 2, 2),
            Token("IDENT", "x", 2, 9),
        ]

    def test_program(self):
        source = 'def f(x,y){if(x<=2.5)return "ok";else while(x>0)x=x-1;for(;;){}}'
        tokens = Tokenizer(source).tokenize()
        assert "".join(token.value for token in tokens) == source.replace(" ", "")
        assert [token.value for token in tokens if token.type == "KEYWORD"] == [
            "def", "if", "return", "else", "while", "for"
        ]
        assert tokens[-1] == Token("SEP", "}", 1, len(source))

    def test_repeated_call(self):
        tokenizer = Tokenizer("x\n1")
        assert tokenizer.tokenize() == tokenizer.tokenize()


class TestErrors:
    @pytest.mark.parametrize("char", ["@", "!", ".", "'", "\\", ":", "[", "\v"])
    def test_unexpected_character(self, char):
        with pytest.raises(LexicalError) as error:
            Tokenizer(f"# comment\n  {char}").tokenize()
        assert str(error.value) == f"unexpected character {char!r}"
        assert (error.value.line, error.value.column) == (2, 3)

    @pytest.mark.parametrize("source", ['"', '"abc', '"abc\n"', '"abc\r"', '"abc\\', '"abc\\\n"'])
    def test_unterminated_string(self, source):
        with pytest.raises(LexicalError, match="unterminated string literal") as error:
            Tokenizer("\n " + source).tokenize()
        assert (error.value.line, error.value.column) == (2, 2)


class TestCLI:
    def test_example(self, tmp_path, capsys):
        source = tmp_path / "input.txt"
        source.write_text("x = y * 2 + z * 3", encoding="utf-8")
        assert main.main(["main.py", str(source)]) == 0
        captured = capsys.readouterr()
        assert captured.err == ""
        assert captured.out == (
            "(IDENT, x, 1:1)\n(OP, =, 1:3)\n(IDENT, y, 1:5)\n"
            "(OP, *, 1:7)\n(INT, 2, 1:9)\n(OP, +, 1:11)\n"
            "(IDENT, z, 1:13)\n(OP, *, 1:15)\n(INT, 3, 1:17)\n"
        )

    @pytest.mark.parametrize("args", [[], ["one.txt", "two.txt"]])
    def test_arguments(self, args, capsys):
        assert main.main(["main.py"] + args) == 1
        assert "Использование:" in capsys.readouterr().err

    @pytest.mark.parametrize(
        "text, position, message",
        [("a @ b", "1:3", "unexpected character '@'"),
         ('\n "abc', "2:2", "unterminated string literal")],
    )
    def test_lexical_error(self, tmp_path, capsys, text, position, message):
        source = tmp_path / "input.txt"
        source.write_text(text, encoding="utf-8")
        assert main.main(["main.py", str(source)]) == 1
        captured = capsys.readouterr()
        assert captured.out == ""
        assert captured.err == f"{source}:{position}: lexical: {message}\n"

    @pytest.mark.parametrize("kind", ["missing", "directory", "encoding"])
    def test_file_error(self, tmp_path, capsys, kind):
        source = tmp_path / "input.txt"
        if kind == "directory":
            source.mkdir()
        elif kind == "encoding":
            source.write_bytes(b"\xff")
        assert main.main(["main.py", str(source)]) == 1
        captured = capsys.readouterr()
        assert captured.out == ""
        assert captured.err.startswith(f"{source}:1:1: lexical: ")

    def test_default_argv(self, tmp_path, monkeypatch, capsys):
        source = tmp_path / "пустой файл.txt"
        source.write_text("", encoding="utf-8")
        monkeypatch.setattr(sys, "argv", ["main.py", str(source)])
        assert main.main() == 0
        assert capsys.readouterr().out == ""

    def test_entrypoint(self, tmp_path, monkeypatch, capsys):
        source = tmp_path / "input.txt"
        source.write_text("return 1", encoding="utf-8")
        monkeypatch.setattr(sys, "argv", ["main.py", str(source)])
        with pytest.raises(SystemExit) as error:
            runpy.run_path(str(BASE_DIR / "main.py"), run_name="__main__")
        assert error.value.code == 0
        assert capsys.readouterr().out == "(KEYWORD, return, 1:1)\n(INT, 1, 1:8)\n"

    @pytest.mark.parametrize("text, code", [("x=1", 0), ("a @ b", 1)])
    def test_subprocess(self, tmp_path, text, code):
        source = tmp_path / "source with spaces.txt"
        source.write_text(text, encoding="utf-8")
        result = subprocess.run(
            [sys.executable, str(BASE_DIR / "main.py"), str(source)],
            cwd=tmp_path, capture_output=True, text=True,
            env={**os.environ, "PYDEVD_DISABLE_FILE_VALIDATION": "1"},
        )
        assert result.returncode == code
        if code == 0:
            assert result.stdout == "(IDENT, x, 1:1)\n(OP, =, 1:2)\n(INT, 1, 1:3)\n"
            assert result.stderr == ""
        else:
            assert result.stderr == f"{source}:1:3: lexical: unexpected character '@'\n"
