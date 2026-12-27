from __future__ import annotations

import cv2
import numpy as np


class Renderer:
    def render(self, frame: np.ndarray) -> bool:
        raise NotImplementedError

    def close(self) -> None:
        raise NotImplementedError


class WindowRenderer(Renderer):
    def __init__(self, title: str = "WAVEFORM VIZ", fullscreen: bool = False) -> None:
        self.title = title
        cv2.namedWindow(self.title, cv2.WINDOW_NORMAL)
        if fullscreen:
            cv2.setWindowProperty(
                self.title, cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN
            )

    def render(self, frame: np.ndarray) -> bool:
        if cv2.getWindowProperty(self.title, cv2.WND_PROP_VISIBLE) < 1:
            return False
        cv2.imshow(self.title, frame)
        key = cv2.waitKey(1) & 0xFF
        return key not in (27, ord("q"))

    def close(self) -> None:
        cv2.destroyWindow(self.title)
