from __future__ import annotations

import json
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
            "amplitude_gain",
            "line_width",
            "smoothing",
            "bar_count",
            "particle_count",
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
            amplitude_gain=float(visual.get("amplitude_gain", base.amplitude_gain)),
            line_width=int(visual.get("line_width", base.line_width)),
            smoothing=float(visual.get("smoothing", base.smoothing)),
            bar_count=int(visual.get("bar_count", base.bar_count)),
            particle_count=int(
                visual.get("particle_count", base.particle_count)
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

