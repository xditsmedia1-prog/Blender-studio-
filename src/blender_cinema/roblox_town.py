"""Reusable Roblox 3D suburban town & 'In This Town' twist-stage builder (v3 Cinema Edition).

Features:
- Unified `RobloxRenderSpec(surface_preset=...)` Lookdev sharing materials from `bpy_materials.py`
- Zero per-shader Ambient Occlusion nodes (clean compositor AO pass -> faster EEVEE, zero skin stipple)
- Deduplicated 6 house wall/roof palette materials (no 24x redundant shader compilation)
- 512x512 Pillow textures: window blinds (warm day / lit & dim night), weathered asphalt, #10 jersey,
  top-left -> bottom-right MAYOR sash, stitched baseball, and hero blink decals
- Procedural Character Life Layer (`apply_character_life_layer`) + beat-synced acting cues + NPC waves
- Asymmetric varied houses, chimneys, porch awnings, mailboxes, hydrants, trash bins, hedges, parked cars,
  utility poles with sagging catenary power lines, distant treeline silhouette, and flush crosswalk
- Surge-animated semi-truck with spinning wheels, midnight rim/bounce fill, and bounded local volumetric
  headlight fog cube (`Density=0.014`)
"""

from __future__ import annotations

import math
import pathlib
import random
from typing import Any

try:
    import bpy
except ImportError:  # pragma: no cover - allows pure-Python helpers to be tested outside Blender
    bpy = None  # type: ignore[assignment]

from .asset_catalog import load_asset_catalog, resolve_catalog_asset
from .config import AssetPlacementSpec, RobloxRenderSpec, StylePreset

if bpy is not None:
    from .bpy_assets import apply_character_life_layer, attach_head_accessory_glb, compute_blink_ranges, instantiate_glb_asset
    from .bpy_materials import (
        create_emissive_material,
        create_face_decal_material,
        create_glowing_sun_material,
        create_sky_gradient_backdrop_mat,
        create_soft_matte_pbr,
        create_textured_matte_pbr,
        set_bsdf_input,
    )
    from .roblox_set import _add_beveled_block, _key_visibility, _shade_smooth_auto


def _point_to_segment_dist(
    px: float,
    py: float,
    ax: float,
    ay: float,
    bx: float,
    by: float,
) -> float:
    vx, vy = bx - ax, by - ay
    wx, wy = px - ax, py - ay
    c1 = vx * wx + vy * wy
    if c1 <= 0.0:
        return math.hypot(px - ax, py - ay)
    c2 = vx * vx + vy * vy
    if c2 <= c1:
        return math.hypot(px - bx, py - by)
    t = c1 / c2
    return math.hypot(px - (ax + t * vx), py - (ay + t * vy))


def is_clear_of_paths(
    xy: tuple[float, float],
    paths: list[list[tuple[float, float]]] | tuple[tuple[tuple[float, float], ...], ...],
    radius: float = 0.85,
) -> bool:
    """Return True iff point (x, y) is at least `radius` away from every polyline path segment."""
    px, py = xy
    for poly in paths:
        if not poly:
            continue
        if len(poly) == 1:
            if math.hypot(px - poly[0][0], py - poly[0][1]) < radius:
                return False
            continue
        for i in range(len(poly) - 1):
            ax, ay = poly[i]
            bx, by = poly[i + 1]
            if _point_to_segment_dist(px, py, ax, ay, bx, by) < radius:
                return False
    return True


def _pick_catalog_glb(catalog: dict[str, dict[str, Any]], prefixes: tuple[str, ...]) -> pathlib.Path | None:
    for aid in sorted(catalog):
        if any(aid.startswith(p) for p in prefixes):
            resolved = resolve_catalog_asset(aid)
            if resolved is not None and resolved.suffix.lower() in (".glb", ".gltf", ".fbx"):
                return resolved
    return None


def _apply_noise_displace(obj: Any, tex_name: str, scale: float = 0.85, strength: float = 0.14, seed_offset: float = 0.0) -> None:
    tex = bpy.data.textures.get(tex_name)
    if tex is None:
        tex = bpy.data.textures.new(tex_name, type="CLOUDS")
        tex.noise_scale = scale
        tex.noise_depth = 3
    mod = obj.modifiers.new("OrganicDisplace", type="DISPLACE")
    mod.texture = tex
    mod.strength = strength
    mod.mid_level = 0.5 + seed_offset * 0.02


def _build_gabled_roof(name: str, loc: tuple[float, float, float], width: float, depth: float, height: float, mat: Any) -> Any:
    hw, hd = width * 0.5, depth * 0.5
    verts = [
        (-hw, -hd, 0.0), (hw, -hd, 0.0), (hw, hd, 0.0), (-hw, hd, 0.0),
        (0.0, -hd, height), (0.0, hd, height),
    ]
    faces = [(0, 1, 2, 3), (0, 4, 5, 3), (1, 2, 5, 4), (0, 1, 4), (2, 3, 5)]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    bpy.context.collection.objects.link(obj)
    bev = obj.modifiers.new("RoofBevel", type="BEVEL")
    bev.width = 0.05
    bev.segments = 2
    bev.limit_method = "ANGLE"
    _shade_smooth_auto(obj)
    obj.data.materials.append(mat)
    return obj


def _build_catenary_wire(name: str, p0: tuple[float, float, float], p1: tuple[float, float, float], sag: float, mat: Any) -> Any:
    curve = bpy.data.curves.new(name, type="CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = 0.022
    curve.bevel_resolution = 2
    sp = curve.splines.new("POLY")
    steps = 10
    sp.points.add(steps)
    for i in range(steps + 1):
        t = i / float(steps)
        x = p0[0] + (p1[0] - p0[0]) * t
        y = p0[1] + (p1[1] - p0[1]) * t
        z = p0[2] + (p1[2] - p0[2]) * t - sag * 4.0 * t * (1.0 - t)
        sp.points[i].co = (x, y, z, 1.0)
    obj = bpy.data.objects.new(name, curve)
    obj.visible_shadow = False
    obj.data.materials.append(mat)
    bpy.context.collection.objects.link(obj)
    return obj


def _build_branching_tree(
    name: str,
    loc: tuple[float, float, float],
    trunk_mat: Any,
    puff_mesh: Any,
    rng: random.Random,
    end_frame: int,
    idx: int,
    scale_mult: float = 1.22,
) -> Any:
    root = bpy.data.objects.new(name, None)
    root.location = loc
    root.scale = (scale_mult, scale_mult, scale_mult)
    bpy.context.collection.objects.link(root)

    bpy.ops.mesh.primitive_cone_add(vertices=10, radius1=0.25, radius2=0.14, depth=2.1, location=(0.0, 0.0, 1.05))
    trunk = bpy.context.active_object
    trunk.name = f"{name}_Trunk"
    _shade_smooth_auto(trunk)
    trunk.data.materials.append(trunk_mat)
    trunk.parent = root

    crown = bpy.data.objects.new(f"{name}_Crown", None)
    crown.location = (0.0, 0.0, 1.75)
    crown.parent = root
    bpy.context.collection.objects.link(crown)

    sway_amp = math.radians(2.1)
    phase = idx * 0.85
    for f in range(1, end_frame + 1, 20):
        t_s = f / 30.0
        crown.rotation_euler = (math.sin(t_s * 1.45 + phase) * sway_amp * 0.65, math.cos(t_s * 1.15 + phase) * sway_amp, 0.0)
        crown.keyframe_insert(data_path="rotation_euler", frame=f)

    for bi in range(3):
        ang = bi * (2.0 * math.pi / 3.0) + rng.uniform(-0.28, 0.28)
        bx, by = math.cos(ang) * 0.56, math.sin(ang) * 0.56
        bpy.ops.mesh.primitive_cone_add(vertices=8, radius1=0.11, radius2=0.05, depth=1.15, location=(bx * 0.52, by * 0.52, 0.34))
        br = bpy.context.active_object
        br.name = f"{name}_Branch_{bi}"
        br.rotation_euler = (math.sin(ang) * 0.72, -math.cos(ang) * 0.72, 0.0)
        _shade_smooth_auto(br)
        br.data.materials.append(trunk_mat)
        br.parent = crown

        puff = bpy.data.objects.new(f"{name}_Puff_{bi}", puff_mesh)
        puff.location = (bx * 1.05, by * 1.05, 0.92 + rng.uniform(-0.14, 0.22))
        s = rng.uniform(0.76, 1.06)
        puff.scale = (s, s * rng.uniform(0.9, 1.1), s * 0.86)
        puff.rotation_euler = (rng.uniform(0, 6.2), rng.uniform(0, 6.2), rng.uniform(0, 6.2))
        bpy.context.collection.objects.link(puff)
        puff.parent = crown

    top = bpy.data.objects.new(f"{name}_TopPuff", puff_mesh)
    top.location = (rng.uniform(-0.12, 0.12), rng.uniform(-0.12, 0.12), 1.62)
    top.scale = (1.12, 1.08, 0.92)
    bpy.context.collection.objects.link(top)
    top.parent = crown
    return root


def _build_parked_car(name: str, loc: tuple[float, float, float], rot_z_deg: float, paint_mat: Any, trim_mat: Any, glass_mat: Any, lamp_mat: Any) -> Any:
    root = bpy.data.objects.new(name, None)
    root.location = loc
    root.rotation_euler = (0.0, 0.0, math.radians(rot_z_deg))
    bpy.context.collection.objects.link(root)
    _add_beveled_block(f"{name}_Body", (0.0, 0.0, 0.56), (1.68, 3.65, 0.72), paint_mat, parent=root, bevel_width=0.07, segments=3)
    _add_beveled_block(f"{name}_Cabin", (0.0, 0.18, 1.16), (1.46, 1.88, 0.58), paint_mat, parent=root, bevel_width=0.08, segments=3)
    _add_beveled_block(f"{name}_Windshield", (0.0, -0.76, 1.14), (1.32, 0.06, 0.42), glass_mat, parent=root, bevel_width=0.015)
    for sx in (-0.56, 0.56):
        _add_beveled_block(f"{name}_Lamp_{sx:+.2f}", (sx, -1.83, 0.58), (0.30, 0.06, 0.16), lamp_mat, parent=root, bevel_width=0.01)
    for wx in (-0.82, 0.82):
        for wy in (-1.12, 1.12):
            bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.34, depth=0.22, location=(wx, wy, 0.34), rotation=(0.0, math.radians(90.0), 0.0))
            w = bpy.context.active_object
            w.name = f"{name}_Wheel_{wx:+.1f}_{wy:+.1f}"
            _shade_smooth_auto(w)
            w.data.materials.append(trim_mat)
            w.parent = root
    return root


