from __future__ import annotations

import queue
import threading
import wave
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np


@dataclass(frozen=True)
class AudioFormat:
    channels: int
    sample_rate: int
    sample_width: int


class WaveFileSource:
    """Reads a WAV file in fixed-size chunks."""

    def __init__(self, path: str | Path, chunk_size: int = 2048) -> None:
        self.path = Path(path)
        if not self.path.is_file():
            raise FileNotFoundError(f"Audio file does not exist: {self.path}")

        try:
            self._wav = wave.open(str(self.path), "rb")
        except (EOFError, wave.Error) as exc:
            raise ValueError(f"Unsupported or invalid WAV file: {self.path}") from exc

        self.chunk_size = chunk_size
        self.format = AudioFormat(
            channels=self._wav.getnchannels(),
            sample_rate=self._wav.getframerate(),
            sample_width=self._wav.getsampwidth(),
        )

    def read(self) -> bytes:
        return self._wav.readframes(self.chunk_size)

    def close(self) -> None:
        self._wav.close()

    def __enter__(self) -> WaveFileSource:
        return self

    def __exit__(self, *_args: object) -> None:
        self.close()


def list_input_devices() -> list[dict[str, Any]]:
    """Return recording devices with stable indexes and useful capabilities."""
    try:
        import pyaudio
    except ImportError as exc:
        raise RuntimeError(
            "PyAudio is required for live capture; install requirements.txt"
        ) from exc

    audio = pyaudio.PyAudio()
    try:
        devices = []
        for index in range(audio.get_device_count()):
            info = audio.get_device_info_by_index(index)
            if info["maxInputChannels"] > 0:
                devices.append(
                    {
                        "index": index,
                        "name": info["name"],
                        "max_channels": info["maxInputChannels"],
                        "sample_rate": int(info["defaultSampleRate"]),
                    }
                )
        return devices
    finally:
        audio.terminate()


class SystemAudioSource:
    """Captures the default Windows speaker output through WASAPI loopback."""

    def __init__(
        self,
        chunk_size: int = 2048,
        sample_rate: int = 48000,
        latency_chunks: int = 2,
    ) -> None:
        try:
            import soundcard
        except ImportError as exc:
            raise RuntimeError(
                "soundcard is required for speaker capture; install requirements.txt"
            ) from exc

        self._soundcard = soundcard
        self._speaker = soundcard.default_speaker()
        self.device_index = self._speaker.id
        self.device_name = f"Loopback: {self._speaker.name}"
        self.chunk_size = chunk_size
        self.sample_rate = sample_rate
        self.format = AudioFormat(
            channels=1,
            sample_rate=sample_rate,
            sample_width=2,
        )
        self._samples: queue.Queue[np.ndarray] = queue.Queue(maxsize=latency_chunks)
        self._stop = threading.Event()
        self._finished = threading.Event()
        self._error: Exception | None = None
        self._thread = threading.Thread(target=self._capture, daemon=True)

    def _capture(self) -> None:
        try:
            microphone = self._soundcard.get_microphone(
                self._speaker.id, include_loopback=True
            )
            with microphone.recorder(
                samplerate=self.sample_rate, channels=2
            ) as recorder:
                while not self._stop.is_set():
                    frames = recorder.record(numframes=self.chunk_size)
                    samples = np.clip(
                        frames[:, 0] * 32767.0, -32768.0, 32767.0
                    ).astype(np.float32)
                    try:
                        self._samples.put_nowait(samples)
                    except queue.Full:
                        try:
                            self._samples.get_nowait()
                        except queue.Empty:
                            pass
                        self._samples.put_nowait(samples)
        except Exception as exc:
            self._error = exc
        finally:
            self._finished.set()

    def start(self) -> None:
        if not self._thread.is_alive():
            self._thread.start()

    def read_latest(self, timeout: float = 0.1) -> np.ndarray | None:
        try:
            return self._samples.get(timeout=timeout)
        except queue.Empty:
            if self._error is not None:
                raise RuntimeError(
                    f"Could not capture speaker output: {self._error}"
                ) from self._error
            return None

    @property
    def finished(self) -> bool:
        return self._finished.is_set() and self._samples.empty()

    def close(self) -> None:
        self._stop.set()
        if self._thread.is_alive() and self._thread.ident != threading.get_ident():
            self._thread.join(timeout=2)

    def __enter__(self) -> SystemAudioSource:
        return self

    def __exit__(self, *_args: object) -> None:
        self.close()


