"""Headless Blender script: Cozy Late-90s PS1/PS2 Retro Bedroom Loop.

Run inside Blender CLI:
  blender --background --python src/blender_cinema/render_ps1_bedroom.py -- --stage preview --aspect 9:16 --still 45 --out-dir projects/ps1_bedroom_pilot/renders_9x16
"""

from __future__ import annotations

import argparse
import math
import pathlib
import sys
from typing import Any

import bpy

SRC_ROOT = str(pathlib.Path(__file__).resolve().parents[1])
if SRC_ROOT not in sys.path:
    sys.path.insert(0, SRC_ROOT)

from blender_cinema.bpy_materials import configure_render_engine, create_emissive_material
from blender_cinema.bpy_retro import (
    configure_retro_compositor,
    create_crt_screen_material,
    create_rainy_night_window_material,
    create_retro_pixel_material,
    shade_flat,
)
from blender_cinema.config import AspectPreset, RetroRenderSpec, SceneRenderConfig


def clear_scene() -> None:
    """Remove default objects cleanly before building the retro bedroom."""
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for collection in (bpy.data.meshes, bpy.data.materials, bpy.data.lights, bpy.data.cameras, bpy.data.images):
        for item in list(collection):
            if item.users == 0:
                collection.remove(item)


def _add_box(
    name: str,
    location: tuple[float, float, float],
    scale: tuple[float, float, float],
    material: Any,
    rotation: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> Any:
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=location, rotation=rotation)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    shade_flat(obj)
    obj.data.materials.append(material)
    return obj


def _add_cylinder(
    name: str,
    location: tuple[float, float, float],
    radius: float,
    depth: float,
    vertices: int,
    material: Any,
    rotation: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> Any:
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=vertices,
        radius=radius,
        depth=depth,
        location=location,
        rotation=rotation,
    )
    obj = bpy.context.active_object
    obj.name = name
    shade_flat(obj)
    obj.data.materials.append(material)
    return obj


def setup_retro_world() -> None:
    """Keep ambient world fill deep late-night indigo so CRT and lamp glow dominate."""
    world = bpy.context.scene.world
    if world is None:
        world = bpy.data.worlds.new("RetroNightWorld")
        bpy.context.scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg is not None:
        bg.inputs["Color"].default_value = (0.045, 0.055, 0.13, 1.0)
        bg.inputs["Strength"].default_value = 0.42


