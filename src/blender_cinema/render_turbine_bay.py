"""Headless Blender script: Jet Turbine / Fusion Reactor in a Wet Concrete Test Bay.

Run inside Blender CLI:
  blender --background --python src/blender_cinema/render_turbine_bay.py -- --stage preview --still 60 --out-dir renders/turbine_pilot
"""

from __future__ import annotations

import argparse
import math
import pathlib
import sys
from typing import Any

import bpy

# Allow running directly as `blender --background --python src/blender_cinema/render_turbine_bay.py`.
SRC_ROOT = str(pathlib.Path(__file__).resolve().parents[1])
if SRC_ROOT not in sys.path:
    sys.path.insert(0, SRC_ROOT)

from blender_cinema.bpy_materials import (
    configure_render_engine,
    create_brushed_metal_material,
    create_emissive_material,
    create_sapphire_glass_material,
    create_volumetric_hangar_domain,
    create_wet_concrete_puddle_material,
)
from blender_cinema.config import CameraRigSpec, LightingSpec, SceneRenderConfig


def clear_scene() -> None:
    """Remove default cube/camera/lights cleanly before building the shot."""
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for collection in (bpy.data.meshes, bpy.data.materials, bpy.data.lights, bpy.data.cameras):
        for item in list(collection):
            if item.users == 0:
                collection.remove(item)


def add_bevel_and_smooth(obj: Any, width: float = 0.005, segments: int = 2) -> None:
    """Bevel sharp hard-surface edges so key/rim lights catch realistic specular highlights."""
    bev = obj.modifiers.new(name="EdgeBevel", type="BEVEL")
    bev.width = width
    bev.segments = segments
    bev.limit_method = "ANGLE"
    if hasattr(bpy.ops.object, "shade_smooth"):
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        bpy.ops.object.shade_smooth()
        obj.select_set(False)


def setup_world_atmosphere(strength: float = 0.06) -> None:
    """Keep ambient world fill dark cool slate so spotlight beams & wet reflections dominate."""
    world = bpy.context.scene.world
    if world is None:
        world = bpy.data.worlds.new("HangarNightWorld")
        bpy.context.scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg is not None:
        bg.inputs["Color"].default_value = (0.015, 0.024, 0.04, 1.0)
        bg.inputs["Strength"].default_value = strength


def build_test_bay_environment(volumetric_density: float) -> dict[str, Any]:
    """Build wet concrete puddle floor, steel gantry ribs, floor LED strips, and mist domain."""
    wet_concrete = create_wet_concrete_puddle_material("WetConcreteBay")
    steel_dark = create_brushed_metal_material("DarkHangarSteel", (0.12, 0.14, 0.17, 1.0), roughness=0.38)
    cyan_strip = create_emissive_material("BayCyanLED", (0.18, 0.78, 1.0, 1.0), strength=10.0)
    amber_strip = create_emissive_material("BayAmberLED", (1.0, 0.54, 0.12, 1.0), strength=9.0)

    bpy.ops.mesh.primitive_plane_add(size=24.0, location=(0.0, 0.0, 0.0))
    floor = bpy.context.active_object
    floor.name = "WetConcreteFloor"
    floor.data.materials.append(wet_concrete)

    # Structural steel hangar gantry arches for framing depth & puddle reflections
    for idx, y_pos in enumerate((-4.8, -1.6, 1.6, 4.8)):
        for side in (-1.0, 1.0):
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(side * 3.8, y_pos, 2.8))
            col = bpy.context.active_object
            col.name = f"GantryPillar_{idx}_{'L' if side < 0 else 'R'}"
            col.scale = (0.28, 0.32, 5.6)
            add_bevel_and_smooth(col, width=0.012)
            col.data.materials.append(steel_dark)

        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, y_pos, 5.4))
        beam = bpy.context.active_object
        beam.name = f"GantryBeam_{idx}"
        beam.scale = (8.0, 0.34, 0.28)
        add_bevel_and_smooth(beam, width=0.012)
        beam.data.materials.append(steel_dark)

    # Embedded LED floor guide strips that reflect dramatically in nearby rainwater puddles
    for side, mat in ((-1.35, cyan_strip), (1.35, amber_strip)):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(side, 0.0, 0.012))
        strip = bpy.context.active_object
        strip.name = f"FloorSafetyStrip_{'Cyan' if side < 0 else 'Amber'}"
        strip.scale = (0.045, 9.6, 0.016)
        strip.data.materials.append(mat)

    vol_domain = create_volumetric_hangar_domain(density=volumetric_density)
    return {"floor": floor, "volumetric_domain": vol_domain, "steel_dark": steel_dark}


