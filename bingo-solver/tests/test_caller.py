import pytest

from bingo_solver.bingo import patterns
from bingo_solver.bingo.caller import CallEngine
from bingo_solver.boards.tracker import BoardTracker


class FakeDetector:
    def detect(self, frame):
        return []


class FakeReader:
    def read_grid(self, image):
        return None


def winning_row_grid():
    # Row 0 fully populated; the rest doesn't matter for this test.
    return [
        [1, 16, 31, 46, 61],
        [2, 17, 32, 47, 62],
        [3, 18, None, 48, 63],
        [4, 19, 34, 49, 64],
        [5, 20, 35, 50, 65],
    ]


def make_engine():
    tracker = BoardTracker(FakeDetector(), FakeReader())
    tracker.boards["A"] = _direct_board("A")
    engine = CallEngine(tracker, active_patterns=patterns.PATTERN_GROUPS["any-line"])
    return engine, tracker


def _direct_board(board_id):
    from bingo_solver.boards.board import Board

    return Board(board_id=board_id, grid=winning_row_grid(), fingerprint=frozenset())


def test_call_marks_number_across_boards():
    engine, tracker = make_engine()
    engine.call("B1")
    assert tracker.boards["A"].is_marked(0, 0)


def test_call_rejects_malformed_input():
    engine, _ = make_engine()
    with pytest.raises(ValueError):
        engine.call("not-a-call")


def test_completing_a_row_triggers_bingo_event_once():
    engine, tracker = make_engine()
    for code in ["B1", "I16", "G46", "O61"]:  # N is the free space
        events = engine.call(code)
        assert events == []
    events = engine.call("N31")
    assert len(events) == 1
    assert events[0].board_id == "A"
    assert events[0].pattern_name == "row-1"
    # Calling further numbers must not re-announce the same win.
    events_again = engine.call("N32")
    assert events_again == []


def test_set_pattern_group_switches_active_patterns_and_resets_announcements():
    engine, tracker = make_engine()
    engine.set_pattern_group("blackout")
    assert engine.active_patterns == ["blackout"]
    with pytest.raises(ValueError):
        engine.set_pattern_group("not-a-real-group")


def test_forget_board_clears_its_announcement_history():
    engine, tracker = make_engine()
    for code in ["B1", "I16", "G46", "O61", "N31"]:
        engine.call(code)
    engine.forget_board("A")
    # Re-adding a board with the identical grid/marks should be able to re-announce.
    tracker.boards["A"] = _direct_board("A")
    for code in ["B1", "I16", "G46", "O61"]:
        engine.call(code)
    events = engine.call("N31")
    assert len(events) == 1
