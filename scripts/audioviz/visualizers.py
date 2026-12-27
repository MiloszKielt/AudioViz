from __future__ import annotations

import cv2
import numpy as np


class Visualizer:
    def render(
        self, frame: np.ndarray, samples: np.ndarray, sample_width: int
    ) -> None:
        raise NotImplementedError


class WaveformVisualizer(Visualizer):
    """Draw a single cached polyline from PCM samples onto a BGR frame."""

    def __init__(
        self,
        line_width: int = 1,
        amplitude_gain: float = 2.5,
        quiet_threshold_ratio: float = 1 / 16,
    ) -> None:
        # OpenCV line thickness in pixels. Keep this small for a detailed trace.
        self.line_width = line_width
        # Multiplies normalized audio before clipping. Increase for quiet sources.
        self.amplitude_gain = amplitude_gain
        # Fraction of signed PCM full scale used to classify samples as quiet.
        self.quiet_threshold_ratio = quiet_threshold_ratio
        # These arrays are reused so rendering does not allocate per audio chunk.
        self._x_indices: np.ndarray | None = None
        self._points: np.ndarray | None = None

    def render(
        self, frame: np.ndarray, samples: np.ndarray, sample_width: int
    ) -> None:
        if samples.size < 2:
            return

        # The canvas and all image layers use the same (height, width) resolution.
        height, width = frame.shape[:2]
        # One horizontal point per output pixel gives smooth, detailed curves
        # without drawing more points than the display can represent.
        point_count = min(samples.size, width)
        if self._x_indices is None or self._x_indices.size != point_count:
            # Uniformly sample the audio chunk when it is wider than the canvas.
            self._x_indices = np.linspace(
                0, samples.size - 1, point_count, dtype=np.int32
            )
            # OpenCV polylines expect an N x 1 x 2 array of integer coordinates.
            self._points = np.empty((point_count, 1, 2), dtype=np.int32)
            self._points[:, 0, 0] = np.linspace(
                0, width - 1, point_count, dtype=np.int32
            )
        elif self._x_indices[-1] != samples.size - 1:
            self._x_indices = np.linspace(
                0, samples.size - 1, point_count, dtype=np.int32
            )

        selected = samples[self._x_indices]
        # Signed PCM reaches approximately +-2^(bits - 1). Dividing by this
        # value maps sample values to [-1, 1] regardless of WAV sample width.
        full_scale = float(1 << (sample_width * 8 - 1))
        # Gain is applied before clipping to emphasize weak music/system audio.
        # Values outside [-1, 1] touch the visualizer's vertical boundary.
        normalized = np.clip(
            selected / full_scale * self.amplitude_gain, -1.0, 1.0
        )
        if self._points is None:
            return
        # Convert audio amplitude to image Y coordinates. The 0.45 factor keeps
        # 5% of the canvas above and below the maximum waveform excursion.
        self._points[:, 0, 1] = (
            height / 2 - normalized * height * 0.45
        ).astype(np.int32)

        # quiet_ratio is 0.0 for a loud chunk and 1.0 for a nearly silent chunk.
        # It currently drives a red/blue color response; change the BGR tuple
        # below to experiment with static colors or another gradient.
        quiet_threshold = full_scale * self.quiet_threshold_ratio
        quiet_ratio = float(np.mean(np.abs(samples) < quiet_threshold))
        # OpenCV uses BGR rather than RGB: tuple values are (blue, green, red).
        color = (
            int(255 * (0.55 + 0.45 * quiet_ratio)),
            int(0 * quiet_ratio * 0.25),
            int(255 * (1.0 - quiet_ratio * 0.35)),
        )
        cv2.polylines(
            frame,
            [self._points],
            False,
            color,
            self.line_width,
            cv2.LINE_AA,
        )
