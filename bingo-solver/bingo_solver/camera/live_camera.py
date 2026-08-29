"""Wraps a physical webcam via OpenCV's VideoCapture."""
from __future__ import annotations

from typing import Optional

import cv2
import numpy as np


class LiveCamera:
    def __init__(self, index: int = 0, backend=None):
        self._cap = (backend or cv2.VideoCapture)(index)
        if not self._cap.isOpened():
            raise RuntimeError(
                f"Could not open camera at index {index}. Check that a camera is "
                "connected and not in use by another application."
            )

    def read(self) -> Optional[np.ndarray]:
        ok, frame = self._cap.read()
        return frame if ok else None

    def release(self) -> None:
        self._cap.release()
