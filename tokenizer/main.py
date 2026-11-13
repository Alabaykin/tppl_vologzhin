import sys
from pathlib import Path

from src.tokenizer import LexicalError, Tokenizer


def main(argv: list[str] | None = None) -> int:
    args = sys.argv if argv is None else argv
    if len(args) != 2:
        print("Использование: python main.py <путь к файлу>", file=sys.stderr)
        return 1

    filename = args[1]
    try:
        source = Path(filename).read_text(encoding="utf-8")
    except (OSError, UnicodeError) as e:
        print(f"{filename}:1:1: lexical: {e}", file=sys.stderr)
        return 1

    try:
        tokens = Tokenizer(source).tokenize()
    except LexicalError as e:
        print(f"{filename}:{e.line}:{e.column}: lexical: {e}", file=sys.stderr)
        return 1

    for token in tokens:
        print(token)
    return 0


if __name__ == "__main__":
    sys.exit(main())
