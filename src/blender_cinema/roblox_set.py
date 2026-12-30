"""Cinematic Roblox R6/R15 beveled ABS plastic character rig & neon rooftop vault set builder."""

from __future__ import annotations

import math
import pathlib
from typing import Any

import bpy

from .bpy_assets import load_hero_or_prop
from .bpy_materials import (
    _new_principled_material,
    create_emissive_material,
    create_face_decal_material,
    load_image_packed,
    set_action_interpolation,
    set_bsdf_input,
)
from .config import AssetPlacementSpec, RobloxRenderSpec, StylePreset


def _load_image_packed(path: pathlib.Path, colorspace: str = "sRGB") -> Any | None:
    return load_image_packed(path, colorspace=colorspace)


def _shade_smooth_auto(obj: Any) -> None:
    mesh = getattr(obj, "data", None)
    if mesh is not None and hasattr(mesh, "polygons"):
        for poly in mesh.polygons:
            poly.use_smooth = True


def _create_abs_plastic_material(
    name: str,
    rgba: tuple[float, float, float, float],
    spec: RobloxRenderSpec,
    metallic: float = 0.0,
    roughness: float | None = None,
) -> Any:
    mat, _, bsdf = _new_principled_material(name)
    set_bsdf_input(bsdf, ("Base Color",), rgba)
    set_bsdf_input(bsdf, ("Metallic",), metallic)
    set_bsdf_input(bsdf, ("Roughness",), spec.plastic_roughness if roughness is None else roughness)
    set_bsdf_input(bsdf, ("Specular IOR Level", "Specular"), spec.specular_ior_level)
    set_bsdf_input(bsdf, ("Coat Weight", "Clearcoat"), spec.coat_weight)
    set_bsdf_input(bsdf, ("Coat Roughness", "Clearcoat Roughness"), spec.coat_roughness)
    return mat


def _create_textured_abs_material(
    name: str,
    img_path: pathlib.Path,
    fallback_rgba: tuple[float, float, float, float],
    spec: RobloxRenderSpec,
    roughness: float | None = None,
    vertical_plane: str = "XZ",
) -> Any:
    mat, nt, bsdf = _new_principled_material(name)
    set_bsdf_input(bsdf, ("Roughness",), spec.plastic_roughness if roughness is None else roughness)
    set_bsdf_input(bsdf, ("Specular IOR Level", "Specular"), spec.specular_ior_level)
    set_bsdf_input(bsdf, ("Coat Weight", "Clearcoat"), spec.coat_weight * 0.65)
    set_bsdf_input(bsdf, ("Coat Roughness", "Clearcoat Roughness"), spec.coat_roughness)
    set_bsdf_input(bsdf, ("Base Color",), fallback_rgba)

    img = _load_image_packed(img_path, "sRGB")
    if img is None:
        return mat

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    tex_coord.location = (-780, 0)
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    sep.location = (-580, 0)
    comb = nt.nodes.new("ShaderNodeCombineXYZ")
    comb.location = (-390, 0)
    nt.links.new(tex_coord.outputs["Generated"], sep.inputs["Vector"])
    if vertical_plane == "XZ":
        nt.links.new(sep.outputs["X"], comb.inputs["X"])
        nt.links.new(sep.outputs["Z"], comb.inputs["Y"])
    else:
        nt.links.new(sep.outputs["X"], comb.inputs["X"])
        nt.links.new(sep.outputs["Y"], comb.inputs["Y"])

    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.location = (-200, 40)
    tex.image = img
    tex.interpolation = "Linear"
    nt.links.new(comb.outputs["Vector"], tex.inputs["Vector"])
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    return mat


def _create_face_decal_material(name: str, img_path: pathlib.Path, emission_fill: float = 0.09) -> Any:
    """Delegate crisp matte face-decal shader to the unified bpy_materials helper."""
    return create_face_decal_material(name, img_path, emission_fill=emission_fill)


