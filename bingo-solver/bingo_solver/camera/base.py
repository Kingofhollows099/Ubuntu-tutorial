"""Common interface both the real webcam and the simulated camera implement.

Everything downstream (detector, tracker, CLI) only ever talks to this
interface, which is what makes swapping a physical camera for a simulated
one during development a one-line change.
"""
from __future__ import annotations

from typing import Optional, Protocol

import numpy as np


class CameraSource(Protocol):
    def read(self) -> Optional[np.ndarray]:
        """Return the next available frame (BGR numpy array), or None."""
        ...

    def release(self) -> None:
        """Release any underlying resources (device handle, files, ...)."""
        ...