def build_bedroom_architecture() -> dict[str, Any]:
    """Build corner bedroom walls, planked wood floor, checker rug, and rainy night window."""
    wood_floor = create_retro_pixel_material(
        "RetroWoodFloor",
        dark_rgba=(0.14, 0.085, 0.055, 1.0),
        light_rgba=(0.24, 0.145, 0.09, 1.0),
        pixel_res=192.0,
        noise_scale=2.2,
        roughness=0.72,
        pattern="planks",
    )
    wall_mat = create_retro_pixel_material(
        "RetroWallPlaster",
        dark_rgba=(0.11, 0.13, 0.21, 1.0),
        light_rgba=(0.17, 0.19, 0.29, 1.0),
        pixel_res=160.0,
        noise_scale=3.4,
        roughness=0.90,
    )
    trim_wood = create_retro_pixel_material(
        "RetroTrimWood",
        dark_rgba=(0.18, 0.11, 0.07, 1.0),
        light_rgba=(0.28, 0.18, 0.11, 1.0),
        pixel_res=192.0,
        noise_scale=4.0,
        roughness=0.78,
    )
    rug_mat = create_retro_pixel_material(
        "RetroCheckerRug",
        dark_rgba=(0.14, 0.16, 0.34, 1.0),
        light_rgba=(0.44, 0.22, 0.36, 1.0),
        pixel_res=128.0,
        noise_scale=3.8,
        roughness=0.94,
        pattern="checker",
    )
    rain_glass = create_rainy_night_window_material("RainyNightWindow")

    # Diorama Platform Base & Cutaway Walls
    _add_box("MiniatureBasePlinth", (0.0, 0.0, -0.14), (4.8, 4.8, 0.14), trim_wood)
    _add_box("BedroomFloor", (0.0, 0.0, -0.04), (4.6, 4.6, 0.08), wood_floor)
    _add_box("BackWall", (0.0, 2.2, 1.45), (4.6, 0.12, 3.0), wall_mat)
    _add_box("LeftWall", (-2.2, 0.0, 1.45), (0.12, 4.6, 3.0), wall_mat)
    _add_box("WallCapBack", (0.0, 2.2, 2.97), (4.68, 0.16, 0.06), trim_wood)
    _add_box("WallCapLeft", (-2.2, 0.0, 2.97), (0.16, 4.68, 0.06), trim_wood)
    _add_box("BaseboardBack", (0.0, 2.13, 0.08), (4.5, 0.04, 0.16), trim_wood)
    _add_box("BaseboardLeft", (-2.13, 0.0, 0.08), (0.04, 4.5, 0.16), trim_wood)

    # Cozy Rug under desk & bed gap
    _add_box("CenterRug", (-0.15, 0.25, 0.008), (2.2, 1.85, 0.016), rug_mat)

    # Hollow Rainy Window on Back-Left Wall (visible in both 9:16 Reels and 16:9 cinema)
    wx, wy, wz = -1.42, 2.11, 1.76
    _add_box("WindowGlassPane", (wx, wy + 0.02, wz), (1.02, 0.02, 0.98), rain_glass)
    _add_box("WindowFrameTop", (wx, wy, wz + 0.51), (1.14, 0.06, 0.06), trim_wood)
    _add_box("WindowFrameLeft", (wx - 0.54, wy, wz), (0.06, 0.06, 1.06), trim_wood)
    _add_box("WindowFrameRight", (wx + 0.54, wy, wz), (0.06, 0.06, 1.06), trim_wood)
    _add_box("WindowMullionV", (wx, wy - 0.01, wz), (0.04, 0.03, 0.98), trim_wood)
    _add_box("WindowMullionH", (wx, wy - 0.01, wz), (1.02, 0.03, 0.04), trim_wood)
    _add_box("WindowSill", (wx, wy - 0.04, wz - 0.52), (1.20, 0.14, 0.06), trim_wood)

    return {"trim_wood": trim_wood, "wall_mat": wall_mat}