def build_procedural_turbine_assembly(start_frame: int, end_frame: int) -> dict[str, Any]:
    """Build multi-stage turbine cutaway with spinning rotor blades, copper coils & sapphire collar."""
    titanium = create_brushed_metal_material("BrushedTitanium", (0.48, 0.52, 0.58, 1.0), roughness=0.22)
    copper = create_brushed_metal_material("CopperInductionCoil", (0.78, 0.38, 0.20, 1.0), roughness=0.25)
    dark_alloy = create_brushed_metal_material("CarbonAlloyStand", (0.10, 0.11, 0.13, 1.0), roughness=0.35)
    sapphire = create_sapphire_glass_material("SapphireCollar")
    plasma_core = create_emissive_material("PlasmaCombustionCore", (1.0, 0.42, 0.08, 1.0), strength=24.0)

    center_z = 1.55
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=(0.0, 0.0, center_z))
    hero_root = bpy.context.active_object
    hero_root.name = "TurbineHeroRoot"

    # Hydraulic test-stand cradle anchored to wet floor
    for y_off in (-1.15, 1.15):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, y_off, 0.52))
        stand = bpy.context.active_object
        stand.name = f"HydraulicCradle_{y_off:+.1f}"
        stand.scale = (1.35, 0.26, 1.04)
        add_bevel_and_smooth(stand, width=0.015)
        stand.data.materials.append(dark_alloy)

    # Spinning compressor rotor hub + 18 twisted titanium blades
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=(0.0, 0.0, center_z))
    rotor_pivot = bpy.context.active_object
    rotor_pivot.name = "TurbineRotorPivot"
    rotor_pivot.parent = hero_root

    bpy.ops.mesh.primitive_cone_add(vertices=32, radius1=0.28, radius2=0.02, depth=0.65, location=(0.0, -1.35, center_z))
    nose_cone = bpy.context.active_object
    nose_cone.name = "CompressorNoseCone"
    nose_cone.rotation_euler = (math.radians(-90), 0.0, 0.0)
    add_bevel_and_smooth(nose_cone, width=0.004)
    nose_cone.data.materials.append(titanium)
    nose_cone.parent = rotor_pivot

    blade_count = 18
    for i in range(blade_count):
        angle = (2.0 * math.pi * i) / blade_count
        radius_mid = 0.52
        bx = math.cos(angle) * radius_mid
        bz = center_z + math.sin(angle) * radius_mid
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(bx, -1.02, bz))
        blade = bpy.context.active_object
        blade.name = f"CompressorBlade_{i:02d}"
        blade.scale = (0.04, 0.22, 0.48)
        blade.rotation_euler = (math.radians(24), math.radians(90) - angle, math.radians(14))
        add_bevel_and_smooth(blade, width=0.003)
        blade.data.materials.append(titanium)
        blade.parent = rotor_pivot

    # Outer cylindrical intake cowl + sliding cutaway inspection shroud
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.92, depth=1.05, location=(0.0, -0.98, center_z))
    intake = bpy.context.active_object
    intake.name = "IntakeTitaniumShroud"
    intake.rotation_euler = (math.radians(90), 0.0, 0.0)
    solid = intake.modifiers.new(name="ShroudThickness", type="SOLIDIFY")
    solid.thickness = 0.06
    add_bevel_and_smooth(intake, width=0.005)
    intake.data.materials.append(dark_alloy)

    # Sapphire glass inspection collar revealing copper induction coils & plasma core
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.84, depth=0.92, location=(0.0, 0.12, center_z))
    glass_collar = bpy.context.active_object
    glass_collar.name = "SapphireInspectionCollar"
    glass_collar.rotation_euler = (math.radians(90), 0.0, 0.0)
    g_solid = glass_collar.modifiers.new(name="GlassWall", type="SOLIDIFY")
    g_solid.thickness = 0.035
    add_bevel_and_smooth(glass_collar, width=0.003)
    glass_collar.data.materials.append(sapphire)

    for idx, y_coil in enumerate((-0.24, 0.0, 0.24, 0.48)):
        bpy.ops.mesh.primitive_torus_add(
            major_radius=0.68,
            minor_radius=0.055,
            major_segments=48,
            minor_segments=16,
            location=(0.0, y_coil, center_z),
        )
        coil = bpy.context.active_object
        coil.name = f"CopperStatorRing_{idx}"
        coil.rotation_euler = (math.radians(90), 0.0, 0.0)
        coil.data.materials.append(copper)

    # Glowing central fusion/afterburner plasma core
    bpy.ops.mesh.primitive_cylinder_add(vertices=36, radius=0.32, depth=1.55, location=(0.0, 0.35, center_z))
    core = bpy.context.active_object
    core.name = "PlasmaCoreCylinder"
    core.rotation_euler = (math.radians(90), 0.0, 0.0)
    core.data.materials.append(plasma_core)

    # Animated cutaway cover plate sliding up cleanly across frames 30..85
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.82, 0.12, center_z + 0.32))
    cutaway_panel = bpy.context.active_object
    cutaway_panel.name = "AnimatedCutawayCowling"
    cutaway_panel.scale = (0.14, 0.96, 0.78)
    cutaway_panel.rotation_euler = (0.0, math.radians(-18), 0.0)
    add_bevel_and_smooth(cutaway_panel, width=0.008)
    cutaway_panel.data.materials.append(titanium)

    cutaway_panel.location = (0.82, 0.12, center_z + 0.32)
    cutaway_panel.keyframe_insert(data_path="location", frame=max(start_frame, 25))
    cutaway_panel.location = (1.18, 0.12, center_z + 0.88)
    cutaway_panel.keyframe_insert(data_path="location", frame=min(end_frame, 80))

    # Continuous linear rotor spin (~2.5 revolutions over 150 frames)
    rotor_pivot.rotation_euler = (0.0, 0.0, 0.0)
    rotor_pivot.keyframe_insert(data_path="rotation_euler", frame=start_frame)
    rotor_pivot.rotation_euler = (0.0, math.radians(900.0 * ((end_frame - start_frame + 1) / 150.0)), 0.0)
    rotor_pivot.keyframe_insert(data_path="rotation_euler", frame=end_frame)
    if rotor_pivot.animation_data and rotor_pivot.animation_data.action:
        for fc in rotor_pivot.animation_data.action.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = "LINEAR"

    return {"root": hero_root, "target_location": (0.0, -0.25, center_z)}


