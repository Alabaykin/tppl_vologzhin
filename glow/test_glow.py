import errno
import os
import runpy
import subprocess
import sys
import tempfile
import unittest
from contextlib import contextmanager, redirect_stderr, redirect_stdout
from io import BytesIO, StringIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import device
from language import MAX_WAIT_MS, GlowError, compile_program, tokenize
from main import Led, main, make_frame, play


class LanguageTests(unittest.TestCase):
    def test_tokens_and_positions(self):
        source = "leds 2; // Note\r\nset all color #A1b2C3;\rwait 500ms;"
        tokens = list(tokenize(source))
        self.assertEqual(
            [token.kind for token in tokens],
            ["leds", "integer", ";", "set", "all", "color", "rgb", ";",
             "wait", "integer", "ms", ";", "EOF"],
        )
        self.assertEqual((tokens[6].text, tokens[6].line, tokens[6].column), ("#A1b2C3", 2, 15))
        self.assertEqual((tokens[10].line, tokens[10].column), (3, 9))

    def test_invalid_lexemes(self):
        for lexeme in ["#CCDDE", "#0000000", "#00000Z", "ON", "-"]:
            with self.subTest(lexeme=lexeme), self.assertRaisesRegex(GlowError, "Строка 2, столбец 1"):
                compile_program("leds 1;\n" + lexeme)

    def test_syntax_errors(self):
        cases = {
            "": r"Строка 1, столбец 1: ожидалось leds",
            "leds 2;\nset 0 color color;": r"Строка 2, столбец 13",
            "leds 1;\nwait 50 ms": r"Строка 2, столбец 11: ожидалось ;",
            "leds 1;\nrepeat 2 {\n": r"Строка 3, столбец 1: незакрытый блок",
            "leds 1;\nrepeat 2 {};": r"Строка 2, столбец 12",
            "leds 1; }": r"Строка 1, столбец 9",
        }
        for source, diagnostic in cases.items():
            with self.subTest(source=source), self.assertRaisesRegex(GlowError, diagnostic):
                compile_program(source)

    def test_collects_semantic_errors_in_repeat_zero(self):
        with self.assertRaises(GlowError) as raised:
            compile_program("leds 3;\nrepeat 0 { set 5 brightness 150%; }")
        errors = str(raised.exception).splitlines()
        self.assertEqual(len(errors), 2)
        self.assertIn("индекс светодиода 5 вне диапазона 0..2", errors[0])
        self.assertIn("яркость 150% вне диапазона 0-100%", errors[1])

    def test_ranges(self):
        compile_program(f"leds 9; wait {MAX_WAIT_MS}ms; set 8 brightness 0%; wait 0s;")
        for source, diagnostic in [
            ("leds 0;", "должно быть положительным"),
            ("leds 9; on 9;", "индекс светодиода 9 вне диапазона 0..8"),
            (f"leds 1; wait {MAX_WAIT_MS + 1}ms;", "длительность больше"),
            (f"leds 1; wait {MAX_WAIT_MS // 1000 + 1}s;", "длительность больше"),
        ]:
            with self.subTest(source=source), self.assertRaisesRegex(GlowError, diagnostic):
                compile_program(source)


