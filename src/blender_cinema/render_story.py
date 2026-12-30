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

from blender_cinema.asset_catalog import resolve_catalog_asset
from blender_cinema.bpy_assets import build_faceted_ps2_character, instantiate_glb_asset, load_hero_or_prop
from blender_cinema.bpy_materials import (
    DARK_MOOD_SOFT_FILL_WATTS,
    apply_mood_timeline_switches,
    attach_camera_soft_fill,
    configure_render_engine,
    create_emissive_material,
    create_stylized_diffuse_material,
    setup_mood_world_and_lighting,
    switch_scene_render_engine,
)
from blender_cinema.bpy_retro import (
    apply_ps1_vertex_jitter,
    configure_ps2_cinema_compositor,
    configure_retro_compositor,
    configure_roblox_cinema_compositor,
    create_retro_pixel_material,
    shade_flat,
)
from blender_cinema.config import (
    AssetPlacementSpec,
    ExpressionCueSpec,
    LookCueSpec,
    RetroRenderSpec,
    RobloxRenderSpec,
    SceneRenderConfig,
    StylePreset,
    get_mood_spec,
)
from blender_cinema.framing_audit import print_framing_summary, run_framing_audit
from blender_cinema.office_set import build_office_interview_set
from blender_cinema.roblox_set import build_roblox_vault_stage
from blender_cinema.roblox_town import build_roblox_town_stage
from blender_cinema.timeline import (
    apply_collection_location_switches,
    apply_storyboard_timeline,
    export_ass,
    export_srt,
    load_storyboard,
    plan_hybrid_render_segments,
)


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


