"""Detailed Video 2-style sunset office interior props, 5-caster chairs, articulated lamp, and characters."""

from __future__ import annotations

import math
import pathlib
from typing import Any

import bmesh
import bpy

from .bpy_assets import build_faceted_ps2_character, load_hero_or_prop
from .bpy_materials import (
    create_brushed_desk_material,
    create_desktop_crt_wallpaper_material,
    create_emissive_material,
    create_mottled_carpet_material,
    create_printed_clipboard_material,
    create_stylized_diffuse_material,
    create_sunset_cloud_window_material,
)
from .bpy_retro import create_retro_pixel_material, shade_flat
from .config import AssetPlacementSpec, ExpressionCueSpec, LookCueSpec, StylePreset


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
    lx, ly = -0.04, 0.60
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


def _build_desk_clutter_props(
    desk_z: float,
    mug_mat: Any,
    coffee_mat: Any,
    holder_mat: Any,
    folder_blue: Any,
    folder_red: Any,
    pad_mat: Any,
) -> None:
    """Add rich foreground/midground desk clutter: coffee mug, pen holder, folders, and mouse pad."""
    # Mouse pad under keyboard/mouse
    _add_beveled_box("DeskMousePad", (0.23, 0.14, desk_z + 0.004), (0.24, 0.28, 0.006), pad_mat, rot_deg=(0.0, 0.0, 12.0), bevel_width=0.002)

    # Ceramic mug + dark coffee surface + handle
    mx, my = -0.26, -0.34
    bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.044, depth=0.095, location=(mx, my, desk_z + 0.048))
    mug = bpy.context.active_object
    mug.name = "DeskCoffeeMug"
    shade_flat(mug)
    mug.data.materials.append(mug_mat)

    bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.036, depth=0.008, location=(mx, my, desk_z + 0.092))
    coffee = bpy.context.active_object
    coffee.name = "DeskCoffeeLiquid"
    shade_flat(coffee)
    coffee.data.materials.append(coffee_mat)

    _add_beveled_box("DeskMugHandle", (mx + 0.046, my, desk_z + 0.050), (0.022, 0.014, 0.052), mug_mat, bevel_width=0.004)

    # Pen cup + 3 angled pens
    px, py = -0.34, 0.42
    bpy.ops.mesh.primitive_cylinder_add(vertices=10, radius=0.040, depth=0.105, location=(px, py, desk_z + 0.054))
    cup = bpy.context.active_object
    cup.name = "DeskPenHolder"
    shade_flat(cup)
    cup.data.materials.append(holder_mat)
    for idx, (dx, dy, tilt, pmat) in enumerate(
        (
            (-0.012, 0.006, (10.0, -12.0, 18.0), folder_blue),
            (0.014, -0.008, (-8.0, 14.0, -10.0), folder_red),
            (0.002, 0.014, (14.0, 6.0, 42.0), mug_mat),
        )
    ):
        bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=0.0055, depth=0.145, location=(px + dx, py + dy, desk_z + 0.105))
        pen = bpy.context.active_object
        pen.name = f"DeskPen_{idx}"
        pen.rotation_euler = tuple(math.radians(a) for a in tilt)
        shade_flat(pen)
        pen.data.materials.append(pmat)

    # Stacked manila/colored file folders on corner of desk
    _add_beveled_box("DeskFolderBottom", (-0.30, -0.58, desk_z + 0.012), (0.24, 0.31, 0.018), folder_blue, rot_deg=(0.0, 0.0, 8.0), bevel_width=0.003)
    _add_beveled_box("DeskFolderTop", (-0.28, -0.56, desk_z + 0.029), (0.23, 0.30, 0.016), folder_red, rot_deg=(0.0, 0.0, -6.0), bevel_width=0.003)


def _try_load_external_character(
    char_name: str,
    location: tuple[float, float, float],
    facing_deg: float,
    style: StylePreset,
    fps: int,
    end_frame: int,
    expression_cues: tuple[ExpressionCueSpec, ...],
    look_cues: tuple[LookCueSpec, ...],
) -> dict[str, Any] | None:
    """Check assets/characters/ for matching .glb/.gltf/.fbx rig before building stylized fallback."""
    char_dir = pathlib.Path(__file__).resolve().parents[2] / "assets" / "characters"
    if not char_dir.exists():
        return None
    slug = char_name.lower()
    for ext in (".glb", ".gltf", ".fbx"):
        cand = char_dir / f"{slug}{ext}"
        if cand.exists():
            spec = AssetPlacementSpec(
                path=str(cand),
                name=char_name,
                location=location,
                rotation_deg=(0.0, 0.0, facing_deg),
                target_height=1.62,
                ground_z=0.0,
                material_mode="adapt",
                expression_cues=expression_cues,
                look_cues=look_cues,
            )
            loaded = load_hero_or_prop(spec, style=style, start_frame=1, end_frame=end_frame)
            return {
                "root": loaded["root"],
                "torso": loaded["root"],
                "external": True,
            }
    return None