class CliTests(unittest.TestCase):
    def invoke(self, contents, *args):
        output, errors = StringIO(), StringIO()
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "test.glow"
            if contents is not None:
                source.write_bytes(contents)
            with redirect_stdout(output), redirect_stderr(errors):
                status = main([str(source), *args])
        return status, output.getvalue(), errors.getvalue()

    def test_nested_repeats_time_and_led_state(self):
        code = b"""leds 2;
        set all color #ab1234;
        set 0 brightness 25%;
        repeat 0 { wait 10s; on all; }
        repeat 25 {}
        repeat 2 {
            repeat 2 { on all; wait 250ms; off all; }
            wait 1 s;
        }
        on 0;
        """
        status, stdout, stderr = self.invoke(code)
        self.assertEqual((status, stderr), (0, ""))
        trace = stdout.splitlines()
        self.assertEqual(trace[:2], [
            "0ms: LED 0 off, color #000000, brightness 100%",
            "0ms: LED 1 off, color #000000, brightness 100%",
        ])
        self.assertIn("250ms: LED 0 off, color #AB1234, brightness 25%", trace)
        self.assertIn("250ms: LED 1 on, color #AB1234, brightness 100%", trace)
        self.assertIn("1500ms: LED 0 on, color #AB1234, brightness 25%", trace)
        self.assertIn("1500ms: LED 1 on, color #AB1234, brightness 100%", trace)
        self.assertEqual(trace[-2:], [
            "3000ms: LED 0 on, color #AB1234, brightness 25%",
            "Время завершения программы: 3000ms",
        ])

    def test_errors_use_stderr(self):
        for contents in [None, b"\xff", b"leds 1; on 5;"]:
            with self.subTest(contents=contents):
                status, stdout, stderr = self.invoke(contents)
                self.assertEqual((status, stdout), (1, ""))
                self.assertTrue(stderr)

    def test_dispatches_to_device_after_validation(self):
        @contextmanager
        def fake_device(path, baud):
            self.assertEqual((path, baud), ("fake", 9600))
            yield "fake port"

        with patch("main.open_device", fake_device), patch("main.play") as playback:
            self.assertEqual(
                self.invoke(b"leds 9; on 8;", "--port", "fake", "--baud", "9600"),
                (0, "", ""),
            )
            self.assertEqual(playback.call_args.args[1], "fake port")
            playback.reset_mock()
            status, stdout, stderr = self.invoke(b"leds 9; on 9;", "--port", "fake")
            self.assertEqual((status, stdout), (1, ""))
            self.assertIn("индекс светодиода 9 вне диапазона 0..8", stderr)
            playback.assert_not_called()

    def test_script(self):
        directory = Path(__file__).resolve().parent
        result = subprocess.run(
            [sys.executable, "-B", "main.py", "example.glow"],
            cwd=directory, capture_output=True, check=True,
        )
        self.assertTrue(result.stdout.rstrip().endswith(b"3000ms"))


