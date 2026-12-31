# AudioViz

AudioViz plays WAV files or captures live audio and renders a responsive
waveform. Rendering is split into reusable audio source, background, visualizer,
and renderer modules under `scripts/audioviz`.

## Requirements

- Windows 10/11
- Python 3.10+
- PyAudio-compatible recording/playback devices
- WASAPI for speaker-output capture

Install dependencies:

```powershell
python -m venv virtualenv
.\virtualenv\Scripts\python.exe -m pip install -r requirements.txt
```

## Quick start

With no file, live capture mode must be selected:

```powershell
.\virtualenv\Scripts\python.exe scripts\makemovie.py .\Headache.wav
```

The default render uses:

- no image background, producing a solid black background;
- `quad_view_transparent.png` as a centered, transparent 16:9 foreground;
- a 1280 x 720 canvas;
- a 1-pixel waveform with 2.5x amplitude gain.
- the `base` JSON preset;
- a separate live control panel.

Visualize the default speaker output:

```powershell
.\virtualenv\Scripts\python.exe scripts\makemovie.py --system-audio
```

Visualize a microphone or another recording input:

```powershell
.\virtualenv\Scripts\python.exe scripts\makemovie.py --live
```

List the available recording devices:

```powershell
.\virtualenv\Scripts\python.exe scripts\makemovie.py --list-devices
```

Select one by index:

```powershell
.\virtualenv\Scripts\python.exe scripts\makemovie.py --live --device 1
```

## Image layers

The scene is composed in this order:

```text
background -> audio waveform -> transparent foreground
```

Set an image or animated GIF behind the waveform:

```powershell
.\virtualenv\Scripts\python.exe scripts\makemovie.py --system-audio --background .\wolf_1.gif
```

Override the default transparent quad overlay:

```powershell
.\virtualenv\Scripts\python.exe scripts\makemovie.py --system-audio --foreground .\custom-overlay.png
```

Disable the default foreground:

```powershell
.\virtualenv\Scripts\python.exe scripts\makemovie.py --system-audio --no-foreground
```

Backgrounds fill the complete output canvas. Foregrounds preserve their aspect
ratio and are centered on a transparent canvas. PNG transparency and animated
GIF timing are supported.

## Waveform controls

```powershell
.\virtualenv\Scripts\python.exe scripts\makemovie.py --system-audio `
  --amplitude-gain 4 `
  --line-width 1 `
  --chunk-size 1024
```

- `--amplitude-gain`: vertical sensitivity; larger values make quiet audio taller.
- `--line-width`: OpenCV line thickness in pixels.
- `--chunk-size`: audio samples fetched per update. Smaller values are more
  responsive; larger values are smoother but have more latency.
- `--width` and `--height`: output canvas resolution.
- `--sample-rate`: live-capture sample rate.
- `--fullscreen`: open the visualization in fullscreen mode.
- `--duration`: stop after a set number of seconds, useful for testing.
- `--visualizer`: select `waveform`, `spectrum`, `radial`, `particles`, or
  `combined`.
- `--palette`: select `neon`, `cyan-magenta`, `fire`, `ice`, or `monochrome`.
- `--controls` / `--no-controls`: show or hide the separate control panel.

For color and behavior experiments, edit
`scripts/audioviz/visualizers.py`. It documents the PCM scaling, point reuse,
vertical clipping, quiet/loud threshold, and BGR gradient calculation.

## Visualizer modes

```powershell
.\virtualenv\Scripts\python.exe scripts\makemovie.py --system-audio --visualizer spectrum
.\virtualenv\Scripts\python.exe scripts\makemovie.py --system-audio --visualizer radial
.\virtualenv\Scripts\python.exe scripts\makemovie.py --system-audio --visualizer particles
.\virtualenv\Scripts\python.exe scripts\makemovie.py --system-audio --visualizer combined
```

- `waveform`: the original low-latency time-domain waveform.
- `spectrum`: logarithmic FFT bars with temporal smoothing.
- `radial`: smoothed spectrum arranged around the center of the frame.
- `particles`: adaptive beat detection spawning short-lived particles.
- `combined`: waveform, radial spectrum, and particles in one scene.

The live control panel changes mode, palette, gain, line width, smoothing,
spectrum-bar count, particle limit, glow, and layer visibility without restarting
the audio source.

The panel now groups controls by the selected mode:

- **Common:** amplitude, glow, built-in/custom palette, gradient endpoints.
- **Waveform:** line width, analysis-window/FFT size, waveform smoothing.
- **Spectrum:** FFT size, bar count, smoothing, logarithmic dB floor.
- **Radial:** line width, FFT size, bar count, smoothing, base radius, and
  radial extension scale.
- **Particles:** particle limit, speed, lifetime, radius, beat threshold, and
  particles spawned per detected beat.

Every slider also has an editable numeric field. The gradient endpoints can be
typed as `#RRGGBB` values or selected with the native color picker. Choose
`custom` in the palette list to use them.

