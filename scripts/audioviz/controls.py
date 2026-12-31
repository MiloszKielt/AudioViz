from __future__ import annotations

from dataclasses import replace
from tkinter import (
    BooleanVar,
    DoubleVar,
    IntVar,
    Label,
    StringVar,
    TclError,
    Tk,
    colorchooser,
    messagebox,
    simpledialog,
    ttk,
)
from typing import Callable

from .config import (
    CUSTOM_PALETTE,
    PALETTES,
    VISUALIZER_MODES,
    VisualizationConfig,
)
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
        self.current_preset = current_preset
        self.baseline = replace(config)
        self._closed = False
        self._syncing = False
        self.root = Tk()
        self.root.title("AudioViz Controls")
        self.root.geometry("420x900")
        self.root.protocol("WM_DELETE_WINDOW", self.close)

        self.preset = StringVar(value=current_preset)
        self.mode = StringVar(value=config.mode)
        self.palette = StringVar(value=config.palette)
        self.gradient_start = StringVar(value=config.gradient_start)
        self.gradient_end = StringVar(value=config.gradient_end)
        self.amplitude = DoubleVar(value=config.amplitude_gain)
        self.line_width = IntVar(value=config.line_width)
        self.fft_size = IntVar(value=config.fft_size)
        self.waveform_smoothing = DoubleVar(value=config.waveform_smoothing)
        self.smoothing = DoubleVar(value=config.smoothing)
        self.bar_count = IntVar(value=config.bar_count)
        self.db_floor = DoubleVar(value=config.db_floor)
        self.radial_radius = DoubleVar(value=config.radial_radius)
        self.radial_scale = DoubleVar(value=config.radial_scale)
        self.particle_count = IntVar(value=config.particle_count)
        self.particle_speed = DoubleVar(value=config.particle_speed)
        self.particle_lifetime = DoubleVar(value=config.particle_lifetime)
        self.particle_size = IntVar(value=config.particle_size)
        self.beat_sensitivity = DoubleVar(value=config.beat_sensitivity)
        self.particle_spawn_count = IntVar(value=config.particle_spawn_count)
        self.glow = IntVar(value=config.glow)
        self.background = BooleanVar(value=config.background_visible)
        self.foreground = BooleanVar(value=config.foreground_visible)

        container = ttk.Frame(self.root, padding=12)
        container.pack(fill="both", expand=True)
        preset_row = ttk.Frame(container)
        preset_row.pack(fill="x", pady=(0, 8))
        ttk.Label(preset_row, text="Preset", width=11).pack(side="left")
        self.preset_box = ttk.Combobox(
            preset_row,
            textvariable=self.preset,
            values=self.presets.names(),
            state="readonly",
        )
        self.preset_box.pack(side="left", fill="x", expand=True)
        self.preset_box.bind("<<ComboboxSelected>>", self._load_preset)
        ttk.Button(
            preset_row, text="Reset", command=self._reset, width=8
        ).pack(side="left", padx=(5, 0))
        ttk.Button(
            preset_row, text="Save as...", command=self._save_as, width=10
        ).pack(side="left", padx=(5, 0))

        common = ttk.LabelFrame(container, text="Common", padding=8)
        common.pack(fill="x", pady=4)
        self._selector(
            common,
            "Mode",
            self.mode,
            VISUALIZER_MODES,
            self._mode_changed,
        )
        self._selector(
            common,
            "Palette",
            self.palette,
            (*PALETTES, CUSTOM_PALETTE),
            self._palette_changed,
        )
        self._scale(common, "Amplitude", self.amplitude, 0.2, 8.0)
        self._scale(common, "Glow", self.glow, 0, 12, digits=0)
        self._color_row(common, "Gradient start", self.gradient_start)
        self._color_row(common, "Gradient end", self.gradient_end)

        self.mode_sections: dict[str, ttk.LabelFrame] = {}
        waveform = self._section(container, "Waveform")
        self._scale(waveform, "Line width", self.line_width, 1, 10, digits=0)
        self._scale(
            waveform, "FFT size", self.fft_size, 256, 8192, digits=0
        )
        self._scale(
            waveform, "Smoothing", self.waveform_smoothing, 0.0, 0.95
        )

        spectrum = self._section(container, "Spectrum")
        self._scale(spectrum, "Bars", self.bar_count, 8, 160, digits=0)
        self._scale(spectrum, "FFT size", self.fft_size, 256, 8192, digits=0)
        self._scale(spectrum, "Smoothing", self.smoothing, 0.0, 0.98)
        self._scale(spectrum, "Floor (dB)", self.db_floor, -120, -12)

        radial = self._section(container, "Radial")
        self._scale(radial, "Line width", self.line_width, 1, 10, digits=0)
        self._scale(radial, "Bars", self.bar_count, 8, 160, digits=0)
        self._scale(radial, "FFT size", self.fft_size, 256, 8192, digits=0)
        self._scale(radial, "Smoothing", self.smoothing, 0.0, 0.98)
        self._scale(radial, "Base radius", self.radial_radius, 0.05, 0.45)
        self._scale(radial, "Radial scale", self.radial_scale, 0.05, 0.6)

        particles = self._section(container, "Particles")
        self._scale(
            particles, "Particle limit", self.particle_count, 20, 1000, digits=0
        )
        self._scale(particles, "Speed", self.particle_speed, 20, 400)
        self._scale(particles, "Lifetime", self.particle_lifetime, 0.2, 5.0)
        self._scale(particles, "Size", self.particle_size, 1, 12, digits=0)
        self._scale(
            particles, "Beat threshold", self.beat_sensitivity, 1.05, 3.0
        )
        self._scale(
            particles,
            "Spawn count",
            self.particle_spawn_count,
            1,
            80,
            digits=0,
        )

        layers = ttk.LabelFrame(container, text="Layers", padding=8)
        layers.pack(fill="x", pady=4)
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
            container,
            text="Use sliders or type exact values, then press Enter.",
            foreground="#666666",
        ).pack(anchor="w", pady=(8, 0))
        self._show_mode_sections()

    def _section(self, parent: ttk.Frame, title: str) -> ttk.LabelFrame:
        frame = ttk.LabelFrame(parent, text=title, padding=8)
        self.mode_sections[title.lower()] = frame
        return frame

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
        digits: int = 2,
    ) -> None:
        row = ttk.Frame(parent)
        row.pack(fill="x", pady=4)
        ttk.Label(row, text=label, width=13).pack(anchor="w")
        controls = ttk.Frame(row)
        controls.pack(fill="x")
        scale = ttk.Scale(
            controls,
            from_=minimum,
            to=maximum,
            variable=variable,
            command=lambda _value: self._sync(),
        )
        scale.pack(side="left", fill="x", expand=True)
        entry_value = StringVar(value=str(variable.get()))
        entry = ttk.Entry(controls, textvariable=entry_value, width=7)
        entry.pack(side="left", padx=(6, 0))

        def commit(_event: object = None) -> None:
            try:
                parsed = (
                    float(entry_value.get())
                    if isinstance(variable, DoubleVar)
                    else int(float(entry_value.get()))
                )
                variable.set(min(maximum, max(minimum, parsed)))
                self._sync()
            except (TclError, ValueError):
                messagebox.showerror("Invalid value", f"{label} must be numeric.")
                entry_value.set(str(variable.get()))

        def update_entry(*_args: object) -> None:
            value = variable.get()
            entry_value.set(
                f"{value:.{digits}f}" if digits else str(int(round(value)))
            )

        entry.bind("<Return>", commit)
        entry.bind("<FocusOut>", commit)
        variable.trace_add("write", update_entry)
        update_entry()

    def _color_row(self, parent: ttk.Frame, label: str, variable: StringVar) -> None:
        row = ttk.Frame(parent)
        row.pack(fill="x", pady=3)
        ttk.Label(row, text=label, width=13).pack(side="left")
        entry = ttk.Entry(row, textvariable=variable, width=9)
        entry.pack(side="left")
        preview = Label(row, width=4, background=variable.get())
        preview.pack(side="left", padx=6)

        def choose() -> None:
            result = colorchooser.askcolor(
                color=variable.get(),
                title=f"Choose {label.lower()}",
                parent=self.root,
            )
            if result[1]:
                variable.set(result[1].upper())
                self.palette.set(CUSTOM_PALETTE)
                self._sync()

        def update(*_args: object) -> None:
            value = variable.get()
            if len(value) == 7 and value.startswith("#"):
                try:
                    int(value[1:], 16)
                except ValueError:
                    return
                preview.configure(background=value)
                self.palette.set(CUSTOM_PALETTE)
                self._sync()

        variable.trace_add("write", update)
        ttk.Button(row, text="Choose", command=choose).pack(side="right")
        entry.bind("<Return>", update)
        entry.bind("<FocusOut>", update)

    def _show_mode_sections(self) -> None:
        for frame in self.mode_sections.values():
            frame.pack_forget()
        mode = self.mode.get()
        section_names = {
            "waveform": ("waveform",),
            "spectrum": ("spectrum",),
            "radial": ("radial",),
            "particles": ("particles",),
            "combined": ("waveform", "spectrum", "radial", "particles"),
        }.get(mode, ())
        for name in section_names:
            self.mode_sections[name].pack(fill="x", pady=4)

    def _mode_changed(self) -> None:
        self._sync()
        self._show_mode_sections()

    def _palette_changed(self) -> None:
        if self.palette.get() != CUSTOM_PALETTE:
            first, second = PALETTES[self.palette.get()]
            self.gradient_start.set(
                "#{:02X}{:02X}{:02X}".format(first[2], first[1], first[0])
            )
            self.gradient_end.set(
                "#{:02X}{:02X}{:02X}".format(second[2], second[1], second[0])
            )
        self._sync()

    def _sync(self) -> None:
        if self._syncing:
            return
        self.config.mode = self.mode.get()
        self.config.palette = self.palette.get()
        self.config.gradient_start = self.gradient_start.get()
        self.config.gradient_end = self.gradient_end.get()
        self.config.amplitude_gain = float(self.amplitude.get())
        self.config.line_width = int(round(self.line_width.get()))
        self.config.fft_size = int(round(self.fft_size.get()))
        self.config.waveform_smoothing = float(self.waveform_smoothing.get())
        self.config.smoothing = float(self.smoothing.get())
        self.config.bar_count = int(round(self.bar_count.get()))
        self.config.db_floor = float(self.db_floor.get())
        self.config.radial_radius = float(self.radial_radius.get())
        self.config.radial_scale = float(self.radial_scale.get())
        self.config.particle_count = int(round(self.particle_count.get()))
        self.config.particle_speed = float(self.particle_speed.get())
        self.config.particle_lifetime = float(self.particle_lifetime.get())
        self.config.particle_size = int(round(self.particle_size.get()))
        self.config.beat_sensitivity = float(self.beat_sensitivity.get())
        self.config.particle_spawn_count = int(
            round(self.particle_spawn_count.get())
        )
        self.config.glow = int(round(self.glow.get()))
        self.config.background_visible = self.background.get()
        self.config.foreground_visible = self.foreground.get()

    def _load_preset(self, _event: object = None) -> None:
        try:
            self.on_preset(self.preset.get())
            self.baseline = replace(self.config)
            self.refresh()
        except (OSError, ValueError) as exc:
            messagebox.showerror("Could not load preset", str(exc), parent=self.root)

    def _save_as(self) -> None:
        self._sync()
        name = simpledialog.askstring(
            "Save preset", "Preset name (letters, numbers, - or _):", parent=self.root
        )
        if not name:
            return
        try:
            self.presets.save(name, self.config)
            self.current_preset = name
            self.preset.set(name)
            self.preset_box.configure(values=self.presets.names())
            self.baseline = replace(self.config)
            messagebox.showinfo(
                "Preset saved",
                f"Saved preset '{name}'.",
                parent=self.root,
            )
        except (OSError, ValueError) as exc:
            messagebox.showerror("Could not save preset", str(exc), parent=self.root)

    def _reset(self) -> None:
        self.config.apply(self.baseline)
        self.refresh()

    def refresh(self) -> None:
        self._syncing = True
        try:
            self.mode.set(self.config.mode)
            self.palette.set(self.config.palette)
            self.gradient_start.set(self.config.gradient_start)
            self.gradient_end.set(self.config.gradient_end)
            self.amplitude.set(self.config.amplitude_gain)
            self.line_width.set(self.config.line_width)
            self.fft_size.set(self.config.fft_size)
            self.waveform_smoothing.set(self.config.waveform_smoothing)
            self.smoothing.set(self.config.smoothing)
            self.bar_count.set(self.config.bar_count)
            self.db_floor.set(self.config.db_floor)
            self.radial_radius.set(self.config.radial_radius)
            self.radial_scale.set(self.config.radial_scale)
            self.particle_count.set(self.config.particle_count)
            self.particle_speed.set(self.config.particle_speed)
            self.particle_lifetime.set(self.config.particle_lifetime)
            self.particle_size.set(self.config.particle_size)
            self.beat_sensitivity.set(self.config.beat_sensitivity)
            self.particle_spawn_count.set(self.config.particle_spawn_count)
            self.glow.set(self.config.glow)
            self.background.set(self.config.background_visible)
            self.foreground.set(self.config.foreground_visible)
        finally:
            self._syncing = False
        self._show_mode_sections()

    def update(self) -> bool:
        if self._closed:
            return False
        try:
            self.root.update()
            return True
        except TclError:
            self._closed = True
            return False

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        try:
            self.root.destroy()
        except TclError:
            pass
