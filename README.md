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

For color and behavior experiments, edit
`scripts/audioviz/visualizers.py`. It documents the PCM scaling, point reuse,
vertical clipping, quiet/loud threshold, and BGR gradient calculation.

## Testing

```powershell
.\virtualenv\Scripts\python.exe -m unittest discover -s tests -v
```

The previous Matplotlib implementation is preserved in
`scripts/makemovie_legacy.py`.

## Current issues

- File playback has no seek, pause, or timeline controls.
- Speaker capture currently targets the default Windows output device.
- Live capture uses one selected PCM channel for the waveform.
- GIFs and overlays are fully decoded into memory at startup, so very large
  animations can increase launch time and memory usage.
- Video backgrounds and visualizer plugins are not implemented yet.
- The visualizer window is not currently an OBS virtual-camera or Spout output.
