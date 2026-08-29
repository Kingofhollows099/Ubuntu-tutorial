"""Interactive shell tying camera capture, board tracking, and calling together."""
from __future__ import annotations

import argparse
import cmd
import sys

from .bingo import patterns
from .bingo.caller import CallEngine
from .boards.board import COLUMNS, letter_for_number
from .boards.tracker import BoardTracker
from .camera.live_camera import LiveCamera
from .camera.simulated_camera import SimulatedCamera
from .notify.notifier import Notifier
from .vision.board_detector import BoardDetector
from .vision.grid_reader import GridReader


def format_board(board) -> str:
    lines = [" ".join(f"{c:^4}" for c in COLUMNS)]
    for r, row in enumerate(board.grid):
        cells = []
        for c, value in enumerate(row):
            text = "FREE" if value is None else str(value)
            marked = board.is_marked(r, c)
            cells.append(f"[{text:>4}]" if marked else f" {text:>4} ")
        lines.append(" ".join(cells))
    return "\n".join(lines)


class BingoShell(cmd.Cmd):
    intro = (
        "Bingo Solver — camera-driven multi-board tracker.\n"
        "Type 'scan' to capture/register boards, 'call B7' to mark a number, "
        "'help' for all commands.\n"
    )
    prompt = "bingo> "

    def __init__(self, camera, tracker: BoardTracker, call_engine: CallEngine, notifier: Notifier):
        super().__init__()
        self.camera = camera
        self.tracker = tracker
        self.call_engine = call_engine
        self.notifier = notifier

    # -- scanning -----------------------------------------------------
    def do_scan(self, arg: str) -> None:
        "Capture a frame from the camera and detect/register bingo boards: scan"
        frame = self.camera.read()
        if frame is None:
            print("No frame available from camera (feed exhausted or device error).")
            return
        result = self.tracker.scan_frame(frame)
        for board in result.new_boards:
            print(f"[+] Registered new board {board.board_id}")
        for board in result.updated_boards:
            print(f"[=] Board {board.board_id} re-seen (already tracked)")
        if result.unreadable_regions:
            print(f"[!] {result.unreadable_regions} region(s) detected but couldn't be read reliably")
        if result.rejected_full:
            print(f"[!] {result.rejected_full} board(s) ignored: at capacity ({self.tracker.max_boards})")
        if not any([result.new_boards, result.updated_boards, result.unreadable_regions, result.rejected_full]):
            print("No bingo boards detected in this frame.")
        print(f"Tracking {len(self.tracker.boards)}/{self.tracker.max_boards} board(s) total.")

    def do_scanall(self, arg: str) -> None:
        "Repeatedly scan until the camera feed is exhausted: scanall"
        scanned_any = False
        while True:
            frame = self.camera.read()
            if frame is None:
                break
            scanned_any = True
            result = self.tracker.scan_frame(frame)
            for board in result.new_boards:
                print(f"[+] Registered new board {board.board_id}")
        if not scanned_any:
            print("No frames available from camera.")
        print(f"Tracking {len(self.tracker.boards)}/{self.tracker.max_boards} board(s) total.")

    # -- calling --------------------------------------------------------
    def do_call(self, arg: str) -> None:
        "Call a bingo number: call B7"
        if not arg.strip():
            print("Usage: call <LETTER><NUMBER>, e.g. call B7")
            return
        try:
            events = self.call_engine.call(arg)
        except ValueError as exc:
            print(f"Invalid call: {exc}")
            return
        print(f"Called {arg.strip().upper()}  ({len(self.tracker.boards)} board(s) checked)")
        for event in events:
            self.notifier.bingo(event.board_id, event.pattern_name)

    def do_history(self, arg: str) -> None:
        "Show numbers called so far, in call order."
        if not self.tracker.call_history:
            print("No numbers called yet.")
            return
        codes = [f"{letter_for_number(n)}{n}" for n in self.tracker.call_history]
        print(", ".join(codes))

    # -- board management -------------------------------------------------
    def do_boards(self, arg: str) -> None:
        "List all tracked boards and how many cells each has marked."
        if not self.tracker.boards:
            print("No boards tracked yet. Use 'scan' first.")
            return
        for board_id in sorted(self.tracker.boards, key=len_then_alpha):
            board = self.tracker.boards[board_id]
            print(f"{board_id}: {board.marked_count()}/25 marked")

    def do_show(self, arg: str) -> None:
        "Print a board's grid with marks highlighted: show A"
        board_id = arg.strip().upper()
        board = self.tracker.boards.get(board_id)
        if board is None:
            print(f"No board '{board_id}'. Use 'boards' to list tracked boards.")
            return
        print(format_board(board))

    def do_remove(self, arg: str) -> None:
        "Stop tracking a board (e.g. it was picked up off the table): remove A"
        board_id = arg.strip().upper()
        board = self.tracker.remove(board_id)
        if board:
            self.call_engine.forget_board(board_id)
            print(f"Removed board {board_id}")
        else:
            print(f"No board '{board_id}'")

    def do_closest(self, arg: str) -> None:
        "Show the boards closest to winning under the active pattern: closest [n]"
        limit = int(arg.strip()) if arg.strip().isdigit() else 5
        if not self.call_engine.active_patterns:
            print("No active win pattern set.")
            return
        best_per_board = {}
        for name in self.call_engine.active_patterns:
            mask = patterns.ALL_PATTERNS[name]
            for board in self.tracker.boards.values():
                needed = len(board.cells_needed(mask))
                if board.board_id not in best_per_board or needed < best_per_board[board.board_id]:
                    best_per_board[board.board_id] = needed
        for board_id, needed in sorted(best_per_board.items(), key=lambda kv: kv[1])[:limit]:
            print(f"{board_id}: {needed} cell(s) away")

    # -- pattern / game mode -----------------------------------------------
    def do_pattern(self, arg: str) -> None:
        "View/set the active win pattern group: pattern list | pattern <name>"
        name = arg.strip().lower()
        if not name or name == "list":
            for group in patterns.PATTERN_GROUPS:
                marker = "*" if group in _group_name(self.call_engine.active_patterns) else " "
                print(f"{marker} {group}")
            return
        try:
            self.call_engine.set_pattern_group(name)
            print(f"Active win pattern set to '{name}'")
        except ValueError as exc:
            print(exc)

    # -- misc ---------------------------------------------------------------
    def do_quit(self, arg: str) -> bool:
        "Exit the program."
        self.camera.release()
        print("Goodbye.")
        return True

    do_exit = do_quit

    def do_EOF(self, arg: str) -> bool:
        print()
        return self.do_quit(arg)

    def emptyline(self) -> None:
        pass


