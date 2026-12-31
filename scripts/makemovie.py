from __future__ import annotations

import argparse
import time
from pathlib import Path
from tkinter import TclError

import numpy as np

from audioviz.audio import (
    AudioPlayer,
    LiveAudioSource,
    SystemAudioSource,
    WaveFileSource,
    list_input_devices,
)
from audioviz.backgrounds import create_background, create_foreground
from audioviz.config import PALETTES, VISUALIZER_MODES, VisualizationConfig
from audioviz.controls import ControlPanel
from audioviz.presets import DEFAULT_PRESET_NAME, PresetStore
from audioviz.renderers import WindowRenderer
from audioviz.visualizers import VisualizerManager

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_FOREGROUND = REPOSITORY_ROOT / "quad_view_transparent.png"
PRESET_DIRECTORY = REPOSITORY_ROOT / "presets"


def positive_int(value: str) -> int:
    parsed = int(value)
    if parsed <= 0:
        raise argparse.ArgumentTypeError("must be greater than zero")
    return parsed


def positive_float(value: str) -> float:
    parsed = float(value)
    if parsed <= 0:
        raise argparse.ArgumentTypeError("must be greater than zero")
    return parsed


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Play a WAV file with an extensible audio visualizer."
    )
    parser.add_argument("file", nargs="?", type=Path, help="WAV file to visualize")
    parser.add_argument(
        "--background",
        type=Path,
        help="Background image or GIF; defaults to a solid black frame",
    )
    parser.add_argument(
        "--foreground",
        type=Path,
        default=DEFAULT_FOREGROUND,
        help=f"Overlay PNG/GIF (default: {DEFAULT_FOREGROUND.name})",
    )
    parser.add_argument(
        "--no-foreground",
        action="store_true",
        help="Disable the default transparent quad overlay",
    )
    parser.add_argument("--width", type=positive_int, default=1280)
    parser.add_argument("--height", type=positive_int, default=720)
    parser.add_argument("--chunk-size", type=positive_int, default=2048)
    parser.add_argument(
        "--line-width",
        type=positive_int,
        help="Waveform thickness in pixels (preset default)",
    )
    parser.add_argument(
        "--amplitude-gain",
        type=positive_float,
        help="Vertical waveform amplification (preset default)",
    )
    parser.add_argument(
        "--visualizer",
        choices=VISUALIZER_MODES,
        help="Visualization mode (preset default)",
    )
    parser.add_argument(
        "--palette",
        choices=tuple(PALETTES),
        help="Color palette (preset default)",
    )
    parser.add_argument(
        "--preset",
        default=DEFAULT_PRESET_NAME,
        help="Named JSON preset from the presets directory",
    )
    parser.add_argument(
        "--list-presets",
        action="store_true",
        help="List available presets and exit",
    )
    parser.add_argument(
        "--controls",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Open the live control panel (enabled by default)",
    )
    parser.add_argument("--fullscreen", action="store_true")
    parser.add_argument(
        "--live", action="store_true", help="Visualize a live audio input instead"
    )
    parser.add_argument(
        "--system-audio",
        action="store_true",
        help="Visualize speaker output using Windows WASAPI loopback",
    )
    parser.add_argument(
        "--device", type=int, help="Input device index (defaults to system input)"
    )
    parser.add_argument(
        "--sample-rate", type=positive_int, help="Live input sample rate"
    )
    parser.add_argument(
        "--list-devices", action="store_true", help="List audio input devices and exit"
    )
    parser.add_argument(
        "--duration",
        type=float,
        help="Stop automatically after this many seconds (useful for testing)",
    )
    return parser.parse_args()


def apply_cli_overrides(
    args: argparse.Namespace, config: VisualizationConfig
) -> None:
    if args.visualizer is not None:
        config.mode = args.visualizer
    if args.palette is not None:
        config.palette = args.palette
    if args.amplitude_gain is not None:
        config.amplitude_gain = args.amplitude_gain
    if args.line_width is not None:
        config.line_width = args.line_width
    if args.background is not None:
        config.background_path = args.background.resolve()
    if args.foreground is not None:
        config.foreground_path = args.foreground.resolve()
    if args.no_foreground:
        config.foreground_visible = False
    config.validate()


