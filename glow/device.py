import os
import select
import time
from contextlib import contextmanager


@contextmanager
def open_device(path, baud):
    if os.name != "posix":
        raise OSError("Режим устройства требует POSIX-порта, например /dev/ttyUSB0 в Linux")

    import termios
    import tty

    speed = getattr(termios, f"B{baud}", None)
    if baud <= 0 or speed is None:
        raise OSError(f"Неподдерживаемая скорость порта: {baud}")

    fd = os.open(path, os.O_RDWR | os.O_NOCTTY)
    with os.fdopen(fd, "r+b", buffering=0) as port:
        try:
            previous = termios.tcgetattr(fd)
            try:
                tty.setraw(fd, termios.TCSANOW)
                settings = termios.tcgetattr(fd)
                settings[2] &= ~(termios.CSTOPB | getattr(termios, "CRTSCTS", 0))
                settings[2] |= termios.CLOCAL | termios.CREAD
                settings[4] = settings[5] = speed
                termios.tcsetattr(fd, termios.TCSANOW, settings)
                yield port
            finally:
                termios.tcsetattr(fd, termios.TCSANOW, previous)
        except termios.error as error:
            raise OSError(f"Не удалось настроить порт {path}: {error}") from error


def send_frame(port, frame, timeout=2.0):
    remaining = memoryview(frame)
    while remaining:
        written = port.write(remaining)
        if not written:
            raise OSError("Не удалось записать кадр в порт")
        remaining = remaining[written:]

    deadline = time.monotonic() + timeout
    response = read_reply(port, deadline)
    if response == b"READY":
        response = read_reply(port, deadline)
    if response == b"ERR":
        raise OSError("Устройство отклонило кадр (ERR)")
    if response != b"OK":
        raise OSError(f"Неожиданный ответ устройства: {response!r}")


def read_reply(port, deadline):
    reply = bytearray()
    while len(reply) < 16:
        seconds_left = max(0, deadline - time.monotonic())
        if not select.select([port], [], [], seconds_left)[0]:
            raise OSError("Устройство не ответило на кадр")
        char = port.read(1)
        if not char:
            raise OSError("Порт закрыт до получения ответа устройства")
        if char == b"\n":
            return bytes(reply).removesuffix(b"\r")
        reply.extend(char)
    raise OSError(f"Слишком длинный ответ устройства: {bytes(reply)!r}")