def import_glb_hero(glb_path: str) -> dict[str, Any]:
    """Import an external `.glb`/`.gltf` machine asset and center it on the bay cradle."""
    bpy.ops.import_scene.gltf(filepath=glb_path)
    imported = [obj for obj in bpy.context.selected_objects if obj.type == "MESH"]
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=(0.0, 0.0, 1.55))
    root = bpy.context.active_object
    root.name = "ImportedGLBHeroRoot"
    for obj in imported:
        if obj.parent is None:
            obj.parent = root
    return {"root": root, "target_location": (0.0, 0.0, 1.55)}


def setup_dynamic_lighting(light_spec: LightingSpec, start_frame: int, end_frame: int) -> None:
    """Create volumetric hangar spots, cool steel rim light, and flickering combustion point light."""
    # 1. Overhead key spotlight sweeping slowly to animate god-ray shafts through mist
    bpy.ops.object.light_add(type="SPOT", location=(-2.4, -3.2, 4.9))
    key_spot = bpy.context.active_object
    key_spot.name = "HangarKeySpotlight"
    key_spot.data.energy = light_spec.key_spot_watts
    key_spot.data.color = (1.0, 0.92, 0.80)
    key_spot.data.spot_size = math.radians(36.0)
    key_spot.data.spot_blend = 0.45
    key_spot.data.shadow_soft_size = 0.25
    key_spot.rotation_euler = (math.radians(46), math.radians(-12), math.radians(-32))
    key_spot.keyframe_insert(data_path="location", frame=start_frame)
    key_spot.location = (-1.6, -2.5, 4.9)
    key_spot.keyframe_insert(data_path="location", frame=end_frame)

    # 2. Cool cyan/blue rim area light carving turbine metallic edges
    bpy.ops.object.light_add(type="AREA", location=(3.2, 2.2, 2.8))
    rim_light = bpy.context.active_object
    rim_light.name = "CoolSteelRimLight"
    rim_light.data.energy = light_spec.rim_area_watts
    rim_light.data.color = (0.35, 0.72, 1.0)
    rim_light.data.size = 2.4
    rim_light.rotation_euler = (math.radians(68), 0.0, math.radians(128))

    # 3. Animated plasma core combustion point light casting moving rotor blade shadows
    bpy.ops.object.light_add(type="POINT", location=(0.0, 0.2, 1.55))
    core_light = bpy.context.active_object
    core_light.name = "CombustionFlickerLight"
    core_light.data.color = (1.0, 0.46, 0.12)
    core_light.data.shadow_soft_size = 0.14
    for f in range(start_frame, end_frame + 1, 5):
        core_light.data.energy = light_spec.core_point_watts * (0.82 + 0.34 * math.sin(f * 0.75))
        core_light.data.keyframe_insert(data_path="energy", frame=f)