Use **Reset** to restore values from the currently loaded preset. **Save as...**
creates a new JSON file in `presets/`; the new preset immediately appears in the
preset selector and can be selected from later sessions.

## Presets

Presets are JSON files in `presets/`. List and select them with:

```powershell
.\virtualenv\Scripts\python.exe scripts\makemovie.py --list-presets
.\virtualenv\Scripts\python.exe scripts\makemovie.py --system-audio --preset base
```

`presets/base.json` contains the baseline visualizer and layer configuration.
Copy it to another name such as `presets/ambient.json` to create a new scene.
The preset selector in the control panel swaps visual settings and image paths
mid-play.

Supported preset structure:

```json
{
  "name": "Example",
  "visualizer": {
    "mode": "radial",
    "palette": "cyan-magenta",
    "gradient_start": "#14C8FF",
    "gradient_end": "#FF14C8",
    "amplitude_gain": 3.0,
    "line_width": 2,
    "fft_size": 4096,
    "waveform_smoothing": 0.2,
    "smoothing": 0.8,
    "bar_count": 96,
    "db_floor": -72.0,
    "radial_radius": 0.2,
    "radial_scale": 0.24,
    "particle_count": 240,
    "particle_speed": 100.0,
    "particle_lifetime": 1.0,
    "particle_size": 3,
    "beat_sensitivity": 1.25,
    "particle_spawn_count": 18,
    "glow": 2
  },
  "layers": {
    "background_visible": true,
    "foreground_visible": true,
    "background": "../wolf_1.gif",
    "foreground": "../quad_view_transparent.png"
  }
}
```

Paths inside presets are relative to the preset file. CLI visualizer, palette,
gain, line-width, background, and foreground options override the loaded preset
at startup.

Keep personal audio, backgrounds, overlays, and videos in the ignored `media/`
directory. Only required defaults such as `quad_view_transparent.png` are
tracked in Git. Refer to local media from a preset with a path such as
`../media/background.gif`.

## Testing

```powershell
.\virtualenv\Scripts\python.exe -m unittest discover -s tests -v
```

The previous Matplotlib implementation is preserved in
`scripts/makemovie_legacy.py`.

## Current issues

- File playback has no seek, pause, or timeline controls.
- Speaker capture currently targets the default Windows output device.
- Spectrum analysis assumes the selected sample rate and does not expose a
  configurable frequency window yet.
- Particle and radial modes are tuned for a 16:9 canvas; extreme aspect ratios
  may need additional balancing.
- The control panel and source window must remain on the same desktop session.
- GIFs and overlays are fully decoded into memory at startup, so very large
  animations can increase launch time and memory usage.
- Arbitrary third-party visualizer plugins are not implemented yet.
- The visualizer window is not currently an OBS virtual-camera or Spout output.
