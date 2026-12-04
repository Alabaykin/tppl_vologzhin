import json
import sys

from .errors import InterpreterError
from .interpreter import Interpreter


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv

    if len(args) != 1:
        print("usage: python main.py <path/to/program.pas>", file=sys.stderr)
        return 1

    filepath = args[0]

    try:
        with open(filepath, "r", encoding="utf-8") as f:
            source = f.read()
    except OSError as exc:
        reason = exc.strerror or str(exc)
        print(f"{filepath}: {reason}", file=sys.stderr)
        return 1

    interp = Interpreter()
    try:
        result = interp.eval(source)
    except InterpreterError as exc:
        print(exc.format_error(filepath), file=sys.stderr)
        return 1

    print(json.dumps(result, sort_keys=True))
    return 0