def _create_studded_wet_floor_material(tex_dir: pathlib.Path, spec: RobloxRenderSpec) -> Any:
    mat, nt, bsdf = _new_principled_material("RobloxStuddedWetRooftop")
    set_bsdf_input(bsdf, ("Base Color",), (0.14, 0.17, 0.24, 1.0))
    set_bsdf_input(bsdf, ("Specular IOR Level", "Specular"), 0.68)
    set_bsdf_input(bsdf, ("Coat Weight", "Clearcoat"), 0.65)
    set_bsdf_input(bsdf, ("Coat Roughness", "Clearcoat Roughness"), 0.08)

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    tex_coord.location = (-980, 0)
    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.location = (-780, 0)
    mapping.inputs["Scale"].default_value = (4.5, 5.5, 1.0)
    nt.links.new(tex_coord.outputs["Object"], mapping.inputs["Vector"])

    albedo_img = _load_image_packed(tex_dir / "rooftop_studs_albedo.png", "sRGB")
    if albedo_img is not None:
        tex_a = nt.nodes.new("ShaderNodeTexImage")
        tex_a.location = (-460, 220)
        tex_a.image = albedo_img
        nt.links.new(mapping.outputs["Vector"], tex_a.inputs["Vector"])
        nt.links.new(tex_a.outputs["Color"], bsdf.inputs["Base Color"])

    rough_img = _load_image_packed(tex_dir / "rooftop_studs_rough.png", "Non-Color")
    if rough_img is not None:
        tex_r = nt.nodes.new("ShaderNodeTexImage")
        tex_r.location = (-460, -40)
        tex_r.image = rough_img
        nt.links.new(mapping.outputs["Vector"], tex_r.inputs["Vector"])
        nt.links.new(tex_r.outputs["Color"], bsdf.inputs["Roughness"])
    else:
        set_bsdf_input(bsdf, ("Roughness",), spec.plastic_roughness)

    bump_img = _load_image_packed(tex_dir / "rooftop_studs_bump.png", "Non-Color")
    if bump_img is not None:
        tex_b = nt.nodes.new("ShaderNodeTexImage")
        tex_b.location = (-460, -300)
        tex_b.image = bump_img
        bump = nt.nodes.new("ShaderNodeBump")
        bump.location = (-160, -300)
        bump.inputs["Strength"].default_value = 0.55
        bump.inputs["Distance"].default_value = 0.015
        nt.links.new(mapping.outputs["Vector"], tex_b.inputs["Vector"])
        nt.links.new(tex_b.outputs["Color"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def _create_emissive_sign_material(name: str, img_path: pathlib.Path, strength: float = 3.2) -> Any:
    mat, nt, bsdf = _new_principled_material(name)
    set_bsdf_input(bsdf, ("Roughness",), 0.18)
    img = _load_image_packed(img_path, "sRGB")
    if img is None:
        set_bsdf_input(bsdf, ("Base Color",), (1.0, 0.25, 0.28, 1.0))
        set_bsdf_input(bsdf, ("Emission Color", "Emission"), (1.0, 0.25, 0.28, 1.0))
        set_bsdf_input(bsdf, ("Emission Strength",), strength)
        return mat

    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.location = (-280, 40)
    tex.image = img
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    set_bsdf_input(bsdf, ("Emission Strength",), strength)
    if "Emission Color" in bsdf.inputs:
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
    elif "Emission" in bsdf.inputs:
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission"])
    return mat


def _add_beveled_block(
    name: str,
    loc: tuple[float, float, float],
    scale: tuple[float, float, float],
    mat: Any,
    parent: Any = None,
    rot_deg: tuple[float, float, float] = (0.0, 0.0, 0.0),
    bevel_width: float = 0.014,
    segments: int = 2,
) -> Any:
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    obj.rotation_euler = tuple(math.radians(a) for a in rot_deg)
    if bevel_width > 0.0:
        bev = obj.modifiers.new(name="RobloxBevel", type="BEVEL")
        bev.width = bevel_width
        bev.segments = segments
        bev.limit_method = "ANGLE"
    _shade_smooth_auto(obj)
    obj.data.materials.append(mat)
    if parent is not None:
        obj.parent = parent
    return obj


def _key_visibility(obj: Any, visible_ranges: list[tuple[int, int]], end_frame: int) -> None:
    """Toggle visibility across exact frame ranges with guaranteed CONSTANT interpolation."""
    states = [False] * (end_frame + 2)
    for sf, ef in visible_ranges:
        for f in range(max(1, sf), min(end_frame + 1, ef + 1)):
            states[f] = True

    last_val = None
    for f in range(1, end_frame + 1):
        hidden = not states[f]
        if hidden != last_val:
            obj.hide_render = hidden
            obj.hide_viewport = hidden
            obj.keyframe_insert(data_path="hide_render", frame=f)
            obj.keyframe_insert(data_path="hide_viewport", frame=f)
            last_val = hidden
    set_action_interpolation(obj, ("hide_render", "hide_viewport"), "CONSTANT")


def _set_constant_interp(obj: Any, data_paths: tuple[str, ...]) -> None:
    set_action_interpolation(obj, data_paths, "CONSTANT")


def build_roblox_character(
    name: str,
    location: tuple[float, float, float],
    facing_deg: float,
    tex_dir: pathlib.Path,
    shirt_tex: str,
    pants_tex: str,
    skin_rgba: tuple[float, float, float, float],
    hair_rgba: tuple[float, float, float, float],
    face_map: dict[str, str],
    face_schedule: list[tuple[str, float, float]],
    fps: int,
    end_frame: int,
    spec: RobloxRenderSpec,
    scale_mult: float = 1.0,
    is_boss: bool = False,
) -> dict[str, Any]:
    """Build an authentic beveled Roblox R6/R15 toy character with painted 2D HD face decals."""
    skin_mat = _create_abs_plastic_material(f"{name}_Skin", skin_rgba, spec, roughness=0.30)
    hair_mat = _create_abs_plastic_material(f"{name}_Hair", hair_rgba, spec, roughness=0.36)
    shirt_mat = _create_textured_abs_material(f"{name}_Shirt", tex_dir / shirt_tex, (0.20, 0.30, 0.48, 1.0), spec)
    sleeve_mat = _create_abs_plastic_material(f"{name}_Sleeve", (0.08, 0.10, 0.15, 1.0) if is_boss else (0.16, 0.22, 0.34, 1.0), spec)
    pants_mat = _create_textured_abs_material(f"{name}_Pants", tex_dir / pants_tex, (0.12, 0.14, 0.18, 1.0), spec)
    shoe_mat = _create_abs_plastic_material(f"{name}_Shoes", (0.90, 0.92, 0.96, 1.0) if not is_boss else (0.06, 0.07, 0.09, 1.0), spec, roughness=0.22)
    accent_mat = _create_abs_plastic_material(f"{name}_Accent", (0.10, 0.92, 0.74, 1.0) if is_boss else (1.0, 0.72, 0.20, 1.0), spec, roughness=0.20)

    bpy.ops.object.empty_add(type="PLAIN_AXES", location=location)
    root = bpy.context.active_object
    root.name = name
    root.rotation_euler = (0.0, 0.0, math.radians(facing_deg))
    root.scale = (scale_mult, scale_mult, scale_mult)

    # Legs (hip pivot at z=0.62 -> ground at 0.0)
    leg_pivots: dict[str, Any] = {}
    for side, tag in ((-1.0, "L"), (1.0, "R")):
        bpy.ops.object.empty_add(type="PLAIN_AXES", location=(side * 0.145, 0.0, 0.62))
        hip = bpy.context.active_object
        hip.name = f"{name}_Hip_{tag}"
        hip.parent = root
        _add_beveled_block(f"{name}_Leg_{tag}", (0.0, 0.0, -0.27), (0.26, 0.26, 0.54), pants_mat, parent=hip, bevel_width=0.018)
        _add_beveled_block(f"{name}_Shoe_{tag}", (0.0, -0.04, -0.57), (0.27, 0.34, 0.10), shoe_mat, parent=hip, bevel_width=0.014)
        leg_pivots[tag] = hip

    # Torso pivot at pelvis (z=0.62)
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=(0.0, 0.0, 0.62))
    torso_pivot = bpy.context.active_object
    torso_pivot.name = f"{name}_TorsoPivot"
    torso_pivot.parent = root
    _add_beveled_block(f"{name}_Torso", (0.0, 0.0, 0.30), (0.56, 0.29, 0.60), shirt_mat, parent=torso_pivot, bevel_width=0.020)

    if is_boss:
        # Dramatic broad suit collar/shoulder pads + glowing emerald lapel line
        for side in (-1.0, 1.0):
            _add_beveled_block(
                f"{name}_ShoulderPad_{'L' if side < 0 else 'R'}",
                (side * 0.36, 0.0, 0.58),
                (0.24, 0.34, 0.12),
                sleeve_mat,
                parent=torso_pivot,
                bevel_width=0.018,
            )
        _add_beveled_block(f"{name}_GlowBadge", (0.14, -0.155, 0.42), (0.06, 0.02, 0.06), create_emissive_material(f"{name}_BadgeGlow", (0.10, 0.96, 0.76, 1.0), strength=4.2), parent=torso_pivot, bevel_width=0.004)
    else:
        # Sleek popped collar + utility belt buckle
    # Hero sleeves/collar stay crisp dark cobalt-charcoal rather than repeating chest zipper UV
        _add_beveled_block(f"{name}_Collar", (0.0, 0.02, 0.60), (0.34, 0.28, 0.07), sleeve_mat, parent=torso_pivot, bevel_width=0.012)
        _add_beveled_block(f"{name}_Buckle", (0.0, -0.15, 0.06), (0.14, 0.04, 0.07), accent_mat, parent=torso_pivot, bevel_width=0.008)

    # Articulated blocky Roblox arms with shoulder & elbow pivots
    arm_pivots: dict[str, Any] = {}
    elbow_pivots: dict[str, Any] = {}
    for side, tag in ((-1.0, "L"), (1.0, "R")):
        bpy.ops.object.empty_add(type="PLAIN_AXES", location=(side * 0.415, 0.0, 0.53))
        sh = bpy.context.active_object
        sh.name = f"{name}_Shoulder_{tag}"
        sh.parent = torso_pivot
        _add_beveled_block(f"{name}_UpperArm_{tag}", (0.0, 0.0, -0.14), (0.24, 0.24, 0.30), sleeve_mat, parent=sh, bevel_width=0.018)

        bpy.ops.object.empty_add(type="PLAIN_AXES", location=(0.0, 0.0, -0.28))
        el = bpy.context.active_object
        el.name = f"{name}_Elbow_{tag}"
        el.parent = sh
        _add_beveled_block(f"{name}_ForeArm_{tag}", (0.0, 0.0, -0.14), (0.22, 0.22, 0.28), skin_mat if not is_boss else sleeve_mat, parent=el, bevel_width=0.018)
        if is_boss:
            _add_beveled_block(f"{name}_Hand_{tag}", (0.0, 0.0, -0.27), (0.20, 0.20, 0.09), skin_mat, parent=el, bevel_width=0.012)
        arm_pivots[tag] = sh
        elbow_pivots[tag] = el

    # Iconic beveled cylinder Roblox Head
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=(0.0, 0.0, 0.61))
    head_pivot = bpy.context.active_object
    head_pivot.name = f"{name}_HeadPivot"
    head_pivot.parent = torso_pivot

    bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.205, depth=0.38, location=(0.0, 0.0, 0.20))
    head = bpy.context.active_object
    head.name = f"{name}_Head"
    bev = head.modifiers.new(name="RobloxHeadBevel", type="BEVEL")
    bev.width = 0.068
    bev.segments = 5
    bev.limit_method = "ANGLE"
    _shade_smooth_auto(head)
    head.data.materials.append(skin_mat)
    head.parent = head_pivot

    # Painted 2D HD face decal planes swapped cleanly across story beats
    face_planes: dict[str, Any] = {}
    ranges_by_expr: dict[str, list[tuple[int, int]]] = {k: [] for k in face_map}
    for expr, s_sec, e_sec in face_schedule:
        if expr in ranges_by_expr:
            ranges_by_expr[expr].append((int(round(s_sec * fps)) + 1, int(round(e_sec * fps))))

    for expr, fname in face_map.items():
        mat_f = _create_face_decal_material(f"{name}_Face_{expr}", tex_dir / fname)
        bpy.ops.mesh.primitive_plane_add(size=0.31, location=(0.0, -0.208, 0.20), rotation=(math.radians(90.0), 0.0, 0.0))
        plane = bpy.context.active_object
        plane.name = f"{name}_FacePlane_{expr}"
        plane.data.materials.append(mat_f)
        plane.parent = head_pivot
        if hasattr(plane, "visible_shadow"):
            plane.visible_shadow = False
        _key_visibility(plane, ranges_by_expr.get(expr, []), end_frame)
        _set_constant_interp(plane, ("hide_render", "hide_viewport"))
        face_planes[expr] = plane

    # Stylized chunky layered Roblox hair (or Boss crown/slicked hair + glowing visor silhouette)
    if is_boss:
        _add_beveled_block(f"{name}_HairTop", (0.0, 0.02, 0.40), (0.43, 0.44, 0.14), hair_mat, parent=head_pivot, rot_deg=(-8.0, 0.0, 0.0), bevel_width=0.042, segments=3)
        _add_beveled_block(f"{name}_HairBack", (0.0, 0.17, 0.27), (0.41, 0.16, 0.26), hair_mat, parent=head_pivot, bevel_width=0.048, segments=3)
        for side in (-1.0, 1.0):
            _add_beveled_block(f"{name}_Horn_{'L' if side < 0 else 'R'}", (side * 0.16, -0.06, 0.50), (0.06, 0.08, 0.16), accent_mat, parent=head_pivot, rot_deg=(24.0, side * -18.0, 0.0), bevel_width=0.012)
    else:
        _add_beveled_block(f"{name}_HairCrown", (0.0, 0.03, 0.42), (0.46, 0.44, 0.14), hair_mat, parent=head_pivot, rot_deg=(-6.0, 0.0, 0.0), bevel_width=0.048, segments=3)
        _add_beveled_block(f"{name}_HairBack", (0.0, 0.17, 0.26), (0.42, 0.16, 0.26), hair_mat, parent=head_pivot, bevel_width=0.056, segments=3)
        _add_beveled_block(f"{name}_HairNape", (0.0, 0.16, 0.14), (0.34, 0.12, 0.10), hair_mat, parent=head_pivot, rot_deg=(18.0, 0.0, 0.0), bevel_width=0.028, segments=2)
        for side in (-1.0, 1.0):
            _add_beveled_block(f"{name}_HairSide_{'L' if side < 0 else 'R'}", (side * 0.20, 0.04, 0.26), (0.08, 0.24, 0.22), hair_mat, parent=head_pivot, rot_deg=(0.0, side * 8.0, 0.0), bevel_width=0.026, segments=2)
        # Smooth sculpted anime Roblox bangs tucked flush onto head crown (no floating bricks!)
        for idx, (bx, by, bz, brot, bsc) in enumerate(
            (
                (-0.14, -0.175, 0.34, (12.0, 14.0, -10.0), (0.068, 0.055, 0.088)),
                (-0.065, -0.190, 0.35, (14.0, 8.0, -4.0), (0.072, 0.055, 0.095)),
                (0.015, -0.195, 0.355, (12.0, -4.0, 4.0), (0.074, 0.055, 0.096)),
                (0.095, -0.188, 0.345, (10.0, -10.0, 8.0), (0.072, 0.055, 0.090)),
                (0.16, -0.165, 0.335, (8.0, -16.0, 12.0), (0.064, 0.052, 0.084)),
            )
        ):
            bpy.ops.mesh.primitive_uv_sphere_add(segments=14, ring_count=10, radius=1.0, location=(bx, by, bz))
            lock = bpy.context.active_object
            lock.name = f"{name}_Bang_{idx}"
            lock.scale = bsc
            lock.rotation_euler = tuple(math.radians(a) for a in brot)
            _shade_smooth_auto(lock)
            lock.data.materials.append(hair_mat)
            lock.parent = head_pivot

    return {
        "root": root,
        "torso": torso_pivot,
        "head": head_pivot,
        "arms": arm_pivots,
        "elbows": elbow_pivots,
        "legs": leg_pivots,
        "faces": face_planes,
    }


