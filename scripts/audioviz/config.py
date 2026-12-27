from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


PALETTES = {
    "neon": ((255, 70, 0), (30, 20, 255)),
    "cyan-magenta": ((255, 200, 20), (180, 20, 255)),
    "fire": ((20, 120, 255), (0, 255, 255)),
    "ice": ((255, 90, 20), (255, 255, 220)),
    "monochrome": ((190, 190, 190), (255, 255, 255)),
}

VISUALIZER_MODES = ("waveform", "spectrum", "radial", "particles", "combined")


@dataclass
class VisualizationConfig:
    mode: str = "waveform"
    palette: str = "neon"
    amplitude_gain: float = 2.5
    line_width: int = 1
    smoothing: float = 0.72
    bar_count: int = 72
    particle_count: int = 180
    glow: int = 0
    foreground_visible: bool = True
    background_visible: bool = True
    background_path: Path | None = None
    foreground_path: Path | None = None

    def validate(self) -> None:
        if self.mode not in VISUALIZER_MODES:
            raise ValueError(f"unknown visualizer mode: {self.mode}")
        if self.palette not in PALETTES:
            raise ValueError(f"unknown palette: {self.palette}")
        if self.amplitude_gain <= 0:
            raise ValueError("amplitude_gain must be greater than zero")
        if self.line_width <= 0:
            raise ValueError("line_width must be greater than zero")
        if not 0 <= self.smoothing < 1:
            raise ValueError("smoothing must be between 0 and 0.99")
        if self.bar_count < 4:
            raise ValueError("bar_count must be at least 4")
        if self.particle_count < 0:
            raise ValueError("particle_count cannot be negative")
        if self.glow < 0:
            raise ValueError("glow cannot be negative")

    def apply(self, other: VisualizationConfig) -> None:
        """Apply a preset while preserving the shared object used by controls."""
        self.mode = other.mode
        self.palette = other.palette
        self.amplitude_gain = other.amplitude_gain
        self.line_width = other.line_width
        self.smoothing = other.smoothing
        self.bar_count = other.bar_count
        self.particle_count = other.particle_count
        self.glow = other.glow
        self.foreground_visible = other.foreground_visible
        self.background_visible = other.background_visible
        self.background_path = other.background_path
        self.foreground_path = other.foreground_path


