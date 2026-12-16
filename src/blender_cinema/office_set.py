"""Detailed Video 2-style sunset office interior props, 5-caster chairs, articulated lamp, and characters."""

from __future__ import annotations

import math
from typing import Any

import bmesh
import bpy

from .bpy_assets import build_faceted_ps2_character
from .bpy_materials import (
    create_brushed_desk_material,
    create_desktop_crt_wallpaper_material,
    create_emissive_material,
    create_mottled_carpet_material,
    create_printed_clipboard_material,
    create_stylized_diffuse_material,
    create_sunset_cloud_window_material,
)
from .bpy_retro import shade_flat


def _add_beveled_box(
    name: str,
    loc: tuple[float, float, float],
    scale: tuple[float, float, float],
    mat: Any,
    rot_deg: tuple[float, float, float] = (0.0, 0.0, 0.0),
    bevel_width: float = 0.008,
) -> Any:
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    obj.rotation_euler = tuple(math.radians(a) for a in rot_deg)
    if bevel_width > 0.0:
        bev = obj.modifiers.new(name="EdgeChamfer", type="BEVEL")
        bev.width = bevel_width
        bev.segments = 1
        bev.limit_method = "ANGLE"
    shade_flat(obj)
    obj.data.materials.append(mat)
    return obj


def _build_swivel_chair(name: str, x: float, y: float, facing_deg: float, cushion_mat: Any, metal_mat: Any) -> Any:
    """Build a 5-star caster office swivel chair with contoured seat and curved backrest."""
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=(x, y, 0.0))
    chair_root = bpy.context.active_object
    chair_root.name = name
    chair_root.rotation_euler = (0.0, 0.0, math.radians(facing_deg))

    seat = _add_beveled_box(f"{name}_Seat", (0.0, -0.02, 0.45), (0.46, 0.46, 0.075), cushion_mat, bevel_width=0.014)
    seat.parent = chair_root
    back = _add_beveled_box(f"{name}_Back", (0.0, 0.21, 0.77), (0.43, 0.065, 0.44), cushion_mat, rot_deg=(-8.0, 0.0, 0.0), bevel_width=0.014)
    back.parent = chair_root
    spine = _add_beveled_box(f"{name}_Spine", (0.0, 0.20, 0.56), (0.07, 0.05, 0.24), metal_mat, rot_deg=(10.0, 0.0, 0.0), bevel_width=0.004)
    spine.parent = chair_root

    bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.032, depth=0.34, location=(0.0, 0.0, 0.25))
    post = bpy.context.active_object
    post.name = f"{name}_Post"
    shade_flat(post)
    post.data.materials.append(metal_mat)
    post.parent = chair_root

    for i in range(5):
        ang = (2.0 * math.pi * i) / 5.0
        leg = _add_beveled_box(
            f"{name}_StarLeg_{i}",
            (math.cos(ang) * 0.14, math.sin(ang) * 0.14, 0.085),
            (0.28, 0.042, 0.032),
            metal_mat,
            rot_deg=(0.0, -6.0, math.degrees(ang)),
            bevel_width=0.004,
        )
        leg.parent = chair_root
        bpy.ops.mesh.primitive_cylinder_add(
            vertices=8,
            radius=0.028,
            depth=0.026,
            location=(math.cos(ang) * 0.26, math.sin(ang) * 0.26, 0.03),
            rotation=(math.radians(90.0), 0.0, ang),
        )
        wheel = bpy.context.active_object
        wheel.name = f"{name}_Caster_{i}"
        shade_flat(wheel)
        wheel.data.materials.append(metal_mat)
        wheel.parent = chair_root

    return chair_root


def _build_wrinkled_pillow(name: str, loc: tuple[float, float, float], mat: Any) -> Any:
    """Create a sculpted faceted fabric desk pillow with gentle corner seams and crease folds."""
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=3, radius=0.22)
    for v in bm.verts:
        nx, ny, nz = v.co.x / 0.22, v.co.y / 0.22, v.co.z / 0.22
        v.co.x *= 1.18
        v.co.y *= 1.52
        v.co.z *= 0.34 + 0.06 * math.sin(nx * 5.2) * math.cos(ny * 4.4)
        if abs(nz) < 0.22:
            v.co.z *= 0.85
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.location = loc
    shade_flat(obj)
    obj.data.materials.append(mat)
    return obj