def _animate_keyframe_rot(obj: Any, keys: list[tuple[float, tuple[float, float, float]]], fps: int) -> None:
    for t_sec, degs in keys:
        f = max(1, int(round(t_sec * fps)) + 1)
        obj.rotation_euler = tuple(math.radians(a) for a in degs)
        obj.keyframe_insert(data_path="rotation_euler", frame=f)


def _animate_keyframe_loc(obj: Any, keys: list[tuple[float, tuple[float, float, float]]], fps: int) -> None:
    for t_sec, loc in keys:
        f = max(1, int(round(t_sec * fps)) + 1)
        obj.location = loc
        obj.keyframe_insert(data_path="location", frame=f)


def _build_master_key(loc: tuple[float, float, float], fps: int, end_frame: int, spec: RobloxRenderSpec) -> dict[str, Any]:
    gold_mat = _create_abs_plastic_material("MasterKeyGold", (1.0, 0.78, 0.20, 1.0), spec, metallic=0.88, roughness=0.16)
    glow_mat = create_emissive_material("MasterKeyCoreGlow", (1.0, 0.80, 0.24, 1.0), strength=3.6)

    bpy.ops.object.empty_add(type="PLAIN_AXES", location=loc)
    key_root = bpy.context.active_object
    key_root.name = "MasterKey"

    bpy.ops.mesh.primitive_torus_add(
        major_radius=0.12,
        minor_radius=0.028,
        major_segments=24,
        minor_segments=10,
        location=(0.0, 0.0, 0.16),
        rotation=(math.radians(90.0), 0.0, 0.0),
    )
    bow = bpy.context.active_object
    bow.name = "MasterKeyBow"
    _shade_smooth_auto(bow)
    bow.data.materials.append(gold_mat)
    bow.parent = key_root

    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=0.055, location=(0.0, 0.0, 0.16))
    core = bpy.context.active_object
    core.name = "MasterKeyGem"
    _shade_smooth_auto(core)
    core.data.materials.append(glow_mat)
    core.parent = key_root

    _add_beveled_block("MasterKeyShaft", (0.0, 0.0, -0.05), (0.044, 0.044, 0.26), gold_mat, parent=key_root, bevel_width=0.008)
    _add_beveled_block("MasterKeyTooth1", (0.055, 0.0, -0.10), (0.09, 0.038, 0.036), gold_mat, parent=key_root, bevel_width=0.006)
    _add_beveled_block("MasterKeyTooth2", (0.048, 0.0, -0.16), (0.07, 0.038, 0.032), gold_mat, parent=key_root, bevel_width=0.006)

    # Hover/spin until grabbed at t=3.5s, then fly cleanly into Hero's right hand grip!
    _animate_keyframe_loc(
        key_root,
        [
            (0.0, (loc[0], loc[1], loc[2])),
            (1.6, (loc[0], loc[1], loc[2] + 0.05)),
            (3.2, (loc[0], loc[1], loc[2] + 0.01)),
            (3.55, (-0.10, 0.18, 1.12)),
            (4.1, (-0.14, 0.12, 1.06)),
            (6.0, (-0.12, 0.14, 1.02)),
            (8.2, (-0.18, 0.05, 1.10)),
            (10.0, (-0.18, 0.05, 1.10)),
        ],
        fps,
    )
    _animate_keyframe_rot(
        key_root,
        [
            (0.0, (0.0, 0.0, 0.0)),
            (3.2, (0.0, 0.0, 360.0)),
            (3.6, (18.0, 0.0, 415.0)),
            (7.5, (18.0, 12.0, 450.0)),
            (10.0, (18.0, 8.0, 470.0)),
        ],
        fps,
    )

    key_light_d = bpy.data.lights.new("MasterKeyPoint", type="POINT")
    key_light_d.color = (1.0, 0.80, 0.34)
    key_light_d.energy = 65.0
    key_light_d.shadow_soft_size = 0.25
    kl = bpy.data.objects.new("MasterKeyPoint", key_light_d)
    kl.parent = key_root
    bpy.context.collection.objects.link(kl)
    return {"root": key_root, "light": key_light_d}


