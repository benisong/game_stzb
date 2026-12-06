import numpy as np

from client.ocr import PaddleOcrEngine


class FakePaddle:
    def __init__(self, result):
        self.result = result
        self.seen = None

    def ocr(self, image, cls=True):
        self.seen = image
        return self.result


def test_empty_result_returns_zero_confidence():
    engine = PaddleOcrEngine(backend=FakePaddle([[]]))
    res = engine.recognize(np.zeros((10, 10, 3), dtype=np.uint8))
    assert res.text == ""
    assert res.confidence == 0.0


def test_joins_lines_and_averages_confidence():
    backend = FakePaddle([[[None, ("张三", 0.8)]], [[None, ("李四", 0.6)]]])
    engine = PaddleOcrEngine(backend=backend)
    res = engine.recognize(np.zeros((10, 10, 3), dtype=np.uint8))
    assert res.text == "张三李四"
    assert abs(res.confidence - 0.7) < 1e-6