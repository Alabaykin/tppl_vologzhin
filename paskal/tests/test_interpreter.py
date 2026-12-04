import pytest

from interpreter import Interpreter


@pytest.fixture(scope="function")
def interpreter():
    return Interpreter()


class TestInterpreter:

    def test_add(self, interpreter):
        assert interpreter.eval("2+2") == 4

    def test_sub(self, interpreter):
        assert interpreter.eval("2-2") == 0

    def test_mul_and_div(self, interpreter):
        assert interpreter.eval("2*3/4") == 1.5

    def test_chained_operators(self, interpreter):
        assert interpreter.eval("2*3*4") == 24
        assert interpreter.eval("10/2/5") == 1
        assert interpreter.eval("10-2-3") == 5

    def test_precedence(self, interpreter):
        assert interpreter.eval("2+3*4") == 14
        assert interpreter.eval("(2+3)*4") == 20

    def test_unary_minus(self, interpreter):
        assert interpreter.eval("-2+3") == 1
        assert interpreter.eval("2*-3") == -6
        assert interpreter.eval("--2") == 2
        assert interpreter.eval("+2") == 2

    def test_float_numbers(self, interpreter):
        assert interpreter.eval(".5+0.5") == 1
        assert interpreter.eval("1.") == 1

    @pytest.mark.parametrize("code", ["2 + 2", "2 +2 ", " 2+2", "\t2 + 2\n"])
    def test_add_spaces(self, interpreter, code):
        assert interpreter.eval(code) == 4

    @pytest.mark.parametrize("code", ["2+a", "t+2"])
    def test_bad_token(self, interpreter, code):
        with pytest.raises(SyntaxError):
            interpreter.eval(code)

    @pytest.mark.parametrize("code", ["2&3", "1..2", ".", "2(3)", ")"])
    def test_invalid_input(self, interpreter, code):
        with pytest.raises(SyntaxError):
            interpreter.eval(code)

    @pytest.mark.parametrize("code", ["", "   ", "2+", "(2+2", "2 3"])
    def test_incomplete_or_trailing_input(self, interpreter, code):
        with pytest.raises(SyntaxError):
            interpreter.eval(code)

    def test_division_by_zero(self, interpreter):
        with pytest.raises(ZeroDivisionError):
            interpreter.eval("2/(1-1)")

    def test_reusable_after_error(self, interpreter):
        with pytest.raises(SyntaxError):
            interpreter.eval("2+")
        assert interpreter.eval("2+2") == 4