def build_whatif_reactor_stage(fps: int, end_frame: int, style: StylePreset) -> dict[str, Any]:
    """Build a 16:9 vibrant explainer stage for 'What If You Controlled Doom's Latveria Reactor?'."""
    props: dict[str, Any] = {}
    stone_mat = create_retro_pixel_material("LatveriaTerraceStone", (0.62, 0.65, 0.70, 1.0), (0.78, 0.80, 0.84, 1.0), pixel_res=256.0, noise_scale=4.5, roughness=0.78, pattern="planks")
    gold_mat = create_retro_pixel_material("LatveriaGoldTrim", (0.78, 0.58, 0.18, 1.0), (0.95, 0.76, 0.30, 1.0), pixel_res=192.0, noise_scale=7.0, roughness=0.35, metallic=0.65)
    steel_mat = create_retro_pixel_material("ReactorSteel", (0.34, 0.38, 0.44, 1.0), (0.50, 0.55, 0.62, 1.0), pixel_res=192.0, noise_scale=6.5, roughness=0.36, metallic=0.55)
    emerald_mat = create_retro_pixel_material("BannerEmerald", (0.08, 0.34, 0.16, 1.0), (0.16, 0.48, 0.24, 1.0), pixel_res=192.0, noise_scale=6.0, roughness=0.80)
    cyan_glow = create_emissive_material("ReactorCoreGlow", (0.12, 0.88, 0.76, 1.0), strength=2.2)
    coral_mat = create_retro_pixel_material("ChartCoral", (0.86, 0.28, 0.24, 1.0), (0.96, 0.42, 0.34, 1.0), pixel_res=128.0, noise_scale=8.0, roughness=0.62)
    amber_mat = create_retro_pixel_material("ChartAmber", (0.88, 0.64, 0.18, 1.0), (0.98, 0.78, 0.28, 1.0), pixel_res=128.0, noise_scale=8.0, roughness=0.62)
    mint_mat = create_retro_pixel_material("ChartMint", (0.18, 0.76, 0.52, 1.0), (0.30, 0.90, 0.64, 1.0), pixel_res=128.0, noise_scale=8.0, roughness=0.62)
    alpine_mat = create_retro_pixel_material("LatveriaRidge", (0.28, 0.46, 0.32, 1.0), (0.40, 0.58, 0.42, 1.0), pixel_res=256.0, noise_scale=3.5, roughness=0.86)

    def _finish(obj: Any, mat: Any) -> Any:
        if style in ("vibrant_lowpoly", "ps1_retro", "ps2_faceted"):
            shade_flat(obj)
        obj.data.materials.append(mat)
        return obj

    # Parapet balcony balustrade behind hero & display area for clean sunlit skyline separation
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 1.55, 0.42))
    parapet = _finish(bpy.context.active_object, stone_mat)
    parapet.name = "LatveriaParapet"
    parapet.scale = (5.4, 0.24, 0.84)

    for bx in (-1.95, 1.95):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(bx, 1.48, 1.45))
        col = _finish(bpy.context.active_object, stone_mat)
        col.name = f"BalconyPillar_{bx:+.1f}"
        col.scale = (0.38, 0.38, 2.90)

        bpy.ops.mesh.primitive_plane_add(size=1.0, location=(bx, 1.24, 1.55), rotation=(math.radians(90.0), 0.0, 0.0))
        banner = _finish(bpy.context.active_object, emerald_mat)
        banner.name = f"LatveriaBanner_{bx:+.1f}"
        banner.scale = (0.28, 1.15, 1.0)

    # Stylized distant Latveria spires visible above balustrade
    for idx, (mx, my, mz, r, h) in enumerate(((-2.6, 8.5, 1.2, 2.4, 3.6), (0.2, 10.5, 1.6, 3.0, 4.4), (2.9, 8.8, 1.4, 2.2, 3.8))):
        bpy.ops.mesh.primitive_cone_add(vertices=7, radius1=r, radius2=0.18, depth=h, location=(mx, my, mz))
        peak = _finish(bpy.context.active_object, alpine_mat)
        peak.name = f"LatveriaPeak_{idx}"

    # Rule-of-thirds Presenter (Doom Monarch) on X = -0.78 facing slightly right toward props
    char_dir = pathlib.Path(__file__).resolve().parents[2] / "assets" / "characters"
    presenter_root = None
    for ext in (".glb", ".gltf", ".fbx"):
        cand = char_dir / f"presenter{ext}"
        if cand.exists():
            loaded = load_hero_or_prop(
                AssetPlacementSpec(
                    path=str(cand),
                    name="DoomPresenter",
                    location=(-0.78, 0.0, 0.0),
                    rotation_deg=(0.0, 0.0, -22.0),
                    target_height=1.74,
                    ground_z=0.0,
                ),
                style=style,
                start_frame=1,
                end_frame=end_frame,
            )
            presenter_root = loaded["root"]
            break

    if presenter_root is None:
        presenter_rig = build_faceted_ps2_character(
            name="DoomPresenter",
            location=(-0.78, 0.0, 0.0),
            facing_deg=-22.0,
            posture="standing",
            hair_style="spiky",
            has_glasses=False,
            skin_rgba=(0.64, 0.66, 0.70, 1.0),
            hair_rgba=(0.12, 0.24, 0.14, 1.0),
            top_rgba=(0.10, 0.36, 0.16, 1.0),
            bottom_rgba=(0.24, 0.27, 0.32, 1.0),
            dialogue_beats=((0.2, 2.2), (2.4, 5.0), (5.2, 7.6), (7.8, 11.4)),
            fps=fps,
            back_graphic=False,
            end_frame=end_frame,
            expression_cues=(
                ExpressionCueSpec(at_sec=0.1, expression="confident"),
                ExpressionCueSpec(at_sec=2.3, expression="curious"),
                ExpressionCueSpec(at_sec=7.2, expression="shocked"),
                ExpressionCueSpec(at_sec=9.6, expression="smirk"),
            ),
            look_cues=(
                LookCueSpec(at_sec=0.0, target_xyz=(0.0, -2.5, 1.45), duration_sec=0.25),
                LookCueSpec(at_sec=2.3, target_xyz=(0.65, -0.05, 1.25), duration_sec=0.30),
                LookCueSpec(at_sec=5.1, target_xyz=(0.82, 0.25, 1.08), duration_sec=0.30),
                LookCueSpec(at_sec=7.2, target_xyz=(0.0, -2.2, 1.42), duration_sec=0.25),
            ),
        )
        presenter_root = presenter_rig["root"]
    props["DoomPresenter"] = presenter_root

    # Explainer Props on Right Stage (x = +0.45 .. +1.25) for pop_in beat reveals
    bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.42, depth=0.68, location=(0.68, 0.0, 0.34))
    ped = _finish(bpy.context.active_object, steel_mat)
    ped.name = "ReactorPedestal"
    props["ReactorPedestal"] = ped

    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=0.30, location=(0.68, 0.0, 1.18))
    core = _finish(bpy.context.active_object, cyan_glow)
    core.name = "LatveriaReactorCore"
    # Slow continuous energy float/spin
    core.rotation_euler = (0.0, 0.0, 0.0)
    core.keyframe_insert(data_path="rotation_euler", frame=1)
    core.rotation_euler = (0.0, math.radians(180.0), math.radians(360.0))
    core.keyframe_insert(data_path="rotation_euler", frame=max(2, end_frame))
    props["LatveriaReactorCore"] = core

    bpy.ops.mesh.primitive_torus_add(
        major_radius=0.48,
        minor_radius=0.045,
        major_segments=16,
        minor_segments=8,
        location=(0.68, 0.0, 1.18),
        rotation=(math.radians(62.0), math.radians(24.0), 0.0),
    )
    halo = _finish(bpy.context.active_object, gold_mat)
    halo.name = "ReactorGyroRing"
    props["ReactorGyroRing"] = halo

    # 3 Escalating Power Output Chart Bars + Base Slab
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.76, -0.46, 0.14))
    map_slab = _finish(bpy.context.active_object, stone_mat)
    map_slab.name = "LatveriaMapSlab"
    map_slab.scale = (0.96, 0.52, 0.28)
    props["LatveriaMapSlab"] = map_slab

    for bname, bx, h, mat in (
        ("PowerGridChartA", 0.44, 0.48, mint_mat),
        ("PowerGridChartB", 0.76, 0.84, amber_mat),
        ("PowerGridChartC", 1.08, 1.24, coral_mat),
    ):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(bx, -0.46, 0.28 + h * 0.5))
        bar = _finish(bpy.context.active_object, mat)
        bar.name = bname
        bar.scale = (0.20, 0.20, h)
        props[bname] = bar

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
    parser.add_argument("--stage", choices=("preview", "eevee_raytraced", "hybrid", "final"), default="preview")
    parser.add_argument("--aspect", choices=("16:9", "9:16"), default=None)
    parser.add_argument(
        "--mood",
        choices=(
            "moody_hangar",
            "vibrant_daylight",
            "bright_studio",
            "pastel_explainer",
            "golden_sunset",
            "neon_rooftop",
            "two_suns_pastel",
            "midnight_headlights",
        ),
        default=None,
    )
    parser.add_argument("--style", choices=("cycles_pbr", "vibrant_lowpoly", "ps1_retro", "ps2_faceted", "roblox_3d"), default=None)
    parser.add_argument("--still", type=int, default=None, help="Render a single QA frame instead of range")
    parser.add_argument("--start", type=int, default=1)
    parser.add_argument("--end", type=int, default=None)
    parser.add_argument("--samples", type=int, default=None)
    parser.add_argument("--out-dir", type=str, default="projects/explainer_demo/renders")
    parser.add_argument("--export-captions", choices=("none", "srt", "ass", "both"), default="both")
    parser.add_argument("--save-blend", type=str, default=None, help="Save built scene to a .blend for resumable chunk renders")
    parser.add_argument("--use-blend", type=str, default=None, help="Open pre-built .blend instead of rebuilding scene")
    parser.add_argument("--audit-framing", action="store_true", help="Run zero-render 9:16/16:9 composition framing audit")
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
        samples_preview=args.samples or 16,
        samples_eevee=args.samples or 20,
        samples_final=args.samples or 96,
        volumetric_density=0.0,
    )
    out_dir = pathlib.Path(args.out_dir).resolve()
    frames_dir = out_dir / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)

    if args.use_blend:
        blend_in = pathlib.Path(args.use_blend).resolve()
        bpy.ops.wm.open_mainfile(filepath=str(blend_in))
        engine_name = configure_render_engine(bpy.context.scene, cfg)
        cam = bpy.context.scene.camera
        print(f"OPENED_BLEND path={blend_in} engine={engine_name}")
    else:
        clear_scene()
        engine_name = configure_render_engine(bpy.context.scene, cfg)
        mood_spec = get_mood_spec(mood)
        mood_rig = setup_mood_world_and_lighting(bpy.context.scene, mood_spec, focus_location=(0.0, 0.0, 0.95))

        objects_by_name: dict[str, Any] = {}
        if sb.extra.get("office_interview", False):
            objects_by_name.update(
                build_office_interview_set(fps=cfg.fps, end_frame=cfg.end_frame, style=style, extra=sb.extra)
            )
        elif sb.extra.get("roblox_vault", False):
            objects_by_name.update(
                build_roblox_vault_stage(fps=cfg.fps, end_frame=cfg.end_frame, style=style, extra=sb.extra)
            )
        elif sb.extra.get("roblox_town", False):
            objects_by_name.update(
                build_roblox_town_stage(fps=cfg.fps, end_frame=cfg.end_frame, style=style, extra=sb.extra, base_dir=sb_path.parent)
            )
        else:
            build_stage_floor_and_pedestal(mood_spec.backdrop_rgba, style=style)

        if sb.extra.get("whatif_reactor", False):
            objects_by_name.update(build_whatif_reactor_stage(fps=cfg.fps, end_frame=cfg.end_frame, style=style))

        if sb.extra.get("demo_props", False):
            objects_by_name.update(build_explainer_demo_props(style=style))

        proto_cache: dict[str, Any] = {}
        use_instancing = bool(sb.extra.get("instance_glbs", False))
        for asset_spec in sb.assets:
            resolved_path: pathlib.Path | None = None
            if asset_spec.catalog_id:
                resolved_path = resolve_catalog_asset(asset_spec.catalog_id)
                if resolved_path is None:
                    raise FileNotFoundError(f"Catalog asset not found: {asset_spec.catalog_id}")
            else:
                rp = pathlib.Path(asset_spec.path)
                if not rp.is_absolute():
                    cand = sb_path.parent / rp
                    rp = cand if cand.exists() else rp.resolve()
                resolved_path = rp
            resolved_spec = dataclasses.replace(asset_spec, path=str(resolved_path))
            if use_instancing or (
                asset_spec.catalog_id
                and not asset_spec.catalog_id.startswith("characters/")
                and not resolved_spec.action_clips
                and not resolved_spec.expression_cues
                and not resolved_spec.dialogue_beats
                and not resolved_spec.look_cues
            ):
                loaded = instantiate_glb_asset(resolved_spec, style=style, proto_cache=proto_cache)
            else:
                loaded = load_hero_or_prop(
                    resolved_spec,
                    style=style,
                    start_frame=cfg.start_frame,
                    end_frame=cfg.end_frame,
                )
            objects_by_name[asset_spec.name] = loaded["root"]

        cam, target = setup_story_camera()
        camera_soft_fill = attach_camera_soft_fill(
            cam,
            initial_energy=DARK_MOOD_SOFT_FILL_WATTS.get(mood, 0.0),
        )
        apply_storyboard_timeline(cam, target, sb, objects_by_name=objects_by_name)
        apply_collection_location_switches(sb)

        # Dynamic per-beat sky/lighting mood switches for twist reveals (e.g. two suns -> midnight headlights)
        mood_switches: list[tuple[int, Any]] = []
        active_mood = mood
        if any(b.mood is not None for b in sb.beats):
            for beat in sb.beats:
                target_mood = beat.mood or mood
                if beat.start_frame(sb.fps) == 1 or target_mood != active_mood:
                    mood_switches.append((beat.start_frame(sb.fps), target_mood))
                    active_mood = target_mood
            apply_mood_timeline_switches(
                bpy.context.scene, mood_rig, mood_switches, camera_soft_fill=camera_soft_fill
            )

        if style == "ps1_retro":
            for obj in bpy.context.scene.objects:
                if getattr(obj, "type", None) == "MESH":
                    apply_ps1_vertex_jitter(obj, grid_size=0.008)
            configure_retro_compositor(bpy.context.scene, RetroRenderSpec())
        elif style == "ps2_faceted":
            configure_ps2_cinema_compositor(bpy.context.scene, bloom_strength=0.22)
        elif style == "roblox_3d":
            r_spec = RobloxRenderSpec.for_preset(sb.extra.get("surface_preset", "soft_matte"))
            cam.data.dof.use_dof = True
            cam.data.dof.focus_object = target
            cam.data.dof.aperture_fstop = float(sb.extra.get("dof_fstop", r_spec.dof_fstop))
            bpy.context.scene.render.use_motion_blur = cfg.stage != "preview"
            bpy.context.scene.render.motion_blur_shutter = float(
                sb.extra.get("motion_blur_shutter", 0.25 if cfg.stage == "eevee_raytraced" else r_spec.motion_blur_shutter)
            )
            configure_roblox_cinema_compositor(
                bpy.context.scene,
                bloom_strength=float(sb.extra.get("bloom_strength", r_spec.bloom_strength)),
                ao_factor=float(sb.extra.get("ao_compositor_factor", r_spec.ao_compositor_factor)),
            )

        if args.save_blend:
            blend_out = pathlib.Path(args.save_blend).resolve()
            blend_out.parent.mkdir(parents=True, exist_ok=True)
            bpy.ops.wm.save_as_mainfile(filepath=str(blend_out), relative_remap=False)
            print(f"SAVED_BLEND path={blend_out}")

    if args.export_captions in ("srt", "both"):
        export_srt(sb, out_dir / "captions.srt")
    if args.export_captions in ("ass", "both"):
        export_ass(sb, out_dir / "captions.ass", aspect=aspect, caption_preset=sb.caption_preset)

    scene = bpy.context.scene
    scene.frame_start = cfg.start_frame
    scene.frame_end = cfg.end_frame

    if args.audit_framing:
        audit_report = run_framing_audit(
            scene,
            cam,
            sb,
            out_json=out_dir / "framing_audit.json",
            sample_step_sec=0.5,
        )
        print_framing_summary(audit_report)
        if args.still is None and args.stage == "preview" and not args.save_blend:
            return

    if args.still is not None:
        tag = f"{mood}_{style}_{aspect.replace(':', 'x')}"
        still_path = out_dir / f"preview_{tag}_f{args.still:04d}_{cfg.stage}.png"
        scene.frame_set(args.still)
        scene.render.filepath = str(still_path)
        bpy.ops.render.render(write_still=True)
        print(f"RENDERED_STORY_STILL engine={engine_name} mood={mood} style={style} path={still_path}")
    elif cfg.stage == "hybrid":
        segments = plan_hybrid_render_segments(sb, cfg.start_frame, cfg.end_frame)
        print(f"HYBRID_SEGMENTS count={len(segments)} plan={segments}")
        prev_eng_id: str | None = None
        for seg_eng, s0, s1 in segments:
            if prev_eng_id is not None and hasattr(scene.render, "use_persistent_data"):
                # Flush cached GPU BVH/shader state before switching BLENDER_EEVEE <-> CYCLES
                scene.render.use_persistent_data = False
            active_eng = switch_scene_render_engine(scene, seg_eng, cfg)
            if hasattr(scene.render, "use_persistent_data"):
                scene.render.use_persistent_data = cfg.use_persistent_data
            prev_eng_id = active_eng
            scene.frame_start = s0
            scene.frame_end = s1
            scene.render.filepath = str(frames_dir / "frame_")
            bpy.ops.render.render(animation=True)
            print(f"RENDERED_HYBRID_SEG engine={active_eng} frames={s0}-{s1}")
        print(f"RENDERED_STORY_ANIM engine=HYBRID mood={mood} style={style} dir={frames_dir}")
    else:
        scene.render.filepath = str(frames_dir / "frame_")
        bpy.ops.render.render(animation=True)
        print(f"RENDERED_STORY_ANIM engine={engine_name} mood={mood} style={style} dir={frames_dir}")


if __name__ == "__main__":
    main()
