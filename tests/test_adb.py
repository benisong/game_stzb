import subprocess

import numpy as np
import pytest

from client.adb import AdbCapture, _default_runner
from client.errors import DeviceOfflineError

PNG_1x1 = bytes.fromhex(
    "89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c489"
    "0000000a49444154081d63000100000500018a6dbc200000000049454e44ae426082"
)


class FakeRunner:
    def __init__(self, out: bytes = PNG_1x1, fail: bool = False) -> None:
        self.out = out
        self.fail = fail
        self.calls: list[list[str]] = []

    def __call__(self, args: list[str]) -> bytes:
        self.calls.append(args)
        if self.fail:
            raise DeviceOfflineError("offline")
        return self.out


def test_screenshot_decodes_png():
    runner = FakeRunner()
    cap = AdbCapture("127.0.0.1:16384", runner=runner)
    frame = cap.screenshot()
    assert frame.width == 1
    assert frame.height == 1
    assert isinstance(frame.image, np.ndarray)
    assert runner.calls[0] == ["-s", "127.0.0.1:16384", "exec-out", "screencap", "-p"]


def test_tap_builds_input_command():
    runner = FakeRunner()
    cap = AdbCapture("127.0.0.1:16384", runner=runner)
    cap.tap(100, 200)
    assert runner.calls[-1] == [
        "-s", "127.0.0.1:16384", "shell", "input", "tap", "100", "200",
    ]


def test_swipe_builds_input_command_with_duration():
    runner = FakeRunner()
    cap = AdbCapture("127.0.0.1:16384", runner=runner)
    cap.swipe(1, 2, 3, 4, 250)
    assert runner.calls[-1] == [
        "-s", "127.0.0.1:16384", "shell", "input", "swipe", "1", "2", "3", "4", "250",
    ]


def test_offline_raises():
    runner = FakeRunner(fail=True)
    cap = AdbCapture("127.0.0.1:16384", runner=runner)
    with pytest.raises(DeviceOfflineError):
        cap.screenshot()


class _Proc:
    def __init__(self, returncode: int, stdout: bytes = b"", stderr: bytes = b"") -> None:
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr


def test_default_runner_returns_stdout(monkeypatch):
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: _Proc(0, b"out"))
    assert _default_runner(["-s", "x", "shell"]) == b"out"


def test_default_runner_nonzero_raises(monkeypatch):
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: _Proc(1, b"", b"err"))
    with pytest.raises(DeviceOfflineError, match="err"):
        _default_runner([])


def test_default_runner_oserror_raises(monkeypatch):
    def boom(*a, **k):
        raise OSError("no adb")

    monkeypatch.setattr(subprocess, "run", boom)
    with pytest.raises(DeviceOfflineError):
        _default_runner([])


def test_default_runner_timeout_raises(monkeypatch):
    def boom(*a, **k):
        raise subprocess.TimeoutExpired("adb", 1)

    monkeypatch.setattr(subprocess, "run", boom)
    with pytest.raises(DeviceOfflineError):
        _default_runner([])


def test_screenshot_bad_png_raises():
    runner = FakeRunner(out=b"not a png")
    cap = AdbCapture("127.0.0.1:16384", runner=runner)
    with pytest.raises(DeviceOfflineError):
        cap.screenshot()
