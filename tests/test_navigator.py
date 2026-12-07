import numpy as np
from client.navigator import TapNavigator
from client.templates import BoardTemplate, EndMarker, ScrollSpec

TEMPLATE = BoardTemplate(
    board="attack",
    fields={},
    icon_regions={},
    end_marker=EndMarker(region=(0.4, 0.9, 0.2, 0.1), template="end.png", threshold=0.9),
    scroll=ScrollSpec(x=0.5, y1=0.8, y2=0.3, duration_ms=200),
)


class FakeCapture:
    def __init__(self):
        self.taps = []
        self.swipes = []
        self.shots = 0

    def screenshot(self):
        from client.models import Frame
        self.shots += 1
        return Frame(np.zeros((100, 100, 3), dtype=np.uint8), 100, 100)

    def tap(self, x, y):
        self.taps.append((x, y))

    def swipe(self, x1, y1, x2, y2, ms):
        self.swipes.append((x1, y1, x2, y2, ms))


class FakeEndDetector:
    def __init__(self, results):
        self.results = list(results)

    def is_end(self, frame, marker):
        return self.results.pop(0)


class RecordingSleeper:
    def __init__(self):
        self.calls = []

    def __call__(self, seconds):
        self.calls.append(seconds)


def test_open_board_taps_entries_in_order():
    cap = FakeCapture()
    sleeper = RecordingSleeper()
    nav = TapNavigator(
        cap, {"attack": [(10, 20), (30, 40)]}, FakeEndDetector([]), sleeper=sleeper
    )
    nav.open_board("attack")
    assert cap.taps == [(10, 20), (30, 40)]
    assert sleeper.calls == [0.4]


def test_advance_swipes_using_template():
    cap = FakeCapture()
    sleeper = RecordingSleeper()
    nav = TapNavigator(cap, {}, FakeEndDetector([]), sleeper=sleeper)
    nav.set_template(TEMPLATE)
    nav.advance()
    assert cap.swipes == [(50, 80, 50, 30, 200)]
    assert sleeper.calls == [0.5]


def test_at_end_delegates_to_detector():
    cap = FakeCapture()
    nav = TapNavigator(cap, {}, FakeEndDetector([False, True]), sleeper=lambda s: None)
    nav.set_template(TEMPLATE)
    assert nav.at_end() is False
    assert nav.at_end() is True


def test_at_end_takes_fresh_screenshot_after_advance():
    cap = FakeCapture()
    nav = TapNavigator(cap, {}, FakeEndDetector([True]), sleeper=lambda s: None)
    nav.set_template(TEMPLATE)
    nav.advance()
    assert cap.shots == 1
    nav.at_end()
    assert cap.shots == 2
