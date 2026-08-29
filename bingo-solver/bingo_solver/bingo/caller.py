"""Marks called numbers across every tracked board and reports bingos."""
from __future__ import annotations

from dataclasses import dataclass

from ..boards.board import parse_call
from . import patterns


@dataclass(frozen=True)
class BingoEvent:
    board_id: str
    pattern_name: str


class CallEngine:
    def __init__(self, tracker, active_patterns: list[str] | None = None):
        self.tracker = tracker
        self.active_patterns = list(active_patterns or patterns.PATTERN_GROUPS["any-line"])
        self._announced: set[tuple[str, str]] = set()

    def set_pattern_group(self, name: str) -> None:
        if name not in patterns.PATTERN_GROUPS:
            raise ValueError(f"Unknown pattern group '{name}' (options: {', '.join(patterns.PATTERN_GROUPS)})")
        self.active_patterns = list(patterns.PATTERN_GROUPS[name])
        # A new round means previous wins for the old pattern shouldn't
        # suppress a fresh win under the new one.
        self._announced.clear()

    def call(self, text: str) -> list[BingoEvent]:
        number = parse_call(text)
        self.tracker.call_number(number)
        return self._check_wins()

    def _check_wins(self) -> list[BingoEvent]:
        events = []
        for board in self.tracker.boards.values():
            for name in self.active_patterns:
                mask = patterns.ALL_PATTERNS[name]
                if not patterns.pattern_satisfied(board, mask):
                    continue
                key = (board.board_id, name)
                if key in self._announced:
                    continue
                self._announced.add(key)
                events.append(BingoEvent(board.board_id, name))
        return events

    def forget_board(self, board_id: str) -> None:
        self._announced = {k for k in self._announced if k[0] != board_id}
