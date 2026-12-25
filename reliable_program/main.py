import argparse
import csv
import math
import socket
import struct
import time
from queue import Queue
from statistics import mean, pstdev
from threading import Thread


HOSTS = ("95.163.237.76", "84.237.21.36")
CONNECTIONS = 4
TIMEOUT = 2.0
RETRY_DELAY = 0.1


def valid_packet(packet, size):
    return len(packet) == size and sum(packet[:-1]) % 256 == packet[-1]


def outlier_indices(values):
    finite = [value for value in values if math.isfinite(value)]
    if not finite:
        return set(range(len(values)))

    center = mean(finite)
    limit = 2 * pstdev(finite)
    return {
        index for index, value in enumerate(values)
        if not math.isfinite(value) or abs(value - center) > limit
    }


def excluded_rows(rows, fields):
    excluded = set()
    for field in fields:
        values = [float(row[field]) for row in rows]
        excluded.update(outlier_indices(values))
    return excluded


def filter_measurements(source, output):
    reader = csv.DictReader(source)
    writer = csv.DictWriter(output, fieldnames=reader.fieldnames)
    writer.writeheader()
    rows = list(reader)
    excluded = excluded_rows(rows, reader.fieldnames[1:])
    for index, row in enumerate(rows):
        if index not in excluded:
            writer.writerow(row)
    return len(rows) - len(excluded)


class Sensor:
    def __init__(self, port, fmt, file, header):
        self.port = port
        self.layout = struct.Struct(fmt)
        self.writer = csv.writer(file)
        self.writer.writerow(header)
        self.received = 0
        self.valid = 0
        self.seen = set()

    def record(self, packet):
        self.received += 1
        if not valid_packet(packet, self.layout.size + 1):
            return

        self.valid += 1
        values = self.layout.unpack_from(packet)
        key = values
        if self.port == 5123 and math.isnan(values[1]):
            key = (values[0], "nan", values[2])
        if key not in self.seen:
            self.writer.writerow(values)
            self.seen.add(key)


def time_left(deadline):
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise TimeoutError
    return min(TIMEOUT, remaining)


def receive(sock, size, deadline):
    packet = bytearray()
    end = min(deadline, time.monotonic() + TIMEOUT)
    try:
        while len(packet) < size:
            sock.settimeout(time_left(end))
            # На каждый запрос приходит один ответ. Лишний байт выдаёт сбой границы пакета.
            chunk = sock.recv(size + 1 - len(packet))
            if not chunk:
                break
            packet.extend(chunk)
    except OSError:
        pass
    return packet


class Requester:
    def __init__(self, sensor, queue, deadline):
        self.sensor = sensor
        self.queue = queue
        self.deadline = deadline

    def request(self, host):
        size = self.sensor.layout.size + 1
        address = (host, self.sensor.port)
        end = min(self.deadline, time.monotonic() + TIMEOUT)
        try:
            with socket.create_connection(address, time_left(end)) as sock:
                sock.settimeout(time_left(end))
                sock.sendall(b"isu_pt")
                if receive(sock, 7, end) != b"granted":
                    return False

                while time.monotonic() < self.deadline:
                    sock.settimeout(time_left(self.deadline))
                    sock.sendall(b"get")
                    packet = receive(sock, size, self.deadline)
                    if not packet:
                        return False
                    self.queue.put((self.sensor, packet))
                    if not valid_packet(packet, size):
                        # После сбоя заново открываем соединение с ответившим узлом.
                        return True
        except OSError:
            return False
        return True

    def __call__(self):
        host = 0
        try:
            while time.monotonic() < self.deadline:
                if not self.request(HOSTS[host]):
                    host = (host + 1) % len(HOSTS)
                    remaining = self.deadline - time.monotonic()
                    if remaining > 0:
                        time.sleep(min(RETRY_DELAY, remaining))
        finally:
            self.queue.put(None)


def collect(duration):
    queue = Queue()
    threads = []
    with (
        open("temp_pressure_raw.csv", "w+", newline="", encoding="utf-8", buffering=1) as temp,
        open("accel_raw.csv", "w+", newline="", encoding="utf-8", buffering=1) as accel,
    ):
        sensors = [
            Sensor(5123, ">Qfh", temp, ("timestamp_us", "temperature", "pressure")),
            Sensor(5124, ">Qiii", accel, ("timestamp_us", "x", "y", "z")),
        ]
        deadline = time.monotonic() + duration
        for sensor in sensors:
            for _ in range(CONNECTIONS):
                thread = Thread(target=Requester(sensor, queue, deadline))
                thread.start()
                threads.append(thread)

        active = len(threads)
        while active:
            item = queue.get()
            if item is None:
                active -= 1
            else:
                sensor, packet = item
                sensor.record(packet)

        for thread in threads:
            thread.join()

        for number, (sensor, source, filename) in enumerate([
            (sensors[0], temp, "temp_pressure.csv"),
            (sensors[1], accel, "accel.csv"),
        ], 1):
            source.seek(0)
            with open(filename, "w", newline="", encoding="utf-8") as output:
                saved = filter_measurements(source, output)
            print(f"server{number}: received={sensor.received}, valid={sensor.valid}, saved={saved}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Сбор показаний двух датчиков")
    parser.add_argument("--duration", type=float, default=60, help="время сбора в секундах (по умолчанию 60)")
    args = parser.parse_args()
    if not math.isfinite(args.duration) or args.duration < 0:
        parser.error("--duration должно быть конечным неотрицательным числом")
    collect(args.duration)
