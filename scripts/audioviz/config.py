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
CUSTOM_PALETTE = "custom"

VISUALIZER_MODES = ("waveform", "spectrum", "radial", "particles", "combined")


@dataclass
class VisualizationConfig:
    mode: str = "waveform"
    palette: str = "neon"
    gradient_start: str = "#FF4500"
    gradient_end: str = "#FF0078"
    amplitude_gain: float = 2.5
    line_width: int = 1
    fft_size: int = 2048
    waveform_smoothing: float = 0.15
    smoothing: float = 0.72
    bar_count: int = 72
    db_floor: float = -72.0
    radial_radius: float = 0.2
    radial_scale: float = 0.24
    particle_count: int = 180
    particle_speed: float = 100.0
    particle_lifetime: float = 1.0
    particle_size: int = 3
    beat_sensitivity: float = 1.25
    particle_spawn_count: int = 18
    glow: int = 0
    foreground_visible: bool = True
    background_visible: bool = True
    background_path: Path | None = None
    foreground_path: Path | None = None

    def validate(self) -> None:
        if self.mode not in VISUALIZER_MODES:
            raise ValueError(f"unknown visualizer mode: {self.mode}")
        if self.palette not in PALETTES and self.palette != CUSTOM_PALETTE:
            raise ValueError(f"unknown palette: {self.palette}")
        for name, color in (
            ("gradient_start", self.gradient_start),
            ("gradient_end", self.gradient_end),
        ):
            if (
                len(color) != 7
                or not color.startswith("#")
                or any(character not in "0123456789abcdefABCDEF" for character in color[1:])
            ):
                raise ValueError(f"{name} must be a #RRGGBB color")
        if self.amplitude_gain <= 0:
            raise ValueError("amplitude_gain must be greater than zero")
        if self.line_width <= 0:
            raise ValueError("line_width must be greater than zero")
        if self.fft_size < 256 or self.fft_size > 65536:
            raise ValueError("fft_size must be between 256 and 65536")
        if not 0 <= self.waveform_smoothing < 1:
            raise ValueError("waveform_smoothing must be between 0 and 0.99")
        if not 0 <= self.smoothing < 1:
            raise ValueError("smoothing must be between 0 and 0.99")
        if self.bar_count < 4:
            raise ValueError("bar_count must be at least 4")
        if not -120 <= self.db_floor < 0:
            raise ValueError("db_floor must be between -120 and 0")
        if not 0.05 <= self.radial_radius <= 0.45:
            raise ValueError("radial_radius must be between 0.05 and 0.45")
        if self.radial_scale <= 0:
            raise ValueError("radial_scale must be greater than zero")
        if self.particle_count < 0:
            raise ValueError("particle_count cannot be negative")
        if self.particle_speed <= 0 or self.particle_lifetime <= 0:
            raise ValueError("particle speed and lifetime must be greater than zero")
        if self.particle_size <= 0 or self.particle_spawn_count <= 0:
            raise ValueError("particle size and spawn count must be greater than zero")
        if self.beat_sensitivity <= 1:
            raise ValueError("beat_sensitivity must be greater than 1")
        if self.glow < 0:
            raise ValueError("glow cannot be negative")

    def apply(self, other: VisualizationConfig) -> None:
        """Apply a preset while preserving the shared object used by controls."""
        self.mode = other.mode
        self.palette = other.palette
        self.gradient_start = other.gradient_start
        self.gradient_end = other.gradient_end
        self.amplitude_gain = other.amplitude_gain
        self.line_width = other.line_width
        self.fft_size = other.fft_size
        self.waveform_smoothing = other.waveform_smoothing
        self.smoothing = other.smoothing
        self.bar_count = other.bar_count
        self.db_floor = other.db_floor
        self.radial_radius = other.radial_radius
        self.radial_scale = other.radial_scale
        self.particle_count = other.particle_count
        self.particle_speed = other.particle_speed
        self.particle_lifetime = other.particle_lifetime
        self.particle_size = other.particle_size
        self.beat_sensitivity = other.beat_sensitivity
        self.particle_spawn_count = other.particle_spawn_count
        self.glow = other.glow
        self.foreground_visible = other.foreground_visible
        self.background_visible = other.background_visible
        self.background_path = other.background_path
        self.foreground_path = other.foreground_path