def build_furniture_and_props(start_frame: int, end_frame: int) -> dict[str, Any]:
    """Build CRT TV desk, 90s game console, boombox, cozy bed, nightstand lamp, and posters."""
    desk_wood = create_retro_pixel_material(
        "DeskOakWood",
        dark_rgba=(0.24, 0.13, 0.075, 1.0),
        light_rgba=(0.36, 0.21, 0.12, 1.0),
        pixel_res=192.0,
        noise_scale=3.2,
        roughness=0.72,
    )
    tv_plastic = create_retro_pixel_material(
        "CRTBeigeGray",
        dark_rgba=(0.20, 0.21, 0.24, 1.0),
        light_rgba=(0.32, 0.33, 0.36, 1.0),
        pixel_res=224.0,
        noise_scale=6.0,
        roughness=0.62,
    )
    console_slate = create_retro_pixel_material(
        "ConsoleDarkSlate",
        dark_rgba=(0.07, 0.08, 0.11, 1.0),
        light_rgba=(0.14, 0.15, 0.19, 1.0),
        pixel_res=256.0,
        noise_scale=7.0,
        roughness=0.52,
    )
    bed_sheet = create_retro_pixel_material(
        "BedComforterPlum",
        dark_rgba=(0.16, 0.12, 0.30, 1.0),
        light_rgba=(0.29, 0.22, 0.48, 1.0),
        pixel_res=160.0,
        noise_scale=4.2,
        roughness=0.92,
    )
    pillow_mat = create_retro_pixel_material(
        "PillowCream",
        dark_rgba=(0.56, 0.52, 0.46, 1.0),
        light_rgba=(0.74, 0.70, 0.64, 1.0),
        pixel_res=160.0,
        noise_scale=5.0,
        roughness=0.90,
    )
    poster_a = create_retro_pixel_material(
        "PosterCyber",
        dark_rgba=(0.12, 0.06, 0.28, 1.0),
        light_rgba=(0.86, 0.28, 0.56, 1.0),
        pixel_res=64.0,
        noise_scale=2.4,
        roughness=0.85,
    )
    poster_b = create_retro_pixel_material(
        "PosterMecha",
        dark_rgba=(0.06, 0.22, 0.32, 1.0),
        light_rgba=(0.24, 0.78, 0.86, 1.0),
        pixel_res=64.0,
        noise_scale=2.8,
        roughness=0.85,
    )
    chrome_mat = create_retro_pixel_material(
        "RetroChrome",
        dark_rgba=(0.45, 0.48, 0.54, 1.0),
        light_rgba=(0.72, 0.76, 0.82, 1.0),
        pixel_res=256.0,
        roughness=0.35,
        metallic=0.88,
    )

    crt_screen = create_crt_screen_material("CRTScreenGlow", strength=1.35)
    led_green = create_emissive_material("ConsoleGreenLED", (0.18, 1.0, 0.38, 1.0), strength=5.0)
    led_amber = create_emissive_material("BoomboxAmberLED", (1.0, 0.56, 0.14, 1.0), strength=4.2)
    lamp_shade_glow = create_emissive_material("WarmLampShade", (1.0, 0.58, 0.22, 1.0), strength=1.55)

    # --- 1. CRT Desk & Media Unit (Right-Back Hero Zone) ---
    desk_x, desk_y = 0.55, 1.52
    _add_box("DeskTop", (desk_x, desk_y, 0.72), (1.68, 0.78, 0.06), desk_wood)
    _add_box("DeskLeftCabinet", (desk_x - 0.62, desk_y, 0.35), (0.38, 0.70, 0.68), desk_wood)
    _add_box("DeskRightLeg", (desk_x + 0.72, desk_y, 0.35), (0.08, 0.70, 0.68), desk_wood)
    _add_box("DeskDrawer1", (desk_x - 0.62, desk_y - 0.36, 0.50), (0.32, 0.03, 0.18), desk_wood)
    _add_box("DeskDrawer2", (desk_x - 0.62, desk_y - 0.36, 0.24), (0.32, 0.03, 0.22), desk_wood)
    _add_box("DrawerPull1", (desk_x - 0.62, desk_y - 0.38, 0.50), (0.10, 0.02, 0.02), chrome_mat)
    _add_box("DrawerPull2", (desk_x - 0.62, desk_y - 0.38, 0.24), (0.10, 0.02, 0.02), chrome_mat)

    # --- 2. Chunky CRT Television ---
    tv_x, tv_y, tv_z = 0.62, 1.56, 1.04
    _add_box("CRTShellFront", (tv_x, tv_y - 0.04, tv_z), (0.76, 0.42, 0.58), tv_plastic, (0.0, 0.0, -0.18))
    _add_box("CRTShellRear", (tv_x + 0.05, tv_y + 0.20, tv_z - 0.02), (0.50, 0.26, 0.42), tv_plastic, (0.0, 0.0, -0.18))
    _add_box("CRTBezel", (tv_x - 0.04, tv_y - 0.24, tv_z + 0.02), (0.64, 0.05, 0.46), console_slate, (0.0, 0.0, -0.18))
    _add_box("CRTScreenGlass", (tv_x - 0.045, tv_y - 0.255, tv_z + 0.02), (0.58, 0.03, 0.40), crt_screen, (0.0, 0.0, -0.18))
    # TV Rabbit-Ear Antennas
    _add_cylinder("TVAntennaBase", (tv_x, tv_y + 0.02, tv_z + 0.30), 0.06, 0.04, 8, console_slate)
    _add_cylinder(
        "TVAntennaL",
        (tv_x - 0.14, tv_y + 0.04, tv_z + 0.48),
        0.008,
        0.42,
        6,
        chrome_mat,
        (0.15, -0.58, 0.0),
    )
    _add_cylinder(
        "TVAntennaR",
        (tv_x + 0.14, tv_y + 0.04, tv_z + 0.48),
        0.008,
        0.42,
        6,
        chrome_mat,
        (0.15, 0.58, 0.0),
    )

    # --- 3. Retro Console + Controllers + Game Stack ---
    con_x, con_y, con_z = 0.06, 1.38, 0.785
    _add_box("RetroConsoleBody", (con_x, con_y, con_z), (0.34, 0.26, 0.07), console_slate, (0.0, 0.0, 0.12))
    _add_cylinder("ConsoleDiscLid", (con_x, con_y, con_z + 0.038), 0.095, 0.012, 12, tv_plastic)
    _add_box("ConsolePowerLED", (con_x - 0.12, con_y - 0.125, con_z + 0.02), (0.022, 0.02, 0.012), led_green, (0.0, 0.0, 0.12))
    # Dual low-poly controllers on rug/desk
    _add_box("ControllerDesk", (0.28, 1.18, 0.768), (0.16, 0.09, 0.035), tv_plastic, (0.0, 0.0, -0.32))
    _add_box("ControllerFloor", (-0.05, 0.62, 0.032), (0.17, 0.10, 0.035), console_slate, (0.0, 0.0, 0.45))

    # --- 4. Retro Boombox on Desk Right ---
    bx, by, bz = 1.18, 1.44, 0.87
    _add_box("BoomboxBody", (bx, by, bz), (0.38, 0.16, 0.24), tv_plastic, (0.0, 0.0, -0.45))
    _add_cylinder("BoomboxSpeakerL", (bx - 0.09, by - 0.08, bz), 0.068, 0.025, 10, chrome_mat, (math.radians(90), 0.0, -0.45))
    _add_cylinder("BoomboxSpeakerR", (bx + 0.09, by - 0.04, bz), 0.068, 0.025, 10, chrome_mat, (math.radians(90), 0.0, -0.45))
    _add_box("BoomboxDisplay", (bx, by - 0.07, bz + 0.055), (0.11, 0.025, 0.038), led_amber, (0.0, 0.0, -0.45))

    # --- 5. Cozy Low-Poly Bed (Left Side under Rainy Window) ---
    _add_box("BedFrame", (-1.38, 0.48, 0.18), (1.18, 1.98, 0.24), desk_wood)
    _add_box("BedHeadboard", (-1.38, 1.44, 0.56), (1.22, 0.09, 0.78), desk_wood)
    _add_box("BedMattress", (-1.38, 0.46, 0.38), (1.10, 1.88, 0.22), pillow_mat)
    _add_box("BedComforter", (-1.38, 0.25, 0.42), (1.14, 1.44, 0.24), bed_sheet)
    _add_box("BedPillowL", (-1.62, 1.18, 0.54), (0.44, 0.30, 0.12), pillow_mat, (0.16, 0.0, 0.08))
    _add_box("BedPillowR", (-1.14, 1.18, 0.54), (0.44, 0.30, 0.12), pillow_mat, (0.16, 0.0, -0.10))

    # --- 6. Nightstand & Warm Retro Lamp (Between Bed and Desk) ---
    nx, ny = -0.58, 1.66
    _add_box("NightstandBody", (nx, ny, 0.28), (0.48, 0.44, 0.56), desk_wood)
    _add_cylinder("LampBase", (nx, ny, 0.60), 0.09, 0.08, 8, chrome_mat)
    _add_cylinder("LampStem", (nx, ny, 0.72), 0.022, 0.20, 8, chrome_mat)
    lamp_shade = _add_cylinder("LampShade", (nx, ny, 0.85), 0.16, 0.18, 10, lamp_shade_glow)

    # Subtle breathing pulse on lamp shade intensity via scale/lamp power later
    # --- 7. Wall Posters & Shelf Stack (clean spacing to right of window) ---
    _add_box("WallPosterCyber", (0.76, 2.13, 1.90), (0.64, 0.02, 0.84), poster_a)
    _add_box("WallPosterMecha", (-0.16, 2.13, 1.94), (0.54, 0.02, 0.70), poster_b)
    _add_box("WallShelf", (-0.28, 1.99, 1.34), (0.82, 0.22, 0.04), desk_wood)
    for idx, color_mat in enumerate((poster_a, tv_plastic, poster_b, console_slate)):
        _add_box(f"VHSCase_{idx}", (-0.52 + idx * 0.11, 1.99, 1.45), (0.045, 0.14, 0.20), color_mat)

    # --- 8. Low-Poly Desk Chair (Tucked right so console stays clear and 9:16 border doesn't clip) ---
    chair_mat = create_retro_pixel_material(
        "ChairTealCushion",
        dark_rgba=(0.11, 0.22, 0.28, 1.0),
        light_rgba=(0.18, 0.36, 0.44, 1.0),
        pixel_res=160.0,
        roughness=0.82,
    )
    _add_box("ChairSeat", (0.86, 0.56, 0.44), (0.42, 0.40, 0.06), chair_mat, (0.0, 0.0, 0.58))
    _add_box("ChairBack", (0.98, 0.42, 0.70), (0.38, 0.06, 0.38), chair_mat, (-0.10, 0.0, 0.58))
    _add_cylinder("ChairPost", (0.86, 0.56, 0.24), 0.035, 0.36, 8, chrome_mat)
    _add_box("ChairBase", (0.86, 0.56, 0.05), (0.42, 0.42, 0.04), console_slate, (0.0, 0.0, 0.85))

    return {
        "target_location": (0.04, 1.32, 0.98),
        "crt_location": (tv_x - 0.15, tv_y - 0.35, tv_z + 0.05),
        "lamp_location": (nx, ny, 0.84),
        "lamp_shade": lamp_shade,
    }


