"""A drop-in stand-in for a physical camera, used during development/testing
and whenever no webcam is available.

Frames can come from image files on disk, a pre-built list of numpy frames,
or be procedurally generated (see `bingo_solver.synthetic`) so the full
scan -> detect -> OCR -> track pipeline can be exercised end-to-end with
zero external assets.
"""
from __future__ import annotations

from pathlib import Path
from typing import Optional, Sequence

import cv2
import numpy as np

from .. import synthetic


class SimulatedCamera:
    def __init__(self, frames: Sequence[np.ndarray] | None = None, loop: bool = False):
        self._frames: list[np.ndarray] = list(frames) if frames else []
        self._loop = loop
        self._index = 0
        self.ground_truth_grids: list = []  # populated by from_synthetic, for demos/tests

    @classmethod
    def from_images(cls, image_paths: Sequence[str | Path], loop: bool = False) -> "SimulatedCamera":
        frames = []
        for path in image_paths:
            img = cv2.imread(str(path))
            if img is None:
                raise FileNotFoundError(f"Could not read image: {path}")
            frames.append(img)
        return cls(frames=frames, loop=loop)

    @classmethod
    def from_synthetic(
        cls,
        num_boards: int = 6,
        boards_per_frame: int = 3,
        seed: int | None = None,
        cell_size: int = 100,
        loop: bool = False,
        header: bool = False,
    ) -> "SimulatedCamera":
        deck = synthetic.generate_deck(
            num_boards=num_boards,
            boards_per_frame=boards_per_frame,
            seed=seed,
            cell_size=cell_size,
            header=header,
        )
        cam = cls(frames=deck.frames, loop=loop)
        cam.ground_truth_grids = deck.grids
        return cam

    def read(self) -> Optional[np.ndarray]:
        if not self._frames:
            return None
        if self._index >= len(self._frames):
            if not self._loop:
                return None
            self._index = 0
        frame = self._frames[self._index]
        self._index += 1
        return frame

    def remaining(self) -> int:
        return max(0, len(self._frames) - self._index)

    @property
    def frame_count(self) -> int:
        return len(self._frames)

    def release(self) -> None:
        pass
