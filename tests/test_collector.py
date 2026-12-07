from client.collector import Collector
from client.models import MatchResult, RawRecord, TextResult, Knowledge
from client.templates import BoardTemplate, EndMarker, ScrollSpec


def _template() -> BoardTemplate:
    return BoardTemplate(
        board="attack", fields={}, icon_regions={},
        end_marker=EndMarker((0, 0, 1, 1), "end.png", 0.9),
        scroll=ScrollSpec(0.5, 0.8, 0.3, 200),
    )


def _raw(defender: str) -> RawRecord:
    return RawRecord(
        board="attack",
        fields={
            "attacker": TextResult("张三", 0.9),
            "defender": TextResult(defender, 0.95),
            "alliance": TextResult("同盟", 0.9),
            "coord": TextResult("(1,2)", 0.9),
            "general_1": TextResult("甲", 0.9),
            "general_2": TextResult("乙", 0.9),
            "general_3": TextResult("丙", 0.9),
            "skill_1": TextResult("战法1", 0.9),
            "skill_2": TextResult("战法2", 0.9),
            "occurred_at": TextResult("2026-12-05", 0.9),
            "result": TextResult("胜", 0.9),
            "casualties": TextResult("100", 0.9),
        },
        icons={
            "troop_1": MatchResult("骑", 0.9),
            "troop_2": MatchResult("步", 0.9),
            "troop_3": MatchResult("弓", 0.9),
        },
        card_image=None,
    )


class FakeNav:
    def __init__(self, ends):
        self.ends = list(ends)
        self.advanced = 0

    def set_template(self, t):
        pass

    def open_board(self, board):
        pass

    def advance(self):
        self.advanced += 1

    def at_end(self):
        return self.ends.pop(0) if self.ends else True


class FakeCards:
    def __init__(self, boxes):
        self.boxes = boxes

    def __call__(self, image):
        return self.boxes


class FakeScorer:
    def score(self, record):
        return 0.95


class FakeQueue:
    def __init__(self):
        self.items = []

    def enqueue(self, r):
        self.items.append(r)


def _build(ends, scorer):
    from tests.fakes import FakeCapture, FakeDictionary
    raw = _raw("李四")
    queue = FakeQueue()
    collector = Collector(
        capture=FakeCapture(),
        navigator=FakeNav(ends),
        cards=FakeCards([(0, 0, 100, 50)]),
        parser=type("P", (), {"parse": lambda self, f, t: raw})(),
        dictionary=FakeDictionary(),
        scorer=scorer,
        queue=queue,
        template=_template(),
        threshold=0.75,
        max_cards=10,
        sleeper=lambda ms: None,
    )
    return collector, queue


def test_collect_stops_at_end_and_returns_records():
    collector, _queue = _build([False, True], FakeScorer())
    records = collector.collect("attack")
    assert len(records) == 2
    assert records[0].defender == "李四"
    assert records[0].low_confidence is False


def test_low_confidence_records_are_enqueued():
    class LowScorer:
        def score(self, record):
            return 0.1

    collector, queue = _build([True], LowScorer())
    collector.collect("attack")
    assert len(queue.items) == 1


def test_parser_receives_cropped_card_frame():
    from tests.fakes import FakeCapture, FakeDictionary

    class RecordingParser:
        def __init__(self):
            self.sizes = []

        def parse(self, frame, template):
            self.sizes.append((frame.width, frame.height))
            return _raw("李四")

    parser = RecordingParser()
    collector = Collector(
        capture=FakeCapture(),
        navigator=FakeNav([True]),
        cards=FakeCards([(10, 20, 100, 50)]),
        parser=parser,
        dictionary=FakeDictionary(),
        scorer=FakeScorer(),
        queue=FakeQueue(),
        template=_template(),
        threshold=0.75,
        max_cards=10,
        sleeper=lambda ms: None,
    )
    collector.collect("attack")
    assert parser.sizes == [(100, 50)]


def test_jitter_is_applied_in_seconds():
    from tests.fakes import FakeCapture, FakeDictionary

    calls = []
    collector = Collector(
        capture=FakeCapture(),
        navigator=FakeNav([True]),
        cards=FakeCards([(0, 0, 100, 50)]),
        parser=type("P", (), {"parse": lambda self, f, t: _raw("李四")})(),
        dictionary=FakeDictionary(),
        scorer=FakeScorer(),
        queue=FakeQueue(),
        template=_template(),
        threshold=0.75,
        max_cards=10,
        sleeper=calls.append,
        jitter_ms=(80, 260),
    )
    collector.collect("attack")
    assert len(calls) == 1
    assert 0.08 <= calls[0] <= 0.26