def setup_retro_lighting(
    crt_location: tuple[float, float, float],
    lamp_location: tuple[float, float, float],
    start_frame: int,
    end_frame: int,
) -> None:
    """Create cool CRT TV glow, warm bedside lamp contrast, and moody rainy window spill."""
    # 1. CRT TV Cool Blue-Violet Key Spill
    crt_data = bpy.data.lights.new(name="CRTKeyArea", type="AREA")
    crt_data.shape = "RECTANGLE"
    crt_data.size = 0.56
    crt_data.size_y = 0.40
    crt_data.color = (0.36, 0.58, 1.0)
    crt_data.energy = 38.0
    crt_obj = bpy.data.objects.new(name="CRTKeyArea", object_data=crt_data)
    crt_obj.location = crt_location
    crt_obj.rotation_euler = (math.radians(82.0), 0.0, math.radians(-190.0))
    bpy.context.collection.objects.link(crt_obj)

    # Subtle CRT flicker loop on energy
    total_frames = max(1, end_frame - start_frame)
    for f in range(start_frame, end_frame + 1, 10):
        t = (f - start_frame) / total_frames
        crt_data.energy = 38.0 + 4.5 * math.sin(2.0 * math.pi * t * 3.0)
        crt_data.keyframe_insert(data_path="energy", frame=f)

    # 2. Warm Amber Nightstand Lamp Point Light
    lamp_data = bpy.data.lights.new(name="BedsideWarmPoint", type="POINT")
    lamp_data.color = (1.0, 0.60, 0.24)
    lamp_data.energy = 68.0
    lamp_data.shadow_soft_size = 0.22
    lamp_obj = bpy.data.objects.new(name="BedsideWarmPoint", object_data=lamp_data)
    lamp_obj.location = lamp_location
    bpy.context.collection.objects.link(lamp_obj)

    # 3. Cool Moonlight / Rainy Window Spill shining INTO the room (-Y)
    win_data = bpy.data.lights.new(name="WindowMoonArea", type="AREA")
    win_data.shape = "RECTANGLE"
    win_data.size = 0.96
    win_data.size_y = 0.92
    win_data.color = (0.30, 0.50, 1.0)
    win_data.energy = 24.0
    win_obj = bpy.data.objects.new(name="WindowMoonArea", object_data=win_data)
    win_obj.location = (-1.42, 1.96, 1.76)
    win_obj.rotation_euler = (math.radians(-90.0), 0.0, 0.0)
    bpy.context.collection.objects.link(win_obj)

    # 4. Soft Overhead Cool Indigo Room Fill so PS2 wood/posters never crush to pure black
    fill_data = bpy.data.lights.new(name="RoomSoftFill", type="AREA")
    fill_data.shape = "RECTANGLE"
    fill_data.size = 2.8
    fill_data.size_y = 2.4
    fill_data.color = (0.38, 0.46, 0.88)
    fill_data.energy = 52.0
    fill_obj = bpy.data.objects.new(name="RoomSoftFill", object_data=fill_data)
    fill_obj.location = (-0.25, -0.35, 2.75)
    fill_obj.rotation_euler = (math.radians(18.0), 0.0, 0.0)
    bpy.context.collection.objects.link(fill_obj)


