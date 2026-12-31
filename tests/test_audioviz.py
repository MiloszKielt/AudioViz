import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from audioviz.audio import AudioFormat, decode_pcm, list_input_devices
from audioviz.backgrounds import ImageBackground, ImageForeground, SolidBackground
from audioviz.config import VisualizationConfig
from audioviz.presets import PresetStore
from audioviz.visualizers import VisualizerManager, WaveformVisualizer, _color_for


class AudioDecodingTests(unittest.TestCase):
    def test_decodes_stereo_to_first_channel_without_unpacking(self) -> None:
        interleaved = np.array([100, 900, -200, 800], dtype=np.int16).tobytes()

        samples = decode_pcm(
            interleaved, AudioFormat(channels=2, sample_rate=44100, sample_width=2)
        )

        np.testing.assert_array_equal(samples, np.array([100, -200], dtype=np.float32))

    def test_decodes_signed_24_bit_samples(self) -> None:
        samples = decode_pcm(
            bytes((0x00, 0x00, 0x80, 0xFF, 0xFF, 0xFF)),
            AudioFormat(channels=1, sample_rate=48000, sample_width=3),
        )

        np.testing.assert_array_equal(samples, np.array([-8388608, -1]))

    def test_input_device_listing_reports_only_recording_devices(self) -> None:
        devices = list_input_devices()

        self.assertGreater(len(devices), 0)
        for device in devices:
            self.assertGreater(device["max_channels"], 0)
            self.assertIsInstance(device["name"], str)


class BackgroundTests(unittest.TestCase):
    def test_static_background_is_copied_into_cached_canvas(self) -> None:
        background = SolidBackground((10, 20, 30))
        frame = np.zeros((20, 30, 3), dtype=np.uint8)

        background.render_into(frame, 0)

        np.testing.assert_array_equal(frame[0, 0], (10, 20, 30))

    def test_rectangular_background_fills_target_resolution(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "background.png"
            source = np.zeros((20, 100, 3), dtype=np.uint8)
            source[:, :50] = (255, 0, 0)
            source[:, 50:] = (0, 0, 255)
            Image.fromarray(source).save(path)
            frame = np.zeros((80, 80, 3), dtype=np.uint8)

            ImageBackground(path, 80, 80).render_into(frame, 0)

            self.assertGreater(frame[40, 10, 2], 200)
            self.assertGreater(frame[40, 70, 0], 200)

    def test_gif_background_advances_at_frame_duration(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "animated.gif"
            Image.new("RGB", (2, 2), "red").save(
                path,
                save_all=True,
                append_images=[Image.new("RGB", (2, 2), "blue")],
                duration=[100, 100],
                loop=0,
            )
            background = ImageBackground(path, 20, 20)
            frame = np.zeros((20, 20, 3), dtype=np.uint8)

            background.render_into(frame, 0.01)
            first_color = frame[10, 10].copy()
            background.render_into(frame, 0.15)
            second_color = frame[10, 10].copy()

            self.assertFalse(np.array_equal(first_color, second_color))

    def test_transparent_foreground_obstructs_waveform_after_render(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "foreground.png"
            foreground = Image.new("RGBA", (10, 10), (0, 0, 0, 0))
            foreground.putpixel((5, 5), (255, 0, 0, 255))
            foreground.save(path)
            frame = np.full((10, 10, 3), (100, 100, 100), dtype=np.uint8)

            ImageForeground(path, 10, 10).composite_over(frame, 0)

            np.testing.assert_array_equal(frame[5, 5], (0, 0, 255))
            np.testing.assert_array_equal(frame[0, 0], (100, 100, 100))

    def test_foreground_preserves_aspect_ratio_and_is_centered(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "foreground.png"
            source = Image.new("RGBA", (100, 20), (255, 0, 0, 255))
            source.save(path)
            frame = np.zeros((100, 100, 3), dtype=np.uint8)

            ImageForeground(path, 100, 100).composite_over(frame, 0)

            self.assertEqual(frame[50, 50, 2], 255)
            self.assertEqual(frame[10, 50, 2], 0)

class WaveformTests(unittest.TestCase):
    def test_default_gain_increases_waveform_displacement(self) -> None:
        frame = np.zeros((100, 100, 3), dtype=np.uint8)
        samples = np.full(100, 8192, dtype=np.float32)
        visualizer = WaveformVisualizer()

        visualizer.render(frame, samples, sample_width=2)

        self.assertLess(visualizer._points[0, 0, 1], 22)

    def test_visualizer_draws_without_reallocating_point_buffer(self) -> None:
        visualizer = WaveformVisualizer()
        frame = np.zeros((100, 200, 3), dtype=np.uint8)
        samples = np.linspace(-32768, 32767, 400, dtype=np.float32)

        visualizer.render(frame, samples, sample_width=2)
        points = visualizer._points
        visualizer.render(frame, samples * 0.5, sample_width=2)

        self.assertGreater(np.count_nonzero(frame), 0)
        self.assertIs(points, visualizer._points)

    def test_all_visualizer_modes_render_frames(self) -> None:
        samples = np.sin(
            np.linspace(0, 32 * np.pi, 2048)
        ).astype(np.float32) * 12000
        for mode in ("waveform", "spectrum", "radial", "particles", "combined"):
            with self.subTest(mode=mode):
                config = VisualizationConfig(mode=mode, particle_count=20)
                frame = np.zeros((240, 320, 3), dtype=np.uint8)
                VisualizerManager(config).render(
                    frame, samples, sample_width=2, elapsed=1.0
                )
                self.assertGreater(np.count_nonzero(frame), 0)


class PresetTests(unittest.TestCase):
    def test_base_preset_preserves_default_foreground_layout(self) -> None:
        repository = Path(__file__).resolve().parents[1]
        config = PresetStore(repository / "presets").load("base")

        self.assertEqual(config.mode, "waveform")
        self.assertEqual(
            config.foreground_path,
            repository / "quad_view_transparent.png",
        )
        self.assertTrue(config.foreground_visible)
        self.assertIsNone(config.background_path)

    def test_config_apply_preserves_shared_object(self) -> None:
        shared = VisualizationConfig()
        updated = VisualizationConfig(mode="radial", palette="fire")

        shared.apply(updated)

        self.assertEqual(shared.mode, "radial")
        self.assertEqual(shared.palette, "fire")

    def test_custom_preset_round_trips_all_mode_parameters(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = PresetStore(directory)
            config = VisualizationConfig(
                mode="particles",
                palette="custom",
                gradient_start="#123456",
                gradient_end="#ABCDEF",
                fft_size=4096,
                particle_speed=175,
                particle_lifetime=2.5,
                beat_sensitivity=1.8,
            )

            store.save("custom-scene", config)
            loaded = store.load("custom-scene")

            self.assertEqual(loaded.mode, "particles")
            self.assertEqual(loaded.palette, "custom")
            self.assertEqual(loaded.gradient_start, "#123456")
            self.assertEqual(loaded.fft_size, 4096)
            self.assertEqual(loaded.particle_speed, 175)
            self.assertEqual(loaded.particle_lifetime, 2.5)
            self.assertEqual(loaded.beat_sensitivity, 1.8)

    def test_custom_gradient_interpolates_in_bgr(self) -> None:
        config = VisualizationConfig(
            palette="custom",
            gradient_start="#FF0000",
            gradient_end="#0000FF",
        )

        self.assertEqual(_color_for(config, 0.0), (0, 0, 255))
        self.assertEqual(_color_for(config, 1.0), (255, 0, 0))


if __name__ == "__main__":
    unittest.main()