def _build_keyboard_and_mouse(desk_z: float, plastic_mat: Any, dark_key_mat: Any) -> None:
    """Create a sloped keyboard with keycap grid plus sculpted mouse beside it."""
    kx, ky = 0.14, 0.34
    _add_beveled_box("KeyboardBase", (kx, ky, desk_z + 0.014), (0.17, 0.40, 0.022), plastic_mat, rot_deg=(0.0, -5.0, 14.0), bevel_width=0.004)
    # Minimalist crisp keycap strips across 4 rows
    for row_idx, x_off in enumerate((-0.045, -0.015, 0.015, 0.045)):
        _add_beveled_box(
            f"KeyRow_{row_idx}",
            (kx + x_off, ky, desk_z + 0.026 + row_idx * 0.002),
            (0.020, 0.35, 0.010),
            dark_key_mat,
            rot_deg=(0.0, -5.0, 14.0),
            bevel_width=0.002,
        )
    bpy.ops.mesh.primitive_uv_sphere_add(segments=10, ring_count=6, radius=0.045, location=(0.24, 0.08, desk_z + 0.016))
    mouse = bpy.context.active_object
    mouse.name = "DeskMouse"
    mouse.scale = (1.15, 0.78, 0.42)
    mouse.rotation_euler = (0.0, 0.0, math.radians(18.0))
    shade_flat(mouse)
    mouse.data.materials.append(plastic_mat)


def _build_articulated_desk_lamp(
    desk_z: float,
    fps: int,
    metal_mat: Any,
    shade_mat: Any,
    bulb_mat: Any,
) -> Any:
    """Create an articulated swing-arm lamp with glowing bulb & practical spot light."""
    lx, ly = 0.04, 0.56
    bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.075, depth=0.026, location=(lx, ly, desk_z + 0.013))
    base = bpy.context.active_object
    base.name = "DeskLampBase"
    shade_flat(base)
    base.data.materials.append(metal_mat)

    _add_beveled_box("LampArmLower", (lx - 0.02, ly + 0.02, desk_z + 0.14), (0.022, 0.022, 0.24), metal_mat, rot_deg=(0.0, -14.0, 0.0), bevel_width=0.002)
    _add_beveled_box("LampArmUpper", (lx + 0.04, ly + 0.01, desk_z + 0.31), (0.020, 0.020, 0.22), metal_mat, rot_deg=(18.0, 28.0, 0.0), bevel_width=0.002)

    bpy.ops.mesh.primitive_cone_add(
        vertices=14,
        radius1=0.088,
        radius2=0.032,
        depth=0.14,
        location=(lx + 0.14, ly - 0.05, desk_z + 0.36),
        rotation=(math.radians(30.0), math.radians(28.0), 0.0),
    )
    shade = bpy.context.active_object
    shade.name = "DeskLampShade"
    shade_flat(shade)
    shade.data.materials.append(shade_mat)

    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=0.032, location=(lx + 0.15, ly - 0.07, desk_z + 0.33))
    bulb = bpy.context.active_object
    bulb.name = "DeskLampBulbMesh"
    shade_flat(bulb)
    bulb.data.materials.append(bulb_mat)

    lamp_data = bpy.data.lights.new(name="OfficeDeskLampSpot", type="SPOT")
    lamp_data.color = (1.0, 0.86, 0.62)
    lamp_data.energy = 110.0
    lamp_data.spot_size = math.radians(72.0)
    lamp_data.spot_blend = 0.55
    lamp_obj = bpy.data.objects.new(name="OfficeDeskLampSpot", object_data=lamp_data)
    lamp_obj.location = (lx + 0.15, ly - 0.07, desk_z + 0.31)
    lamp_obj.rotation_euler = (math.radians(24.0), math.radians(-26.0), 0.0)
    bpy.context.collection.objects.link(lamp_obj)

    # Practical switch-off at start of Beat 5 (t ~ 7.2s)
    lamp_data.energy = 110.0
    lamp_data.keyframe_insert(data_path="energy", frame=1)
    lamp_data.keyframe_insert(data_path="energy", frame=int(round(7.1 * fps)))
    lamp_data.energy = 0.0
    lamp_data.keyframe_insert(data_path="energy", frame=int(round(7.4 * fps)))
    return lamp_obj


