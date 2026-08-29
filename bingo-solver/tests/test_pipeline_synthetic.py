"""End-to-end test of the real computer-vision pipeline (detection + OCR)
against procedurally generated bingo cards, standing in for a camera frame.
Skipped automatically if the `tesseract` binary isn't installed.
"""
import shutil

import pytest

from bingo_solver import synthetic
from bingo_solver.bingo import patterns
from bingo_solver.bingo.caller import CallEngine
from bingo_solver.boards.board import letter_for_number
from bingo_solver.boards.tracker import BoardTracker
from bingo_solver.camera.simulated_camera import SimulatedCamera
from bingo_solver.vision.board_detector import BoardDetector
from bingo_solver.vision.grid_reader import GridReader

pytestmark = pytest.mark.skipif(
    shutil.which("tesseract") is None, reason="tesseract binary not installed"
)


def test_detector_finds_every_card_in_a_multi_card_frame():
    deck = synthetic.generate_deck(num_boards=4, boards_per_frame=4, seed=1)
    frame = deck.frames[0]
    regions = BoardDetector().detect(frame)
    assert len(regions) == 4


def test_grid_reader_recovers_most_numbers_correctly():
    deck = synthetic.generate_deck(num_boards=1, boards_per_frame=1, seed=2, cell_size=120)
    frame = deck.frames[0]
    region = BoardDetector().detect(frame)[0]
    grid = GridReader().read_grid(region.image)
    assert grid is not None

    truth = deck.grids[0]
    correct = sum(
        1
        for r in range(5)
        for c in range(5)
        if grid[r][c] == truth[r][c]
    )
    # OCR on rendered (non-photographed) text should be close to perfect;
    # leave slack for the occasional misread digit.
    assert correct >= 23


def test_grid_reader_ignores_header_band_and_serial_number():
    """Real bingo cards print a colored title band + a serial/catalog
    number above the 5x5 grid (not just bare numbers on a blank card) —
    the detector's grid-line extraction must crop past that."""
    deck = synthetic.generate_deck(num_boards=1, boards_per_frame=1, seed=4, cell_size=120, header=True)
    frame = deck.frames[0]
    regions = BoardDetector().detect(frame)
    assert len(regions) == 1
    grid = GridReader().read_grid(regions[0].image)
    assert grid is not None

    truth = deck.grids[0]
    correct = sum(1 for r in range(5) for c in range(5) if grid[r][c] == truth[r][c])
    assert correct >= 23


def test_multi_card_frame_with_headers_detects_and_reads_every_card():
    deck = synthetic.generate_deck(num_boards=4, boards_per_frame=4, seed=5, cell_size=100, header=True)
    frame = deck.frames[0]
    regions = BoardDetector().detect(frame)
    assert len(regions) == 4
    reader = GridReader()
    readable = sum(1 for region in regions if reader.read_grid(region.image) is not None)
    assert readable == 4


def test_full_pipeline_multiple_boards_scan_and_call_to_bingo():
    camera = SimulatedCamera.from_synthetic(
        num_boards=6, boards_per_frame=3, seed=7, cell_size=110
    )
    tracker = BoardTracker(BoardDetector(), GridReader(), max_boards=50)
    call_engine = CallEngine(tracker, active_patterns=patterns.PATTERN_GROUPS["any-line"])

    while True:
        frame = camera.read()
        if frame is None:
            break
        tracker.scan_frame(frame)

    # Detection + legible OCR should register at least most of the 6 cards.
    assert len(tracker.boards) >= 4

    # Call the true first row of one known card to force a deterministic win,
    # verifying that calls propagate to the OCR'd (not ground-truth) grid.
    board = next(iter(tracker.boards.values()))
    row0_numbers = [n for n in board.grid[0] if n is not None]
    won = False
    for number in row0_numbers:
        events = call_engine.call(f"{letter_for_number(number)}{number}")
        if any(e.board_id == board.board_id for e in events):
            won = True
    assert won, "expected completing board's own first row to trigger a bingo event"


def test_rescanning_same_frame_does_not_duplicate_boards():
    camera = SimulatedCamera.from_synthetic(num_boards=2, boards_per_frame=2, seed=3)
    tracker = BoardTracker(BoardDetector(), GridReader(), max_boards=50)
    frame = camera.read()
    first = tracker.scan_frame(frame)
    second = tracker.scan_frame(frame)
    assert len(first.new_boards) == len(tracker.boards)
    assert len(second.new_boards) == 0
    assert len(second.updated_boards) == len(tracker.boards)
