"""Tracks bingo boards discovered across camera scans.

Scanning the same physical card twice (e.g. because it's still in frame on
the next `scan`) must not create a duplicate entry. Boards are matched by
content fingerprint (the set of numbers printed on them) rather than by
screen position, so a card can even be picked up and moved between scans
without losing its identity.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .board import GRID_SIZE, Board
from .id_allocator import IdAllocator

# A card has 24 numbered cells (25 minus the free space). Requiring most of
# them to match tolerates a cell or two of OCR noise between re-scans of the
# same physical card while still telling genuinely different cards apart.
DEFAULT_MATCH_THRESHOLD = 20


@dataclass
class ScanResult:
    new_boards: list[Board] = field(default_factory=list)
    updated_boards: list[Board] = field(default_factory=list)
    unreadable_regions: int = 0
    rejected_full: int = 0  # boards that would exceed max_boards


class BoardTracker:
    def __init__(self, detector, reader, max_boards: int = 50, match_threshold: int = DEFAULT_MATCH_THRESHOLD):
        self.detector = detector
        self.reader = reader
        self.max_boards = max_boards
        self.match_threshold = match_threshold
        self.boards: dict[str, Board] = {}
        self.id_allocator = IdAllocator()
        self.call_history: list[int] = []

    def scan_frame(self, frame) -> ScanResult:
        result = ScanResult()
        regions = self.detector.detect(frame)
        for region in regions:
            grid = self.reader.read_grid(region.image)
            if grid is None:
                result.unreadable_regions += 1
                continue
            self._ingest(grid, result)
        return result

    def _ingest(self, grid, result: ScanResult) -> None:
        fingerprint = Board.fingerprint_for(grid)
        existing = self._find_match(fingerprint)
        if existing is not None:
            existing.touch()
            result.updated_boards.append(existing)
            return
        if len(self.boards) >= self.max_boards:
            result.rejected_full += 1
            return
        board_id = self.id_allocator.allocate()
        board = Board(board_id=board_id, grid=grid, fingerprint=fingerprint)
        for number in self.call_history:
            board.mark_number(number)
        self.boards[board_id] = board
        result.new_boards.append(board)

    def _find_match(self, fingerprint: frozenset) -> Board | None:
        best = None
        best_overlap = 0
        for board in self.boards.values():
            overlap = len(board.fingerprint & fingerprint)
            if overlap >= self.match_threshold and overlap > best_overlap:
                best, best_overlap = board, overlap
        return best

    def remove(self, board_id: str) -> Board | None:
        board = self.boards.pop(board_id.upper(), None)
        if board is not None:
            self.id_allocator.release(board.board_id)
        return board

    def call_number(self, number: int) -> list[Board]:
        self.call_history.append(number)
        newly_marked = []
        for board in self.boards.values():
            if board.mark_number(number):
                newly_marked.append(board)
        return newly_marked

    def closest_to_bingo(self, mask, limit: int = 5):
        """Rank tracked boards by how few cells of `mask` remain unmarked."""
        ranked = sorted(
            self.boards.values(),
            key=lambda b: len(b.cells_needed(mask)),
        )
        return ranked[:limit]
