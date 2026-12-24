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
                wait_for_startup(port)
                yield port
            finally:
                termios.tcsetattr(fd, termios.TCSANOW, previous)
        except termios.error as error:
            raise OSError(f"Не удалось настроить порт {path}: {error}") from error


def wait_for_startup(port, timeout=2.0):
    # При открытии порта плата может перезагрузиться и напечатать сообщения.
    deadline = time.monotonic() + timeout
    pending = b""
    while True:
        seconds_left = deadline - time.monotonic()
        if seconds_left <= 0 or not select.select([port], [], [], seconds_left)[0]:
            return
        chunk = port.read(1024)
        if not chunk:
            raise OSError("Порт закрыт во время запуска устройства")
        *lines, pending = (pending + chunk).split(b"\n")
        if any(line.strip() == b"READY" for line in lines):
            return
        pending = pending[-16:]


def send_frame(port, frame, timeout=2.0, *, first_frame=False):
    remaining = memoryview(frame)
    while remaining:
        written = port.write(remaining)
        if not written:
            raise OSError("Не удалось записать кадр в порт")
        remaining = remaining[written:]

    deadline = time.monotonic() + timeout
    response = read_reply(port, deadline, skip_long_line=first_frame)
    if first_frame:
        while response not in (b"OK", b"ERR"):
            response = read_reply(port, deadline, skip_long_line=True)
    elif response == b"READY":
        response = read_reply(port, deadline)
    if response == b"ERR":
        raise OSError("Устройство отклонило кадр (ERR)")
    if response != b"OK":
        raise OSError(f"Неожиданный ответ устройства: {response!r}")


def read_reply(port, deadline, *, skip_long_line=False):
    reply = bytearray()
    while True:
        seconds_left = deadline - time.monotonic()
        if seconds_left <= 0 or not select.select([port], [], [], seconds_left)[0]:
            raise OSError("Устройство не ответило на кадр")
        char = port.read(1)
        if not char:
            raise OSError("Порт закрыт до получения ответа устройства")
        if char == b"\n":
            return bytes(reply).strip() if len(reply) < 16 else None
        if len(reply) < 16:
            reply.extend(char)
        if len(reply) == 16 and not skip_long_line:
            raise OSError(f"Слишком длинный ответ устройства: {bytes(reply)!r}")