def _parse_expression_cues(raw: Any) -> tuple[ExpressionCueSpec, ...]:
    if not raw:
        return ()
    return tuple(
        ExpressionCueSpec(
            at_sec=float(item.get("at_sec", 0.0)),
            expression=item.get("expression", "neutral"),
            intensity=float(item.get("intensity", 1.0)),
        )
        for item in raw
    )


def _parse_look_cues(raw: Any) -> tuple[LookCueSpec, ...]:
    if not raw:
        return ()
    return tuple(
        LookCueSpec(
            at_sec=float(item.get("at_sec", 0.0)),
            target_xyz=tuple(float(v) for v in item["target_xyz"]),  # type: ignore[arg-type]
            duration_sec=float(item.get("duration_sec", 0.35)),
        )
        for item in raw
    )


def build_office_interview_set(
    fps: int,
    end_frame: int = 240,
    style: StylePreset = "ps2_faceted",
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build textured sunset office with doorway foreground frame, clutter props, and expressive characters."""
    props: dict[str, Any] = {}
    meta = extra or {}

    wall_mat = create_retro_pixel_material("OfficeWallBeige", (0.52, 0.43, 0.35, 1.0), (0.64, 0.54, 0.45, 1.0), pixel_res=256.0, noise_scale=3.8, roughness=0.90)
    trim_mat = create_retro_pixel_material("OfficeTrimCharcoal", (0.19, 0.21, 0.25, 1.0), (0.28, 0.30, 0.34, 1.0), pixel_res=192.0, noise_scale=6.0, roughness=0.65)
    carpet_mat = create_mottled_carpet_material("OfficeMottledCarpet")
    desk_mat = create_brushed_desk_material("OfficeBrushedDesk")
    plastic_mat = create_retro_pixel_material("CRTPaleBeige", (0.64, 0.65, 0.68, 1.0), (0.76, 0.77, 0.79, 1.0), pixel_res=192.0, noise_scale=6.5, roughness=0.56)
    dark_key_mat = create_retro_pixel_material("KeycapSlate", (0.34, 0.36, 0.40, 1.0), (0.46, 0.48, 0.52, 1.0), pixel_res=128.0, noise_scale=8.0, roughness=0.62)
    metal_mat = create_retro_pixel_material("BrushedLampSteel", (0.56, 0.58, 0.62, 1.0), (0.74, 0.76, 0.80, 1.0), pixel_res=192.0, noise_scale=9.0, roughness=0.32, metallic=0.65)
    plant_pot = create_retro_pixel_material("PotTerracotta", (0.42, 0.20, 0.12, 1.0), (0.56, 0.28, 0.17, 1.0), pixel_res=128.0, noise_scale=7.5, roughness=0.84)
    plant_leaf = create_retro_pixel_material("PlantLushGreen", (0.12, 0.38, 0.16, 1.0), (0.22, 0.54, 0.24, 1.0), pixel_res=128.0, noise_scale=8.5, roughness=0.72)
    pillow_mat = create_retro_pixel_material("WhiteDeskPillow", (0.84, 0.85, 0.88, 1.0), (0.94, 0.95, 0.97, 1.0), pixel_res=160.0, noise_scale=6.0, roughness=0.88)
    chair_mat = create_retro_pixel_material("SwivelFabricCharcoal", (0.13, 0.14, 0.17, 1.0), (0.21, 0.22, 0.26, 1.0), pixel_res=160.0, noise_scale=9.5, roughness=0.86)
    wood_mat = create_retro_pixel_material("ClipboardWood", (0.44, 0.25, 0.14, 1.0), (0.58, 0.36, 0.20, 1.0), pixel_res=192.0, noise_scale=5.5, roughness=0.74, pattern="planks")
    mug_mat = create_retro_pixel_material("DeskMugCeramic", (0.82, 0.80, 0.74, 1.0), (0.94, 0.92, 0.88, 1.0), pixel_res=128.0, noise_scale=6.0, roughness=0.38)
    coffee_mat = create_stylized_diffuse_material("DeskCoffeeDark", (0.08, 0.04, 0.02, 1.0), roughness=0.14, specular=0.65)
    folder_blue = create_retro_pixel_material("FolderSlateBlue", (0.20, 0.36, 0.56, 1.0), (0.28, 0.46, 0.68, 1.0), pixel_res=128.0, noise_scale=7.0, roughness=0.78)
    folder_red = create_retro_pixel_material("FolderTerracotta", (0.64, 0.26, 0.22, 1.0), (0.76, 0.34, 0.28, 1.0), pixel_res=128.0, noise_scale=7.0, roughness=0.78)
    pad_mat = create_retro_pixel_material("MousePadCharcoal", (0.14, 0.16, 0.20, 1.0), (0.20, 0.22, 0.27, 1.0), pixel_res=128.0, noise_scale=8.0, roughness=0.86)

    sunset_glass = create_sunset_cloud_window_material("SunsetCloudsWindow")
    crt_screen = create_desktop_crt_wallpaper_material("ClassicCloudDesktopCRT")
    clipboard_paper = create_printed_clipboard_material("ApprovedClipboardPaper")
    lamp_bulb = create_emissive_material("DeskLampBulb", (1.0, 0.86, 0.60, 1.0), strength=3.4)

    # 1. Room Shell, Baseboards, Ceiling & Foreground Doorway Frame (y = -1.62)
    _add_beveled_box("OfficeFloor", (0.0, 0.0, -0.05), (7.0, 7.0, 0.10), carpet_mat, bevel_width=0.0)
    ceil = _add_beveled_box("OfficeCeiling", (0.0, 0.0, 2.75), (7.0, 7.0, 0.12), wall_mat, bevel_width=0.0)
    if hasattr(ceil, "visible_shadow"):
        ceil.visible_shadow = False
    _add_beveled_box("OfficeBackWall", (0.0, 1.75, 1.4), (7.0, 0.12, 3.0), wall_mat, bevel_width=0.0)
    _add_beveled_box("OfficeLeftWall", (-2.5, 0.0, 1.4), (0.12, 7.0, 3.0), wall_mat, bevel_width=0.0)
    _add_beveled_box("OfficeRightWall", (2.5, 0.0, 1.4), (0.12, 7.0, 3.0), wall_mat, bevel_width=0.0)
    _add_beveled_box("BaseboardBack", (0.0, 1.68, 0.06), (6.8, 0.03, 0.12), trim_mat, bevel_width=0.004)

    # Open foreground office doorway to frame establishing shots with authentic depth
    door_y = -1.40
    _add_beveled_box("DoorWallLeft", (-1.56, door_y, 1.4), (1.98, 0.12, 3.0), wall_mat, bevel_width=0.0)
    _add_beveled_box("DoorWallRight", (1.56, door_y, 1.4), (1.98, 0.12, 3.0), wall_mat, bevel_width=0.0)
    _add_beveled_box("DoorHeaderWall", (0.0, door_y, 2.48), (1.18, 0.12, 0.88), wall_mat, bevel_width=0.0)
    _add_beveled_box("DoorJambLeft", (-0.53, door_y, 1.01), (0.07, 0.16, 2.02), wood_mat, bevel_width=0.006)
    _add_beveled_box("DoorJambRight", (0.53, door_y, 1.01), (0.07, 0.16, 2.02), wood_mat, bevel_width=0.006)
    _add_beveled_box("DoorLintel", (0.0, door_y, 2.03), (1.14, 0.16, 0.07), wood_mat, bevel_width=0.006)

    # 2. Pixel-Art Sunset Window + Venetian Blind Slats
    wx, wy, wz = 0.62, 1.66, 1.56
    _add_beveled_box("SunsetWindowGlass", (wx, wy + 0.03, wz), (1.34, 0.03, 1.38), sunset_glass, bevel_width=0.0)
    _add_beveled_box("WindowTrimTop", (wx, wy, wz + 0.71), (1.48, 0.08, 0.08), trim_mat)
    _add_beveled_box("WindowTrimBot", (wx, wy, wz - 0.71), (1.48, 0.08, 0.08), trim_mat)
    _add_beveled_box("WindowTrimL", (wx - 0.69, wy, wz), (0.08, 0.08, 1.48), trim_mat)
    _add_beveled_box("WindowTrimR", (wx + 0.69, wy, wz), (0.08, 0.08, 1.48), trim_mat)
    for b_idx in range(4):
        _add_beveled_box(
            f"WindowBlind_{b_idx}",
            (wx, wy - 0.01, wz + 0.61 - b_idx * 0.055),
            (1.32, 0.035, 0.010),
            trim_mat,
            rot_deg=(18.0, 0.0, 0.0),
            bevel_width=0.002,
        )

    # Warm Sunset Window Sunlight Beam angled diagonally across desk & faces
    sun_beam = bpy.data.lights.new(name="WindowSunsetKeySpot", type="AREA")
    sun_beam.shape = "RECTANGLE"
    sun_beam.size = 1.25
    sun_beam.size_y = 1.35
    sun_beam.color = (1.0, 0.70, 0.42)
    sun_beam.energy = 135.0
    sun_obj = bpy.data.objects.new(name="WindowSunsetKeySpot", object_data=sun_beam)
    sun_obj.location = (wx + 0.05, wy - 0.14, wz - 0.05)
    sun_obj.rotation_euler = (math.radians(-62.0), math.radians(12.0), math.radians(18.0))
    bpy.context.collection.objects.link(sun_obj)

    # 3. Filing Cabinet with Drawers & Handles
    fx, fy = -0.46, 1.38
    _add_beveled_box("FilingCabinetBody", (fx, fy, 0.76), (0.56, 0.50, 1.52), plastic_mat, bevel_width=0.012)
    for d_idx, dz in enumerate((0.35, 0.76, 1.17)):
        _add_beveled_box(f"CabDrawer_{d_idx}", (fx, fy - 0.25, dz), (0.46, 0.03, 0.33), desk_mat, bevel_width=0.006)
        _add_beveled_box(f"CabLabel_{d_idx}", (fx, fy - 0.27, dz + 0.06), (0.12, 0.015, 0.05), metal_mat, bevel_width=0.002)
        _add_beveled_box(f"CabPull_{d_idx}", (fx, fy - 0.275, dz - 0.04), (0.14, 0.02, 0.02), metal_mat, bevel_width=0.002)

    # 4. Brushed-Top Office Desk + Legs
    desk_z = 0.74
    _add_beveled_box("DeskTop", (0.0, 0.0, desk_z), (1.12, 1.66, 0.055), desk_mat, bevel_width=0.010)
    for lx in (-0.46, 0.46):
        for ly in (-0.74, 0.74):
            _add_beveled_box(f"DeskLeg_{lx:+.1f}_{ly:+.1f}", (lx, ly, 0.36), (0.055, 0.055, 0.72), trim_mat, bevel_width=0.006)
    _add_beveled_box("DeskModestyPanel", (0.0, 0.0, 0.44), (0.035, 1.44, 0.56), desk_mat, bevel_width=0.005)

    # 5. Retro CRT Monitor, Keyboard, Mouse, Potted Plant, Clutter Props & Articulated Desk Lamp
    _add_beveled_box("MonitorFrontBezel", (-0.12, 0.40, 0.99), (0.16, 0.42, 0.36), plastic_mat, rot_deg=(0.0, 0.0, 18.0), bevel_width=0.014)
    _add_beveled_box("MonitorRearHousing", (-0.28, 0.45, 0.98), (0.24, 0.30, 0.27), plastic_mat, rot_deg=(0.0, 0.0, 18.0), bevel_width=0.014)
    _add_beveled_box("MonitorStandNeck", (-0.18, 0.42, 0.79), (0.14, 0.16, 0.06), plastic_mat, rot_deg=(0.0, 0.0, 18.0))
    _add_beveled_box("MonitorScreen", (-0.035, 0.37, 1.00), (0.025, 0.34, 0.28), crt_screen, rot_deg=(0.0, 0.0, 18.0), bevel_width=0.0)
    _build_keyboard_and_mouse(desk_z + 0.028, plastic_mat, dark_key_mat)
    _build_desk_clutter_props(desk_z + 0.028, mug_mat, coffee_mat, trim_mat, folder_blue, folder_red, pad_mat)

    bpy.ops.mesh.primitive_cylinder_add(vertices=10, radius=0.085, depth=0.14, location=(-0.18, 0.12, desk_z + 0.095))
    pot = bpy.context.active_object
    pot.name = "DeskPlantPot"
    shade_flat(pot)
    pot.data.materials.append(plant_pot)
    for l_idx, (ang, tilt, sc) in enumerate(((0, 28, 1.0), (72, 34, 0.9), (144, 24, 1.05), (216, 36, 0.9), (288, 26, 0.95))):
        _add_beveled_box(
            f"PlantLeaf_{l_idx}",
            (-0.18 + math.cos(math.radians(ang)) * 0.06, 0.12 + math.sin(math.radians(ang)) * 0.06, desk_z + 0.18),
            (0.08 * sc, 0.13 * sc, 0.016),
            plant_leaf,
            rot_deg=(tilt, 0.0, ang),
            bevel_width=0.002,
        )

    props["DeskLampLight"] = _build_articulated_desk_lamp(desk_z + 0.028, fps, metal_mat, trim_mat, lamp_bulb)

    # 6. Printed APPROVED Clipboard & Clip on Desk
    _add_beveled_box("DeskClipboardBoard", (0.24, 0.36, desk_z + 0.034), (0.24, 0.30, 0.014), wood_mat, rot_deg=(0.0, 0.0, -16.0), bevel_width=0.003)
    _add_beveled_box("DeskClipboardPaper", (0.24, 0.36, desk_z + 0.043), (0.20, 0.26, 0.006), clipboard_paper, rot_deg=(0.0, 0.0, -16.0), bevel_width=0.0)
    _add_beveled_box("DeskClipboardClip", (0.16, 0.39, desk_z + 0.050), (0.045, 0.09, 0.016), metal_mat, rot_deg=(0.0, 0.0, -16.0), bevel_width=0.003)

    # 7. Wrinkled Desk Pillow (pops in on Beat 4!)
    pillow = _build_wrinkled_pillow("DeskPillow", (0.20, -0.02, desk_z + 0.082), pillow_mat)
    props["DeskPillow"] = pillow

    # 8. Two 5-Star Caster Swivel Chairs
    _build_swivel_chair("ChairInterviewer", -0.84, 0.0, 90.0, chair_mat, trim_mat)
    _build_swivel_chair("ChairCandidate", 0.84, 0.0, -90.0, chair_mat, trim_mat)

    # 9. Characters (load external rigged .glb/.fbx from assets/characters/ if present, else upgraded PS2 rigs)
    int_expr = _parse_expression_cues(meta.get("interviewer_expression_cues")) or (
        ExpressionCueSpec(at_sec=0.1, expression="stern"),
        ExpressionCueSpec(at_sec=3.6, expression="curious"),
        ExpressionCueSpec(at_sec=7.4, expression="smirk"),
    )
    int_look = _parse_look_cues(meta.get("interviewer_look_cues")) or (
        LookCueSpec(at_sec=0.0, target_xyz=(0.82, 0.0, 1.24), duration_sec=0.30),
        LookCueSpec(at_sec=4.2, target_xyz=(0.24, 0.36, 0.80), duration_sec=0.30),
        LookCueSpec(at_sec=7.2, target_xyz=(0.45, -0.02, 0.90), duration_sec=0.35),
    )
    cand_expr = _parse_expression_cues(meta.get("candidate_expression_cues")) or (
        ExpressionCueSpec(at_sec=0.1, expression="neutral"),
        ExpressionCueSpec(at_sec=2.1, expression="confident"),
        ExpressionCueSpec(at_sec=5.2, expression="curious"),
    )
    cand_look = _parse_look_cues(meta.get("candidate_look_cues")) or (
        LookCueSpec(at_sec=0.0, target_xyz=(-0.82, 0.0, 1.25), duration_sec=0.30),
        LookCueSpec(at_sec=2.7, target_xyz=(0.62, 1.66, 1.56), duration_sec=0.35),
        LookCueSpec(at_sec=5.2, target_xyz=(-0.82, 0.0, 1.25), duration_sec=0.25),
    )

    interviewer = _try_load_external_character(
        "Interviewer", (-0.82, 0.0, 0.0), 90.0, style, fps, end_frame, int_expr, int_look
    )
    if interviewer is None:
        interviewer = build_faceted_ps2_character(
            name="Interviewer",
            location=(-0.82, 0.0, 0.0),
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
            end_frame=end_frame,
            expression_cues=int_expr,
            look_cues=int_look,
        )

    candidate = _try_load_external_character(
        "Candidate", (0.82, 0.0, 0.0), -90.0, style, fps, end_frame, cand_expr, cand_look
    )
    if candidate is None:
        candidate = build_faceted_ps2_character(
            name="Candidate",
            location=(0.82, 0.0, 0.0),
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
            end_frame=end_frame,
            expression_cues=cand_expr,
            look_cues=cand_look,
        )

    # Candidate slams head cleanly onto DeskPillow during Beat 4
    c_torso = candidate["torso"]
    c_torso.rotation_euler = (0.0, 0.0, 0.0)
    c_torso.keyframe_insert(data_path="rotation_euler", frame=1)
    c_torso.keyframe_insert(data_path="rotation_euler", frame=int(round(5.4 * fps)))
    c_torso.rotation_euler = (math.radians(55.5), 0.0, 0.0)
    c_torso.keyframe_insert(data_path="rotation_euler", frame=int(round(6.1 * fps)))

    props["Interviewer"] = interviewer["root"]
    props["Candidate"] = candidate["root"]
    return props