def setup_looping_camera(
    aspect: AspectPreset,
    target_location: tuple[float, float, float],
    start_frame: int,
    end_frame: int,
) -> Any:
    """Create a seamless looping figure-8 drift camera tuned for 9:16 Reels or 16:9 cinema."""
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=target_location)
    target = bpy.context.active_object
    target.name = "RetroCameraTarget"

    cam_data = bpy.data.cameras.new("RetroMainCamera")
    cam = bpy.data.objects.new("RetroMainCamera", cam_data)
    bpy.context.collection.objects.link(cam)
    # Lock horizontal sensor fit so 9:16 vertical shots retain wide room framing (no 25-deg sliver crop)
    cam.data.sensor_fit = "HORIZONTAL"
    cam.data.sensor_width = 32.0
    cam.data.lens = 24.0 if aspect == "16:9" else 29.5
    cam.data.dof.use_dof = True
    cam.data.dof.focus_object = target
    cam.data.dof.aperture_fstop = 4.5

    track = cam.constraints.new(type="TRACK_TO")
    track.target = target
    track.track_axis = "TRACK_NEGATIVE_Z"
    track.up_axis = "UP_Y"

    base_pos = (-0.62, -1.78, 1.48) if aspect == "16:9" else (-0.12, -1.38, 1.32)
    total_frames = max(1, end_frame - start_frame)
    for f in range(start_frame, end_frame + 1, 5):
        t = (f - start_frame) / total_frames
        theta = 2.0 * math.pi * t
        cam.location = (
            base_pos[0] + 0.14 * math.sin(theta),
            base_pos[1] + 0.08 * math.cos(theta),
            base_pos[2] + 0.05 * math.sin(2.0 * theta),
        )
        cam.keyframe_insert(data_path="location", frame=f)

    bpy.context.scene.camera = cam
    return cam


