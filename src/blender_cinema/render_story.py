"""Headless Blender multi-beat storytelling & explainer runner.

Run inside Blender CLI:
  blender --background --factory-startup --python src/blender_cinema/render_story.py -- \
    --storyboard projects/explainer_demo/story.json --stage preview --still 15 --out-dir projects/explainer_demo/renders
"""

from __future__ import annotations

import argparse
import dataclasses
import math
import pathlib
import sys
from typing import Any

import bpy

SRC_ROOT = str(pathlib.Path(__file__).resolve().parents[1])
if SRC_ROOT not in sys.path:
    sys.path.insert(0, SRC_ROOT)

from blender_cinema.bpy_assets import load_hero_or_prop
from blender_cinema.bpy_materials import (
    configure_render_engine,
    create_emissive_material,
    create_stylized_diffuse_material,
    setup_mood_world_and_lighting,
)
from blender_cinema.bpy_retro import configure_ps2_cinema_compositor, configure_retro_compositor, shade_flat
from blender_cinema.config import RetroRenderSpec, SceneRenderConfig, StylePreset, get_mood_spec
from blender_cinema.office_set import build_office_interview_set
from blender_cinema.timeline import apply_storyboard_timeline, export_ass, export_srt, load_storyboard


def clear_scene() -> None:
    """Clear default objects and unused datablocks cleanly."""
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for collection in (bpy.data.meshes, bpy.data.materials, bpy.data.lights, bpy.data.cameras, bpy.data.images):
        for item in list(collection):
            if item.users == 0:
                collection.remove(item)


def build_stage_floor_and_pedestal(backdrop_rgba: tuple[float, float, float, float], style: StylePreset) -> dict[str, Any]:
    """Build a clean studio/daylight stage floor and subtle circular display plinth."""
    floor_mat = create_stylized_diffuse_material(
        "StoryStageFloor",
        base_rgba=backdrop_rgba,
        roughness=0.84,
        specular=0.18,
    )
    plinth_rgba = (
        max(0.08, backdrop_rgba[0] * 0.70),
        max(0.08, backdrop_rgba[1] * 0.70),
        max(0.08, backdrop_rgba[2] * 0.76),
        1.0,
    )
    plinth_mat = create_stylized_diffuse_material(
        "StoryStagePlinth",
        base_rgba=plinth_rgba,
        roughness=0.72,
        specular=0.25,
    )

    bpy.ops.mesh.primitive_plane_add(size=36.0, location=(0.0, 0.0, 0.0))
    floor = bpy.context.active_object
    floor.name = "StoryStageFloor"
    floor.data.materials.append(floor_mat)

    bpy.ops.mesh.primitive_cylinder_add(vertices=28 if style == "cycles_pbr" else 14, radius=1.55, depth=0.12, location=(0.0, 0.0, -0.055))
    plinth = bpy.context.active_object
    plinth.name = "StoryDisplayPlinth"
    if style in ("vibrant_lowpoly", "ps1_retro"):
        shade_flat(plinth)
    plinth.data.materials.append(plinth_mat)
    return {"floor": floor, "plinth": plinth}


def build_explainer_demo_props(style: StylePreset) -> dict[str, Any]:
    """Create stylized explainer props (orbit ring, energy core, data blocks) keyed by name for beat cues."""
    props: dict[str, Any] = {}
    coral = create_stylized_diffuse_material("DemoCoral", (0.94, 0.36, 0.28, 1.0), roughness=0.68)
    mint = create_stylized_diffuse_material("DemoMint", (0.24, 0.82, 0.64, 1.0), roughness=0.68)
    cobalt = create_stylized_diffuse_material("DemoCobalt", (0.20, 0.48, 0.94, 1.0), roughness=0.65)
    gold_glow = create_emissive_material("DemoGoldGlow", (1.0, 0.78, 0.22, 1.0), strength=2.6)

    def _finish_mesh(obj: Any, mat: Any) -> Any:
        if style in ("vibrant_lowpoly", "ps1_retro"):
            shade_flat(obj)
        obj.data.materials.append(mat)
        return obj

    # 1. Floating Energy Core Orb (pops in on beat 2)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=0.28, location=(-0.95, 0.15, 0.92))
    orb = _finish_mesh(bpy.context.active_object, gold_glow)
    orb.name = "EnergyOrb"
    props["EnergyOrb"] = orb

    # 2. Stylized Modular Data Pillars (pop in on beat 2 & 3)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.95, -0.10, 0.42))
    bar_a = _finish_mesh(bpy.context.active_object, coral)
    bar_a.name = "DataPillarA"
    bar_a.scale = (0.34, 0.34, 0.84)
    props["DataPillarA"] = bar_a

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(1.38, 0.22, 0.62))
    bar_b = _finish_mesh(bpy.context.active_object, mint)
    bar_b.name = "DataPillarB"
    bar_b.scale = (0.34, 0.34, 1.24)
    props["DataPillarB"] = bar_b

    # 3. Stylized Backdrop Accent Arch / Ring
    bpy.ops.mesh.primitive_torus_add(
        major_radius=1.18,
        minor_radius=0.065,
        major_segments=18 if style != "cycles_pbr" else 42,
        minor_segments=8 if style != "cycles_pbr" else 16,
        location=(0.0, 1.25, 1.25),
        rotation=(math.radians(90.0), 0.0, 0.0),
    )
    arch = _finish_mesh(bpy.context.active_object, cobalt)
    arch.name = "HeroBackdropRing"
    props["HeroBackdropRing"] = arch
    return props


