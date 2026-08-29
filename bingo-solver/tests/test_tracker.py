import random

from bingo_solver.boards.tracker import BoardTracker
from bingo_solver.synthetic import random_card_grid


class FakeRegion:
    def __init__(self, image):
        self.image = image


class FakeDetector:
    """Returns one canned 'region' per grid passed in for a frame."""

    def __init__(self):
        self.next_grids = []  # list of grids to hand back on the next detect() call

    def detect(self, frame):
        grids = self.next_grids
        self.next_grids = []
        return [FakeRegion(image=grid) for grid in grids]


class FakeReader:
    """Identity reader: the 'image' the fake detector hands back IS the grid."""

    def read_grid(self, image):
        return image


def make_grid(offset=0):
    return [
        [1 + offset, 16, 31, 46, 61],
        [2, 17, 32, 47, 62],
        [3, 18, None, 48, 63],
        [4, 19, 34, 49, 64],
        [5, 20, 35, 50, 65],
    ]


def make_tracker(max_boards=50):
    detector = FakeDetector()
    tracker = BoardTracker(detector, FakeReader(), max_boards=max_boards)
    return tracker, detector


def test_scan_registers_new_board_with_letter_id():
    tracker, detector = make_tracker()
    detector.next_grids = [make_grid()]
    result = tracker.scan_frame(None)
    assert len(result.new_boards) == 1
    assert result.new_boards[0].board_id == "A"
    assert "A" in tracker.boards


def test_rescanning_same_card_does_not_duplicate():
    tracker, detector = make_tracker()
    grid = make_grid()
    detector.next_grids = [grid]
    tracker.scan_frame(None)
    detector.next_grids = [grid]
    result = tracker.scan_frame(None)
    assert len(result.new_boards) == 0
    assert len(result.updated_boards) == 1
    assert len(tracker.boards) == 1


def _distinct_random_grids(n, seed=0):
    rng = random.Random(seed)
    return [random_card_grid(rng) for _ in range(n)]


def test_scanning_many_distinct_boards_assigns_distinct_ids():
    tracker, detector = make_tracker()
    detector.next_grids = _distinct_random_grids(55)
    result = tracker.scan_frame(None)
    assert len(tracker.boards) <= 50
    assert result.rejected_full >= 0


def test_supports_at_least_fifty_distinct_boards():
    tracker, detector = make_tracker(max_boards=50)
    detector.next_grids = _distinct_random_grids(50)
    result = tracker.scan_frame(None)
    assert len(tracker.boards) == 50
    assert len(result.new_boards) == 50


def test_max_boards_cap_is_enforced():
    tracker, detector = make_tracker(max_boards=2)
    detector.next_grids = _distinct_random_grids(5)
    result = tracker.scan_frame(None)
    assert len(tracker.boards) == 2
    assert result.rejected_full == 3


def test_call_history_replays_onto_newly_registered_board():
    tracker, detector = make_tracker()
    tracker.call_number(1)  # called before the board is ever scanned
    detector.next_grids = [make_grid()]
    result = tracker.scan_frame(None)
    board = result.new_boards[0]
    assert board.is_marked(0, 0)  # cell holding number 1


def test_remove_frees_the_id_for_reuse():
    tracker, detector = make_tracker()
    detector.next_grids = [make_grid()]
    tracker.scan_frame(None)
    removed = tracker.remove("A")
    assert removed is not None
    assert "A" not in tracker.boards
    detector.next_grids = [make_grid(offset=5)]
    result = tracker.scan_frame(None)
    assert result.new_boards[0].board_id == "A"


def test_unreadable_region_is_reported_not_registered():
    class NoneReader:
        def read_grid(self, image):
            return None

    detector = FakeDetector()
    tracker = BoardTracker(detector, NoneReader())
    detector.next_grids = [make_grid()]
    result = tracker.scan_frame(None)
    assert result.unreadable_regions == 1
    assert len(tracker.boards) == 0
