from __future__ import annotations

import math

import cv2
import numpy as np

from .config import CUSTOM_PALETTE, PALETTES, VISUALIZER_MODES, VisualizationConfig


class Visualizer:
    def render(
        self,
        frame: np.ndarray,
        samples: np.ndarray,
        sample_width: int,
        elapsed: float = 0.0,
    ) -> None:
        raise NotImplementedError


class WaveformVisualizer(Visualizer):
    """Draw a single cached polyline from PCM samples onto a BGR frame."""

    def __init__(
        self,
        line_width: int = 1,
        amplitude_gain: float = 2.5,
        quiet_threshold_ratio: float = 1 / 16,
        palette: str = "neon",
        waveform_smoothing: float = 0.15,
        gradient_start: str = "#FF4500",
        gradient_end: str = "#FF0078",
    ) -> None:
        # OpenCV line thickness in pixels. Keep this small for a detailed trace.
        self.line_width = line_width
        # Multiplies normalized audio before clipping. Increase for quiet sources.
        self.amplitude_gain = amplitude_gain
        # Fraction of signed PCM full scale used to classify samples as quiet.
        self.quiet_threshold_ratio = quiet_threshold_ratio
        self.palette = palette
        self.gradient_start = gradient_start
        self.gradient_end = gradient_end
        self.waveform_smoothing = waveform_smoothing
        self._smoothed_y: np.ndarray | None = None
        # These arrays are reused so rendering does not allocate per audio chunk.
        self._x_indices: np.ndarray | None = None
        self._points: np.ndarray | None = None

    def render(
        self,
        frame: np.ndarray,
        samples: np.ndarray,
        sample_width: int,
        elapsed: float = 0.0,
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
        target_y = (
            height / 2 - normalized * height * 0.45
        )
        if (
            self._smoothed_y is None
            or self._smoothed_y.shape != target_y.shape
        ):
            self._smoothed_y = target_y
        else:
            self._smoothed_y = (
                self._smoothed_y * self.waveform_smoothing
                + target_y * (1.0 - self.waveform_smoothing)
            )
        self._points[:, 0, 1] = self._smoothed_y.astype(np.int32)

        # quiet_ratio is 0.0 for a loud chunk and 1.0 for a nearly silent chunk.
        # It currently drives a red/blue color response; change the BGR tuple
        # below to experiment with static colors or another gradient.
        quiet_threshold = full_scale * self.quiet_threshold_ratio
        quiet_ratio = float(np.mean(np.abs(samples) < quiet_threshold))
        # OpenCV uses BGR rather than RGB: tuple values are (blue, green, red).
        if self.palette == CUSTOM_PALETTE:
            quiet_color = _hex_to_bgr(self.gradient_start)
            loud_color = _hex_to_bgr(self.gradient_end)
            strength = 1.0 - quiet_ratio
            color = tuple(
                int(start + (end - start) * strength)
                for start, end in zip(quiet_color, loud_color)
            )
        elif self.palette in PALETTES:
            quiet_color, loud_color = PALETTES[self.palette]
            strength = 1.0 - quiet_ratio
            color = tuple(
                int(start + (end - start) * strength)
                for start, end in zip(quiet_color, loud_color)
            )
        else:
            color = (
                int(255 * (0.55 + 0.45 * quiet_ratio)),
                0,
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


def _color_for(
    config: VisualizationConfig, strength: float
) -> tuple[int, int, int]:
    if config.palette == CUSTOM_PALETTE:
        quiet = _hex_to_bgr(config.gradient_start)
        loud = _hex_to_bgr(config.gradient_end)
    else:
        quiet, loud = PALETTES[config.palette]
    strength = min(1.0, max(0.0, strength))
    return tuple(
        int(start + (end - start) * strength)
        for start, end in zip(quiet, loud)
    )


def _hex_to_bgr(value: str) -> tuple[int, int, int]:
    color = value.lstrip("#")
    if len(color) != 6:
        raise ValueError(f"invalid color: {value}")
    try:
        red, green, blue = (
            int(color[0:2], 16),
            int(color[2:4], 16),
            int(color[4:6], 16),
        )
    except ValueError as exc:
        raise ValueError(f"invalid color: {value}") from exc
    return blue, green, red


def _full_scale(sample_width: int) -> float:
    return float(1 << (sample_width * 8 - 1))


class SpectrumAnalyzer:
    """Create logarithmic, smoothed frequency levels for spectrum modes."""

    def __init__(self, config: VisualizationConfig) -> None:
        self.config = config
        self._smoothed: np.ndarray | None = None

    def levels(self, samples: np.ndarray, sample_width: int) -> np.ndarray:
        full_scale = _full_scale(sample_width)
        windowed_samples = samples
        if samples.size > self.config.fft_size:
            windowed_samples = samples[-self.config.fft_size :]
        elif samples.size < self.config.fft_size:
            windowed_samples = np.pad(
                samples, (self.config.fft_size - samples.size, 0)
            )
        centered = windowed_samples - np.mean(windowed_samples)
        window = np.hanning(windowed_samples.size)
        magnitudes = np.abs(np.fft.rfft(centered * window))
        magnitudes /= windowed_samples.size * full_scale
        db_floor = self.config.db_floor
        magnitudes = np.clip(
            (20 * np.log10(magnitudes + 1e-8) - db_floor) / -db_floor,
            0.0,
            1.0,
        )
        positive = magnitudes[1:]
        if positive.size == 0:
            return np.zeros(self.config.bar_count, dtype=np.float32)
        positions = np.geomspace(
            1, max(2, positive.size), self.config.bar_count
        ) - 1
        levels = positive[
            np.clip(positions.astype(np.int32), 0, positive.size - 1)
        ]
        if self._smoothed is None or self._smoothed.shape != levels.shape:
            self._smoothed = levels.astype(np.float32)
        else:
            self._smoothed = (
                self._smoothed * self.config.smoothing
                + levels * (1.0 - self.config.smoothing)
            )
        return self._smoothed


class SpectrumVisualizer(Visualizer):
    def __init__(self, config: VisualizationConfig) -> None:
        self.config = config
        self.analyzer = SpectrumAnalyzer(config)

    def render(
        self,
        frame: np.ndarray,
        samples: np.ndarray,
        sample_width: int,
        elapsed: float = 0.0,
    ) -> None:
        levels = (
            self.analyzer.levels(samples, sample_width)
            * self.config.amplitude_gain
        )
        height, width = frame.shape[:2]
        slot_width = width / max(1, levels.size)
        bar_width = max(1, int(slot_width * 0.8))
        for index, raw_level in enumerate(levels):
            level = min(1.0, float(raw_level))
            x1 = int(index * slot_width)
            y1 = int(height * (0.9 - level * 0.8))
            cv2.rectangle(
                frame,
                (x1, y1),
                (min(width - 1, x1 + bar_width), height - 1),
                _color_for(self.config, level),
                -1,
            )
            if self.config.glow > 0:
                cv2.rectangle(
                    frame,
                    (x1, y1),
                    (min(width - 1, x1 + bar_width), height - 1),
                    _color_for(self.config, level),
                    self.config.glow,
                )


class RadialVisualizer(Visualizer):
    def __init__(self, config: VisualizationConfig) -> None:
        self.config = config
        self.analyzer = SpectrumAnalyzer(config)

    def render(
        self,
        frame: np.ndarray,
        samples: np.ndarray,
        sample_width: int,
        elapsed: float = 0.0,
    ) -> None:
        levels = self.analyzer.levels(samples, sample_width)
        height, width = frame.shape[:2]
        center = np.array((width / 2, height / 2))
        base_radius = min(width, height) * self.config.radial_radius
        for index, level in enumerate(levels):
            angle = index / levels.size * math.tau
            direction = np.array((math.cos(angle), math.sin(angle)))
            start = center + direction * base_radius
            length = (
                min(width, height)
                * self.config.radial_scale
                * level
                * self.config.amplitude_gain
            )
            end = start + direction * length
            cv2.line(
                frame,
                tuple(start.astype(np.int32)),
                tuple(end.astype(np.int32)),
                _color_for(self.config, level),
                self.config.line_width + self.config.glow,
                cv2.LINE_AA,
            )


class ParticleVisualizer(Visualizer):
    def __init__(self, config: VisualizationConfig) -> None:
        self.config = config
        self._energy_average = 0.0
        self._last_beat = -10.0
        self._last_elapsed = 0.0
        self._particles: list[np.ndarray] = []
        self._rng = np.random.default_rng(2025)

    def _spawn(self, shape: tuple[int, ...], strength: float) -> None:
        height, width = shape[:2]
        available = self.config.particle_count - len(self._particles)
        count = min(
            available,
            max(1, int(self.config.particle_spawn_count * strength)),
        )
        center = np.array((width / 2, height / 2), dtype=np.float32)
        for _ in range(count):
            angle = self._rng.uniform(-math.pi, math.pi)
            speed = (
                self._rng.uniform(0.35, 1.5)
                * self.config.particle_speed
                * strength
            )
            velocity = np.array(
                (math.cos(angle) * speed, math.sin(angle) * speed)
            )
            self._particles.append(
                np.array(
                    [
                        *center,
                        *velocity,
                        self.config.particle_lifetime
                        * self._rng.uniform(0.75, 1.25),
                        0.0,
                    ],
                    dtype=np.float32,
                )
            )

    def render(
        self,
        frame: np.ndarray,
        samples: np.ndarray,
        sample_width: int,
        elapsed: float = 0.0,
    ) -> None:
        energy = float(
            np.sqrt(
                np.mean(np.square(samples / _full_scale(sample_width)))
            )
        )
        self._energy_average = self._energy_average * 0.94 + energy * 0.06
        beat = (
            energy > self._energy_average * self.config.beat_sensitivity
            and elapsed - self._last_beat > 0.18
        )
        if beat:
            self._last_beat = elapsed
            self._spawn(
                frame.shape,
                max(0.2, energy * self.config.amplitude_gain * 2),
            )

        delta = max(0.0, min(0.05, elapsed - self._last_elapsed))
        self._last_elapsed = elapsed
        alive: list[np.ndarray] = []
        height, width = frame.shape[:2]
        for particle in self._particles:
            particle[0:2] += particle[2:4] * delta
            particle[5] += delta
            life = 1.0 - particle[5] / particle[4]
            x, y = int(particle[0]), int(particle[1])
            if life > 0 and -4 < x < width + 4 and -4 < y < height + 4:
                cv2.circle(
                    frame,
                    (x, y),
                    max(
                        1,
                        int((self.config.particle_size + self.config.glow) * life),
                    ),
                    _color_for(self.config, 1.0 - life),
                    -1,
                    cv2.LINE_AA,
                )
                alive.append(particle)
        self._particles = alive


class VisualizerManager(Visualizer):
    """Select or combine visualizer modes from one mutable configuration."""

    def __init__(self, config: VisualizationConfig) -> None:
        self.config = config
        self.waveform = WaveformVisualizer()
        self.spectrum = SpectrumVisualizer(config)
        self.radial = RadialVisualizer(config)
        self.particles = ParticleVisualizer(config)

    def _render_waveform(
        self,
        frame: np.ndarray,
        samples: np.ndarray,
        sample_width: int,
        elapsed: float,
    ) -> None:
        waveform_samples = samples[-self.config.fft_size :]
        if self.config.glow > 0:
            self.waveform.line_width = (
                self.config.line_width + self.config.glow * 2
            )
            self.waveform.render(
                frame, waveform_samples, sample_width, elapsed
            )
        self.waveform.line_width = self.config.line_width
        self.waveform.render(
            frame, waveform_samples, sample_width, elapsed
        )

    def render(
        self,
        frame: np.ndarray,
        samples: np.ndarray,
        sample_width: int,
        elapsed: float = 0.0,
    ) -> None:
        self.waveform.amplitude_gain = self.config.amplitude_gain
        self.waveform.line_width = self.config.line_width
        self.waveform.palette = self.config.palette
        self.waveform.gradient_start = self.config.gradient_start
        self.waveform.gradient_end = self.config.gradient_end
        self.waveform.waveform_smoothing = self.config.waveform_smoothing
        self.waveform.quiet_threshold_ratio = 1 / 16
        if self.config.mode == "waveform":
            self._render_waveform(frame, samples, sample_width, elapsed)
        elif self.config.mode == "spectrum":
            self.spectrum.render(frame, samples, sample_width, elapsed)
        elif self.config.mode == "radial":
            self.radial.render(frame, samples, sample_width, elapsed)
        elif self.config.mode == "particles":
            self.particles.render(frame, samples, sample_width, elapsed)
        elif self.config.mode == "combined":
            self._render_waveform(frame, samples, sample_width, elapsed)
            self.radial.render(frame, samples, sample_width, elapsed)
            self.particles.render(frame, samples, sample_width, elapsed)
        else:
            raise ValueError(
                f"unknown visualizer mode: {self.config.mode}; "
                f"choose {', '.join(VISUALIZER_MODES)}"
            )
