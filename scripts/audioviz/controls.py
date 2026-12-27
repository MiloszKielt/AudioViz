from __future__ import annotations

from tkinter import BooleanVar, DoubleVar, IntVar, StringVar, TclError, Tk, ttk
from typing import Callable

from .config import PALETTES, VISUALIZER_MODES, VisualizationConfig
from .presets import PresetStore


class ControlPanel:
    """Tk controls that mutate the shared visualization configuration."""

    def __init__(
        self,
        config: VisualizationConfig,
        presets: PresetStore,
        current_preset: str,
        on_preset: Callable[[str], None],
    ) -> None:
        self.config = config
        self.presets = presets
        self.on_preset = on_preset
        self._closed = False
        self.root = Tk()
        self.root.title("AudioViz Controls")
        self.root.geometry("360x520")
        self.root.protocol("WM_DELETE_WINDOW", self.close)

        self.preset = StringVar(value=current_preset)
        self.mode = StringVar(value=config.mode)
        self.palette = StringVar(value=config.palette)
        self.amplitude = DoubleVar(value=config.amplitude_gain)
        self.line_width = IntVar(value=config.line_width)
        self.smoothing = DoubleVar(value=config.smoothing)
        self.bar_count = IntVar(value=config.bar_count)
        self.particle_count = IntVar(value=config.particle_count)
        self.glow = IntVar(value=config.glow)
        self.background = BooleanVar(value=config.background_visible)
        self.foreground = BooleanVar(value=config.foreground_visible)

        outer = ttk.Frame(self.root, padding=12)
        outer.pack(fill="both", expand=True)
        self._selector(
            outer,
            "Preset",
            self.preset,
            self.presets.names(),
            self._load_preset,
        )
        self._selector(
            outer, "Mode", self.mode, VISUALIZER_MODES, self._sync
        )
        self._selector(
            outer, "Palette", self.palette, tuple(PALETTES), self._sync
        )
        self._scale(outer, "Amplitude", self.amplitude, 0.2, 8.0, self._sync)
        self._scale(
            outer,
            "Line width",
            self.line_width,
            1,
            10,
            self._sync,
            digits=0,
        )
        self._scale(
            outer, "Smoothing", self.smoothing, 0.0, 0.98, self._sync
        )
        self._scale(
            outer,
            "Spectrum bars",
            self.bar_count,
            8,
            160,
            self._sync,
            digits=0,
        )
        self._scale(
            outer,
            "Particle limit",
            self.particle_count,
            20,
            600,
            self._sync,
            digits=0,
        )
        self._scale(outer, "Glow", self.glow, 0, 12, self._sync, digits=0)
        layers = ttk.LabelFrame(outer, text="Layers", padding=8)
        layers.pack(fill="x", pady=(8, 0))
        ttk.Checkbutton(
            layers,
            text="Background visible",
            variable=self.background,
            command=self._sync,
        ).pack(anchor="w")
        ttk.Checkbutton(
            layers,
            text="Foreground visible",
            variable=self.foreground,
            command=self._sync,
        ).pack(anchor="w")
        ttk.Label(
            outer,
            text="Changes apply while the visualization is running.",
            foreground="#666666",
        ).pack(anchor="w", pady=(10, 0))

    def _selector(
        self,
        parent: ttk.Frame,
        label: str,
        variable: StringVar,
        values: tuple[str, ...] | list[str],
        command: Callable[[], None],
    ) -> None:
        row = ttk.Frame(parent)
        row.pack(fill="x", pady=2)
        ttk.Label(row, text=label, width=13).pack(side="left")
        box = ttk.Combobox(
            row, textvariable=variable, values=values, state="readonly"
        )
        box.pack(side="right", fill="x", expand=True)
        box.bind("<<ComboboxSelected>>", lambda _event: command())

    def _scale(
        self,
        parent: ttk.Frame,
        label: str,
        variable: DoubleVar | IntVar,
        minimum: float,
        maximum: float,
        command: Callable[[], None],
        digits: int = 2,
    ) -> None:
        row = ttk.Frame(parent)
        row.pack(fill="x", pady=5)
        ttk.Label(row, text=label, width=13).pack(anchor="w")
        scale = ttk.Scale(
            row,
            from_=minimum,
            to=maximum,
            variable=variable,
            command=lambda _value: command(),
        )
        scale.pack(fill="x")
        value = ttk.Label(row, text=str(variable.get()))
        value.pack(anchor="e")

        def update_label(*_args: object) -> None:
            number = variable.get()
            value.configure(
                text=f"{number:.{digits}f}"
                if digits
                else str(int(round(number)))
            )

        variable.trace_add("write", update_label)
        update_label()

    def _sync(self) -> None:
        self.config.mode = self.mode.get()
        self.config.palette = self.palette.get()
        self.config.amplitude_gain = float(self.amplitude.get())
        self.config.line_width = int(round(self.line_width.get()))
        self.config.smoothing = float(self.smoothing.get())
        self.config.bar_count = int(round(self.bar_count.get()))
        self.config.particle_count = int(round(self.particle_count.get()))
        self.config.glow = int(round(self.glow.get()))
        self.config.background_visible = self.background.get()
        self.config.foreground_visible = self.foreground.get()

    def _load_preset(self) -> None:
        name = self.preset.get()
        self.on_preset(name)
        self.refresh()

    def refresh(self) -> None:
        self.mode.set(self.config.mode)
        self.palette.set(self.config.palette)
        self.amplitude.set(self.config.amplitude_gain)
        self.line_width.set(self.config.line_width)
        self.smoothing.set(self.config.smoothing)
        self.bar_count.set(self.config.bar_count)
        self.particle_count.set(self.config.particle_count)
        self.glow.set(self.config.glow)
        self.background.set(self.config.background_visible)
        self.foreground.set(self.config.foreground_visible)

    def update(self) -> bool:
        if self._closed:
            return False
        try:
            self.root.update()
            return True
        except TclError:
            self._closed = True
            return False

    @property
    def is_open(self) -> bool:
        return not self._closed

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        try:
            self.root.destroy()
        except TclError:
            pass
