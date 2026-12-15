"""Unit tests for standalone blender-cinema-studio config and FFmpeg mastering."""

import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from blender_cinema.config import RetroRenderSpec, SceneRenderConfig, build_blender_render_command, resolve_aspect_dimensions
from blender_cinema.finish_video import build_video_encode_command, parse_loudnorm_json


class TestBlenderCinemaPipeline(unittest.TestCase):
    def test_scene_render_config_defaults_and_validation(self) -> None:
        preview = SceneRenderConfig(stage="preview")
        self.assertEqual(preview.active_samples, 24)
        final = SceneRenderConfig(stage="final")
        self.assertEqual(final.active_samples, 128)
        self.assertTrue(final.use_optix)

        with self.assertRaises(ValueError):
            SceneRenderConfig(start_frame=10, end_frame=2)
        with self.assertRaises(ValueError):
            SceneRenderConfig(volumetric_density=0.25)

    def test_aspect_presets_and_retro_spec(self) -> None:
        self.assertEqual(resolve_aspect_dimensions("16:9"), (1920, 1080))
        self.assertEqual(resolve_aspect_dimensions("9:16"), (1080, 1920))

        reels_cfg = SceneRenderConfig(stage="preview", aspect="9:16")
        self.assertEqual((reels_cfg.width, reels_cfg.height), (1080, 1920))

        retro = RetroRenderSpec()
        self.assertAlmostEqual(retro.pixel_scale, 0.38)
        with self.assertRaises(ValueError):
            RetroRenderSpec(pixel_scale=0.01)
        with self.assertRaises(ValueError):
            RetroRenderSpec(color_levels=2)

    def test_blender_cli_builder_for_still_and_glb(self) -> None:
        cmd = build_blender_render_command(
            script_path="src/blender_cinema/render_turbine_bay.py",
            stage="final",
            out_dir="renders/turbine_pilot",
            still_frame=60,
            glb_hero="assets/jet.glb",
        )
        self.assertIn("--factory-startup", cmd)
        self.assertIn("--still", cmd)
        self.assertIn("60", cmd)
        self.assertIn("--glb-hero", cmd)

        retro_cmd = build_blender_render_command(
            script_path="src/blender_cinema/render_ps1_bedroom.py",
            stage="preview",
            out_dir="projects/ps1_bedroom_pilot/renders_9x16",
            still_frame=45,
            aspect="9:16",
        )
        self.assertIn("--aspect", retro_cmd)
        self.assertIn("9:16", retro_cmd)

    def test_ffmpeg_encode_and_loudnorm_parser(self) -> None:
        no_audio_cmd = build_video_encode_command("frames/frame_%04d.png", "out.mp4")
        self.assertIn("-an", no_audio_cmd)

        with_audio_cmd = build_video_encode_command("frames/frame_%04d.png", "out.mp4", audio_path="vo.wav")
        self.assertIn("vo.wav", with_audio_cmd)
        self.assertIn("192k", with_audio_cmd)

        sample_stderr = '''
        [Parsed_loudnorm_0]
        {
            "input_i" : "-18.42",
            "input_tp" : "-2.10",
            "input_lra" : "4.20",
            "input_thresh" : "-28.80",
            "output_i" : "-14.00",
            "output_tp" : "-1.50",
            "output_lra" : "3.90",
            "output_thresh" : "-24.20",
            "normalization_type" : "linear",
            "target_offset" : "4.42"
        }
        '''
        stats = parse_loudnorm_json(sample_stderr)
        self.assertEqual(stats.input_i, "-18.42")
        self.assertEqual(stats.target_offset, "4.42")


if __name__ == "__main__":
    unittest.main()