def len_then_alpha(letter_id: str):
    return (len(letter_id), letter_id)


def _group_name(active_patterns: list[str]) -> str:
    for name, members in patterns.PATTERN_GROUPS.items():
        if members == active_patterns:
            return name
    return ""


def build_camera(args: argparse.Namespace):
    if args.camera == "live":
        return LiveCamera(index=args.camera_index)
    return SimulatedCamera.from_synthetic(
        num_boards=args.sim_boards,
        boards_per_frame=args.sim_boards_per_frame,
        seed=args.seed,
        cell_size=args.sim_cell_size,
        header=not args.sim_no_header,
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Multi-board bingo camera solver")
    parser.add_argument(
        "--camera",
        choices=["live", "simulated"],
        default="simulated",
        help="Use a real webcam ('live') or a synthetic feed for development/testing ('simulated', default)",
    )
    parser.add_argument("--camera-index", type=int, default=0, help="OpenCV device index for --camera live")
    parser.add_argument("--sim-boards", type=int, default=6, help="Number of synthetic cards to generate")
    parser.add_argument(
        "--sim-boards-per-frame",
        type=int,
        default=3,
        help="How many cards appear together in each simulated camera frame",
    )
    parser.add_argument("--sim-cell-size", type=int, default=90, help="Pixel size of each synthetic cell")
    parser.add_argument(
        "--sim-no-header",
        action="store_true",
        help="Generate plain header-less synthetic cards instead of the default cards with a "
        "colored title band + serial number, matching real printed bingo cards",
    )
    parser.add_argument("--seed", type=int, default=None, help="Random seed for synthetic card generation")
    parser.add_argument("--max-boards", type=int, default=50, help="Maximum number of boards to track at once")
    parser.add_argument(
        "--win-pattern",
        default="any-line",
        choices=sorted(patterns.PATTERN_GROUPS),
        help="Starting win-pattern game mode",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        camera = build_camera(args)
    except RuntimeError as exc:
        print(f"Error starting camera: {exc}", file=sys.stderr)
        return 1

    detector = BoardDetector()
    reader = GridReader()
    tracker = BoardTracker(detector, reader, max_boards=args.max_boards)
    call_engine = CallEngine(tracker, active_patterns=patterns.PATTERN_GROUPS[args.win_pattern])
    notifier = Notifier()

    BingoShell(camera, tracker, call_engine, notifier).cmdloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