def _build_r6_town_character(
    name: str,
    location: tuple[float, float, float],
    facing_deg: float,
    spec: RobloxRenderSpec,
    skin_rgba: tuple[float, float, float, float],
    shirt_rgba: tuple[float, float, float, float],
    pants_rgba: tuple[float, float, float, float],
    hair_rgba: tuple[float, float, float, float],
    shirt_tex: pathlib.Path | None = None,
    sleeve_rgba: tuple[float, float, float, float] | None = None,
    collar_rgba: tuple[float, float, float, float] | None = None,
    face_map: dict[str, tuple[pathlib.Path, list[tuple[int, int]]]] | None = None,
    end_frame: int = 300,
    hat_type: str = "none",
    hat_rgba: tuple[float, float, float, float] = (0.10, 0.11, 0.15, 1.0),
    sash: bool = False,
    sash_tex: pathlib.Path | None = None,
    right_arm_pitch_deg: float = 0.0,
    left_arm_pitch_deg: float = 0.0,
    torso_pitch_deg: float = 0.0,
    is_sitting: bool = False,
    head_pitch_deg: float = 0.0,
    face_emission_fill: float = 0.09,
) -> dict[str, Any]:
    root = bpy.data.objects.new(f"{name}_Root", None)
    root.location = location
    root.rotation_euler = (0.0, 0.0, math.radians(facing_deg))
    bpy.context.collection.objects.link(root)

    coat = spec.coat_weight
    s_ior = spec.specular_ior_level
    r_base = max(0.24, spec.plastic_roughness)

    skin_mat = create_soft_matte_pbr(f"{name}_Skin", skin_rgba, roughness=min(0.84, r_base - 0.04), specular=s_ior, coat=coat, sss_weight=0.10, bump_type="micro", bump_strength=0.025, weather_amount=0.06)
    shirt_mat = (
        create_textured_matte_pbr(f"{name}_Shirt", shirt_tex, shirt_rgba, roughness=min(0.88, r_base + 0.10), specular=s_ior * 0.75, coat=coat, bump_strength=0.07)
        if shirt_tex is not None and shirt_tex.exists()
        else create_soft_matte_pbr(f"{name}_Shirt", shirt_rgba, roughness=min(0.88, r_base + 0.12), specular=s_ior * 0.75, coat=coat, bump_type="fabric", bump_strength=0.07, weather_amount=0.08)
    )
    sleeve_mat = (
        create_soft_matte_pbr(f"{name}_Sleeve", sleeve_rgba, roughness=min(0.88, r_base + 0.10), specular=s_ior * 0.75, coat=coat, bump_type="fabric", bump_strength=0.07, weather_amount=0.08)
        if sleeve_rgba is not None
        else shirt_mat
    )
    pants_mat = create_soft_matte_pbr(f"{name}_Pants", pants_rgba, roughness=min(0.88, r_base + 0.14), specular=s_ior * 0.7, coat=coat, bump_type="fabric", bump_strength=0.08, weather_amount=0.10)
    hair_mat = create_soft_matte_pbr(f"{name}_Hair", hair_rgba, roughness=max(0.32, r_base - 0.06), specular=min(0.45, s_ior + 0.02), coat=coat * 0.3, bump_type="hair", bump_strength=0.16, weather_amount=0.14)
    hat_mat = create_soft_matte_pbr(f"{name}_Hat", hat_rgba, roughness=min(0.86, r_base + 0.04), specular=s_ior, coat=coat * 0.4, bump_type="fabric", bump_strength=0.08, weather_amount=0.08)
    shoe_mat = create_soft_matte_pbr(f"{name}_Shoe", (0.14, 0.13, 0.16, 1.0), roughness=0.68, specular=s_ior, coat=coat * 0.4, bump_type="micro", bump_strength=0.06, weather_amount=0.10)

    bw = spec.bevel_width * 1.35

    leg_pivots: dict[str, Any] = {}
    for side, sx in (("L", -0.155), ("R", 0.155)):
        leg_pivot = bpy.data.objects.new(f"{name}_Leg_{side}_Pivot", None)
        leg_pivot.parent = root
        leg_pivot.location = (sx, 0.0, 0.165 if is_sitting else 0.68)
        if is_sitting:
            # Relaxed wide V-pose sitting keeps entire #10 jersey readable!
            yaw = math.radians(-24.0 if side == "L" else 24.0)
            leg_pivot.rotation_euler = (math.radians(-89.0), 0.0, yaw)
        bpy.context.collection.objects.link(leg_pivot)
        _add_beveled_block(f"{name}_Leg_{side}", (0.0, 0.0, -0.33), (0.28, 0.285, 0.66), pants_mat, parent=leg_pivot, bevel_width=bw, segments=3)
        _add_beveled_block(f"{name}_Shoe_{side}", (0.0, -0.05, -0.64), (0.285, 0.36, 0.14), shoe_mat, parent=leg_pivot, bevel_width=bw * 0.75, segments=2)
        leg_pivots[side] = leg_pivot

    torso_pivot = bpy.data.objects.new(f"{name}_TorsoPivot", None)
    torso_pivot.parent = root
    torso_pivot.location = (0.0, 0.0, 0.02 if is_sitting else 0.68)
    torso_pivot.rotation_euler = (math.radians(torso_pitch_deg), 0.0, 0.0)
    bpy.context.collection.objects.link(torso_pivot)

    torso = _add_beveled_block(f"{name}_Torso", (0.0, 0.0, 0.32), (0.62, 0.34, 0.62), shirt_mat, parent=torso_pivot, bevel_width=bw, segments=3)
    _add_beveled_block(f"{name}_Belt", (0.0, 0.0, 0.045), (0.64, 0.355, 0.075), shoe_mat, parent=torso_pivot, bevel_width=0.008)

    if collar_rgba is not None:
        collar_mat = create_soft_matte_pbr(f"{name}_Collar", collar_rgba, roughness=0.78, specular=0.16, bump_type="fabric", bump_strength=0.06)
        bpy.ops.mesh.primitive_torus_add(major_radius=0.155, minor_radius=0.018, major_segments=22, minor_segments=10, location=(0.0, -0.006, 0.618))
        col = bpy.context.active_object
        col.name = f"{name}_NeckCollar"
        _shade_smooth_auto(col)
        col.data.materials.append(collar_mat)
        col.parent = torso_pivot

    if sash:
        sash_mat = (
            create_textured_matte_pbr(f"{name}_Sash", sash_tex, (0.96, 0.78, 0.14, 1.0), roughness=0.78, specular=0.16, bump_strength=0.05)
            if sash_tex is not None and sash_tex.exists()
            else create_soft_matte_pbr(f"{name}_Sash", (0.96, 0.78, 0.14, 1.0), roughness=0.78, bump_type="fabric")
        )
        # Flush thin sash (0.012m) reading naturally top-left -> bottom-right
        _add_beveled_block(
            f"{name}_MayorSash", (0.0, -0.172, 0.33), (0.14, 0.012, 0.76), sash_mat,
            parent=torso_pivot, rot_deg=(0.0, -40.0, 0.0), bevel_width=0.003,
        )

    arm_pivots: dict[str, Any] = {}
    for side, sx, pitch in (("L", -0.46, left_arm_pitch_deg), ("R", 0.46, right_arm_pitch_deg)):
        arm_pivot = bpy.data.objects.new(f"{name}_Arm_{side}_Pivot", None)
        arm_pivot.parent = torso_pivot
        arm_pivot.location = (sx, 0.0, 0.56)
        arm_pivot.rotation_euler = (math.radians(-pitch), 0.0, math.radians(-5.0 if side == "L" else 5.0))
        bpy.context.collection.objects.link(arm_pivot)
        _add_beveled_block(f"{name}_Sleeve_{side}", (0.0, 0.0, -0.18), (0.28, 0.29, 0.36), sleeve_mat, parent=arm_pivot, bevel_width=bw, segments=3)
        _add_beveled_block(f"{name}_Forearm_{side}", (0.0, 0.0, -0.42), (0.27, 0.28, 0.22), skin_mat, parent=arm_pivot, bevel_width=bw, segments=3)
        arm_pivots[side] = arm_pivot

    head_pivot = bpy.data.objects.new(f"{name}_HeadPivot", None)
    head_pivot.parent = torso_pivot
    head_pivot.location = (0.0, 0.0, 0.64)
    head_pivot.rotation_euler = (math.radians(head_pitch_deg), 0.0, 0.0)
    bpy.context.collection.objects.link(head_pivot)

    bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.22, depth=0.39, location=(0.0, 0.0, 0.21))
    head = bpy.context.active_object
    head.name = f"{name}_Head"
    bev = head.modifiers.new("HeadBevel", type="BEVEL")
    bev.width = 0.068
    bev.segments = 5
    bev.limit_method = "ANGLE"
    _shade_smooth_auto(head)
    head.data.materials.append(skin_mat)
    head.parent = head_pivot

    if face_map:
        for expr_name, (img_path, ranges) in face_map.items():
            mat = create_face_decal_material(f"{name}_Face_{expr_name}", img_path, emission_fill=face_emission_fill)
            bpy.ops.mesh.primitive_plane_add(size=0.35, location=(0.0, -0.224, 0.198), rotation=(math.radians(90.0), 0.0, 0.0))
            plane = bpy.context.active_object
            plane.name = f"{name}_FacePlane_{expr_name}"
            plane.visible_shadow = False
            plane.data.materials.append(mat)
            plane.parent = head_pivot
            _key_visibility(plane, ranges, end_frame=end_frame)

    if hat_type == "baseball_cap":
        bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=14, radius=0.244, location=(0.0, 0.014, 0.348))
        cap = bpy.context.active_object
        cap.scale = (1.03, 1.05, 0.72)
        _shade_smooth_auto(cap)
        cap.data.materials.append(hat_mat)
        cap.parent = head_pivot
        # Tilt bill slightly UP (-2 deg) and disable shadow so no dark bar slashes across Max's eyes!
        cap_bill = _add_beveled_block(f"{name}_CapBill", (0.0, -0.21, 0.354), (0.34, 0.25, 0.030), hat_mat, parent=head_pivot, rot_deg=(-2.0, 0.0, 0.0), bevel_width=0.012)
        cap_bill.visible_shadow = False
        for i, cx in enumerate((-0.145, -0.098, -0.05, 0.0, 0.05, 0.098, 0.145)):
            bpy.ops.mesh.primitive_uv_sphere_add(segments=14, ring_count=10, radius=0.046, location=(cx, -0.198, 0.296 + (0.008 if i % 2 else -0.005)))
            curl = bpy.context.active_object
            curl.name = f"{name}_Bang_{i}"
            curl.scale = (0.84, 0.72, 1.24)
            curl.rotation_euler = (math.radians(14.0), math.radians((i - 3) * 6.0), 0.0)
            curl.visible_shadow = False
            _shade_smooth_auto(curl)
            curl.data.materials.append(hair_mat)
            curl.parent = head_pivot
        for sx in (-0.212, 0.212):
            _add_beveled_block(f"{name}_SideHair_{sx:+.2f}", (sx, -0.02, 0.24), (0.075, 0.17, 0.17), hair_mat, parent=head_pivot, bevel_width=0.03, segments=3)
    elif hat_type == "top_hat":
        bpy.ops.mesh.primitive_cylinder_add(vertices=28, radius=0.33, depth=0.042, location=(0.0, 0.0, 0.39))
        brim = bpy.context.active_object
        _shade_smooth_auto(brim)
        brim.data.materials.append(hat_mat)
        brim.parent = head_pivot
        bpy.ops.mesh.primitive_cylinder_add(vertices=28, radius=0.225, depth=0.34, location=(0.0, 0.0, 0.56))
        crown = bpy.context.active_object
        bev_t = crown.modifiers.new("TopHatBevel", type="BEVEL")
        bev_t.width = 0.02
        bev_t.segments = 3
        _shade_smooth_auto(crown)
        crown.data.materials.append(hat_mat)
        crown.parent = head_pivot
        for sx in (-0.205, 0.205):
            _add_beveled_block(f"{name}_WhiteTuft_{sx:+.2f}", (sx, -0.02, 0.26), (0.088, 0.17, 0.15), hair_mat, parent=head_pivot, bevel_width=0.035, segments=3)
    elif hat_type == "bun":
        _add_beveled_block(f"{name}_HairCap", (0.0, 0.01, 0.37), (0.46, 0.45, 0.15), hair_mat, parent=head_pivot, bevel_width=0.05, segments=3)
        for sx in (-0.24, 0.24):
            bpy.ops.mesh.primitive_uv_sphere_add(segments=14, ring_count=10, radius=0.105, location=(sx, 0.02, 0.24))
            puff = bpy.context.active_object
            _shade_smooth_auto(puff)
            puff.data.materials.append(hair_mat)
            puff.parent = head_pivot
    else:
        _add_beveled_block(f"{name}_HairBlock", (0.0, 0.01, 0.37), (0.46, 0.46, 0.15), hair_mat, parent=head_pivot, bevel_width=0.045, segments=3)

    return {
        "root": root,
        "torso": torso,
        "torso_pivot": torso_pivot,
        "head_pivot": head_pivot,
        "arm_l": arm_pivots["L"],
        "arm_r": arm_pivots["R"],
        "leg_l": leg_pivots["L"],
        "leg_r": leg_pivots["R"],
    }