def parse_args() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description="Render PS1/PS2 Retro 90s Bedroom Loop in Blender.")
    parser.add_argument("--stage", choices=("preview", "final"), default="preview")
    parser.add_argument("--aspect", choices=("16:9", "9:16"), default="9:16")
    parser.add_argument("--still", type=int, default=None, help="Render a single QA frame instead of range")
    parser.add_argument("--start", type=int, default=1)
    parser.add_argument("--end", type=int, default=150)
    parser.add_argument("--samples", type=int, default=None)
    parser.add_argument("--out-dir", type=str, default="projects/ps1_bedroom_pilot/renders")
    return parser.parse_args(argv)


def main() -> None:
    args = parse_args()
    cfg = SceneRenderConfig(
        stage=args.stage,
        aspect=args.aspect,
        start_frame=args.start,
        end_frame=args.end,
        samples_preview=args.samples or 16,
        samples_final=args.samples or 96,
        volumetric_density=0.0,
    )
    retro_spec = RetroRenderSpec()

    out_dir = pathlib.Path(args.out_dir).resolve()
    frames_dir = out_dir / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)

    clear_scene()
    setup_retro_world()
    engine_name = configure_render_engine(bpy.context.scene, cfg)
    # Slightly punchier exposure for cozy dark retro room
    bpy.context.scene.view_settings.exposure = 0.25

    build_bedroom_architecture()
    props = build_furniture_and_props(cfg.start_frame, cfg.end_frame)
    setup_retro_lighting(props["crt_location"], props["lamp_location"], cfg.start_frame, cfg.end_frame)
    setup_looping_camera(cfg.aspect, props["target_location"], cfg.start_frame, cfg.end_frame)
    comp_ok = configure_retro_compositor(bpy.context.scene, retro_spec)

    scene = bpy.context.scene
    scene.frame_start = cfg.start_frame
    scene.frame_end = cfg.end_frame

    if args.still is not None:
        aspect_tag = cfg.aspect.replace(":", "x")
        still_path = out_dir / f"preview_{aspect_tag}_f{args.still:04d}_{cfg.stage}.png"
        scene.frame_set(args.still)
        scene.render.filepath = str(still_path)
        bpy.ops.render.render(write_still=True)
        print(f"RENDERED_STILL engine={engine_name} aspect={cfg.aspect} compositor={comp_ok} path={still_path}")
    else:
        scene.render.filepath = str(frames_dir / "frame_")
        bpy.ops.render.render(animation=True)
        print(f"RENDERED_ANIMATION engine={engine_name} aspect={cfg.aspect} compositor={comp_ok} dir={frames_dir}")


if __name__ == "__main__":
    main()
