from __future__ import annotations

import json
import os
import re
from pathlib import Path

from .config import VisualizationConfig


DEFAULT_PRESET_NAME = "base"


def _as_path(value: object, preset_path: Path) -> Path | None:
    if value is None or value == "":
        return None
    path = Path(str(value))
    if not path.is_absolute():
        path = (preset_path.parent / path).resolve()
    return path


class PresetStore:
    def __init__(self, directory: str | Path) -> None:
        self.directory = Path(directory)

    def names(self) -> list[str]:
        if not self.directory.exists():
            return []
        return sorted(path.stem for path in self.directory.glob("*.json"))

    def load(
        self,
        name: str,
        defaults: VisualizationConfig | None = None,
    ) -> VisualizationConfig:
        if Path(name).name != name or name.endswith(("/", "\\")):
            raise ValueError("preset name must not contain path separators")
        path = self.directory / f"{name}.json"
        if not path.is_file():
            raise FileNotFoundError(f"Preset does not exist: {name}")
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSON preset {name}: {exc.msg}") from exc
        base = defaults or VisualizationConfig()
        visual = data.get("visualizer", {}) if isinstance(data, dict) else {}
        if not isinstance(visual, dict):
            raise ValueError(f"Preset {name}: 'visualizer' must be an object")
        layers = data.get("layers", {}) if isinstance(data, dict) else {}
        if not isinstance(layers, dict):
            raise ValueError(f"Preset {name}: 'layers' must be an object")

        allowed_visual = {
            "mode",
            "palette",
            "gradient_start",
            "gradient_end",
            "amplitude_gain",
            "line_width",
            "fft_size",
            "waveform_smoothing",
            "smoothing",
            "bar_count",
            "db_floor",
            "radial_radius",
            "radial_scale",
            "particle_count",
            "particle_speed",
            "particle_lifetime",
            "particle_size",
            "beat_sensitivity",
            "particle_spawn_count",
            "glow",
        }
        unknown = set(visual) - allowed_visual
        if unknown:
            raise ValueError(
                f"Preset {name}: unknown visualizer setting(s): "
                f"{', '.join(sorted(unknown))}"
            )

        config = VisualizationConfig(
            mode=visual.get("mode", base.mode),
            palette=visual.get("palette", base.palette),
            gradient_start=str(
                visual.get("gradient_start", base.gradient_start)
            ),
            gradient_end=str(visual.get("gradient_end", base.gradient_end)),
            amplitude_gain=float(visual.get("amplitude_gain", base.amplitude_gain)),
            line_width=int(visual.get("line_width", base.line_width)),
            fft_size=int(visual.get("fft_size", base.fft_size)),
            waveform_smoothing=float(
                visual.get("waveform_smoothing", base.waveform_smoothing)
            ),
            smoothing=float(visual.get("smoothing", base.smoothing)),
            bar_count=int(visual.get("bar_count", base.bar_count)),
            db_floor=float(visual.get("db_floor", base.db_floor)),
            radial_radius=float(visual.get("radial_radius", base.radial_radius)),
            radial_scale=float(visual.get("radial_scale", base.radial_scale)),
            particle_count=int(
                visual.get("particle_count", base.particle_count)
            ),
            particle_speed=float(
                visual.get("particle_speed", base.particle_speed)
            ),
            particle_lifetime=float(
                visual.get("particle_lifetime", base.particle_lifetime)
            ),
            particle_size=int(
                visual.get("particle_size", base.particle_size)
            ),
            beat_sensitivity=float(
                visual.get("beat_sensitivity", base.beat_sensitivity)
            ),
            particle_spawn_count=int(
                visual.get("particle_spawn_count", base.particle_spawn_count)
            ),
            glow=int(visual.get("glow", base.glow)),
            foreground_visible=bool(
                layers.get("foreground_visible", base.foreground_visible)
            ),
            background_visible=bool(
                layers.get("background_visible", base.background_visible)
            ),
            background_path=_as_path(
                layers.get("background", base.background_path), path
            ),
            foreground_path=_as_path(
                layers.get("foreground", base.foreground_path), path
            ),
        )
        config.validate()
        return config

    def save(self, name: str, config: VisualizationConfig) -> Path:
        name = name.strip()
        if not re.fullmatch(r"[A-Za-z0-9_-]+", name):
            raise ValueError(
                "preset name may contain only letters, numbers, hyphens, and underscores"
            )
        config.validate()
        self.directory.mkdir(parents=True, exist_ok=True)
        path = self.directory / f"{name}.json"

        def relative(path_value: Path | None) -> str | None:
            if path_value is None:
                return None
            try:
                return os.path.relpath(path_value, path.parent)
            except ValueError:
                return str(path_value)

        data = {
            "name": name.replace("-", " ").replace("_", " ").title(),
            "visualizer": {
                "mode": config.mode,
                "palette": config.palette,
                "gradient_start": config.gradient_start,
                "gradient_end": config.gradient_end,
                "amplitude_gain": config.amplitude_gain,
                "line_width": config.line_width,
                "fft_size": config.fft_size,
                "waveform_smoothing": config.waveform_smoothing,
                "smoothing": config.smoothing,
                "bar_count": config.bar_count,
                "db_floor": config.db_floor,
                "radial_radius": config.radial_radius,
                "radial_scale": config.radial_scale,
                "particle_count": config.particle_count,
                "particle_speed": config.particle_speed,
                "particle_lifetime": config.particle_lifetime,
                "particle_size": config.particle_size,
                "beat_sensitivity": config.beat_sensitivity,
                "particle_spawn_count": config.particle_spawn_count,
                "glow": config.glow,
            },
            "layers": {
                "background_visible": config.background_visible,
                "foreground_visible": config.foreground_visible,
                "background": relative(config.background_path),
                "foreground": relative(config.foreground_path),
            },
        }
        path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        return path