def build_office_interview_set(fps: int) -> dict[str, Any]:
    """Build detailed Video 2 sunset office with brushed desk, 5-caster chairs, printed clipboard, and characters."""
    props: dict[str, Any] = {}
    wall_mat = create_stylized_diffuse_material("OfficeWallBeige", (0.56, 0.47, 0.38, 1.0), roughness=0.90)
    trim_mat = create_stylized_diffuse_material("OfficeTrimCharcoal", (0.22, 0.24, 0.27, 1.0), roughness=0.65)
    carpet_mat = create_mottled_carpet_material("OfficeMottledCarpet")
    desk_mat = create_brushed_desk_material("OfficeBrushedDesk")
    plastic_mat = create_stylized_diffuse_material("CRTPaleBeige", (0.68, 0.69, 0.72, 1.0), roughness=0.56)
    dark_key_mat = create_stylized_diffuse_material("KeycapSlate", (0.42, 0.44, 0.48, 1.0), roughness=0.62)
    metal_mat = create_stylized_diffuse_material("BrushedLampSteel", (0.66, 0.68, 0.72, 1.0), roughness=0.30, specular=0.72)
    plant_pot = create_stylized_diffuse_material("PotTerracotta", (0.44, 0.22, 0.14, 1.0), roughness=0.84)
    plant_leaf = create_stylized_diffuse_material("PlantLushGreen", (0.14, 0.42, 0.18, 1.0), roughness=0.72)
    pillow_mat = create_stylized_diffuse_material("WhiteDeskPillow", (0.90, 0.91, 0.94, 1.0), roughness=0.88)
    chair_mat = create_stylized_diffuse_material("SwivelFabricCharcoal", (0.14, 0.15, 0.18, 1.0), roughness=0.86)
    wood_mat = create_stylized_diffuse_material("ClipboardWood", (0.48, 0.28, 0.16, 1.0), roughness=0.74)

    sunset_glass = create_sunset_cloud_window_material("SunsetCloudsWindow")
    crt_screen = create_desktop_crt_wallpaper_material("ClassicCloudDesktopCRT")
    clipboard_paper = create_printed_clipboard_material("ApprovedClipboardPaper")
    lamp_bulb = create_emissive_material("DeskLampBulb", (1.0, 0.86, 0.60, 1.0), strength=3.4)

    # 1. Room Shell, Baseboards & Ceiling (shadow-transparent so golden sun enters cleanly)
    _add_beveled_box("OfficeFloor", (0.0, 0.0, -0.05), (7.0, 7.0, 0.10), carpet_mat, bevel_width=0.0)
    ceil = _add_beveled_box("OfficeCeiling", (0.0, 0.0, 3.25), (7.0, 7.0, 0.12), wall_mat, bevel_width=0.0)
    if hasattr(ceil, "visible_shadow"):
        ceil.visible_shadow = False
    _add_beveled_box("OfficeBackWall", (0.0, 1.85, 1.6), (7.0, 0.12, 3.4), wall_mat, bevel_width=0.0)
    _add_beveled_box("OfficeLeftWall", (-2.6, 0.0, 1.6), (0.12, 7.0, 3.4), wall_mat, bevel_width=0.0)
    _add_beveled_box("OfficeRightWall", (2.6, 0.0, 1.6), (0.12, 7.0, 3.4), wall_mat, bevel_width=0.0)
    _add_beveled_box("BaseboardBack", (0.0, 1.78, 0.06), (6.8, 0.03, 0.12), trim_mat, bevel_width=0.004)

    # 2. Pixel-Art Sunset Window + Venetian Blind Slats
    wx, wy, wz = 0.72, 1.76, 1.78
    _add_beveled_box("SunsetWindowGlass", (wx, wy + 0.03, wz), (1.38, 0.03, 1.48), sunset_glass, bevel_width=0.0)
    _add_beveled_box("WindowTrimTop", (wx, wy, wz + 0.76), (1.52, 0.08, 0.08), trim_mat)
    _add_beveled_box("WindowTrimBot", (wx, wy, wz - 0.76), (1.52, 0.08, 0.08), trim_mat)
    _add_beveled_box("WindowTrimL", (wx - 0.72, wy, wz), (0.08, 0.08, 1.56), trim_mat)
    _add_beveled_box("WindowTrimR", (wx + 0.72, wy, wz), (0.08, 0.08, 1.56), trim_mat)
    for b_idx in range(4):
        _add_beveled_box(
            f"WindowBlind_{b_idx}",
            (wx, wy - 0.01, wz + 0.66 - b_idx * 0.055),
            (1.36, 0.035, 0.010),
            trim_mat,
            rot_deg=(18.0, 0.0, 0.0),
            bevel_width=0.002,
        )

    # Warm Sunset Window Sunlight Beam angled diagonally across desk & faces
    sun_beam = bpy.data.lights.new(name="WindowSunsetKeySpot", type="AREA")
    sun_beam.shape = "RECTANGLE"
    sun_beam.size = 1.25
    sun_beam.size_y = 1.35
    sun_beam.color = (1.0, 0.68, 0.38)
    sun_beam.energy = 240.0
    sun_obj = bpy.data.objects.new(name="WindowSunsetKeySpot", object_data=sun_beam)
    sun_obj.location = (wx + 0.05, wy - 0.14, wz - 0.05)
    sun_obj.rotation_euler = (math.radians(-62.0), math.radians(12.0), math.radians(18.0))
    bpy.context.collection.objects.link(sun_obj)

    # 3. Filing Cabinet with Drawers & Handles
    fx, fy = -0.44, 1.48
    _add_beveled_box("FilingCabinetBody", (fx, fy, 0.78), (0.58, 0.52, 1.56), plastic_mat, bevel_width=0.012)
    for d_idx, dz in enumerate((0.36, 0.78, 1.20)):
        _add_beveled_box(f"CabDrawer_{d_idx}", (fx, fy - 0.26, dz), (0.48, 0.03, 0.34), desk_mat, bevel_width=0.006)
        _add_beveled_box(f"CabLabel_{d_idx}", (fx, fy - 0.28, dz + 0.06), (0.12, 0.015, 0.05), metal_mat, bevel_width=0.002)
        _add_beveled_box(f"CabPull_{d_idx}", (fx, fy - 0.285, dz - 0.04), (0.14, 0.02, 0.02), metal_mat, bevel_width=0.002)

    # 4. Brushed-Top Office Desk + Legs
    desk_z = 0.74
    _add_beveled_box("DeskTop", (0.0, 0.0, desk_z), (1.18, 1.74, 0.055), desk_mat, bevel_width=0.010)
    for lx in (-0.50, 0.50):
        for ly in (-0.78, 0.78):
            _add_beveled_box(f"DeskLeg_{lx:+.1f}_{ly:+.1f}", (lx, ly, 0.36), (0.055, 0.055, 0.72), trim_mat, bevel_width=0.006)
    _add_beveled_box("DeskModestyPanel", (0.0, 0.0, 0.44), (0.035, 1.52, 0.56), desk_mat, bevel_width=0.005)

    # 5. Retro CRT Monitor, Keyboard, Mouse, Potted Plant & Articulated Desk Lamp
    _add_beveled_box("MonitorFrontBezel", (-0.12, 0.42, 0.99), (0.16, 0.44, 0.38), plastic_mat, rot_deg=(0.0, 0.0, 18.0), bevel_width=0.014)
    _add_beveled_box("MonitorRearHousing", (-0.28, 0.47, 0.98), (0.24, 0.32, 0.28), plastic_mat, rot_deg=(0.0, 0.0, 18.0), bevel_width=0.014)
    _add_beveled_box("MonitorStandNeck", (-0.18, 0.44, 0.79), (0.14, 0.16, 0.06), plastic_mat, rot_deg=(0.0, 0.0, 18.0))
    _add_beveled_box("MonitorScreen", (-0.035, 0.39, 1.00), (0.025, 0.36, 0.29), crt_screen, rot_deg=(0.0, 0.0, 18.0), bevel_width=0.0)
    _build_keyboard_and_mouse(desk_z + 0.028, plastic_mat, dark_key_mat)

    bpy.ops.mesh.primitive_cylinder_add(vertices=10, radius=0.085, depth=0.14, location=(-0.18, 0.14, desk_z + 0.095))
    pot = bpy.context.active_object
    pot.name = "DeskPlantPot"
    shade_flat(pot)
    pot.data.materials.append(plant_pot)
    for l_idx, (ang, tilt, sc) in enumerate(((0, 28, 1.0), (72, 34, 0.9), (144, 24, 1.05), (216, 36, 0.9), (288, 26, 0.95))):
        _add_beveled_box(
            f"PlantLeaf_{l_idx}",
            (-0.18 + math.cos(math.radians(ang)) * 0.06, 0.14 + math.sin(math.radians(ang)) * 0.06, desk_z + 0.18),
            (0.08 * sc, 0.13 * sc, 0.016),
            plant_leaf,
            rot_deg=(tilt, 0.0, ang),
            bevel_width=0.002,
        )

    props["DeskLampLight"] = _build_articulated_desk_lamp(desk_z + 0.028, fps, metal_mat, trim_mat, lamp_bulb)

    # 6. Printed APPROVED Clipboard & Pen on Desk (near Lamp)
    _add_beveled_box("DeskClipboardBoard", (0.24, 0.38, desk_z + 0.034), (0.24, 0.30, 0.014), wood_mat, rot_deg=(0.0, 0.0, -16.0), bevel_width=0.003)
    _add_beveled_box("DeskClipboardPaper", (0.24, 0.38, desk_z + 0.043), (0.20, 0.26, 0.006), clipboard_paper, rot_deg=(0.0, 0.0, -16.0), bevel_width=0.0)
    _add_beveled_box("DeskClipboardClip", (0.16, 0.41, desk_z + 0.050), (0.045, 0.09, 0.016), metal_mat, rot_deg=(0.0, 0.0, -16.0), bevel_width=0.003)

    # 7. Wrinkled Desk Pillow (pops in on Beat 4!)
    pillow = _build_wrinkled_pillow("DeskPillow", (0.26, -0.02, desk_z + 0.085), pillow_mat)
    props["DeskPillow"] = pillow

    # 8. Two 5-Star Caster Swivel Chairs
    _build_swivel_chair("ChairInterviewer", -0.92, 0.0, 90.0, chair_mat, trim_mat)
    _build_swivel_chair("ChairCandidate", 0.92, 0.0, -90.0, chair_mat, trim_mat)

    # 9. Sculpted Faceted PS2 Characters
    interviewer = build_faceted_ps2_character(
        name="Interviewer",
        location=(-0.90, 0.0, 0.0),
        facing_deg=90.0,
        posture="seated",
        hair_style="bun",
        has_glasses=True,
        skin_rgba=(0.74, 0.56, 0.44, 1.0),
        hair_rgba=(0.14, 0.10, 0.08, 1.0),
        top_rgba=(0.34, 0.36, 0.40, 1.0),
        bottom_rgba=(0.18, 0.19, 0.22, 1.0),
        dialogue_beats=((0.1, 1.6), (3.7, 4.9), (7.4, 9.0)),
        fps=fps,
        back_graphic=False,
    )
    candidate = build_faceted_ps2_character(
        name="Candidate",
        location=(0.90, 0.0, 0.0),
        facing_deg=-90.0,
        posture="seated",
        hair_style="spiky",
        has_glasses=False,
        skin_rgba=(0.78, 0.58, 0.44, 1.0),
        hair_rgba=(0.07, 0.07, 0.08, 1.0),
        top_rgba=(0.90, 0.87, 0.80, 1.0),
        bottom_rgba=(0.12, 0.12, 0.14, 1.0),
        dialogue_beats=((2.1, 3.2), (5.3, 6.2)),
        fps=fps,
        back_graphic=True,
    )

    # Candidate slams head cleanly onto DeskPillow during Beat 4
    c_torso = candidate["torso"]
    c_torso.rotation_euler = (0.0, 0.0, 0.0)
    c_torso.keyframe_insert(data_path="rotation_euler", frame=1)
    c_torso.keyframe_insert(data_path="rotation_euler", frame=int(round(5.4 * fps)))
    c_torso.rotation_euler = (math.radians(62.0), 0.0, 0.0)
    c_torso.keyframe_insert(data_path="rotation_euler", frame=int(round(6.1 * fps)))

    props["Interviewer"] = interviewer["root"]
    props["Candidate"] = candidate["root"]
    return props