class LiveAudioSource:
    """Captures live audio and exposes the newest chunk to a visualizer."""

    def __init__(
        self,
        chunk_size: int = 2048,
        device_index: int | None = None,
        sample_rate: int | None = None,
        latency_chunks: int = 2,
    ) -> None:
        try:
            import pyaudio
        except ImportError as exc:
            raise RuntimeError(
                "PyAudio is required for live capture; install requirements.txt"
            ) from exc

        self._pyaudio = pyaudio
        self._audio = pyaudio.PyAudio()
        self._samples: queue.Queue[np.ndarray] = queue.Queue(maxsize=latency_chunks)
        self._finished = threading.Event()

        if device_index is None:
            device_index = self._audio.get_default_input_device_info()["index"]
        device = self._audio.get_device_info_by_index(device_index)
        if device["maxInputChannels"] < 1:
            self._audio.terminate()
            raise ValueError(f"Device {device_index} does not support audio input")

        channels = min(2, int(device["maxInputChannels"]))
        rate = sample_rate or int(device["defaultSampleRate"])
        self.device_index = device_index
        self.device_name = device["name"]
        self.chunk_size = chunk_size
        self.format = AudioFormat(
            channels=channels,
            sample_rate=rate,
            sample_width=2,
        )
        self._stream = self._audio.open(
            format=pyaudio.paInt16,
            channels=channels,
            rate=rate,
            input=True,
            input_device_index=device_index,
            frames_per_buffer=chunk_size,
            stream_callback=self._callback,
            start=False,
        )

    def _callback(
        self, in_data: bytes, _frame_count: int, _time_info: object, _status: int
    ) -> tuple[None, int]:
        if in_data:
            samples = decode_pcm(in_data, self.format)
            try:
                self._samples.put_nowait(samples)
            except queue.Full:
                try:
                    self._samples.get_nowait()
                except queue.Empty:
                    pass
                self._samples.put_nowait(samples)
        return None, self._pyaudio.paContinue

    def start(self) -> None:
        if not self._stream.is_active():
            self._stream.start_stream()

    def read_latest(self, timeout: float = 0.1) -> np.ndarray | None:
        try:
            return self._samples.get(timeout=timeout)
        except queue.Empty:
            return None

    @property
    def finished(self) -> bool:
        return self._finished.is_set()

    def close(self) -> None:
        if self._stream.is_active():
            self._stream.stop_stream()
        self._stream.close()
        self._audio.terminate()
    def __enter__(self) -> LiveAudioSource:
        return self

    def __exit__(self, *_args: object) -> None:
        self.close()


def decode_pcm(data: bytes, audio_format: AudioFormat) -> np.ndarray:
    """Decode one-channel PCM samples without Python-level unpacking."""
    if not data:
        return np.empty(0, dtype=np.float32)

    width = audio_format.sample_width
    if width == 1:
        samples = np.frombuffer(data, dtype=np.uint8).astype(np.int16)
        samples -= 128
    elif width == 2:
        samples = np.frombuffer(data, dtype=np.int16)
    elif width == 3:
        raw = np.frombuffer(data, dtype=np.uint8).reshape(-1, 3)
        samples = (
            raw[:, 0].astype(np.int32)
            | (raw[:, 1].astype(np.int32) << 8)
            | (raw[:, 2].astype(np.int32) << 16)
        )
        samples = np.where(samples & 0x800000, samples - 0x1000000, samples)
    elif width == 4:
        samples = np.frombuffer(data, dtype=np.int32)
    else:
        raise ValueError(f"Unsupported PCM sample width: {width} bytes")

    if audio_format.channels > 1:
        samples = samples.reshape(-1, audio_format.channels)[:, 0]
    return samples.astype(np.float32, copy=False)


class AudioPlayer:
    """Plays a source with PyAudio callbacks and exposes coalesced visual data."""

    def __init__(self, source: WaveFileSource, latency_chunks: int = 2) -> None:
        try:
            import pyaudio
        except ImportError as exc:
            raise RuntimeError(
                "PyAudio is required for playback; install requirements.txt"
            ) from exc

        self._pyaudio = pyaudio
        self.source = source
        self._audio = pyaudio.PyAudio()
        self._samples: queue.Queue[np.ndarray] = queue.Queue(maxsize=latency_chunks)
        self._finished = threading.Event()
        self._stream = self._audio.open(
            format=self._audio.get_format_from_width(source.format.sample_width),
            channels=source.format.channels,
            rate=source.format.sample_rate,
            output=True,
            frames_per_buffer=source.chunk_size,
            stream_callback=self._callback,
        )

    def _callback(
        self, _in_data: bytes, frame_count: int, _time_info: object, _status: int
    ) -> tuple[bytes, int]:
        data = self.source.read()
        expected_size = (
            frame_count
            * self.source.format.channels
            * self.source.format.sample_width
        )
        if not data:
            self._finished.set()
            return bytes(expected_size), self._pyaudio.paComplete

        samples = decode_pcm(data, self.source.format)
        self._offer_latest(samples)
        if len(data) < expected_size:
            self._finished.set()
            return (
                data + bytes(expected_size - len(data)),
                self._pyaudio.paComplete,
            )
        return data, self._pyaudio.paContinue

    def _offer_latest(self, samples: np.ndarray) -> None:
        try:
            self._samples.put_nowait(samples)
        except queue.Full:
            try:
                self._samples.get_nowait()
            except queue.Empty:
                pass
            self._samples.put_nowait(samples)

    def start(self) -> None:
        if not self._stream.is_active():
            self._stream.start_stream()

    def read_latest(self, timeout: float = 0.1) -> np.ndarray | None:
        try:
            return self._samples.get(timeout=timeout)
        except queue.Empty:
            return None

    @property
    def finished(self) -> bool:
        return self._finished.is_set() and self._samples.empty()

    def close(self) -> None:
        if self._stream.is_active():
            self._stream.stop_stream()
        self._stream.close()
        self._audio.terminate()
