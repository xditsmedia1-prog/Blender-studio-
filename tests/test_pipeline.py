"""Unit tests for standalone blender-cinema-studio config and FFmpeg mastering."""

import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from blender_cinema.config import (
    ActionClipSpec,
    AssetPlacementSpec,
    ExpressionCueSpec,
    LookCueSpec,
    RetroRenderSpec,
    SceneRenderConfig,
    build_blender_render_command,
    get_mood_spec,
    resolve_aspect_dimensions,
)
from blender_cinema.finish_video import (
    build_audio_stem_mix_command,
    build_contact_sheet_command,
    build_video_encode_command,
    collect_storyboard_stems,
    format_ffmpeg_subtitle_filter,
    parse_loudnorm_json,
)
from blender_cinema.timeline import (
    BeatSpec,
    CameraCutSpec,
    PropCueSpec,
    StoryboardSpec,
    build_closeup_cut,
    build_ots_cut,
    build_overhead_cut,
    export_ass,
    export_srt,
    load_storyboard,
)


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
        self.assertIn("--enable-autoexec", cmd)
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

    def test_mood_presets_and_asset_spec_validation(self) -> None:
        day = get_mood_spec("vibrant_daylight")
        self.assertEqual(day.world_type, "sky")
        self.assertEqual(day.key_type, "SUN")

        studio = get_mood_spec("bright_studio")
        self.assertGreater(studio.world_strength, 0.35)

        pastel = get_mood_spec("pastel_explainer")
        self.assertEqual(pastel.agx_look, "AgX - Medium Contrast")

        with self.assertRaises(ValueError):
            get_mood_spec("unknown_mood")  # type: ignore[arg-type]

        asset = AssetPlacementSpec(path="assets/hero.glb", target_height=1.8, decimate_ratio=0.35)
        self.assertEqual(asset.material_mode, "adapt")
        self.assertAlmostEqual(asset.decimate_ratio or 0.0, 0.35)
        with self.assertRaises(ValueError):
            AssetPlacementSpec(path="assets/hero.glb", decimate_ratio=0.005)
        with self.assertRaises(ValueError):
            AssetPlacementSpec(path="", target_height=1.0)
        with self.assertRaises(ValueError):
            AssetPlacementSpec(path="assets/hero.glb", target_height=0.0)

    def test_storyboard_timeline_and_caption_exports(self) -> None:
        import tempfile

        demo_story = ROOT / "projects" / "explainer_demo" / "story.json"
        sb = load_storyboard(demo_story)
        self.assertEqual(sb.fps, 30)
        self.assertEqual(len(sb.beats), 3)
        self.assertEqual(sb.beats[0].start_frame(30), 1)
        self.assertEqual(sb.beats[1].start_frame(30), 46)
        self.assertEqual(sb.total_frames, 135)

        with tempfile.TemporaryDirectory() as tmp:
            srt_path = export_srt(sb, pathlib.Path(tmp) / "captions.srt")
            ass_path = export_ass(sb, pathlib.Path(tmp) / "captions.ass", aspect="9:16")
            srt_txt = srt_path.read_text(encoding="utf-8")
            ass_txt = ass_path.read_text(encoding="utf-8")
            self.assertIn("00:00:01,500 --> 00:00:03,000", srt_txt)
            self.assertIn("PlayResX: 1080", ass_txt)
            self.assertIn("PlayResY: 1920", ass_txt)

    def test_ffmpeg_subtitle_filter_escaping(self) -> None:
        flt = format_ffmpeg_subtitle_filter(r"D:\work\captions.srt", aspect="9:16")
        self.assertIn("subtitles='D\\:/work/captions.srt'", flt)
        self.assertIn("MarginV=54", flt)

        ass_flt = format_ffmpeg_subtitle_filter(r"D:\work\captions.ass", aspect="16:9")
        self.assertEqual(ass_flt, "ass='D\\:/work/captions.ass'")

        cmd = build_video_encode_command(
            "frames/frame_%04d.png",
            "out.mp4",
            subtitles_path=r"D:\work\captions.srt",
            aspect="9:16",
        )
        self.assertIn("-vf", cmd)

    def test_video2_sunset_narrative_helpers(self) -> None:
        import tempfile

        sunset = get_mood_spec("golden_sunset")
        self.assertEqual(sunset.world_type, "sky")
        self.assertEqual(sunset.key_type, "SUN")

        ots = build_ots_cut((-0.9, 0.0, 0.0), (0.9, 0.0, 0.0))
        self.assertLess(ots.location[0], -0.9)
        self.assertEqual(ots.lens_mm, 42.0)

        cu = build_closeup_cut((-0.9, 0.0, 0.0), look_from_dir=(1.0, -0.3))
        self.assertGreater(cu.location[0], -0.9)

        oh = build_overhead_cut((0.0, 0.0, 0.8))
        self.assertGreater(oh.location[2], 3.0)

        sb = load_storyboard(ROOT / "projects" / "ps2_office_pilot" / "story.json")
        self.assertEqual(sb.fps, 24)
        self.assertEqual(sb.mood, "golden_sunset")
        self.assertEqual(sb.style, "ps2_faceted")
        self.assertEqual(sb.caption_preset, "ps2_pixel")
        with tempfile.TemporaryDirectory() as tmp:
            ass_path = export_ass(sb, pathlib.Path(tmp) / "ps2.ass")
            txt = ass_path.read_text(encoding="utf-8")
            self.assertIn("Consolas,38", txt)
            self.assertIn("MarginV", txt)

        mix_cmd = build_audio_stem_mix_command(
            [("beat1.wav", 0.0), ("beat2.wav", 2.0)],
            "mixed.wav",
            bgm_path="bed.wav",
        )
        self.assertIn("-filter_complex", mix_cmd)
        self.assertIn("adelay=2000|2000", " ".join(mix_cmd))

    def test_autonomous_acting_specs_and_storyboard_parsing(self) -> None:
        import json
        import tempfile

        clip = ActionClipSpec(action_name="TalkCycle", start_sec=0.5, end_sec=3.0, loop=True, blend_frames=6)
        expr = ExpressionCueSpec(at_sec=1.2, expression="shocked", intensity=0.85)
        look = LookCueSpec(at_sec=1.5, target_xyz=(0.6, 1.4, 1.5), duration_sec=0.3)
        asset = AssetPlacementSpec(
            path="assets/characters/hero.glb",
            decimate_ratio=0.45,
            shirt_graphic_path="assets/print.png",
            action_clips=(clip,),
            expression_cues=(expr,),
            look_cues=(look,),
        )
        self.assertEqual(asset.action_clips[0].action_name, "TalkCycle")
        self.assertEqual(asset.expression_cues[0].expression, "shocked")
        self.assertEqual(asset.look_cues[0].target_xyz, (0.6, 1.4, 1.5))

        with self.assertRaises(ValueError):
            CameraCutSpec(location=(0.0, -3.0, 1.0), easing="EASE_INVALID")  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            CameraCutSpec(location=(0.0, -3.0, 1.0), handheld_noise=-0.1)

        with tempfile.TemporaryDirectory() as tmp:
            story_file = pathlib.Path(tmp) / "story.json"
            story_file.write_text(
                json.dumps(
                    {
                        "title": "Acting & Motion QA",
                        "aspect": "16:9",
                        "mood": "vibrant_daylight",
                        "style": "vibrant_lowpoly",
                        "fps": 30,
                        "audio_path": "bgm.wav",
                        "assets": [
                            {
                                "name": "Hero",
                                "path": "hero.glb",
                                "decimate_ratio": 0.4,
                                "shirt_graphic_path": "shirt.png",
                                "action_clips": [{"action_name": "Idle", "start_sec": 0.0, "end_sec": 2.0, "blend_frames": 8}],
                                "expression_cues": [{"at_sec": 0.5, "expression": "curious", "intensity": 0.9}],
                                "look_cues": [{"at_sec": 0.8, "target_xyz": [1.0, 0.5, 1.2], "duration_sec": 0.25}],
                            }
                        ],
                        "beats": [
                            {
                                "beat_id": "b1",
                                "start_sec": 0.0,
                                "end_sec": 2.0,
                                "caption": "Hold on.",
                                "audio_cue": "vo1.wav",
                                "audio_offset_sec": 0.1,
                                "camera": {
                                    "location": [0.0, -2.5, 1.2],
                                    "target": [0.0, 0.0, 1.0],
                                    "lens_mm": 38.0,
                                    "easing": "LINEAR",
                                    "handheld_noise": 0.01,
                                },
                            },
                            {
                                "beat_id": "b2",
                                "start_sec": 2.0,
                                "end_sec": 4.0,
                                "caption": "Really?",
                                "camera": {"location": [0.4, -2.0, 1.2], "target": [0.0, 0.0, 1.0], "lens_mm": 42.0},
                            },
                        ],
                    }
                ),
                encoding="utf-8",
            )
            sb = load_storyboard(story_file)
            self.assertAlmostEqual(sb.assets[0].decimate_ratio or 0.0, 0.4)
            self.assertEqual(sb.assets[0].shirt_graphic_path, "shirt.png")
            self.assertEqual(sb.assets[0].action_clips[0].blend_frames, 8)
            self.assertEqual(sb.assets[0].expression_cues[0].expression, "curious")
            self.assertEqual(sb.assets[0].look_cues[0].target_xyz, (1.0, 0.5, 1.2))
            self.assertEqual(sb.beats[0].camera.easing, "LINEAR")
            self.assertAlmostEqual(sb.beats[0].camera.handheld_noise, 0.01)

            stems, bgm = collect_storyboard_stems(sb, story_file.parent)
            self.assertEqual(len(stems), 1)
            self.assertAlmostEqual(stems[0][1], 0.1)
            self.assertTrue(bgm is not None and bgm.endswith("bgm.wav"))

            ass_16 = export_ass(sb, pathlib.Path(tmp) / "c16.ass", aspect="16:9")
            ass_16_txt = ass_16.read_text(encoding="utf-8")
            self.assertIn(",68,1", ass_16_txt)
            self.assertIn(",,Hold on\n", ass_16_txt)
            self.assertIn(",,Really?\n", ass_16_txt)

            ass_9 = export_ass(sb, pathlib.Path(tmp) / "c9.ass", aspect="9:16")
            self.assertIn(",320,1", ass_9.read_text(encoding="utf-8"))

    def test_contact_sheet_command_and_whatif_pilot(self) -> None:
        sheet_cmd = build_contact_sheet_command(["f1.png", "f2.png", "f3.png", "f4.png", "f5.png"], "qa.png")
        joined = " ".join(sheet_cmd)
        self.assertIn("scale=320:-1,tile=4x2", joined)
        self.assertIn("qa.png", sheet_cmd)

        whatif = load_storyboard(ROOT / "projects" / "whatif_explainer_16x9" / "story.json")
        self.assertEqual(whatif.aspect, "16:9")
        self.assertEqual(whatif.mood, "vibrant_daylight")
        self.assertEqual(whatif.style, "vibrant_lowpoly")
        self.assertEqual(len(whatif.beats), 5)


if __name__ == "__main__":
    unittest.main()
