import argparse
import sys
import time
from dataclasses import dataclass
from pathlib import Path

if __package__:
    from .device import open_device, send_frame
    from .language import GlowError, Repeat, Wait, compile_program
else:
    from device import open_device, send_frame
    from language import GlowError, Repeat, Wait, compile_program


MIN_FRAME_LEDS = 8


@dataclass
class Led:
    enabled: bool = False
    color: str = "#000000"
    brightness: int = 100


def repeat_body(statement):
    for _ in range(statement.count.integer()):
        yield from statement.body


def commands(body):
    blocks = [iter(body)]
    while blocks:
        command = next(blocks[-1], None)
        if command is None:
            blocks.pop()
        elif isinstance(command, Repeat):
            if command.body:
                blocks.append(repeat_body(command))
        else:
            yield command


def run(program, report, delay=None):
    count = program.count.integer()
    leds = [Led() for _ in range(count)]
    elapsed = 0
    report(elapsed, leds, range(count))

    for command in commands(program.body):
        if isinstance(command, Wait):
            milliseconds = command.milliseconds
            if delay is not None:
                delay(milliseconds / 1000)
            elapsed += milliseconds
            continue

        target = command.target
        indices = range(count) if target.kind == "all" else (target.integer(),)
        if command.property == "enabled":
            value = command.value.kind == "on"
        elif command.property == "color":
            value = command.value.text.upper()
        else:
            value = command.value.integer()
        for index in indices:
            setattr(leds[index], command.property, value)
        report(elapsed, leds, indices)
    return elapsed


def print_trace(elapsed, leds, indices):
    for index in indices:
        led = leds[index]
        state = "on" if led.enabled else "off"
        print(f"{elapsed}ms: LED {index} {state}, color {led.color}, brightness {led.brightness}%")


def effective_color(led):
    if not led.enabled:
        return "000000"
    rgb = bytes.fromhex(led.color[1:])
    return bytes((component * led.brightness + 99) // 100 for component in rgb).hex().upper()


def make_frame(leds):
    colors = "".join(effective_color(led) for led in leds)
    padding = "000000" * max(0, MIN_FRAME_LEDS - len(leds))
    return f"F{colors}{padding}\n".encode("ascii")


def play(program, port, delay=time.sleep):
    first_frame = True

    def report(elapsed, leds, indices):
        nonlocal first_frame
        send_frame(port, make_frame(leds), first_frame=first_frame)
        first_frame = False

    return run(program, report, delay)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Интерпретатор Glow")
    parser.add_argument("source", type=Path, help="файл программы Glow")
    parser.add_argument("--port", help="путь к последовательному порту Linux")
    parser.add_argument("--baud", type=int, default=115200, help="скорость порта (по умолчанию 115200)")
    args = parser.parse_args(argv)

    try:
        source = args.source.read_text(encoding="utf-8-sig")
        program = compile_program(source)
        if args.port is None:
            elapsed = run(program, print_trace)
            print(f"Время завершения программы: {elapsed}ms")
        else:
            with open_device(args.port, args.baud) as port:
                play(program, port)
    except (GlowError, OSError, UnicodeError) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
