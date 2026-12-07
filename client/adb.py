from __future__ import annotations

import subprocess
from typing import Callable

import cv2
import numpy as np

from client.errors import DeviceOfflineError
from client.models import Frame

AdbRunner = Callable[[list[str]], bytes]


def _default_runner(args: list[str]) -> bytes:
    try:
        proc = subprocess.run(
            ["adb", *args], capture_output=True, check=False, timeout=30
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise DeviceOfflineError(str(exc)) from exc
    if proc.returncode != 0:
        raise DeviceOfflineError(proc.stderr.decode("utf-8", "ignore"))
    return proc.stdout


class AdbCapture:
    def __init__(self, serial: str, runner: AdbRunner | None = None) -> None:
        self.serial = serial
        self._run = runner or _default_runner

    def _device(self, *args: str) -> bytes:
        return self._run(["-s", self.serial, *args])

    def screenshot(self) -> Frame:
        raw = self._device("exec-out", "screencap", "-p")
        arr = np.frombuffer(raw, dtype=np.uint8)
        image = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if image is None:
            raise DeviceOfflineError("截图解码失败")
        h, w = image.shape[:2]
        return Frame(image=image, width=w, height=h)

    def tap(self, x: int, y: int) -> None:
        self._device("shell", "input", "tap", str(x), str(y))

    def swipe(self, x1: int, y1: int, x2: int, y2: int, duration_ms: int) -> None:
        self._device(
            "shell", "input", "swipe",
            str(x1), str(y1), str(x2), str(y2), str(duration_ms),
        )