def build_roblox_vault_stage(
    fps: int,
    end_frame: int,
    style: StylePreset = "roblox_3d",
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build 'THE LAST KEY' rainy neon rooftop vault stage with beveled Roblox R6/R15 actors."""
    surface_preset = (extra or {}).get("surface_preset", "toy_gloss")
    spec = RobloxRenderSpec.for_preset(surface_preset)
    props: dict[str, Any] = {}
    tex_dir = pathlib.Path(__file__).resolve().parents[2] / "projects" / "roblox_cinema_pilot" / "textures"

    floor_mat = _create_studded_wet_floor_material(tex_dir, spec)
    concrete_mat = _create_abs_plastic_material("VaultConcrete", (0.14, 0.16, 0.22, 1.0), spec, roughness=0.58)
    steel_mat = _create_abs_plastic_material("VaultSteel", (0.24, 0.28, 0.36, 1.0), spec, metallic=0.72, roughness=0.30)
    trim_gold = _create_abs_plastic_material("VaultGoldTrim", (0.94, 0.72, 0.24, 1.0), spec, metallic=0.80, roughness=0.22)
    red_lock_mat = create_emissive_material("VaultLockRed", (1.0, 0.14, 0.18, 1.0), strength=6.0)
    green_unlock_mat = create_emissive_material("VaultLockEmerald", (0.10, 1.0, 0.70, 1.0), strength=7.5)
    sign_mat = _create_emissive_sign_material("SectorSign", tex_dir / "neon_sign_vault.png", strength=3.4)
    city_mat = _create_emissive_sign_material("CitySkylineGlow", tex_dir / "city_windows.png", strength=1.8)

    # 1. Rain-Wet Studded Rooftop Floor + Parapet Guardrail
    bpy.ops.mesh.primitive_plane_add(size=18.0, location=(0.0, 1.0, 0.0))
    floor = bpy.context.active_object
    floor.name = "RooftopFloor"
    floor.data.materials.append(floor_mat)

    _add_beveled_block("RoofParapetL", (-3.2, 4.2, 0.42), (3.8, 0.28, 0.84), concrete_mat, bevel_width=0.020)
    _add_beveled_block("RoofParapetR", (3.2, 4.2, 0.42), (3.8, 0.28, 0.84), concrete_mat, bevel_width=0.020)

    # 2. Monumental Vault Doorway + Swinging Left/Right Blast Doors (compact piers so neon city skyline shows!)
    vy = 2.65
    _add_beveled_block("VaultWallL", (-1.82, vy, 1.55), (1.12, 0.56, 3.10), concrete_mat, bevel_width=0.028)
    _add_beveled_block("VaultWallR", (1.82, vy, 1.55), (1.12, 0.56, 3.10), concrete_mat, bevel_width=0.028)
    _add_beveled_block("VaultHeader", (0.0, vy, 3.22), (2.76, 0.62, 1.10), concrete_mat, bevel_width=0.030)
    _add_beveled_block("VaultFrameL", (-1.18, vy - 0.14, 1.45), (0.24, 0.72, 2.90), steel_mat, bevel_width=0.022)
    _add_beveled_block("VaultFrameR", (1.18, vy - 0.14, 1.45), (0.24, 0.72, 2.90), steel_mat, bevel_width=0.022)
    _add_beveled_block("VaultFrameTop", (0.0, vy - 0.14, 2.78), (2.60, 0.74, 0.24), steel_mat, bevel_width=0.022)

    # Overhead Neon Sign ("SECTOR 07 // LOCKED")
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0.0, vy - 0.36, 3.24), rotation=(math.radians(90.0), 0.0, 0.0))
    sign = bpy.context.active_object
    sign.name = "VaultNeonSign"
    sign.scale = (1.68, 0.84, 1.0)
    sign.data.materials.append(sign_mat)

    # Swinging Blast Doors (hinged at x = ±1.06)
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=(-1.06, vy, 1.35))
    door_l_piv = bpy.context.active_object
    door_l_piv.name = "VaultDoorLPivot"
    _add_beveled_block("VaultDoorL", (0.53, 0.0, 0.0), (1.04, 0.24, 2.66), steel_mat, parent=door_l_piv, bevel_width=0.020)
    _add_beveled_block("VaultDoorTrimL", (0.53, -0.13, 0.0), (0.86, 0.04, 2.34), trim_gold, parent=door_l_piv, bevel_width=0.008)

    bpy.ops.object.empty_add(type="PLAIN_AXES", location=(1.06, vy, 1.35))
    door_r_piv = bpy.context.active_object
    door_r_piv.name = "VaultDoorRPivot"
    _add_beveled_block("VaultDoorR", (-0.53, 0.0, 0.0), (1.04, 0.24, 2.66), steel_mat, parent=door_r_piv, bevel_width=0.020)
    _add_beveled_block("VaultDoorTrimR", (-0.53, -0.13, 0.0), (0.86, 0.04, 2.34), trim_gold, parent=door_r_piv, bevel_width=0.008)

    # Doors stay locked shut until t=4.1s, crack open dramatically, swing wide at t=7.9s!
    _animate_keyframe_rot(door_l_piv, [(0.0, (0, 0, 0)), (4.05, (0, 0, 0)), (5.6, (0, 0, 48)), (7.9, (0, 0, 82)), (10.0, (0, 0, 92))], fps)
    _animate_keyframe_rot(door_r_piv, [(0.0, (0, 0, 0)), (4.05, (0, 0, 0)), (5.6, (0, 0, -48)), (7.9, (0, 0, -82)), (10.0, (0, 0, -92))], fps)

    # Red -> Emerald energy status strips framing the Vault
    f_unlock = int(round(4.05 * fps))
    for side in (-1.0, 1.0):
        bar_r = _add_beveled_block(f"LockBarRed_{'L' if side < 0 else 'R'}", (side * 1.18, vy - 0.51, 1.45), (0.06, 0.04, 2.40), red_lock_mat, bevel_width=0.004)
        bar_g = _add_beveled_block(f"LockBarGreen_{'L' if side < 0 else 'R'}", (side * 1.18, vy - 0.52, 1.45), (0.06, 0.04, 2.40), green_unlock_mat, bevel_width=0.004)
        _key_visibility(bar_r, [(1, f_unlock)], end_frame)
        _key_visibility(bar_g, [(f_unlock + 1, end_frame)], end_frame)
        _set_constant_interp(bar_r, ("hide_render", "hide_viewport"))
        _set_constant_interp(bar_g, ("hide_render", "hide_viewport"))

    # Interior dark vault chamber + powerful dramatic floodlight that flips Red -> Emerald!
    _add_beveled_block("VaultChamberBack", (0.0, vy + 3.2, 1.8), (4.6, 0.30, 3.8), concrete_mat, bevel_width=0.0)
    v_light_d = bpy.data.lights.new("VaultInteriorLight", type="AREA")
    v_light_d.shape = "RECTANGLE"
    v_light_d.size = 2.0
    v_light_d.size_y = 2.4
    v_light_d.color = (1.0, 0.16, 0.22)
    v_light_d.energy = 140.0
    vl = bpy.data.objects.new("VaultInteriorLight", v_light_d)
    vl.location = (0.0, vy + 1.6, 1.55)
    vl.rotation_euler = (math.radians(-85.0), 0.0, 0.0)
    bpy.context.collection.objects.link(vl)
    v_light_d.keyframe_insert(data_path="color", frame=1)
    v_light_d.keyframe_insert(data_path="energy", frame=1)
    v_light_d.keyframe_insert(data_path="color", frame=f_unlock)
    v_light_d.keyframe_insert(data_path="energy", frame=f_unlock)
    v_light_d.color = (0.12, 1.0, 0.72)
    v_light_d.energy = 460.0
    v_light_d.keyframe_insert(data_path="color", frame=f_unlock + 12)
    v_light_d.keyframe_insert(data_path="energy", frame=f_unlock + 12)
    v_light_d.energy = 580.0
    v_light_d.keyframe_insert(data_path="energy", frame=int(round(8.2 * fps)))

    # Subtle warm bounce key on Hero's face during Shot 4 closeup so skin stays natural peach vs emerald rim
    hero_fill_d = bpy.data.lights.new("HeroFaceWarmBounce", type="AREA")
    hero_fill_d.size = 0.85
    hero_fill_d.color = (1.0, 0.88, 0.74)
    hero_fill_d.energy = 0.0
    hfl = bpy.data.objects.new("HeroFaceWarmBounce", hero_fill_d)
    hfl.location = (0.18, 0.82, 1.56)
    hfl.rotation_euler = (math.radians(82.0), 0.0, math.radians(150.0))
    bpy.context.collection.objects.link(hfl)
    hero_fill_d.keyframe_insert(data_path="energy", frame=1)
    hero_fill_d.keyframe_insert(data_path="energy", frame=int(round(5.8 * fps)))
    hero_fill_d.energy = 28.0
    hero_fill_d.keyframe_insert(data_path="energy", frame=int(round(6.0 * fps)))
    hero_fill_d.keyframe_insert(data_path="energy", frame=int(round(7.85 * fps)))
    hero_fill_d.energy = 0.0
    hero_fill_d.keyframe_insert(data_path="energy", frame=int(round(8.0 * fps)))

    # 3. Distant City Skyline Towers for Lush DoF Bokeh
    towers = (
        (-5.5, 11.5, 4.0, 2.6, 2.2, 8.0),
        (-2.6, 14.2, 5.2, 2.8, 2.4, 10.4),
        (0.5, 15.8, 6.0, 3.2, 2.6, 12.0),
        (3.8, 12.8, 4.6, 2.6, 2.2, 9.2),
        (6.4, 10.6, 3.8, 2.5, 2.2, 7.6),
    )
    for idx, (tx, ty, tz, sx, sy, sz) in enumerate(towers):
        _add_beveled_block(f"CityTower_{idx}", (tx, ty, tz), (sx, sy, sz), city_mat, bevel_width=0.04, segments=1)

    # 4. Central Key Pedestal & Spinning Master Key
    _add_beveled_block("KeyPedestalBase", (0.0, 0.78, 0.14), (0.62, 0.62, 0.28), concrete_mat, bevel_width=0.020)
    _add_beveled_block("KeyPedestalCol", (0.0, 0.78, 0.56), (0.36, 0.36, 0.68), steel_mat, bevel_width=0.018)
    _add_beveled_block("KeyPedestalCap", (0.0, 0.78, 0.92), (0.48, 0.48, 0.08), trim_gold, bevel_width=0.012)
    master_key = _build_master_key((0.0, 0.78, 1.24), fps, end_frame, spec)
    props["MasterKey"] = master_key["root"]

    # 5. Bounded Local Volumetric Fog Cube (RTX 3050 safe: Density=0.012)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 1.4, 2.2))
    fog = bpy.context.active_object
    fog.name = "RooftopHazeDomain"
    fog.scale = (11.0, 11.0, 5.4)
    fog_mat = bpy.data.materials.new("RooftopHazeMat")
    fog_mat.use_nodes = True
    fnt = fog_mat.node_tree
    fnt.nodes.clear()
    fout = fnt.nodes.new("ShaderNodeOutputMaterial")
    pvol = fnt.nodes.new("ShaderNodeVolumePrincipled")
    pvol.inputs["Color"].default_value = (0.42, 0.68, 0.96, 1.0)
    pvol.inputs["Density"].default_value = 0.012
    pvol.inputs["Anisotropy"].default_value = 0.45
    fnt.links.new(pvol.outputs["Volume"], fout.inputs["Volume"])
    fog.data.materials.append(fog_mat)

    # 6. Hero & Towering Shadow Boss (check external rigs first, else authentic beveled Roblox rigs)
    hero_faces = {
        "neutral": "face_hero_neutral.png",
        "determined": "face_hero_determined.png",
        "curious": "face_hero_curious.png",
        "shocked": "face_hero_shocked.png",
        "blink": "face_hero_blink.png",
    }
    hero_schedule = [
        ("determined", 0.0, 2.05),
        ("curious", 2.06, 3.05),
        ("blink", 3.06, 3.18),
        ("determined", 3.19, 5.88),
        ("shocked", 5.89, 10.0),
    ]
    hero = build_roblox_character(
        name="RobloxHero",
        location=(-0.38, -0.18, 0.0),
        facing_deg=155.0,
        tex_dir=tex_dir,
        shirt_tex="shirt_hero_front.png",
        pants_tex="pants_dark.png",
        skin_rgba=(0.94, 0.77, 0.62, 1.0),
        hair_rgba=(0.14, 0.11, 0.10, 1.0),
        face_map=hero_faces,
        face_schedule=hero_schedule,
        fps=fps,
        end_frame=end_frame,
        spec=spec,
        scale_mult=1.0,
        is_boss=False,
    )
    # Hero acting: idle breathe -> reach for MasterKey -> pull back in shock!
    _animate_keyframe_rot(hero["torso"], [(0.0, (-4, 0, 0)), (2.0, (0, 0, 0)), (2.9, (-12, 0, -8)), (3.5, (-18, 0, -14)), (4.4, (4, 0, 0)), (5.95, (10, 0, 6)), (7.9, (-4, 0, -18)), (10.0, (-6, 0, -20))], fps)
    _animate_keyframe_rot(hero["head"], [(0.0, (6, 0, -14)), (2.0, (8, 0, -10)), (3.5, (10, 0, -6)), (4.4, (-4, 0, 0)), (5.9, (-6, 0, 14)), (7.9, (-4, 0, 16)), (10.0, (-2, 0, 12))], fps)
    _animate_keyframe_rot(hero["arms"]["R"], [(0.0, (12, 0, 8)), (2.2, (28, 0, 10)), (3.45, (86, 0, -18)), (4.1, (48, 0, -12)), (6.0, (56, 0, -8)), (8.0, (42, 0, 6)), (10.0, (42, 0, 6))], fps)
    _animate_keyframe_rot(hero["elbows"]["R"], [(0.0, (22, 0, 0)), (3.45, (16, 0, 0)), (4.2, (64, 0, 0)), (6.0, (52, 0, 0)), (10.0, (48, 0, 0))], fps)
    _animate_keyframe_rot(hero["arms"]["L"], [(0.0, (-10, 0, -8)), (3.45, (-18, 0, -12)), (5.95, (32, 0, -20)), (7.9, (18, 0, -18)), (10.0, (16, 0, -16))], fps)
    _animate_keyframe_rot(hero["elbows"]["L"], [(0.0, (18, 0, 0)), (5.95, (48, 0, 0)), (10.0, (36, 0, 0))], fps)
    # Hero subtle stance step-back on twist (clean separation left of ShadowBoss in Shot 5!)
    _animate_keyframe_loc(hero["root"], [(0.0, (-0.38, -0.18, 0.0)), (5.8, (-0.38, -0.18, 0.0)), (6.3, (-0.48, -0.34, 0.0)), (8.0, (-0.64, -0.44, 0.0)), (10.0, (-0.64, -0.44, 0.0))], fps)
    props["RobloxHero"] = hero["root"]

    # Towering Shadow Boss stepping out of the unlocked vault!
    boss = build_roblox_character(
        name="ShadowBoss",
        location=(0.24, vy + 1.40, 0.0),
        facing_deg=-10.0,
        tex_dir=tex_dir,
        shirt_tex="shirt_boss_front.png",
        pants_tex="pants_dark.png",
        skin_rgba=(0.12, 0.14, 0.18, 1.0),
        hair_rgba=(0.04, 0.05, 0.08, 1.0),
        face_map={"menacing": "face_boss_menacing.png"},
        face_schedule=[("menacing", 0.0, 10.0)],
        fps=fps,
        end_frame=end_frame,
        spec=spec,
        scale_mult=1.24,
        is_boss=True,
    )
    _animate_keyframe_loc(
        boss["root"],
        [
            (0.0, (0.24, vy + 1.40, 0.0)),
            (4.1, (0.28, vy + 0.95, 0.0)),
            (4.8, (0.34, vy - 0.10, 0.0)),
            (5.5, (0.38, vy - 0.55, 0.0)),
            (7.9, (0.50, 1.05, 0.0)),
            (10.0, (0.50, 0.88, 0.0)),
        ],
        fps,
    )
    _animate_keyframe_rot(boss["legs"]["L"], [(4.0, (0, 0, 0)), (4.5, (28, 0, 0)), (5.0, (-24, 0, 0)), (5.6, (22, 0, 0)), (6.3, (-18, 0, 0)), (7.2, (12, 0, 0)), (8.0, (0, 0, 0))], fps)
    _animate_keyframe_rot(boss["legs"]["R"], [(4.0, (0, 0, 0)), (4.5, (-24, 0, 0)), (5.0, (28, 0, 0)), (5.6, (-20, 0, 0)), (6.3, (22, 0, 0)), (7.2, (-12, 0, 0)), (8.0, (0, 0, 0))], fps)
    _animate_keyframe_rot(boss["arms"]["L"], [(0.0, (-8, 0, -10)), (5.5, (-14, 0, -12)), (8.0, (26, 0, -18)), (10.0, (32, 0, -18))], fps)
    _animate_keyframe_rot(boss["arms"]["R"], [(0.0, (-8, 0, 10)), (5.5, (-14, 0, 12)), (8.0, (44, 0, 16)), (10.0, (52, 0, 14))], fps)
    props["ShadowBoss"] = boss["root"]

    return props