def setup_camera_rig(
    cam_spec: CameraRigSpec,
    target_loc: tuple[float, float, float],
    start_frame: int,
    end_frame: int,
) -> Any:
    """Animate smooth hero dolly + arc tracking the turbine core with physical DOF."""
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=target_loc)
    target = bpy.context.active_object
    target.name = "CinemaCameraTarget"

    bpy.ops.object.camera_add(location=(-2.85, -4.15, 1.18))
    cam = bpy.context.active_object
    cam.name = "CinemaMainCamera"
    cam.data.sensor_width = cam_spec.sensor_width_mm
    cam.data.dof.use_dof = True
    cam.data.dof.focus_object = target
    cam.data.dof.aperture_fstop = cam_spec.fstop

    track = cam.constraints.new(type="TRACK_TO")
    track.target = target
    track.track_axis = "TRACK_NEGATIVE_Z"
    track.up_axis = "UP_Y"

    cam.location = (-2.85, -4.15, 1.18)
    cam.data.lens = cam_spec.focal_start_mm
    cam.keyframe_insert(data_path="location", frame=start_frame)
    cam.data.keyframe_insert(data_path="lens", frame=start_frame)

    cam.location = (2.15, -3.25, 1.72)
    cam.data.lens = cam_spec.focal_end_mm
    cam.keyframe_insert(data_path="location", frame=end_frame)
    cam.data.keyframe_insert(data_path="lens", frame=end_frame)

    bpy.context.scene.camera = cam
    return cam


def parse_args() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description="Render 16:9 Wet Turbine Test Bay in Blender.")
    parser.add_argument("--stage", choices=("preview", "final"), default="preview")
    parser.add_argument("--still", type=int, default=None, help="Render a single QA frame instead of range")
    parser.add_argument("--start", type=int, default=1)
    parser.add_argument("--end", type=int, default=150)
    parser.add_argument("--samples", type=int, default=None)
    parser.add_argument("--glb-hero", type=str, default=None, help="Optional .glb hero machine path")
    parser.add_argument("--out-dir", type=str, default="renders/turbine_pilot")
    return parser.parse_args(argv)


def main() -> None:
    args = parse_args()
    cfg = SceneRenderConfig(
        stage=args.stage,
        start_frame=args.start,
        end_frame=args.end,
        samples_preview=args.samples or 24,
        samples_final=args.samples or 128,
    )
    out_dir = pathlib.Path(args.out_dir).resolve()
    frames_dir = out_dir / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)

    clear_scene()
    setup_world_atmosphere(LightingSpec().world_ambient_strength)
    engine_name = configure_render_engine(bpy.context.scene, cfg)
    build_test_bay_environment(cfg.volumetric_density)

    if args.glb_hero:
        hero = import_glb_hero(str(pathlib.Path(args.glb_hero).resolve()))
    else:
        hero = build_procedural_turbine_assembly(cfg.start_frame, cfg.end_frame)

    setup_dynamic_lighting(LightingSpec(), cfg.start_frame, cfg.end_frame)
    setup_camera_rig(CameraRigSpec(), hero["target_location"], cfg.start_frame, cfg.end_frame)

    scene = bpy.context.scene
    scene.frame_start = cfg.start_frame
    scene.frame_end = cfg.end_frame

    if args.still is not None:
        still_path = out_dir / f"preview_f{args.still:04d}_{cfg.stage}.png"
        scene.frame_set(args.still)
        scene.render.filepath = str(still_path)
        bpy.ops.render.render(write_still=True)
        print(f"RENDERED_STILL engine={engine_name} path={still_path}")
    else:
        scene.render.filepath = str(frames_dir / "frame_")
        bpy.ops.render.render(animation=True)
        print(f"RENDERED_ANIMATION engine={engine_name} dir={frames_dir}")


if __name__ == "__main__":
    main()
