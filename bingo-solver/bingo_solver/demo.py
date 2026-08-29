"""Non-interactive smoke-test / demo of the full pipeline using a simulated
camera: generates synthetic cards, "scans" them a few at a time, then calls
numbers until one of the cards bingos.

Run with:  python -m bingo_solver.demo
"""
from __future__ import annotations

from .bingo import patterns
from .bingo.caller import CallEngine
from .boards.board import letter_for_number
from .boards.tracker import BoardTracker
from .camera.simulated_camera import SimulatedCamera
from .cli import format_board
from .notify.notifier import Notifier
from .vision.board_detector import BoardDetector
from .vision.grid_reader import GridReader


def run(num_boards: int = 8, boards_per_frame: int = 3, seed: int = 42) -> None:
    camera = SimulatedCamera.from_synthetic(
        num_boards=num_boards, boards_per_frame=boards_per_frame, seed=seed, header=True
    )
    tracker = BoardTracker(BoardDetector(), GridReader(), max_boards=50)
    call_engine = CallEngine(tracker, active_patterns=patterns.PATTERN_GROUPS["any-line"])
    notifier = Notifier(use_desktop=False)

    print(f"Simulated camera holds {len(camera.ground_truth_grids)} card(s) across "
          f"{camera.frame_count} frame(s) (up to {boards_per_frame} card(s) per frame).\n")

    frame_no = 0
    while True:
        frame = camera.read()
        if frame is None:
            break
        frame_no += 1
        result = tracker.scan_frame(frame)
        print(f"Frame {frame_no}: +{len(result.new_boards)} new, "
              f"{len(result.updated_boards)} re-seen, {result.unreadable_regions} unreadable")

    print(f"\nTracking {len(tracker.boards)} board(s) total: "
          f"{', '.join(sorted(tracker.boards, key=lambda x: (len(x), x)))}\n")

    if not tracker.boards:
        print("No boards were detected — nothing to call.")
        return

    # Call numbers off a random-but-deterministic 1..75 order until someone bingos.
    import random

    rng = random.Random(seed)
    call_order = list(range(1, 76))
    rng.shuffle(call_order)

    for number in call_order:
        code = f"{letter_for_number(number)}{number}"
        events = call_engine.call(code)
        print(f"Called {code}")
        for event in events:
            notifier.bingo(event.board_id, event.pattern_name)
            board = tracker.boards[event.board_id]
            print(format_board(board))
            print("\nDemo complete: bingo found.")
            return

    print("Ran through all 75 numbers without a bingo (unexpected for 8 cards).")


if __name__ == "__main__":
    run()