def _animate_rot_keys(obj: Any, keys: list[tuple[float, tuple[float, float, float]]], fps: int) -> None:
    for t_s, degs in keys:
        f = max(1, int(round(t_s * fps)) + 1)
        obj.rotation_euler = tuple(math.radians(a) for a in degs)
        obj.keyframe_insert(data_path="rotation_euler", frame=f)


def _subtract_ranges(base: tuple[int, int], cuts: list[tuple[int, int]]) -> list[tuple[int, int]]:
    segs = [base]
    for c0, c1 in sorted(cuts):
        nxt: list[tuple[int, int]] = []
        for s0, s1 in segs:
            if c1 < s0 or c0 > s1:
                nxt.append((s0, s1))
            else:
                if s0 < c0:
                    nxt.append((s0, c0 - 1))
                if s1 > c1:
                    nxt.append((c1 + 1, s1))
        segs = nxt
    return segs


def _build_twist_semi_truck(spec: RobloxRenderSpec, start_loc: tuple[float, float, float], twist_frame: int, end_frame: int, fps: int) -> dict[str, Any]:
    root = bpy.data.objects.new("TwistSemiTruck", None)
    root.location = start_loc
    bpy.context.collection.objects.link(root)

    red_paint = create_soft_matte_pbr("TruckRedPaint", (0.72, 0.09, 0.08, 1.0), roughness=0.46, specular=0.28, coat=spec.coat_weight * 0.2, bump_type="micro", bump_strength=0.04, weather_amount=0.12)
    chrome_mat = create_soft_matte_pbr("TruckChrome", (0.76, 0.78, 0.82, 1.0), roughness=0.34, specular=0.42, metallic=0.72, bump_type="micro", bump_strength=0.03, weather_amount=0.10)
    dark_trim = create_soft_matte_pbr("TruckDarkTrim", (0.08, 0.09, 0.11, 1.0), roughness=0.68, specular=0.18, bump_strength=0.06)
    glass_mat = create_soft_matte_pbr("TruckWindshield", (0.08, 0.12, 0.18, 1.0), roughness=0.24, specular=0.44, coat=0.22)
    headlight_mat = create_emissive_material("TruckHeadlightGlow", (1.0, 0.96, 0.88, 1.0), strength=7.2)
    amber_mat = create_emissive_material("TruckAmberMarker", (1.0, 0.64, 0.14, 1.0), strength=4.2)

    _add_beveled_block("TruckCab", (0.0, 0.85, 2.25), (2.75, 2.15, 2.25), red_paint, parent=root, bevel_width=0.09, segments=3)
    _add_beveled_block("TruckHood", (0.0, -0.75, 1.48), (2.30, 1.65, 1.25), red_paint, parent=root, bevel_width=0.08, segments=3)
    _add_beveled_block("TruckTrailer", (0.0, 4.15, 2.55), (2.95, 5.20, 3.15), create_soft_matte_pbr("TruckTrailer", (0.18, 0.20, 0.26, 1.0), roughness=0.68, bump_type="siding", bump_strength=0.08), parent=root, bevel_width=0.06)

    for sx in (-0.64, 0.64):
        _add_beveled_block(f"TruckGlass_{sx:+.2f}", (sx, -0.23, 2.55), (1.10, 0.06, 0.92), glass_mat, parent=root, bevel_width=0.015)
    _add_beveled_block("TruckGrilleFrame", (0.0, -1.60, 1.38), (1.28, 0.08, 1.02), chrome_mat, parent=root, bevel_width=0.025)
    for sz in (0.98, 1.14, 1.30, 1.46, 1.62, 1.78):
        _add_beveled_block(f"TruckSlat_{sz:.2f}", (0.0, -1.65, sz), (1.12, 0.04, 0.055), dark_trim, parent=root, bevel_width=0.005)
    _add_beveled_block("TruckBumper", (0.0, -1.68, 0.62), (2.82, 0.26, 0.42), chrome_mat, parent=root, bevel_width=0.03)

    for sx in (-1.04, 1.04):
        _add_beveled_block(f"TruckFender_{sx:+.2f}", (sx, -0.78, 1.06), (0.64, 1.50, 0.56), red_paint, parent=root, bevel_width=0.06)
        bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.31, depth=0.14, location=(sx, -1.60, 1.24), rotation=(math.radians(90.0), 0.0, 0.0))
        hl = bpy.context.active_object
        hl.name = f"TruckHeadlight_{sx:+.2f}"
        _shade_smooth_auto(hl)
        hl.data.materials.append(headlight_mat)
        hl.parent = root

        s_data = bpy.data.lights.new(f"TruckBeam_{sx:+.2f}", type="SPOT")
        s_data.energy = 155.0
        s_data.color = (1.0, 0.94, 0.84)
        s_data.spot_size = math.radians(58.0)
        s_data.spot_blend = 0.78
        s_data.shadow_soft_size = 0.55
        s_obj = bpy.data.objects.new(f"TruckBeam_{sx:+.2f}", s_data)
        s_obj.location = (sx, -1.78, 1.24)
        s_obj.rotation_euler = (math.radians(-80.0), 0.0, 0.0)
        bpy.context.collection.objects.link(s_obj)
        s_obj.parent = root

        _add_beveled_block(f"TruckMirror_{sx:+.2f}", (sx * 1.62, -0.18, 2.50), (0.18, 0.16, 0.68), dark_trim, parent=root, bevel_width=0.02)
        _add_beveled_block(f"TruckMirrorArm_{sx:+.2f}", (sx * 1.46, -0.18, 2.66), (0.34, 0.05, 0.05), chrome_mat, parent=root, bevel_width=0.008)

    # Cool midnight rim light behind cab + soft warm under-bumper bounce lifting hood/grille shadow!
    rim_d = bpy.data.lights.new("TruckMidnightRim", type="AREA")
    rim_d.energy = 140.0
    rim_d.size = 3.6
    rim_d.color = (0.36, 0.62, 1.0)
    rim_o = bpy.data.objects.new("TruckMidnightRim", rim_d)
    rim_o.location = (0.0, 2.4, 4.6)
    rim_o.rotation_euler = (math.radians(-145.0), 0.0, 0.0)
    bpy.context.collection.objects.link(rim_o)
    rim_o.parent = root

    bounce_d = bpy.data.lights.new("TruckHoodBounce", type="AREA")
    bounce_d.energy = 38.0
    bounce_d.size = 2.6
    bounce_d.color = (1.0, 0.90, 0.74)
    bounce_o = bpy.data.objects.new("TruckHoodBounce", bounce_d)
    bounce_o.location = (0.0, -2.55, 0.78)
    bounce_o.rotation_euler = (math.radians(78.0), 0.0, 0.0)
    bpy.context.collection.objects.link(bounce_o)
    bounce_o.parent = root

    _add_beveled_block("TruckRoofBar", (0.0, -0.14, 3.44), (2.15, 0.22, 0.16), create_soft_matte_pbr("TruckRoofWhite", (0.86, 0.86, 0.90, 1.0), roughness=0.58), parent=root, bevel_width=0.03)
    for ax in (-0.82, -0.41, 0.0, 0.41, 0.82):
        _add_beveled_block(f"TruckMarker_{ax:+.2f}", (ax, -0.24, 3.44), (0.11, 0.08, 0.09), amber_mat, parent=root, bevel_width=0.015)

    wheels: list[Any] = []
    for wx in (-1.34, 1.34):
        for wy in (-0.82, 1.35):
            bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=0.52, depth=0.38, location=(wx, wy, 0.52), rotation=(0.0, math.radians(90.0), 0.0))
            wheel = bpy.context.active_object
            wheel.name = f"TruckWheel_{wx:+.1f}_{wy:+.1f}"
            _shade_smooth_auto(wheel)
            wheel.data.materials.append(dark_trim)
            wheel.parent = root
            wheels.append(wheel)

    # Surge 1.8m toward camera across 6.6 -> 8.2s with spinning wheels!
    f_end_surge = min(end_frame, int(round(8.2 * fps)))
    root.location = start_loc
    root.keyframe_insert(data_path="location", frame=twist_frame)
    root.location = (start_loc[0], start_loc[1] - 1.80, start_loc[2])
    root.keyframe_insert(data_path="location", frame=f_end_surge)
    for w in wheels:
        w.rotation_euler = (0.0, math.radians(90.0), 0.0)
        w.keyframe_insert(data_path="rotation_euler", frame=twist_frame)
        w.rotation_euler = (math.radians(-198.0), math.radians(90.0), 0.0)
        w.keyframe_insert(data_path="rotation_euler", frame=f_end_surge)

    # Tight bounded local volumetric fog cube strictly in front of headlights (`Density=0.014`)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, -5.85, 1.45))
    fog = bpy.context.active_object
    fog.name = "TruckHeadlightVolFog"
    fog.scale = (5.0, 8.5, 3.2)
    fog.visible_shadow = False
    fog.display_type = "WIRE"
    fmat = bpy.data.materials.new("TruckHeadlightFogMat")
    fmat.use_nodes = True
    fnt = fmat.node_tree
    fnt.nodes.clear()
    fout = fnt.nodes.new("ShaderNodeOutputMaterial")
    pvol = fnt.nodes.new("ShaderNodeVolumePrincipled")
    pvol.inputs["Color"].default_value = (0.94, 0.96, 1.0, 1.0)
    pvol.inputs["Density"].default_value = 0.014
    pvol.inputs["Anisotropy"].default_value = 0.72
    fnt.links.new(pvol.outputs["Volume"], fout.inputs["Volume"])
    fog.data.materials.append(fmat)
    fog.parent = root

    return {"root": root}