def setup_story_camera() -> tuple[Any, Any]:
    """Create camera and Track-To target empty with horizontal sensor fit for 9:16 & 16:9."""
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=(0.0, 0.0, 0.9))
    target = bpy.context.active_object
    target.name = "StoryCameraTarget"

    cam_data = bpy.data.cameras.new("StoryMainCamera")
    cam = bpy.data.objects.new("StoryMainCamera", cam_data)
    bpy.context.collection.objects.link(cam)
    cam.data.sensor_fit = "HORIZONTAL"
    cam.data.sensor_width = 32.0

    track = cam.constraints.new(type="TRACK_TO")
    track.target = target
    track.track_axis = "TRACK_NEGATIVE_Z"
    track.up_axis = "UP_Y"

    bpy.context.scene.camera = cam
    return cam, target


def parse_args() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description="Render multi-beat storyboard in Blender.")
    parser.add_argument("--storyboard", required=True, help="Path to story.json manifest")
    parser.add_argument("--stage", choices=("preview", "final"), default="preview")
    parser.add_argument("--aspect", choices=("16:9", "9:16"), default=None)
    parser.add_argument("--mood", choices=("moody_hangar", "vibrant_daylight", "bright_studio", "pastel_explainer", "golden_sunset"), default=None)
    parser.add_argument("--style", choices=("cycles_pbr", "vibrant_lowpoly", "ps1_retro", "ps2_faceted"), default=None)
    parser.add_argument("--still", type=int, default=None, help="Render a single QA frame instead of range")
    parser.add_argument("--start", type=int, default=1)
    parser.add_argument("--end", type=int, default=None)
    parser.add_argument("--samples", type=int, default=None)
    parser.add_argument("--out-dir", type=str, default="projects/explainer_demo/renders")
    parser.add_argument("--export-captions", choices=("none", "srt", "ass", "both"), default="both")
    return parser.parse_args(argv)


def main() -> None:
    args = parse_args()
    sb_path = pathlib.Path(args.storyboard).resolve()
    sb = load_storyboard(sb_path)

    aspect = args.aspect or sb.aspect
    mood = args.mood or sb.mood
    style: StylePreset = args.style or sb.style
    end_frame = args.end if args.end is not None else sb.total_frames

    cfg = SceneRenderConfig(
        stage=args.stage,
        aspect=aspect,
        fps=sb.fps,
        start_frame=args.start,
        end_frame=end_frame,
        samples_preview=args.samples or 20,
        samples_final=args.samples or 96,
        volumetric_density=0.0,
    )
    out_dir = pathlib.Path(args.out_dir).resolve()
    frames_dir = out_dir / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)

    clear_scene()
    engine_name = configure_render_engine(bpy.context.scene, cfg)
    mood_spec = get_mood_spec(mood)
    setup_mood_world_and_lighting(bpy.context.scene, mood_spec, focus_location=(0.0, 0.0, 0.95))

    objects_by_name: dict[str, Any] = {}
    if sb.extra.get("office_interview", False):
        objects_by_name.update(build_office_interview_set(fps=cfg.fps))
    else:
        build_stage_floor_and_pedestal(mood_spec.backdrop_rgba, style=style)

    if sb.extra.get("demo_props", False):
        objects_by_name.update(build_explainer_demo_props(style=style))

    for asset_spec in sb.assets:
        resolved_path = pathlib.Path(asset_spec.path)
        if not resolved_path.is_absolute():
            # Try relative to storyboard dir first, then workspace root
            cand = sb_path.parent / resolved_path
            if cand.exists():
                resolved_path = cand
            else:
                resolved_path = resolved_path.resolve()
        resolved_spec = dataclasses.replace(asset_spec, path=str(resolved_path))
        loaded = load_hero_or_prop(
            resolved_spec,
            style=style,
            start_frame=cfg.start_frame,
            end_frame=cfg.end_frame,
        )
        objects_by_name[asset_spec.name] = loaded["root"]

    cam, target = setup_story_camera()
    apply_storyboard_timeline(cam, target, sb, objects_by_name=objects_by_name)

    if style == "ps1_retro":
        configure_retro_compositor(bpy.context.scene, RetroRenderSpec())
    elif style == "ps2_faceted":
        configure_ps2_cinema_compositor(bpy.context.scene, bloom_strength=0.22)

    if args.export_captions in ("srt", "both"):
        export_srt(sb, out_dir / "captions.srt")
    if args.export_captions in ("ass", "both"):
        export_ass(sb, out_dir / "captions.ass", aspect=aspect, caption_preset=sb.caption_preset)

    scene = bpy.context.scene
    scene.frame_start = cfg.start_frame
    scene.frame_end = cfg.end_frame

    if args.still is not None:
        tag = f"{mood}_{style}_{aspect.replace(':', 'x')}"
        still_path = out_dir / f"preview_{tag}_f{args.still:04d}_{cfg.stage}.png"
        scene.frame_set(args.still)
        scene.render.filepath = str(still_path)
        bpy.ops.render.render(write_still=True)
        print(f"RENDERED_STORY_STILL engine={engine_name} mood={mood} style={style} path={still_path}")
    else:
        scene.render.filepath = str(frames_dir / "frame_")
        bpy.ops.render.render(animation=True)
        print(f"RENDERED_STORY_ANIM engine={engine_name} mood={mood} style={style} dir={frames_dir}")


if __name__ == "__main__":
    main()
