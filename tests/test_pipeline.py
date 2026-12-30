"""Unit tests for standalone blender-cinema-studio config and FFmpeg mastering."""

import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from blender_cinema.asset_catalog import (
    compute_vram_warning,
    parse_glb_header,
    resolve_catalog_asset,
    scan_assets_directory,
    write_asset_catalog,
)
from blender_cinema.config import (
    ActionClipSpec,
    AssetPlacementSpec,
    ExpressionCueSpec,
    LookCueSpec,
    RetroRenderSpec,
    RobloxRenderSpec,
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
    probe_video_encoder,
)
from blender_cinema.framing_audit import (
    audit_beat_transitions,
    check_safe_box,
    classify_head_shot_size,
    evaluate_framing_verdict,
    select_focal_head,
)
from blender_cinema.timeline import (
    BeatSpec,
    CAMERA_MOVE_PRESETS,
    CameraCutSpec,
    PropCueSpec,
    StoryboardSpec,
    WordCaptionSpec,
    build_closeup_cut,
    build_ots_cut,
    build_overhead_cut,
    export_ass,
    export_srt,
    load_storyboard,
    plan_hybrid_render_segments,
    resolve_camera_preset,
    resolve_word_anchors,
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

    def test_roblox_3d_preset_and_cinema_pilot(self) -> None:
        import tempfile

        neon = get_mood_spec("neon_rooftop")
        self.assertEqual(neon.world_type, "color")
        self.assertEqual(neon.key_type, "AREA")
        r_spec = RobloxRenderSpec()
        self.assertEqual(r_spec.surface_preset, "soft_matte")
        self.assertAlmostEqual(r_spec.coat_weight, 0.0)
        gloss = RobloxRenderSpec.for_preset("toy_gloss")
        self.assertAlmostEqual(gloss.coat_weight, 0.45)
        with self.assertRaises(ValueError):
            RobloxRenderSpec(dof_fstop=0.0)
        with self.assertRaises(ValueError):
            RobloxRenderSpec(surface_preset="chrome")  # type: ignore[arg-type]

        sb = load_storyboard(ROOT / "projects" / "roblox_cinema_pilot" / "story.json")
        self.assertEqual(sb.style, "roblox_3d")
        self.assertEqual(sb.mood, "neon_rooftop")
        self.assertEqual(sb.caption_preset, "roblox_cinematic")
        self.assertEqual(sb.fps, 30)
        self.assertEqual(sb.total_frames, 300)
        with tempfile.TemporaryDirectory() as tmp:
            ass_path = export_ass(sb, pathlib.Path(tmp) / "roblox.ass")
            txt = ass_path.read_text(encoding="utf-8")
            self.assertIn("Arial Black,62", txt)
            self.assertIn(",300,1", txt)

    def test_eevee_raytraced_town_word_pop_and_camera_presets(self) -> None:
        import tempfile

        cfg = SceneRenderConfig(stage="eevee_raytraced", aspect="9:16", samples_eevee=22)
        self.assertEqual(cfg.active_samples, 22)
        self.assertEqual(get_mood_spec("two_suns_pastel").key_type, "SUN")
        self.assertEqual(get_mood_spec("midnight_headlights").world_type, "color")

        self.assertIn("town_establishing_glide", CAMERA_MOVE_PRESETS)
        glide = resolve_camera_preset(
            "town_establishing_glide",
            location=(0.0, -9.0, 4.5),
            target=(0.0, 20.0, 5.0),
            end_target=(0.0, 28.0, 6.0),
        )
        self.assertEqual(glide.end_target, (0.0, 28.0, 6.0))
        self.assertAlmostEqual(glide.end_lens_mm or 0.0, 29.0)

        sb = load_storyboard(ROOT / "projects" / "roblox_town_twosuns_10s" / "story.json")
        self.assertEqual(sb.caption_preset, "roblox_word_pop")
        self.assertEqual(sb.total_frames, 300)
        self.assertEqual(sb.beats[0].mood, "two_suns_pastel")
        self.assertEqual(sb.beats[3].mood, "midnight_headlights")
        self.assertGreater(sb.beats[3].camera.shake_intensity, 0.0)

        words = [
            WordCaptionSpec(word="Two", start_sec=0.0, end_sec=0.52, emphasis="reveal"),
            WordCaptionSpec(word="headlights!", start_sec=0.50, end_sec=0.90, emphasis="danger"),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            ass_path = export_ass(sb, pathlib.Path(tmp) / "word_pop.ass", word_captions=words)
            txt = ass_path.read_text(encoding="utf-8")
            self.assertIn("&H002BD8FF", txt)
            self.assertIn("Arial Black,116", txt)
            self.assertIn(",540,1", txt)
            self.assertIn(r"\1c&H003B3BFF&", txt)
            self.assertIn(r"\1c&H00FFFFE8&", txt)
            self.assertIn(r"\t(0,55,\fscx116\fscy116)", txt)
            # Anti-overlap clamping: word 1 ends at 0.49 (not 0.52!) before word 2 starts at 0.50
            self.assertIn("0:00:00.00,0:00:00.49", txt)
            self.assertIn("0:00:00.50,0:00:00.90", txt)

    def test_v3_location_set_and_ffmpeg_escaping(self) -> None:
        import json
        import tempfile

        flt = format_ffmpeg_subtitle_filter(r"D:\dir [1];test\cap.ass", aspect="9:16")
        self.assertIn(r"\[1\]\;test", flt)

        with tempfile.TemporaryDirectory() as tmp:
            sf = pathlib.Path(tmp) / "s.json"
            sf.write_text(
                json.dumps(
                    {
                        "title": "MultiLoc",
                        "beats": [
                            {"beat_id": "b1", "start_sec": 0.0, "end_sec": 1.0, "location_set": "town", "camera": {"location": [0, -2, 1]}},
                            {"beat_id": "b2", "start_sec": 1.0, "end_sec": 2.0, "location_set": "forest", "camera": {"location": [0, -2, 1]}},
                        ],
                    }
                ),
                encoding="utf-8",
            )
            sb = load_storyboard(sf)
            self.assertEqual(sb.beats[0].location_set, "town")
            self.assertEqual(sb.beats[1].location_set, "forest")

        # Verify shared set_action_interpolation gracefully handles unassigned/missing animation_data outside bpy
        import types
        import sys as _sys

        fake_bpy = types.SimpleNamespace(data=types.SimpleNamespace(materials={}, images={}), types=types.SimpleNamespace())
        prev_bpy = _sys.modules.get("bpy")
        _sys.modules["bpy"] = fake_bpy
        try:
            import importlib
            bm = importlib.import_module("blender_cinema.bpy_materials")
            bm.set_action_interpolation(types.SimpleNamespace(), "location", "CONSTANT")
        finally:
            if prev_bpy is None:
                _sys.modules.pop("bpy", None)
            else:
                _sys.modules["bpy"] = prev_bpy

    def test_v4_glb_catalog_header_parsing_and_vram_warnings(self) -> None:
        import json
        import struct
        import tempfile

        def _make_glb(doc: dict) -> bytes:
            raw_json = json.dumps(doc).encode("utf-8")
            pad = (-len(raw_json)) % 4
            raw_json += b" " * pad
            bin_chunk = b"\x00" * 16
            total = 12 + 8 + len(raw_json) + 8 + len(bin_chunk)
            return (
                struct.pack("<III", 0x46546C67, 2, total)
                + struct.pack("<II", len(raw_json), 0x4E4F534A)
                + raw_json
                + struct.pack("<II", len(bin_chunk), 0x004E4942)
                + bin_chunk
            )

        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            chars = root / "characters"
            props = root / "props"
            chars.mkdir()
            props.mkdir()
            hero_glb = chars / "hero_heavy.glb"
            hero_glb.write_bytes(
                _make_glb(
                    {
                        "meshes": [
                            {"primitives": [{"mode": 4, "attributes": {"POSITION": 0}, "indices": 1}]}
                        ],
                        "accessors": [
                            {"count": 3000, "min": [-0.5, 0.0, -0.3], "max": [0.5, 1.8, 0.3]},
                            {"count": 90000},  # 30,000 tris -> triggers >25k hero warning
                        ],
                        "images": [{"uri": "a.png"}],
                    }
                )
            )
            prop_glb = props / "crate.glb"
            prop_glb.write_bytes(
                _make_glb(
                    {
                        "meshes": [
                            {"primitives": [{"mode": 4, "attributes": {"POSITION": 0}}]}
                        ],
                        "accessors": [
                            {"count": 36, "min": [-0.4, 0.0, -0.4], "max": [0.4, 0.8, 0.4]},
                        ],
                    }
                )
            )
            stats = parse_glb_header(hero_glb)
            self.assertEqual(stats.mesh_count, 1)
            self.assertEqual(stats.tris, 30000)
            self.assertEqual(stats.image_count, 1)
            self.assertEqual(stats.dims_m, (1.0, 1.8, 0.6))

            self.assertIsNotNone(compute_vram_warning("characters", 30000, 100.0))
            self.assertIsNotNone(compute_vram_warning("props", 9000, 100.0))
            self.assertIsNone(compute_vram_warning("props", 12, 10.0))

            cat_path, cat = write_asset_catalog(root, out_path=root / "catalog.json")
            self.assertTrue(cat_path.exists())
            self.assertIn("characters/hero_heavy", cat)
            self.assertIn("props/crate", cat)
            self.assertIsNotNone(cat["characters/hero_heavy"]["vram_warning"])
            self.assertIsNone(cat["props/crate"]["vram_warning"])
            self.assertEqual(cat["props/crate"]["tris"], 12)

            # Verify scenes->nodes 0.01 cm-to-m root scale & TRIANGLE_STRIP (mode=5) counting
            scaled_glb = props / "cm_scaled_strip.glb"
            scaled_glb.write_bytes(
                _make_glb(
                    {
                        "scene": 0,
                        "scenes": [{"nodes": [0]}],
                        "nodes": [{"scale": [0.01, 0.01, 0.01], "mesh": 0}],
                        "meshes": [
                            {"primitives": [{"mode": 5, "attributes": {"POSITION": 0}}]}
                        ],
                        "accessors": [
                            {"count": 6, "min": [-50.0, 0.0, -50.0], "max": [50.0, 200.0, 50.0]},
                        ],
                    }
                )
            )
            s_stats = parse_glb_header(scaled_glb)
            self.assertEqual(s_stats.tris, 4)  # 6 - 2 triangles in strip
            self.assertEqual(s_stats.dims_m, (1.0, 2.0, 1.0))

            spec = AssetPlacementSpec(catalog_id="props/crate", name="CrateInst")
            self.assertEqual(spec.catalog_id, "props/crate")

    def test_v4_hybrid_segments_paths_anchors_captions_encoder_and_framing(self) -> None:
        import tempfile

        sb = StoryboardSpec(
            title="HybridTest",
            fps=30,
            caption_preset="roblox_word_pop",
            beats=(
                BeatSpec("b1", 0.0, 2.0, CameraCutSpec((0.0, -8.0, 3.5), (0.0, 0.0, 1.0), 28.0), render_engine="eevee_raytraced"),
                BeatSpec("b2", 2.0, 4.0, CameraCutSpec((0.2, -7.8, 3.4), (0.0, 0.0, 1.0), 28.0), render_engine="eevee_raytraced"),
                BeatSpec("b3", 4.0, 5.5, CameraCutSpec((2.2, -2.0, 1.3), (0.0, 0.0, 1.2), 50.0), render_engine="cycles_optix"),
                BeatSpec("b4", 5.5, 7.0, CameraCutSpec((-3.0, -9.0, 4.0), (0.0, 0.0, 1.0), 28.0)),
            ),
        )
        segs = plan_hybrid_render_segments(sb, 1, sb.total_frames)
        self.assertEqual(
            segs,
            [
                ("eevee_raytraced", 1, 120),
                ("cycles_optix", 121, 165),
                ("eevee_raytraced", 166, 210),
            ],
        )

        # player_town_follow preset & hybrid render config
        self.assertIn("player_town_follow", CAMERA_MOVE_PRESETS)
        follow = resolve_camera_preset("player_town_follow", (0, -6, 3), (0, 0, 1))
        self.assertAlmostEqual(follow.lens_mm, 28.0)
        h_cfg = SceneRenderConfig(stage="hybrid", samples_cycles_hero=56)
        self.assertTrue(h_cfg.use_persistent_data)
        self.assertEqual(h_cfg.samples_cycles_hero, 56)

        # Polyline crowd exclusion
        from blender_cinema.roblox_town import is_clear_of_paths
        paths = [[(0.0, 0.0), (0.0, 10.0)]]
        self.assertFalse(is_clear_of_paths((0.4, 5.0), paths, radius=0.85))
        self.assertTrue(is_clear_of_paths((2.0, 5.0), paths, radius=0.85))

        # Word-anchor disambiguation with duplicate warning
        words = [
            WordCaptionSpec("The", 0.0, 0.2),
            WordCaptionSpec("next", 0.2, 0.5),
            WordCaptionSpec("day,", 0.5, 0.8),
            WordCaptionSpec("next", 2.0, 2.3),
            WordCaptionSpec("stop!", 2.3, 2.7),
        ]
        warns: list[str] = []
        t1 = resolve_word_anchors(words, "@T(next)", warn_fn=warns.append)
        self.assertAlmostEqual(t1, 0.2)
        self.assertEqual(len(warns), 1)
        t2 = resolve_word_anchors(words, "@T(next#2+0.15)", warn_fn=warns.append)
        self.assertAlmostEqual(t2, 2.15)

        # ASS brace escaping, typographic punctuation stripping & long-word auto-shrink
        with tempfile.TemporaryDirectory() as tmp:
            ass_p = export_ass(
                sb,
                pathlib.Path(tmp) / "safe.ass",
                word_captions=[
                    WordCaptionSpec("\u201c{SUPERCONDUCTIVITY}\u201d\u2026", 0.0, 0.8),
                    WordCaptionSpec("OK\u2014NOW", 0.9, 1.4),
                ],
            )
            txt = ass_p.read_text(encoding="utf-8")
            self.assertIn(r"\{SUPERCONDUCTIVITY\}", txt)
            self.assertNotIn("\u201c", txt)
            self.assertNotIn("\u2026", txt)
            self.assertNotIn("\u2014", txt)
            self.assertNotIn(r"\fscx100\fscy100", txt.splitlines()[-2])  # shrunk below 100%

        # Hardware encoder command builder
        nv_cmd = build_video_encode_command("f_%04d.png", "o.mp4", encoder="nvenc")
        self.assertIn("h264_nvenc", nv_cmd)
        self.assertIn("p6", nv_cmd)
        self.assertIn("17", nv_cmd)
        x_cmd = build_video_encode_command("f_%04d.png", "o.mp4", encoder="x264")
        self.assertIn("libx264", x_cmd)
        self.assertIn(probe_video_encoder("x264"), ("libx264",))

        # Framing audit classifiers, safe box, jump cuts & verdicts
        self.assertEqual(classify_head_shot_size(0.35), "CU")
        self.assertEqual(classify_head_shot_size(0.22), "MCU")
        self.assertEqual(classify_head_shot_size(0.14), "MS")
        self.assertEqual(classify_head_shot_size(0.07), "FS")
        self.assertEqual(classify_head_shot_size(0.03), "WS")
        self.assertTrue(check_safe_box(500, 600, "9:16"))
        self.assertFalse(check_safe_box(980, 600, "9:16"))
        self.assertFalse(check_safe_box(500, 1500, "9:16"))
        focal = select_focal_head(
            [
                {"name": "TownNPC_0_HeadPivot", "head_frac": 0.25, "in_safe_box": False},
                {"name": "MaxKid_HeadPivot", "head_frac": 0.14, "in_safe_box": True},
            ]
        )
        self.assertIsNotNone(focal)
        self.assertEqual(focal["name"], "MaxKid_HeadPivot")
        focal_fb = select_focal_head(
            [{"name": "TownNPC_1_HeadPivot", "head_frac": 0.08, "in_safe_box": True}]
        )
        self.assertEqual(focal_fb["name"], "TownNPC_1_HeadPivot")

        tr = audit_beat_transitions(sb.beats, fps=30)
        self.assertGreaterEqual(len(tr["jump_cuts"]), 1)  # b1 -> b2 is nearly identical
        verdict, warnings, failures = evaluate_framing_verdict(
            [
                {"people_in_frame": 1, "shot_size": "CU", "safe_box_violation": False},
                {"people_in_frame": 1, "shot_size": "MCU", "safe_box_violation": False},
            ],
            tr,
            multi_char_scene=True,
        )
        self.assertEqual(verdict, "FAIL")
        self.assertTrue(any("cu_mcu_share" in f for f in failures))
        self.assertTrue(any("multi_char_share" in w for w in warnings))


if __name__ == "__main__":
    unittest.main()
