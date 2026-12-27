from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
from PIL import Image


class Background:
    def render_into(self, target: np.ndarray, elapsed_seconds: float) -> None:
        raise NotImplementedError


class SolidBackground(Background):
    def __init__(self, color: tuple[int, int, int] = (0, 0, 0)) -> None:
        self.color = color

    def render_into(self, target: np.ndarray, _elapsed_seconds: float) -> None:
        target[:] = self.color


class ImageBackground(Background):
    """Caches a resized static image or decoded GIF animation."""

    def __init__(self, path: str | Path, width: int, height: int) -> None:
        self.path = Path(path)
        if not self.path.is_file():
            raise FileNotFoundError(f"Background does not exist: {self.path}")

        with Image.open(self.path) as image:
            frame_count = getattr(image, "n_frames", 1)
            self._frames: list[np.ndarray] = []
            self._frame_ends_ms: list[int] = []
            elapsed_ms = 0

            for index in range(frame_count):
                image.seek(index)
                duration_ms = max(20, image.info.get("duration", 100))
                elapsed_ms += duration_ms
                self._frame_ends_ms.append(elapsed_ms)
                rgb = image.convert("RGB").resize(
                    (width, height), Image.Resampling.LANCZOS
                )
                self._frames.append(cv2.cvtColor(np.asarray(rgb), cv2.COLOR_RGB2BGR))

        self._duration_ms = max(1, self._frame_ends_ms[-1])

    def _frame_at(self, elapsed_seconds: float) -> np.ndarray:
        if len(self._frames) == 1:
            return self._frames[0]
        position_ms = elapsed_seconds * 1000 % self._duration_ms
        index = next(
            (
                index
                for index, end_ms in enumerate(self._frame_ends_ms)
                if position_ms < end_ms
            ),
            0,
        )
        return self._frames[index]

    def render_into(self, target: np.ndarray, elapsed_seconds: float) -> None:
        np.copyto(target, self._frame_at(elapsed_seconds))


class ImageForeground:
    """Alpha-composites static or animated artwork over a completed waveform."""

    def __init__(self, path: str | Path, width: int, height: int) -> None:
        self.path = Path(path)
        if not self.path.is_file():
            raise FileNotFoundError(f"Foreground does not exist: {self.path}")

        self._frames: list[tuple[np.ndarray, np.ndarray]] = []
        self._frame_ends_ms: list[int] = []
        elapsed_ms = 0

        with Image.open(self.path) as image:
            frame_count = getattr(image, "n_frames", 1)
            for index in range(frame_count):
                image.seek(index)
                duration_ms = max(20, image.info.get("duration", 100))
                elapsed_ms += duration_ms
                self._frame_ends_ms.append(elapsed_ms)

                rgba = image.convert("RGBA")
                rgba.thumbnail((width, height), Image.Resampling.LANCZOS)
                canvas = Image.new("RGBA", (width, height), (0, 0, 0, 0))
                canvas.paste(
                    rgba,
                    ((width - rgba.width) // 2, (height - rgba.height) // 2),
                )
                bgra = cv2.cvtColor(np.asarray(canvas), cv2.COLOR_RGBA2BGRA)
                alpha = bgra[:, :, 3:4].astype(np.float32) / 255.0
                premultiplied = np.rint(
                    bgra[:, :, :3].astype(np.float32) * alpha
                ).astype(np.uint8)
                inverse_alpha = np.repeat(1.0 - alpha, 3, axis=2)
                self._frames.append((premultiplied, inverse_alpha))

        self._duration_ms = max(1, self._frame_ends_ms[-1])

    def _frame_at(
        self, elapsed_seconds: float
    ) -> tuple[np.ndarray, np.ndarray]:
        if len(self._frames) == 1:
            return self._frames[0]
        position_ms = elapsed_seconds * 1000 % self._duration_ms
        index = next(
            (
                index
                for index, end_ms in enumerate(self._frame_ends_ms)
                if position_ms < end_ms
            ),
            0,
        )
        return self._frames[index]

    def composite_over(self, target: np.ndarray, elapsed_seconds: float) -> None:
        premultiplied, inverse_alpha = self._frame_at(elapsed_seconds)
        attenuated = cv2.multiply(target, inverse_alpha, dtype=cv2.CV_8U)
        cv2.add(attenuated, premultiplied, dst=target)


def create_background(
    path: str | Path | None, width: int, height: int
) -> Background:
    if path is None:
        return SolidBackground()
    return ImageBackground(path, width, height)


def create_foreground(
    path: str | Path | None, width: int, height: int
) -> ImageForeground | None:
    if path is None:
        return None
    return ImageForeground(path, width, height)