def run_visualizer(
    args: argparse.Namespace,
    config: VisualizationConfig,
    presets: PresetStore,
    source: WaveFileSource | LiveAudioSource | SystemAudioSource,
    playback: AudioPlayer | LiveAudioSource | SystemAudioSource,
) -> None:
    background = create_background(
        config.background_path if config.background_visible else None,
        args.width,
        args.height,
    )
    foreground_path = (
        config.foreground_path if config.foreground_visible else None
    )
    foreground = create_foreground(foreground_path, args.width, args.height)
    loaded_background = config.background_path if config.background_visible else None
    loaded_foreground = foreground_path
    visualizer = VisualizerManager(config)
    canvas = np.empty((args.height, args.width, 3), dtype=np.uint8)
    samples: np.ndarray | None = None
    renderer: WindowRenderer | None = None
    started_at = time.perf_counter()
    chunks_rendered = 0
    controls: ControlPanel | None = None

    def load_preset(name: str) -> None:
        config.apply(presets.load(name))

    try:
        if args.controls:
            try:
                controls = ControlPanel(
                    config, presets, args.preset, load_preset
                )
            except TclError as exc:
                print(f"Control panel unavailable: {exc}")
        renderer = WindowRenderer(fullscreen=args.fullscreen)
        playback.start()
        if args.live:
            description = (
                f"live input {source.device_index}: {source.device_name}"
            )
        else:
            description = str(args.file)
        print(
            f"Visualizing {description} at {source.format.sample_rate} Hz. "
            "Press Q or Esc to stop."
        )

        while True:
            latest = playback.read_latest()
            if latest is not None:
                samples = latest
            if playback.finished and latest is None:
                break
            if args.duration is not None and (
                time.perf_counter() - started_at >= args.duration
            ):
                break
            if samples is None:
                continue

            elapsed = time.perf_counter() - started_at
            desired_background = (
                config.background_path if config.background_visible else None
            )
            desired_foreground = (
                config.foreground_path if config.foreground_visible else None
            )
            if desired_background != loaded_background:
                background = create_background(
                    desired_background, args.width, args.height
                )
                loaded_background = desired_background
            if desired_foreground != loaded_foreground:
                foreground = create_foreground(
                    desired_foreground, args.width, args.height
                )
                loaded_foreground = desired_foreground
            background.render_into(canvas, elapsed)
            visualizer.render(
                canvas, samples, source.format.sample_width, elapsed
            )
            if foreground is not None:
                foreground.composite_over(canvas, elapsed)
            chunks_rendered += 1
            if not renderer.render(canvas):
                break
            if controls is not None and not controls.update():
                controls = None
    finally:
        if controls is not None:
            controls.close()
        if renderer is not None:
            renderer.close()

    print(f"Rendered {chunks_rendered} audio chunks")


def main() -> int:
    args = parse_args()
    presets = PresetStore(PRESET_DIRECTORY)
    if args.duration is not None and args.duration <= 0:
        print("Error: --duration must be greater than zero")
        return 2

    try:
        if args.list_presets:
            for name in presets.names():
                print(name)
            return 0
        if args.list_devices:
            for device in list_input_devices():
                print(
                    f"{device['index']}: {device['name']} "
                    f"({device['max_channels']} ch, {device['sample_rate']} Hz)"
                )
            return 0

        defaults = VisualizationConfig(
            foreground_path=DEFAULT_FOREGROUND.resolve()
        )
        config = presets.load(args.preset, defaults)
        apply_cli_overrides(args, config)

        live_mode = args.live or args.system_audio
        if live_mode and args.file is not None:
            raise ValueError("provide either a WAV file or live mode, not both")
        if not live_mode and args.file is None:
            raise ValueError("provide a WAV file or use --live/--system-audio")
        if not live_mode and (
            args.device is not None or args.sample_rate is not None
        ):
            raise ValueError(
                "--device and --sample-rate are only valid with live mode"
            )
        if args.system_audio and args.device is not None:
            raise ValueError(
                "--system-audio selects the device automatically; "
                "use --live --device for manual selection"
            )

        if live_mode:
            args.live = True
            if args.system_audio:
                with SystemAudioSource(
                    args.chunk_size, args.sample_rate or 48000
                ) as source:
                    run_visualizer(args, config, presets, source, source)
            else:
                with LiveAudioSource(
                    args.chunk_size, args.device, args.sample_rate
                ) as source:
                    run_visualizer(args, config, presets, source, source)
        else:
            with WaveFileSource(args.file, args.chunk_size) as source:
                player = AudioPlayer(source)
                try:
                    run_visualizer(args, config, presets, source, player)
                finally:
                    player.close()
    except (FileNotFoundError, ValueError, OSError, RuntimeError) as exc:
        print(f"Error: {exc}")
        return 1

    print("Process finished")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