def build_roblox_town_stage(
    fps: int,
    end_frame: int,
    style: StylePreset = "roblox_3d",
    extra: dict[str, Any] | None = None,
    base_dir: pathlib.Path | None = None,
) -> dict[str, Any]:
    """Build v3 detailed soft-matte Roblox suburban street with character life layer & truck climax."""
    del style
    opts = extra or {}
    spec = RobloxRenderSpec.for_preset(opts.get("surface_preset", "soft_matte"))
    tex_dir = (base_dir / opts.get("textures_dir", "textures")).resolve() if base_dir else pathlib.Path(__file__).resolve().parents[2] / "projects" / "roblox_town_twosuns_10s" / "textures"
    use_catalog_glbs = bool(opts.get("use_catalog_glbs", False))
    catalog = load_asset_catalog() if use_catalog_glbs else {}
    proto_cache: dict[str, Any] = {}
    cat_house = _pick_catalog_glb(catalog, ("cities/house", "cities/building")) if catalog else None
    cat_tree = _pick_catalog_glb(catalog, ("cities/tree", "props/tree")) if catalog else None
    cat_car = _pick_catalog_glb(catalog, ("vehicles/car", "vehicles/sedan")) if catalog else None
    cat_mailbox = _pick_catalog_glb(catalog, ("props/mailbox",)) if catalog else None
    cat_hydrant = _pick_catalog_glb(catalog, ("props/hydrant",)) if catalog else None
    cat_hair = _pick_catalog_glb(catalog, ("hair_wardrobe/hair", "hair_wardrobe/")) if catalog else None
    clear_paths: list[list[tuple[float, float]]] = [
        [(0.0, -4.5), (0.0, 26.0)],  # central camera/truck lane
        [(-1.45, 0.95), (0.92, -0.32), (1.32, -0.96)],  # hero sightline triangle
    ]

    twist_frame = max(2, int(round(float(opts.get("twist_at_sec", 6.6)) * fps)) + 1)
    cry_frame = max(twist_frame + 1, int(round(float(opts.get("cry_at_sec", 8.2)) * fps)) + 1)
    day_ranges = [(1, twist_frame - 1)]
    night_ranges = [(twist_frame, end_frame + 2)]
    rng = random.Random(42)

    # 1. Sky Gradient Backdrops (Pure Emission -> zero glare/seams!)
    day_sky_mat = create_sky_gradient_backdrop_mat("DaySkyGradient", (0.98, 0.66, 0.34, 1.0), (0.24, 0.52, 0.94, 1.0), (0.06, 0.28, 0.78, 1.0), 1.0)
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0.0, 56.0, 38.0), rotation=(math.radians(90.0), 0.0, 0.0))
    day_sky = bpy.context.active_object
    day_sky.name = "DaySkyBackdrop"
    day_sky.scale = (210.0, 108.0, 1.0)
    day_sky.visible_shadow = False
    day_sky.data.materials.append(day_sky_mat)
    _key_visibility(day_sky, day_ranges, end_frame=end_frame)

    night_sky_mat = create_sky_gradient_backdrop_mat("NightSkyGradient", (0.055, 0.045, 0.145, 1.0), (0.018, 0.025, 0.095, 1.0), (0.006, 0.010, 0.042, 1.0), 1.0)
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0.0, 56.0, 38.0), rotation=(math.radians(90.0), 0.0, 0.0))
    night_sky = bpy.context.active_object
    night_sky.name = "NightSkyBackdrop"
    night_sky.scale = (210.0, 108.0, 1.0)
    night_sky.visible_shadow = False
    night_sky.data.materials.append(night_sky_mat)
    _key_visibility(night_sky, night_ranges, end_frame=end_frame)

    # 2. Ground: UV weathered 512px asphalt, flush painted crosswalk, grass & instanced tufts
    grass_mat = create_soft_matte_pbr("TownGrassMatte", (0.20, 0.56, 0.17, 1.0), roughness=0.92, specular=0.10, bump_type="grass", bump_strength=0.14, weather_amount=0.18)
    walk_mat = create_soft_matte_pbr("TownSidewalkMatte", (0.64, 0.62, 0.59, 1.0), roughness=0.88, specular=0.12, bump_type="asphalt", bump_strength=0.12, weather_amount=0.16)
    stripe_mat = create_soft_matte_pbr("TownRoadStripeMatte", (0.86, 0.84, 0.80, 1.0), roughness=0.82, specular=0.10, bump_type="asphalt", bump_strength=0.05, weather_amount=0.10)
    road_mat = create_textured_matte_pbr(
        "TownAsphalt512", tex_dir / "road_asphalt_512.png", (0.24, 0.24, 0.27, 1.0),
        roughness=0.78, specular=0.16, bump_strength=0.14, use_uv=True, uv_scale=(1.0, 12.0, 1.0),
    )

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 22.0, -0.15))
    grass = bpy.context.active_object
    grass.name = "TownGrassBase"
    grass.scale = (74.0, 96.0, 0.30)
    grass.data.materials.append(grass_mat)

    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0.0, 22.0, 0.025))
    road = bpy.context.active_object
    road.name = "TownMainRoad"
    road.scale = (6.8, 92.0, 1.0)
    road.data.materials.append(road_mat)

    for sx in (-4.4, 4.4):
        _add_beveled_block(f"Sidewalk_{sx:+.1f}", (sx, 22.0, 0.05), (2.2, 92.0, 0.12), walk_mat, bevel_width=0.025, segments=2)

    # Flush painted lane dashes & crosswalk (`visible_shadow = False` -> zero cardboard edge shadows!)
    for y_pos in range(-6, 52, 4):
        if -1.8 <= y_pos <= 1.8:
            continue
        bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0.0, float(y_pos), 0.027))
        dsh = bpy.context.active_object
        dsh.name = f"RoadDash_{y_pos}"
        dsh.scale = (0.22, 1.9, 1.0)
        dsh.visible_shadow = False
        dsh.data.materials.append(stripe_mat)
    for cx in (-2.5, -1.5, -0.5, 0.5, 1.5, 2.5):
        bpy.ops.mesh.primitive_plane_add(size=1.0, location=(cx, -0.15, 0.027))
        cw = bpy.context.active_object
        cw.name = f"Crosswalk_{cx:+.1f}"
        cw.scale = (0.58, 1.85, 1.0)
        cw.visible_shadow = False
        cw.data.materials.append(stripe_mat)

    # Instanced meadow grass tufts
    bpy.ops.mesh.primitive_cone_add(vertices=4, radius1=0.14, radius2=0.01, depth=0.22, location=(0.0, 0.0, -50.0))
    tuft_proto = bpy.context.active_object
    tuft_mesh = tuft_proto.data
    tuft_mesh.materials.append(grass_mat)
    bpy.data.objects.remove(tuft_proto, do_unlink=True)
    for ti in range(44):
        gx = rng.choice((-1.0, 1.0)) * rng.uniform(5.55, 6.85)
        gy = rng.uniform(-3.0, 26.0)
        tuft = bpy.data.objects.new(f"GrassTuft_{ti}", tuft_mesh)
        tuft.location = (gx, gy, 0.09)
        tuft.rotation_euler = (rng.uniform(-0.18, 0.18), rng.uniform(-0.18, 0.18), rng.uniform(0.0, 6.28))
        sc = rng.uniform(0.7, 1.35)
        tuft.scale = (sc, sc, sc * rng.uniform(0.75, 1.3))
        bpy.context.collection.objects.link(tuft)

    # 3. DEDUPLICATED 6 House Material Pairs + Textured Window Blinds + Suburban Micro-Clutter!
    house_palettes = (
        ((0.30, 0.54, 0.84, 1.0), (0.20, 0.25, 0.38, 1.0)),
        ((0.90, 0.72, 0.28, 1.0), (0.48, 0.24, 0.14, 1.0)),
        ((0.58, 0.44, 0.78, 1.0), (0.28, 0.18, 0.42, 1.0)),
        ((0.78, 0.32, 0.28, 1.0), (0.34, 0.16, 0.16, 1.0)),
        ((0.34, 0.70, 0.54, 1.0), (0.16, 0.32, 0.26, 1.0)),
        ((0.86, 0.52, 0.58, 1.0), (0.44, 0.20, 0.25, 1.0)),
    )
    palette_mats = [
        (
            create_soft_matte_pbr(f"HouseWallPal_{i}", wc, roughness=0.82, specular=0.12, bump_type="siding", bump_strength=0.18, weather_amount=0.16),
            create_soft_matte_pbr(f"HouseRoofPal_{i}", rc, roughness=0.84, specular=0.12, bump_type="shingle", bump_strength=0.22, weather_amount=0.18),
        )
        for i, (wc, rc) in enumerate(house_palettes)
    ]
    trim_white = create_soft_matte_pbr("HouseTrimMatte", (0.90, 0.88, 0.84, 1.0), roughness=0.80, specular=0.14, bump_type="micro", bump_strength=0.04)
    brick_mat = create_soft_matte_pbr("ChimneyBrick", (0.58, 0.26, 0.20, 1.0), roughness=0.88, bump_type="shingle", bump_strength=0.22, weather_amount=0.18)
    win_warm_mat = create_textured_matte_pbr("WinBlindsWarm", tex_dir / "window_blinds_warm.png", (0.98, 0.80, 0.44, 1.0), roughness=0.42, specular=0.22, vertical_plane="YZ", emission_strength=1.25)
    win_dim_mat = create_textured_matte_pbr("WinNightDim", tex_dir / "window_night_dim.png", (0.24, 0.28, 0.42, 1.0), roughness=0.38, specular=0.28, vertical_plane="YZ", emission_strength=0.30)
    trunk_mat = create_soft_matte_pbr("TreeBarkMatte", (0.34, 0.20, 0.12, 1.0), roughness=0.92, specular=0.08, bump_type="bark", bump_strength=0.22, weather_amount=0.20)
    leaf_a = create_soft_matte_pbr("TreeLeafA", (0.20, 0.54, 0.18, 1.0), roughness=0.82, specular=0.10, sss_weight=0.14, bump_type="grass", bump_strength=0.16, weather_amount=0.18)
    leaf_b = create_soft_matte_pbr("TreeLeafB", (0.28, 0.64, 0.20, 1.0), roughness=0.80, specular=0.10, sss_weight=0.14, bump_type="grass", bump_strength=0.16, weather_amount=0.18)
    pole_mat = create_soft_matte_pbr("LampPoleMatte", (0.14, 0.16, 0.20, 1.0), roughness=0.52, metallic=0.60, bump_type="micro", bump_strength=0.05)
    wood_pole_mat = create_soft_matte_pbr("UtilityWoodMat", (0.32, 0.22, 0.14, 1.0), roughness=0.90, bump_type="bark", bump_strength=0.16)
    wire_mat = create_soft_matte_pbr("PowerWireMat", (0.06, 0.06, 0.08, 1.0), roughness=0.85, specular=0.05)
    lamp_bulb = create_emissive_material("LampBulbWarm", (1.0, 0.86, 0.56, 1.0), strength=3.6)
    hydrant_red = create_soft_matte_pbr("HydrantRed", (0.82, 0.16, 0.14, 1.0), roughness=0.60, bump_strength=0.05)
    mailbox_blue = create_soft_matte_pbr("MailboxBlue", (0.20, 0.34, 0.62, 1.0), roughness=0.66, bump_strength=0.04)
    bin_green = create_soft_matte_pbr("TrashBinGreen", (0.20, 0.34, 0.22, 1.0), roughness=0.78, bump_strength=0.06)

    for idx, hy in enumerate((-3.5, 4.5, 12.5, 20.5, 28.5, 36.5)):
        for side_i, sx_base in enumerate((-8.8, 8.8)):
            out_dir = 1.0 if sx_base < 0 else -1.0
            # Asymmetric heights (+22% scale for richer 9:16 sky balance), depths & setbacks!
            h_var = 5.45 + rng.uniform(-0.62, 0.68)
            d_var = 5.20 + rng.uniform(-0.45, 0.45)
            setback = rng.uniform(-0.32, 0.35)
            sx = sx_base + setback * (-out_dir)
            w_mat, r_mat = palette_mats[(idx + side_i * 2) % len(palette_mats)]

            if cat_house is not None:
                instantiate_glb_asset(
                    AssetPlacementSpec(
                        path=str(cat_house),
                        name=f"House_{idx}_{side_i}",
                        target_height=h_var + 1.8,
                        location=(sx, hy, 0.0),
                        rotation_deg=(0.0, 0.0, 90.0 if out_dir > 0 else -90.0),
                        ground_z=0.0,
                    ),
                    style="roblox_3d",
                    proto_cache=proto_cache,
                )
                continue

            _add_beveled_block(f"House_{idx}_{side_i}", (sx, hy, h_var * 0.5), (4.8, d_var, h_var), w_mat, bevel_width=0.05)
            _build_gabled_roof(f"Roof_{idx}_{side_i}", (sx, hy, h_var), 5.8, d_var + 0.9, 2.35 + rng.uniform(-0.2, 0.35), r_mat)
            if (idx + side_i) % 2 == 0:
                _add_beveled_block(f"Chimney_{idx}_{side_i}", (sx - out_dir * 0.8, hy + 1.1, h_var + 1.55), (0.68, 0.68, 2.2), brick_mat, bevel_width=0.03)

            face_x = sx + 2.43 * out_dir
            for wz in (1.75, 3.65):
                for wy in (hy - 1.35, hy + 1.35):
                    wmat = win_warm_mat if (idx + side_i + int(wz)) % 3 != 0 else win_dim_mat
                    _add_beveled_block(f"Win_{idx}_{side_i}_{wz}_{wy}", (face_x, wy, wz), (0.08, 0.98, 1.04), wmat, bevel_width=0.01)
                    _add_beveled_block(f"WinFrame_{idx}_{side_i}_{wz}_{wy}", (face_x - 0.02 * out_dir, wy, wz), (0.09, 1.16, 1.20), trim_white, bevel_width=0.01)
                    _add_beveled_block(f"WinSill_{idx}_{side_i}_{wz}_{wy}", (face_x + 0.09 * out_dir, wy, wz - 0.58), (0.20, 1.28, 0.09), trim_white, bevel_width=0.01)
                    _add_beveled_block(f"WinBarH_{idx}_{side_i}_{wz}_{wy}", (face_x + 0.04 * out_dir, wy, wz), (0.05, 0.98, 0.06), trim_white, bevel_width=0.0)
                    _add_beveled_block(f"WinBarV_{idx}_{side_i}_{wz}_{wy}", (face_x + 0.04 * out_dir, wy, wz), (0.05, 0.06, 1.04), trim_white, bevel_width=0.0)
            _add_beveled_block(f"Door_{idx}_{side_i}", (face_x, hy, 1.08), (0.12, 1.04, 2.16), r_mat, bevel_width=0.015)
            _add_beveled_block(f"PorchAwning_{idx}_{side_i}", (face_x + 0.45 * out_dir, hy, 2.38), (0.98, 1.85, 0.14), trim_white, bevel_width=0.02)
            for py_off in (-0.78, 0.78):
                _add_beveled_block(f"PorchPost_{idx}_{side_i}_{py_off}", (face_x + 0.86 * out_dir, hy + py_off, 1.22), (0.10, 0.10, 2.32), trim_white, bevel_width=0.01)
            _add_beveled_block(f"Step_{idx}_{side_i}", (face_x + 0.36 * out_dir, hy, 0.14), (0.76, 1.60, 0.20), walk_mat, bevel_width=0.02)

            fx = sx_base + 3.35 * out_dir
            _add_beveled_block(f"FenceRail_{idx}_{side_i}", (fx, hy, 0.62), (0.08, 6.2, 0.14), trim_white, bevel_width=0.01)
            for py in range(-3, 4):
                _add_beveled_block(f"FencePost_{idx}_{side_i}_{py}", (fx, hy + py * 0.95, 0.45), (0.10, 0.16, 0.92), trim_white, bevel_width=0.01)

            # Mailboxes, trash bins & yard hedges (skip blocked camera/hero paths)
            mb_xy = (-out_dir * 5.05, hy - 1.9)
            if is_clear_of_paths(mb_xy, clear_paths, radius=0.95):
                if cat_mailbox is not None:
                    instantiate_glb_asset(
                        AssetPlacementSpec(
                            path=str(cat_mailbox),
                            name=f"Mailbox_{idx}_{side_i}",
                            target_height=1.18,
                            location=(mb_xy[0], mb_xy[1], 0.0),
                            ground_z=0.0,
                        ),
                        style="roblox_3d",
                        proto_cache=proto_cache,
                    )
                else:
                    _add_beveled_block(f"MailboxPost_{idx}_{side_i}", (-out_dir * 5.15, hy - 1.9, 0.56), (0.08, 0.08, 1.0), wood_pole_mat, bevel_width=0.01)
                    _add_beveled_block(f"MailboxBox_{idx}_{side_i}", (-out_dir * 5.05, hy - 1.9, 1.08), (0.34, 0.22, 0.20), mailbox_blue, bevel_width=0.03)
            if idx % 2 == 1:
                _add_beveled_block(f"TrashBin_{idx}_{side_i}", (-out_dir * 5.42, hy + 1.85, 0.46), (0.44, 0.44, 0.78), bin_green, bevel_width=0.03)
            _add_beveled_block(f"Hedge_{idx}_{side_i}", (fx - 0.55 * out_dir, hy + 1.8, 0.42), (0.58, 1.85, 0.68), leaf_a, bevel_width=0.14, segments=2)

    # 2 Red Fire Hydrants near crosswalk flanks
    for hi, (hx, hy) in enumerate(((-3.75, -1.6), (3.75, 5.2))):
        if cat_hydrant is not None:
            instantiate_glb_asset(
                AssetPlacementSpec(
                    path=str(cat_hydrant),
                    name=f"Hydrant_{hi}",
                    target_height=0.82,
                    location=(hx, hy, 0.0),
                    ground_z=0.0,
                ),
                style="roblox_3d",
                proto_cache=proto_cache,
            )
            continue
        bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.14, depth=0.62, location=(hx, hy, 0.42))
        hyd = bpy.context.active_object
        hyd.name = f"Hydrant_{hi}"
        _shade_smooth_auto(hyd)
        hyd.data.materials.append(hydrant_red)
        _add_beveled_block(f"HydrantCap_{hi}", (hx, hy, 0.75), (0.24, 0.24, 0.14), hydrant_red, bevel_width=0.04)

    # 2 Parked Stylized Blocky Cars along curb
    if cat_car is not None:
        instantiate_glb_asset(
            AssetPlacementSpec(path=str(cat_car), name="ParkedCar_L", target_height=1.45, location=(-2.65, 16.5, 0.0), rotation_deg=(0.0, 0.0, 0.0)),
            style="roblox_3d",
            proto_cache=proto_cache,
        )
        instantiate_glb_asset(
            AssetPlacementSpec(path=str(cat_car), name="ParkedCar_R", target_height=1.45, location=(2.65, 24.5, 0.0), rotation_deg=(0.0, 0.0, 180.0)),
            style="roblox_3d",
            proto_cache=proto_cache,
        )
    else:
        _build_parked_car("ParkedCar_L", (-2.65, 16.5, 0.0), 0.0, create_soft_matte_pbr("CarTeal", (0.16, 0.56, 0.62, 1.0), roughness=0.50), pole_mat, create_soft_matte_pbr("CarGlass", (0.14, 0.20, 0.28, 1.0), roughness=0.22), lamp_bulb)
        _build_parked_car("ParkedCar_R", (2.65, 24.5, 0.0), 180.0, create_soft_matte_pbr("CarMustard", (0.86, 0.62, 0.18, 1.0), roughness=0.52), pole_mat, create_soft_matte_pbr("CarGlass", (0.14, 0.20, 0.28, 1.0), roughness=0.22), lamp_bulb)

    # Utility poles & sagging catenary power lines overhead
    pole_ys = (5.0, 19.0, 33.0)
    for pi, py in enumerate(pole_ys):
        for sx in (-4.85, 4.85):
            bpy.ops.mesh.primitive_cylinder_add(vertices=10, radius=0.13, depth=7.8, location=(sx, py, 3.9))
            up = bpy.context.active_object
            up.name = f"UtilPole_{pi}_{sx:+.1f}"
            _shade_smooth_auto(up)
            up.data.materials.append(wood_pole_mat)
            _add_beveled_block(f"UtilCross_{pi}_{sx:+.1f}", (sx, py, 7.15), (1.45, 0.14, 0.14), wood_pole_mat, bevel_width=0.01)
        if pi + 1 < len(pole_ys):
            ny = pole_ys[pi + 1]
            _build_catenary_wire(f"WireL_{pi}", (-4.85, py, 7.20), (-4.85, ny, 7.20), 0.72, wire_mat)
            _build_catenary_wire(f"WireR_{pi}", (4.85, py, 7.20), (4.85, ny, 7.20), 0.72, wire_mat)
        if pi == 1:
            _build_catenary_wire(f"WireCross_{pi}", (-4.85, py, 7.18), (4.85, py, 7.18), 0.85, wire_mat)

    # Distant treeline / low hill silhouette framing horizon (y=42-48)
    hill_mat = create_soft_matte_pbr("HorizonTreeline", (0.16, 0.42, 0.18, 1.0), roughness=0.92, bump_type="grass", bump_strength=0.10)
    for hi, (hx, hy, hr) in enumerate(((-16.0, 44.0, 7.5), (-9.0, 46.0, 6.2), (9.5, 46.0, 6.6), (17.0, 44.0, 7.8))):
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=hr, location=(hx, hy, 1.2))
        hl = bpy.context.active_object
        hl.name = f"HorizonHill_{hi}"
        hl.scale = (1.6, 0.7, 0.78)
        hl.visible_shadow = False
        _shade_smooth_auto(hl)
        hl.data.materials.append(hill_mat)

    # Shared displaced foliage puff mesh (1.22x taller trees!)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=0.88, location=(0.0, 0.0, -50.0))
    puff_proto = bpy.context.active_object
    _shade_smooth_auto(puff_proto)
    _apply_noise_displace(puff_proto, "LeafOrganicDisp", scale=0.68, strength=0.18)
    bpy.ops.object.convert(target="MESH")
    puff_mesh_a = puff_proto.data.copy()
    puff_mesh_a.materials.clear()
    puff_mesh_a.materials.append(leaf_a)
    puff_mesh_b = puff_proto.data.copy()
    puff_mesh_b.materials.clear()
    puff_mesh_b.materials.append(leaf_b)
    bpy.data.objects.remove(puff_proto, do_unlink=True)

    for idx, ty in enumerate((0.6, 8.6, 16.6, 24.6, 32.6)):
        for side_i, tx in enumerate((-5.9, 5.9)):
            if cat_tree is not None:
                instantiate_glb_asset(
                    AssetPlacementSpec(
                        path=str(cat_tree),
                        name=f"Tree_{idx}_{side_i}",
                        target_height=4.8,
                        location=(tx, ty, 0.0),
                        rotation_deg=(0.0, 0.0, float((idx * 47 + side_i * 120) % 360)),
                        ground_z=0.0,
                    ),
                    style="roblox_3d",
                    proto_cache=proto_cache,
                )
            else:
                _build_branching_tree(f"Tree_{idx}_{side_i}", (tx, ty, 0.0), trunk_mat, puff_mesh_a if (idx + side_i) % 2 == 0 else puff_mesh_b, rng, end_frame, idx * 2 + side_i, scale_mult=1.22)

    for idx, ly in enumerate((3.2, 14.5, 26.0)):
        for side_i, lx in enumerate((-3.85, 3.85)):
            bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.085, depth=4.6, location=(lx, ly, 2.3))
            pole = bpy.context.active_object
            pole.name = f"LampPole_{idx}_{side_i}"
            _shade_smooth_auto(pole)
            pole.data.materials.append(pole_mat)
            arm_x = lx + (0.42 if lx < 0 else -0.42)
            _add_beveled_block(f"LampArm_{idx}_{side_i}", (arm_x, ly, 4.55), (0.85, 0.12, 0.12), pole_mat, bevel_width=0.01)
            bulb_x = lx + (0.82 if lx < 0 else -0.82)
            bpy.ops.mesh.primitive_uv_sphere_add(segments=14, ring_count=10, radius=0.22, location=(bulb_x, ly, 4.42))
            bulb = bpy.context.active_object
            bulb.name = f"LampBulb_{idx}_{side_i}"
            _shade_smooth_auto(bulb)
            bulb.data.materials.append(lamp_bulb)

    # 4. Clouds + Larger/Lower Twin Suns (drops empty sky from ~45% to ~20-25%!)
    cloud_group = bpy.data.objects.new("DayCloudsGroup", None)
    bpy.context.collection.objects.link(cloud_group)
    cloud_mat = create_soft_matte_pbr("PastelCloudMatte", (0.98, 0.90, 0.82, 1.0), roughness=0.95, specular=0.0, sss_weight=0.35, bump_type="micro", bump_strength=0.02, weather_amount=0.08)
    set_bsdf_input(cloud_mat.node_tree.nodes["Principled BSDF"], ("Emission Color", "Emission"), (1.0, 0.86, 0.72, 1.0))
    set_bsdf_input(cloud_mat.node_tree.nodes["Principled BSDF"], ("Emission Strength",), 0.28)
    for ci, (cx, cy, cz, s) in enumerate(((-9.2, 41.0, 14.2, 2.9), (9.0, 39.0, 14.8, 2.8), (-0.8, 45.0, 16.5, 2.5))):
        for puff_i, (dx, dy, dz, ps) in enumerate(((-1.6, 0.0, 0.0, 0.85), (0.0, -0.3, 0.45, 1.15), (1.7, 0.1, -0.1, 0.82))):
            bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=s * ps, location=(cx + dx * s * 0.55, cy + dy, cz + dz * s * 0.55))
            cl = bpy.context.active_object
            cl.name = f"Cloud_{ci}_{puff_i}"
            cl.scale = (1.28, 0.75, 0.82)
            _shade_smooth_auto(cl)
            _apply_noise_displace(cl, "CloudOrganicDisp", scale=1.35, strength=0.28, seed_offset=float(ci + puff_i))
            cl.visible_shadow = False
            cl.data.materials.append(cloud_mat)
            cl.parent = cloud_group
            _key_visibility(cl, day_ranges, end_frame=end_frame)
    cloud_group.location = (0.0, 0.0, 0.0)
    cloud_group.keyframe_insert(data_path="location", frame=1)
    cloud_group.location = (2.2, 0.0, 0.0)
    cloud_group.keyframe_insert(data_path="location", frame=max(2, end_frame))

    suns_group = bpy.data.objects.new("TwoSunsGroup", None)
    bpy.context.collection.objects.link(suns_group)
    sun_mat = create_glowing_sun_material("TwoSunOrbMat", (1.0, 0.70, 0.18, 1.0), strength=3.6)
    for sname, sx in (("TwoSunLeft", -5.8), ("TwoSunRight", 5.8)):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=20, radius=5.25, location=(sx, 45.0, 8.8))
        sun = bpy.context.active_object
        sun.name = sname
        _shade_smooth_auto(sun)
        sun.visible_shadow = False
        sun.data.materials.append(sun_mat)
        sun.parent = suns_group
        _key_visibility(sun, day_ranges, end_frame=end_frame)

    # 5. TWIST SEMI-TRUCK + MIDNIGHT STARS
    truck_rig = _build_twist_semi_truck(spec, start_loc=(0.0, 7.6, 0.0), twist_frame=twist_frame, end_frame=end_frame, fps=fps)
    for obj in [truck_rig["root"], *truck_rig["root"].children_recursive]:
        _key_visibility(obj, night_ranges, end_frame=end_frame)

    star_group = bpy.data.objects.new("MidnightStarsGroup", None)
    bpy.context.collection.objects.link(star_group)
    star_mat = create_emissive_material("MidnightStarMat", (0.94, 0.96, 1.0, 1.0), strength=3.8)
    for si in range(72):
        sx = rng.uniform(-28.0, 28.0)
        sy = rng.uniform(36.0, 54.0)
        sz = rng.uniform(4.5, 22.0)
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=rng.uniform(0.05, 0.12), location=(sx, sy, sz))
        st = bpy.context.active_object
        st.name = f"Star_{si}"
        st.visible_shadow = False
        st.data.materials.append(star_mat)
        st.parent = star_group
        _key_visibility(st, night_ranges, end_frame=end_frame)

    # 6. HERO CAST + LIFE LAYER + BEAT-SYNCED ACTING CUES + BLINK DECALS
    mayor_blinks = compute_blink_ranges(end_frame, fps, seed=1, avoid_ranges=((int(2.4 * fps), int(4.4 * fps)),))
    mayor_yawn_ranges = _subtract_ranges((1, end_frame + 2), mayor_blinks)
    mayor = _build_r6_town_character(
        name="Mayor", location=(-1.45, 0.95, 0.02), facing_deg=-15.0, spec=spec,
        skin_rgba=(0.95, 0.56, 0.34, 1.0), shirt_rgba=(0.08, 0.10, 0.24, 1.0),
        pants_rgba=(0.07, 0.09, 0.18, 1.0), hair_rgba=(0.90, 0.90, 0.92, 1.0),
        face_map={"yawn": (tex_dir / "face_mayor_yawn.png", mayor_yawn_ranges), "blink": (tex_dir / "face_mayor_blink.png", mayor_blinks)},
        end_frame=end_frame, hat_type="top_hat", hat_rgba=(0.07, 0.08, 0.12, 1.0),
        sash=True, sash_tex=tex_dir / "mayor_sash.png", right_arm_pitch_deg=32.0,
    )
    apply_character_life_layer(mayor, fps=fps, end_frame=end_frame, phase_offset=0.2, animate_arms=False, animate_head=False)
    # Mayor acting: raises right hand up near mouth during yawn (2.4-4.2s) & tilts head slightly back!
    _animate_rot_keys(mayor["arm_l"], [(0.0, (0, 0, -5)), (2.4, (6, 0, -6)), (3.4, (10, 0, -7)), (4.6, (0, 0, -5)), (10.0, (0, 0, -5))], fps)
    _animate_rot_keys(mayor["arm_r"], [(0.0, (-18, 0, 5)), (2.1, (-26, 0, 6)), (2.7, (-118, 16, -24)), (3.85, (-124, 18, -26)), (4.6, (-22, 0, 6)), (10.0, (-18, 0, 5))], fps)
    _animate_rot_keys(mayor["head_pivot"], [(0.0, (0, 0, 0)), (2.2, (2, 0, 0)), (2.85, (-12, 0, 4)), (3.9, (-14, 0, -3)), (4.6, (0, 0, 0)), (10.0, (0, 0, 0))], fps)

    max_blinks = compute_blink_ranges(end_frame, fps, seed=3, avoid_ranges=((twist_frame - 6, twist_frame + 18), (cry_frame - 4, end_frame)))
    max_det_ranges = _subtract_ranges((1, twist_frame - 1), max_blinks)
    max_kid = _build_r6_town_character(
        name="MaxKid", location=(0.92, -0.32, 0.0), facing_deg=14.0, spec=spec,
        skin_rgba=(0.95, 0.56, 0.34, 1.0), shirt_rgba=(0.92, 0.91, 0.89, 1.0),
        pants_rgba=(0.24, 0.36, 0.66, 1.0), hair_rgba=(0.38, 0.17, 0.07, 1.0),
        shirt_tex=tex_dir / "jersey_max_10.png", sleeve_rgba=(0.14, 0.36, 0.82, 1.0),
        collar_rgba=(0.14, 0.36, 0.82, 1.0),
        face_map={
            "determined": (tex_dir / "face_max_determined.png", max_det_ranges),
            "blink": (tex_dir / "face_max_blink.png", max_blinks),
            "shocked": (tex_dir / "face_max_shocked.png", [(twist_frame, cry_frame - 1)]),
            "crying": (tex_dir / "face_max_crying.png", [(cry_frame, end_frame + 2)]),
        },
        end_frame=end_frame, hat_type="baseball_cap", hat_rgba=(0.12, 0.36, 0.86, 1.0),
        right_arm_pitch_deg=48.0, left_arm_pitch_deg=22.0, is_sitting=True,
    )
    apply_character_life_layer(max_kid, fps=fps, end_frame=end_frame, phase_offset=1.4, animate_arms=False, animate_head=False, animate_torso_rot=False)
    # Max acting: gentle tap toward ball -> flinch/arms thrown wide at 6.6s -> slumped quivering cry at 8.2s!
    _animate_rot_keys(max_kid["arm_r"], [(0.0, (-44, 0, 5)), (2.5, (-52, 0, 6)), (4.9, (-46, 0, 5)), (5.4, (-62, 0, 10)), (6.5, (-46, 0, 5)), (6.72, (-124, 0, 32)), (7.4, (-110, 0, 26)), (8.2, (-26, 0, 12)), (10.0, (-24, 0, 10))], fps)
    _animate_rot_keys(max_kid["arm_l"], [(0.0, (-20, 0, -5)), (6.5, (-22, 0, -5)), (6.72, (-118, 0, -30)), (7.4, (-104, 0, -24)), (8.2, (-18, 0, -10)), (10.0, (-16, 0, -8))], fps)
    _animate_rot_keys(max_kid["head_pivot"], [(0.0, (2, 0, -8)), (4.8, (10, 0, -14)), (5.9, (6, 0, -10)), (6.65, (-14, 0, 0)), (7.3, (-10, 0, 4)), (8.2, (6, 4, 2)), (8.8, (9, -3, -2)), (9.4, (7, 4, 3)), (10.0, (8, -2, 0))], fps)
    _animate_rot_keys(max_kid["torso_pivot"], [(0.0, (0, 0, 0)), (6.5, (2, 0, 0)), (6.72, (-10, 0, 0)), (7.4, (-6, 0, 0)), (8.2, (7, 0, 0)), (10.0, (8, 0, 0))], fps)

    # Background NPCs with wave cycles & upward sky gazes (no frozen statues!)
    npc_specs = (
        (-4.1, 3.8, -58.0, (0.72, 0.36, 0.80, 1.0), (0.80, 0.34, 0.14, 1.0), "bun", 105.0),
        (-4.0, 9.2, -32.0, (0.14, 0.56, 0.54, 1.0), (0.28, 0.18, 0.12, 1.0), "none", 132.0),
        (4.1, 2.2, 52.0, (0.88, 0.54, 0.18, 1.0), (0.22, 0.16, 0.12, 1.0), "none", 92.0),
        (4.0, 7.6, 38.0, (0.82, 0.28, 0.44, 1.0), (0.88, 0.72, 0.30, 1.0), "bun", 118.0),
        (-4.2, 15.0, -45.0, (0.22, 0.48, 0.82, 1.0), (0.16, 0.14, 0.18, 1.0), "none", 65.0),
        (4.2, 13.8, 45.0, (0.28, 0.66, 0.36, 1.0), (0.48, 0.26, 0.14, 1.0), "bun", 88.0),
    )
    for ni, (nx, ny, nf, ncol, nhair, nhat, narm) in enumerate(npc_specs):
        if not is_clear_of_paths((nx, ny), clear_paths, radius=0.85):
            continue
        npc = _build_r6_town_character(
            name=f"TownNPC_{ni}", location=(nx, ny, 0.11), facing_deg=nf, spec=spec,
            skin_rgba=(0.94, 0.60, 0.38, 1.0), shirt_rgba=ncol, pants_rgba=(0.18, 0.20, 0.28, 1.0),
            hair_rgba=nhair, face_map={"neutral": (tex_dir / "face_npc_neutral.png", [(1, end_frame + 2)])},
            end_frame=end_frame, hat_type=nhat, right_arm_pitch_deg=narm, head_pitch_deg=-16.0,
        )
        if cat_hair is not None and ni % 2 == 0:
            attach_head_accessory_glb(npc["head_pivot"], cat_hair, style="roblox_3d")
        apply_character_life_layer(npc, fps=fps, end_frame=end_frame, phase_offset=ni * 0.9, breath_amp=0.018, sway_deg=2.2, arm_sway_deg=11.0)

    # 7. Matte Stitched Baseball & Fuzzy Red Slipper
    ball_mat = create_textured_matte_pbr("HeroBaseballMat", tex_dir / "baseball_tex.png", (0.94, 0.92, 0.88, 1.0), roughness=0.72, specular=0.18, bump_strength=0.10)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=28, ring_count=18, radius=0.115, location=(1.32, -0.96, 0.115))
    ball = bpy.context.active_object
    ball.name = "HeroBaseball"
    _shade_smooth_auto(ball)
    ball.data.materials.append(ball_mat)

    slipper_red = create_soft_matte_pbr("SlipperRed", (0.82, 0.18, 0.14, 1.0), roughness=0.88, specular=0.08, bump_type="fabric", bump_strength=0.12)
    slipper_fluff = create_soft_matte_pbr("SlipperFluff", (0.94, 0.92, 0.88, 1.0), roughness=0.95, specular=0.04, bump_type="grass", bump_strength=0.18)
    slipper = bpy.data.objects.new("DadSlipper", None)
    slipper.location = (-0.52, -1.05, 0.03)
    slipper.rotation_euler = (0.0, 0.0, math.radians(24.0))
    bpy.context.collection.objects.link(slipper)
    _add_beveled_block("SlipperSole", (0.0, 0.0, 0.015), (0.20, 0.42, 0.045), slipper_red, parent=slipper, bevel_width=0.015)
    _add_beveled_block("SlipperTop", (0.0, -0.07, 0.068), (0.19, 0.24, 0.085), slipper_red, parent=slipper, bevel_width=0.03)
    _add_beveled_block("SlipperCuff", (0.0, 0.04, 0.095), (0.21, 0.07, 0.07), slipper_fluff, parent=slipper, bevel_width=0.028)
    for obj in [slipper, *slipper.children_recursive]:
        _key_visibility(obj, night_ranges, end_frame=end_frame)

    return {
        "Mayor": mayor["root"],
        "MaxKid": max_kid["root"],
        "HeroBaseball": ball,
        "DadSlipper": slipper,
        "TwoSunsGroup": suns_group,
        "TwistSemiTruck": truck_rig["root"],
    }
