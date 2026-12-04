from .interpreter import Interpreter

import sys


def main():
    interp = Interpreter()

    while True:
        try:
            text = input("in> ")

        except EOFError:
            break
            
        except KeyboardInterrupt:
            print()
            break

        command = text.strip()

        if not command or command == "exit":
            break

        try:
            result = interp.eval(command)
        except (SyntaxError, ValueError, ZeroDivisionError, RecursionError) as e:
            print(f"{type(e).__name__}: {e}", file=sys.stderr)
            continue

        print(f"out> {result}")

    print("Done!")

    return 0