class DeviceTests(unittest.TestCase):
    def test_complete_frame_with_effective_colors(self):
        frame = make_frame([Led(True, "#FF0100", 50), Led(False, "#FFFFFF", 100)])
        self.assertEqual(frame, b"F800100" + b"000000" * 7 + b"\n")
        self.assertEqual(len(frame), 50)

    def test_playback_frame_includes_ninth_led(self):
        program = compile_program("leds 9; set 8 color #FF0000; on 8;")
        with patch("main.send_frame") as send:
            play(program, "test-port")
        send.assert_called_with("test-port", b"F" + b"000000" * 8 + b"FF0000\n", first_frame=False)

    def test_playback_frames_and_delays(self):
        program = compile_program("leds 2; set all color #FF0000; on all; wait 5ms; off 0; wait 1s;")
        events = []
        with patch("main.send_frame", side_effect=lambda port, frame, **kwargs: events.append(frame)):
            self.assertEqual(play(program, object(), events.append), 1005)
        self.assertEqual(events, [
            b"F" + b"000000" * 8 + b"\n",
            b"F" + b"000000" * 8 + b"\n",
            b"FFF0000FF0000" + b"000000" * 6 + b"\n",
            0.005,
            b"F000000FF0000" + b"000000" * 6 + b"\n",
            1.0,
        ])

    def test_protocol_responses(self):
        for reply, error in [
            (b"OK\n", None),
            (b"OK\r\n", None),
            (b"READY\nOK\n", None),
            (b"READY\r\nERR\r\n", "отклонило кадр"),
            (b"ERR\n", "отклонило кадр"),
            (b"BAD\n", "Неожиданный ответ"),
            (b"X" * 16, "Слишком длинный ответ"),
            (b"", "Порт закрыт"),
        ]:
            with self.subTest(reply=reply):
                port = Mock()
                port.write.side_effect = len
                port.read.side_effect = BytesIO(reply).read
                with patch("device.select.select", return_value=([port], [], [])):
                    if error:
                        with self.assertRaisesRegex(OSError, error):
                            device.send_frame(port, b"F000000\n")
                    else:
                        device.send_frame(port, b"F000000\n")

    def test_startup_before_first_write(self):
        port = Mock()
        port.read.side_effect = [b"\xff" * 100 + b"\nREA", b"DY\r\n"]
        with patch("device.select.select", return_value=([port], [], [])):
            device.wait_for_startup(port)
            port.write.assert_not_called()
            port.write.side_effect = len
            port.read.side_effect = BytesIO(b" OK \r\n").read
            device.send_frame(port, b"F000000\n", first_frame=True)
            port.write.assert_called_once()

    def test_startup_without_ready_has_one_deadline(self):
        port = Mock()
        port.read.return_value = b"booting\n"
        with patch("device.select.select", return_value=([port], [], [])), patch(
            "device.time.monotonic", side_effect=[0, 1, 2]
        ):
            device.wait_for_startup(port)
        port.read.assert_called_once()

    def test_playback_skips_startup_lines_only_for_first_frame(self):
        program = compile_program("leds 1; on 0;")
        startup = b"\xff\xfe\r\n" + b"boot message " * 8 + b"\nREADY\r\n"
        for responses, error in [
            (b"OK\r\nOK\n", None),
            (b"OK\nBAD\n", "Неожиданный ответ"),
            (b"ERR\n", "отклонило кадр"),
        ]:
            with self.subTest(responses=responses):
                port = Mock()
                port.write.side_effect = len
                port.read.side_effect = BytesIO(startup + responses).read
                with patch("device.select.select", return_value=([port], [], [])):
                    if error:
                        with self.assertRaisesRegex(OSError, error):
                            play(program, port)
                    else:
                        self.assertEqual(play(program, port), 0)
                        self.assertEqual(port.write.call_count, 2)

    def test_supplied_simulator_protocol(self):
        frame = make_frame([Led(True, "#FF0000", 100)])
        nine_led_frame = make_frame([Led()] * 9)
        input_bytes = BytesIO(frame + b"X" + frame[1:] + nine_led_frame)
        output_bytes = BytesIO()

        def read(size):
            char = input_bytes.read(size)
            if not char:
                raise KeyboardInterrupt
            return char

        serial_port = Mock()
        serial_port.read.side_effect = read
        serial_port.write.side_effect = output_bytes.write
        serial = SimpleNamespace(Serial=Mock(return_value=serial_port), SerialException=OSError)
        simulator = Path(__file__).with_name("simulator.py")
        with patch.dict(sys.modules, {"serial": serial}), patch.object(
            sys, "argv", [str(simulator), "test-port"]
        ), redirect_stdout(StringIO()):
            runpy.run_path(str(simulator), run_name="__main__")

        serial.Serial.assert_called_once_with(port="test-port", baudrate=115200, timeout=0.1)
        self.assertEqual(output_bytes.getvalue(), b"READY\nOK\nERR\nERR\n")
        output_bytes.seek(0)
        interpreter_port = Mock()
        interpreter_port.write.side_effect = len
        interpreter_port.read.side_effect = output_bytes.read
        with patch("device.select.select", return_value=([interpreter_port], [], [])):
            device.send_frame(interpreter_port, frame)
            with self.assertRaisesRegex(OSError, "отклонило кадр"):
                device.send_frame(interpreter_port, b"X" + frame[1:])
            with self.assertRaisesRegex(OSError, "отклонило кадр"):
                device.send_frame(interpreter_port, nine_led_frame)

    def test_timeout_and_write_failure(self):
        port = Mock()
        port.write.side_effect = [2, 3]
        with patch("device.select.select", return_value=([], [], [])):
            with self.assertRaisesRegex(OSError, "не ответило"):
                device.send_frame(port, b"12345")
        self.assertEqual(bytes(port.write.call_args.args[0]), b"345")
        port.write.side_effect = OSError(errno.EIO, "write error")
        with self.assertRaises(OSError):
            device.send_frame(port, b"12345")
        port.write.side_effect = None
        port.write.return_value = 0
        with self.assertRaisesRegex(OSError, "записать кадр"):
            device.send_frame(port, b"12345")

    @unittest.skipUnless(os.name == "posix", "требуется виртуальный терминал POSIX")
    def test_port_with_pty(self):
        import pty
        import threading

        peer, endpoint = pty.openpty()
        self.addCleanup(os.close, peer)
        self.addCleanup(os.close, endpoint)
        frames = []

        def reply():
            with os.fdopen(os.dup(peer), "rb", buffering=0) as channel:
                frames.append(channel.readline())
                os.write(peer, b"OK\n")

        with device.open_device(os.ttyname(endpoint), 115200) as port:
            worker = threading.Thread(target=reply, daemon=True)
            worker.start()
            frame = make_frame([Led(True, "#FF0000", 100)])
            device.send_frame(port, frame)
            worker.join(timeout=2)
        self.assertEqual(frames, [frame])

    @unittest.skipIf(os.name == "posix", "проверка неподдерживаемой платформы")
    def test_windows_port_diagnostic(self):
        with self.assertRaisesRegex(OSError, "требует POSIX-порта"):
            with device.open_device("COM3", 115200):
                self.fail("порт открылся")
