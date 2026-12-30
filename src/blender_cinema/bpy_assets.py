"""Reusable `.glb`/`.gltf`/`.fbx` character & prop loader with auto-scaling, grounding, NLA playback, and style adaptation."""

from __future__ import annotations

import math
import pathlib
from typing import Any

import bmesh
import bpy
from mathutils import Vector

from .bpy_materials import _new_principled_material, create_stylized_diffuse_material, set_bsdf_input
from .bpy_retro import create_retro_pixel_material, shade_flat
from .config import ActionClipSpec, AssetPlacementSpec, ExpressionCueSpec, LookCueSpec, StylePreset


EXPRESSION_SHAPEKEY_WEIGHTS: dict[str, dict[str, float]] = {
    "neutral": {
        "browinnerup": 0.0,
        "browdownleft": 0.0,
        "browdownright": 0.0,
        "eyewideleft": 0.0,
        "eyewideright": 0.0,
        "eyesquintleft": 0.0,
        "eyesquintright": 0.0,
        "mouthsmile": 0.0,
        "mouthfrown": 0.0,
    },
    "curious": {
        "browinnerup": 0.65,
        "browdownleft": 0.0,
        "browdownright": 0.0,
        "eyewideleft": 0.35,
        "eyewideright": 0.35,
        "mouthsmile": 0.15,
        "mouthfrown": 0.0,
    },
    "stern": {
        "browinnerup": 0.0,
        "browdownleft": 0.80,
        "browdownright": 0.80,
        "eyesquintleft": 0.35,
        "eyesquintright": 0.35,
        "mouthsmile": 0.0,
        "mouthfrown": 0.45,
    },
    "confident": {
        "browinnerup": 0.25,
        "browdownleft": 0.10,
        "browdownright": 0.10,
        "eyesquintleft": 0.25,
        "eyesquintright": 0.25,
        "mouthsmile": 0.55,
        "mouthfrown": 0.0,
    },
    "shocked": {
        "browinnerup": 0.95,
        "browdownleft": 0.0,
        "browdownright": 0.0,
        "eyewideleft": 0.90,
        "eyewideright": 0.90,
        "jawopen": 0.55,
        "mouthsmile": 0.0,
    },
    "smirk": {
        "browinnerup": 0.20,
        "browdownleft": 0.30,
        "browdownright": 0.0,
        "eyesquintleft": 0.20,
        "mouthsmile": 0.48,
        "mouthfrown": 0.0,
    },
}


def _normalize_euler_rotation(obj: Any) -> None:
    """Convert QUATERNION rotation mode to XYZ Euler so script/timeline rotations evaluate reliably."""
    if getattr(obj, "rotation_mode", None) == "QUATERNION":
        euler = obj.rotation_quaternion.to_euler("XYZ")
        obj.rotation_mode = "XYZ"
        obj.rotation_euler = euler


def _compute_world_bounds(mesh_objects: list[Any]) -> tuple[Vector, Vector]:
    """Compute world-space axis-aligned bounding box across evaluated mesh objects."""
    depsgraph = bpy.context.evaluated_depsgraph_get()
    mins = [math.inf, math.inf, math.inf]
    maxs = [-math.inf, -math.inf, -math.inf]
    found = False

    for obj in mesh_objects:
        eval_obj = obj.evaluated_get(depsgraph)
        if not getattr(eval_obj, "bound_box", None):
            continue
        mw = eval_obj.matrix_world
        for corner in eval_obj.bound_box:
            pt = mw @ Vector(corner)
            mins[0] = min(mins[0], pt.x)
            mins[1] = min(mins[1], pt.y)
            mins[2] = min(mins[2], pt.z)
            maxs[0] = max(maxs[0], pt.x)
            maxs[1] = max(maxs[1], pt.y)
            maxs[2] = max(maxs[2], pt.z)
            found = True

    if not found:
        return Vector((0.0, 0.0, 0.0)), Vector((0.0, 0.0, 1.0))
    return Vector(mins), Vector(maxs)


def _assign_action_slot(ad: Any, action: Any) -> None:
    if hasattr(ad, "action_slot") and ad.action_slot is None:
        suitable = getattr(ad, "action_suitable_slots", ())
        if suitable:
            ad.action_slot = suitable[0]
        elif hasattr(action, "slots") and len(action.slots) > 0:
            ad.action_slot = action.slots[0]


def _find_action_by_name(action_name: str, default_action: Any) -> Any:
    exact = bpy.data.actions.get(action_name)
    if exact is not None:
        return exact
    target_low = action_name.lower()
    for act in bpy.data.actions:
        if target_low in act.name.lower():
            return act
    return default_action


def _activate_and_loop_actions(
    imported_objs: list[Any],
    anim_start_frame: int,
    end_frame: int,
    loop_animation: bool,
    action_clips: tuple[ActionClipSpec, ...] = (),
    fps: int = 24,
) -> int:
    """Push imported Actions onto NLA tracks with Blender 5.x action_slot, multi-clip sequencing, and cross-fading."""
    animated_count = 0
    for obj in imported_objs:
        ad = getattr(obj, "animation_data", None)
        if ad is None:
            continue
        default_action = ad.action
        if default_action is None and not action_clips:
            continue

        if action_clips:
            track = ad.nla_tracks.new()
            track.name = f"Track_Multi_{obj.name}"
            placed = 0
            for clip in action_clips:
                act = _find_action_by_name(clip.action_name, default_action)
                if act is None:
                    continue
                if ad.action is None:
                    ad.action = act
                _assign_action_slot(ad, act)
                sf = max(1, int(round(clip.start_sec * fps)) + 1)
                ef = int(round(clip.end_sec * fps)) if clip.end_sec is not None else end_frame
                frame_span = max(1.0, act.frame_range[1] - act.frame_range[0])
                strip = track.strips.new(f"{clip.action_name}_{placed}", sf, act)
                if clip.loop and ef > sf:
                    strip.repeat = max(1.0, (ef - sf + 1) / frame_span)
                if clip.blend_frames > 0:
                    strip.blend_in = float(clip.blend_frames)
                    strip.blend_out = float(clip.blend_frames)
                placed += 1
            ad.action = None
            if placed > 0:
                animated_count += 1
            continue

        _assign_action_slot(ad, default_action)
        frame_span = max(1.0, default_action.frame_range[1] - default_action.frame_range[0])
        track = ad.nla_tracks.new()
        track.name = f"Track_{default_action.name}"
        strip = track.strips.new(default_action.name, anim_start_frame, default_action)
        if loop_animation and end_frame > anim_start_frame:
            strip.repeat = max(1.0, (end_frame - anim_start_frame + 1) / frame_span)
        ad.action = None
        animated_count += 1
    return animated_count


def _adapt_material_for_style(mat: Any, style: StylePreset) -> None:
    """Adapt an existing PBR material for stylized low-poly, PS2 faceted, or PS1 retro."""
    if mat is None or not getattr(mat, "use_nodes", False) or mat.node_tree is None:
        return
    nt = mat.node_tree

    for node in nt.nodes:
        if node.type == "TEX_IMAGE" and style == "ps1_retro":
            node.interpolation = "Closest"
        elif node.type == "BSDF_PRINCIPLED":
            if style in ("vibrant_lowpoly", "ps2_faceted"):
                set_bsdf_input(node, ("Roughness",), 0.70)
                set_bsdf_input(node, ("Specular IOR Level", "Specular"), 0.22)
            elif style == "ps1_retro":
                set_bsdf_input(node, ("Roughness",), 0.88)
                set_bsdf_input(node, ("Specular IOR Level", "Specular"), 0.14)
            elif style == "roblox_3d":
                set_bsdf_input(node, ("Roughness",), 0.26)
                set_bsdf_input(node, ("Specular IOR Level", "Specular"), 0.55)
                set_bsdf_input(node, ("Coat Weight", "Clearcoat"), 0.45)
                set_bsdf_input(node, ("Coat Roughness", "Clearcoat Roughness"), 0.14)


def _apply_style_to_meshes(
    mesh_objects: list[Any],
    style: StylePreset,
    spec: AssetPlacementSpec,
) -> None:
    """Apply mesh shading and material adaptation or override according to StylePreset."""
    override_mat = None
    if spec.material_mode == "override" and spec.override_rgba is not None:
        override_mat = create_stylized_diffuse_material(
            name=f"{spec.name}_OverrideMat",
            base_rgba=spec.override_rgba,
            roughness=0.82 if style == "ps1_retro" else 0.70,
        )

    seen_mats: set[Any] = set()
    for obj in mesh_objects:
        if style in ("vibrant_lowpoly", "ps1_retro", "ps2_faceted"):
            shade_flat(obj)

        if spec.decimate_ratio is not None and spec.decimate_ratio < 1.0:
            dec = obj.modifiers.new(name="PS2Decimate", type="DECIMATE")
            dec.decimate_type = "COLLAPSE"
            dec.ratio = spec.decimate_ratio

        if override_mat is not None:
            obj.data.materials.clear()
            obj.data.materials.append(override_mat)
            continue

        if spec.material_mode == "preserve" or style == "cycles_pbr":
            continue

        for slot in obj.material_slots:
            mat = slot.material
            if mat is not None and mat not in seen_mats:
                seen_mats.add(mat)
                _adapt_material_for_style(mat, style)


def apply_shirt_graphic_decal(mesh_objects: list[Any], image_path: str | pathlib.Path) -> int:
    """Attach a graphic print image texture onto torso/shirt materials of an imported asset."""
    img_path = pathlib.Path(image_path).resolve()
    if not img_path.exists():
        raise FileNotFoundError(f"Shirt graphic image not found: {img_path}")
    img = bpy.data.images.load(str(img_path), check_existing=True)

    updated = 0
    for obj in mesh_objects:
        for slot in obj.material_slots:
            mat = slot.material
            if mat is None or not getattr(mat, "use_nodes", False):
                continue
            lname = f"{obj.name}_{mat.name}".lower()
            if not any(k in lname for k in ("shirt", "top", "torso", "tee", "jacket", "coat", "body")):
                continue
            nt = mat.node_tree
            bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if bsdf is None:
                continue
            tex = nt.nodes.new("ShaderNodeTexImage")
            tex.location = (-360, 140)
            tex.image = img
            tex.extension = "CLIP"
            nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
            updated += 1
    return updated


def _add_character_accent_lights(
    name: str,
    center_xy: tuple[float, float],
    ground_z: float,
    height: float,
) -> list[Any]:
    """Add soft front-key and separation rim lights sized to the hero asset."""
    mid_z = ground_z + height * 0.62
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=(center_xy[0], center_xy[1], mid_z))
    aim = bpy.context.active_object
    aim.name = f"{name}_LightTarget"

    created: list[Any] = [aim]
    specs = (
        ("Key", (-1.8, -2.1, ground_z + height * 1.45), (1.0, 0.96, 0.90), 95.0, 1.4),
        ("Rim", (1.6, 1.9, ground_z + height * 1.35), (0.72, 0.88, 1.0), 140.0, 1.2),
    )
    for suffix, loc, color, energy, size in specs:
        ldata = bpy.data.lights.new(name=f"{name}_{suffix}Light", type="AREA")
        ldata.color = color
        ldata.energy = energy
        ldata.size = size
        lobj = bpy.data.objects.new(name=f"{name}_{suffix}Light", object_data=ldata)
        lobj.location = loc
        bpy.context.collection.objects.link(lobj)
        track = lobj.constraints.new(type="TRACK_TO")
        track.target = aim
        track.track_axis = "TRACK_NEGATIVE_Z"
        track.up_axis = "UP_Y"
        created.append(lobj)
    return created


def load_hero_or_prop(
    spec: AssetPlacementSpec,
    style: StylePreset = "cycles_pbr",
    start_frame: int = 1,
    end_frame: int = 150,
) -> dict[str, Any]:
    """Import a .glb/.gltf/.fbx asset, auto-scale, ground to z=ground_z, loop animations, and style it."""
    asset_path = pathlib.Path(spec.path).resolve()
    if not asset_path.exists():
        raise FileNotFoundError(f"Asset file not found: {asset_path}")

    before_objs = set(bpy.data.objects)
    suffix = asset_path.suffix.lower()
    if suffix in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=str(asset_path))
    elif suffix == ".fbx":
        bpy.ops.import_scene.fbx(filepath=str(asset_path))
    else:
        raise ValueError(f"Unsupported asset format {suffix!r}; expected .glb, .gltf, or .fbx")

    imported = [obj for obj in bpy.data.objects if obj not in before_objs]
    imported_set = set(imported)
    mesh_objects = [obj for obj in imported if obj.type == "MESH"]

    for obj in imported:
        _normalize_euler_rotation(obj)

    bpy.ops.object.empty_add(type="PLAIN_AXES", location=(0.0, 0.0, 0.0))
    root = bpy.context.active_object
    root.name = spec.name

    for obj in imported:
        if obj.parent is None or obj.parent not in imported_set:
            obj.parent = root

    # Apply requested yaw/pitch/roll rotation before bounds evaluation
    root.rotation_euler = tuple(math.radians(a) for a in spec.rotation_deg)
    bpy.context.view_layer.update()

    mins, maxs = _compute_world_bounds(mesh_objects)
    current_height = max(1e-4, maxs.z - mins.z)
    scale_factor = spec.target_height / current_height
    root.scale = (
        root.scale.x * scale_factor,
        root.scale.y * scale_factor,
        root.scale.z * scale_factor,
    )
    bpy.context.view_layer.update()

    # Ground lowest mesh point to spec.ground_z and center X/Y at spec.location
    mins_s, maxs_s = _compute_world_bounds(mesh_objects)
    center_x = 0.5 * (mins_s.x + maxs_s.x)
    center_y = 0.5 * (mins_s.y + maxs_s.y)
    root.location = (
        root.location.x + (spec.location[0] - center_x),
        root.location.y + (spec.location[1] - center_y),
        root.location.z + (spec.ground_z - mins_s.z),
    )
    bpy.context.view_layer.update()

    fps = bpy.context.scene.render.fps
    animated_count = _activate_and_loop_actions(
        imported,
        anim_start_frame=max(start_frame, spec.anim_start_frame),
        end_frame=end_frame,
        loop_animation=spec.loop_animation,
        action_clips=spec.action_clips,
        fps=fps,
    )
    _apply_style_to_meshes(mesh_objects, style=style, spec=spec)
    if spec.shirt_graphic_path:
        apply_shirt_graphic_decal(mesh_objects, spec.shirt_graphic_path)
    if spec.dialogue_beats or spec.expression_cues or mesh_objects:
        apply_dialogue_shape_keys(
            mesh_objects,
            spec.dialogue_beats,
            fps=fps,
            end_frame=end_frame,
            expression_cues=spec.expression_cues,
        )
    if spec.look_cues:
        apply_gaze_look_cues(root, spec.look_cues, fps=fps)

    accent_lights: list[Any] = []
    if spec.add_accent_lights:
        accent_lights = _add_character_accent_lights(
            spec.name,
            center_xy=(spec.location[0], spec.location[1]),
            ground_z=spec.ground_z,
            height=spec.target_height,
        )

    final_mins, final_maxs = _compute_world_bounds(mesh_objects)
    return {
        "root": root,
        "meshes": mesh_objects,
        "imported": imported,
        "animated_actions": animated_count,
        "accent_lights": accent_lights,
        "bounds": (tuple(final_mins), tuple(final_maxs)),
        "target_location": (
            spec.location[0],
            spec.location[1],
            spec.ground_z + spec.target_height * 0.55,
        ),
    }


def instantiate_glb_asset(
    spec: AssetPlacementSpec,
    style: StylePreset = "roblox_3d",
    proto_cache: dict[str, Any] | None = None,
    target_collection: Any | None = None,
) -> dict[str, Any]:
    """Place a static .glb/.gltf/.fbx via Collection Instancing for near-zero duplicate VRAM."""
    if spec.action_clips or spec.expression_cues or spec.dialogue_beats or spec.look_cues:
        raise ValueError(
            f"instantiate_glb_asset() only supports static props/buildings/foliage; "
            f"use load_hero_or_prop() for animated asset {spec.name!r}"
        )
    cache = proto_cache if proto_cache is not None else {}
    asset_path = pathlib.Path(spec.path).resolve()
    if not asset_path.exists():
        raise FileNotFoundError(f"Asset file not found: {asset_path}")

    cache_key = f"{asset_path}|{spec.target_height:.4f}|{style}|{spec.material_mode}"
    proto_col = cache.get(cache_key)
    if proto_col is None:
        proto_name = f"_PROTO_{asset_path.stem}"
        suffix_idx = 1
        while proto_name in bpy.data.collections:
            proto_name = f"_PROTO_{asset_path.stem}_{suffix_idx}"
            suffix_idx += 1
        proto_col = bpy.data.collections.new(proto_name)
        bpy.context.scene.collection.children.link(proto_col)
        # Keep collection hide_render=False so collection instances remain visible at render time;
        # hide the prototype exclusively via ViewLayer exclusion!
        proto_col.hide_render = False
        proto_col.hide_viewport = False

        before_objs = set(bpy.data.objects)
        suffix = asset_path.suffix.lower()
        if suffix in (".glb", ".gltf"):
            bpy.ops.import_scene.gltf(filepath=str(asset_path))
        elif suffix == ".fbx":
            bpy.ops.import_scene.fbx(filepath=str(asset_path))
        else:
            raise ValueError(f"Unsupported asset format {suffix!r}; expected .glb, .gltf, or .fbx")

        imported = [obj for obj in bpy.data.objects if obj not in before_objs]
        imported_set = set(imported)
        mesh_objects = [obj for obj in imported if obj.type == "MESH"]

        # Reject rigged/animated/shape-keyed hero assets from static Collection Instancing
        has_rig = any(obj.type == "ARMATURE" for obj in imported)
        has_anim = any(
            getattr(getattr(obj, "animation_data", None), "action", None) is not None for obj in imported
        )
        has_shapes = any(
            getattr(getattr(obj, "data", None), "shape_keys", None) is not None for obj in mesh_objects
        )
        if has_rig or has_anim or has_shapes:
            for obj in imported:
                bpy.data.objects.remove(obj, do_unlink=True)
            bpy.data.collections.remove(proto_col)
            raise ValueError(
                f"Asset {asset_path.name!r} is rigged/animated/shape-keyed; "
                f"use load_hero_or_prop() instead of static Collection Instancing"
            )

        proto_root = bpy.data.objects.new(f"{proto_name}_Root", None)
        proto_col.objects.link(proto_root)
        for obj in imported:
            _normalize_euler_rotation(obj)
            for col in list(obj.users_collection):
                col.objects.unlink(obj)
            proto_col.objects.link(obj)
            if obj.parent is None or obj.parent not in imported_set:
                obj.parent = proto_root

        bpy.context.view_layer.update()
        mins, maxs = _compute_world_bounds(mesh_objects)
        current_height = max(1e-4, maxs.z - mins.z)
        scale_factor = spec.target_height / current_height
        proto_root.scale = (scale_factor, scale_factor, scale_factor)
        bpy.context.view_layer.update()

        mins_s, maxs_s = _compute_world_bounds(mesh_objects)
        center_x = 0.5 * (mins_s.x + maxs_s.x)
        center_y = 0.5 * (mins_s.y + maxs_s.y)
        proto_root.location = (-center_x, -center_y, -mins_s.z)
        _apply_style_to_meshes(mesh_objects, style=style, spec=spec)
        bpy.context.view_layer.update()

        # Exclude prototype strictly on the ViewLayer (NOT hide_render!) so instances render cleanly
        layer_children = bpy.context.view_layer.layer_collection.children
        if proto_col.name in layer_children:
            layer_children[proto_col.name].exclude = True

        cache[cache_key] = proto_col

    inst = bpy.data.objects.new(spec.name, None)
    inst.instance_type = "COLLECTION"
    inst.instance_collection = proto_col
    inst.location = (spec.location[0], spec.location[1], spec.ground_z + spec.location[2])
    inst.rotation_euler = tuple(math.radians(a) for a in spec.rotation_deg)
    dest_col = target_collection if target_collection is not None else bpy.context.collection
    dest_col.objects.link(inst)
    return {"root": inst, "instance": inst, "proto_collection": proto_col, "cached_key": cache_key}


def attach_head_accessory_glb(
    head_pivot: Any,
    glb_path: str | pathlib.Path,
    style: StylePreset = "roblox_3d",
    scale_to_head_width: float = 0.46,
    z_offset: float = 0.22,
    name: str | None = None,
) -> dict[str, Any] | None:
    """Snap a sculpted .glb hair/cap/hat/glasses accessory onto a character's HeadPivot."""
    asset_path = pathlib.Path(glb_path).resolve()
    if not asset_path.exists():
        return None

    before_objs = set(bpy.data.objects)
    suffix = asset_path.suffix.lower()
    if suffix in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=str(asset_path))
    elif suffix == ".fbx":
        bpy.ops.import_scene.fbx(filepath=str(asset_path))
    else:
        raise ValueError(f"Unsupported accessory format {suffix!r}")

    imported = [obj for obj in bpy.data.objects if obj not in before_objs]
    imported_set = set(imported)
    mesh_objects = [obj for obj in imported if obj.type == "MESH"]
    if not mesh_objects:
        return None

    acc_root = bpy.data.objects.new(name or f"HeadAcc_{asset_path.stem}", None)
    bpy.context.collection.objects.link(acc_root)
    for obj in imported:
        _normalize_euler_rotation(obj)
        if obj.parent is None or obj.parent not in imported_set:
            obj.parent = acc_root

    bpy.context.view_layer.update()
    mins, maxs = _compute_world_bounds(mesh_objects)
    width = max(1e-4, maxs.x - mins.x)
    scale_factor = scale_to_head_width / width
    acc_root.scale = (scale_factor, scale_factor, scale_factor)
    bpy.context.view_layer.update()

    mins_s, maxs_s = _compute_world_bounds(mesh_objects)
    cx = 0.5 * (mins_s.x + maxs_s.x)
    cy = 0.5 * (mins_s.y + maxs_s.y)
    acc_root.parent = head_pivot
    acc_root.location = (-cx, -cy, z_offset - mins_s.z)

    dummy_spec = AssetPlacementSpec(path=str(asset_path), name=acc_root.name, target_height=max(0.1, maxs_s.z - mins_s.z))
    _apply_style_to_meshes(mesh_objects, style=style, spec=dummy_spec)
    return {"root": acc_root, "meshes": mesh_objects, "imported": imported}


def apply_dialogue_shape_keys(
    mesh_objects: list[Any],
    dialogue_beats: tuple[tuple[float, float], ...],
    fps: int = 24,
    end_frame: int = 150,
    expression_cues: tuple[ExpressionCueSpec, ...] = (),
) -> int:
    """Drive mouth/jaw, expression presets, and full-range eye blinks on imported GLB/FBX meshes."""
    mouth_names = ("jawopen", "mouthopen", "viseme_aa", "speak", "open")
    blink_names = ("eyeblinkleft", "eyeblinkright", "blink", "eyesclosed")
    keyed = 0

    for obj in mesh_objects:
        sk = getattr(obj.data, "shape_keys", None)
        if sk is None:
            continue
        for kb in sk.key_blocks:
            lname = kb.name.lower()
            if any(token in lname for token in mouth_names) and dialogue_beats:
                kb.value = 0.0
                kb.keyframe_insert(data_path="value", frame=1)
                for start_sec, end_sec in dialogue_beats:
                    sf = max(1, int(round(start_sec * fps)) + 1)
                    ef = max(sf + 2, int(round(end_sec * fps)))
                    kb.value = 0.0
                    kb.keyframe_insert(data_path="value", frame=max(1, sf - 1))
                    for step_f in range(sf, ef, 4):
                        kb.value = 0.65 if ((step_f - sf) // 4) % 2 == 0 else 0.15
                        kb.keyframe_insert(data_path="value", frame=step_f)
                    kb.value = 0.0
                    kb.keyframe_insert(data_path="value", frame=ef)
                keyed += 1
            elif any(token in lname for token in blink_names):
                for blink_f in range(36, max(end_frame, 37) + 1, 68):
                    kb.value = 0.0
                    kb.keyframe_insert(data_path="value", frame=blink_f - 2)
                    kb.value = 1.0
                    kb.keyframe_insert(data_path="value", frame=blink_f)
                    kb.value = 0.0
                    kb.keyframe_insert(data_path="value", frame=blink_f + 3)
                keyed += 1

            for cue in expression_cues:
                weights = EXPRESSION_SHAPEKEY_WEIGHTS.get(cue.expression, {})
                for key_sub, base_w in weights.items():
                    if key_sub in lname:
                        cf = max(1, int(round(cue.at_sec * fps)) + 1)
                        kb.value = max(0.0, min(1.0, base_w * cue.intensity))
                        kb.keyframe_insert(data_path="value", frame=cf)
                        keyed += 1
    return keyed


def apply_gaze_look_cues(
    head_or_root_obj: Any,
    look_cues: tuple[LookCueSpec, ...],
    fps: int = 24,
    eye_height_z: float = 1.35,
) -> None:
    """Smoothly rotate head/root toward world-space gaze targets in parent-local coordinates."""
    if not look_cues:
        return
    if hasattr(bpy.context, "view_layer") and hasattr(bpy.context.view_layer, "update"):
        bpy.context.view_layer.update()
    _normalize_euler_rotation(head_or_root_obj)
    base_rot = tuple(head_or_root_obj.rotation_euler)
    origin = (
        head_or_root_obj.matrix_world.translation.copy()
        if hasattr(head_or_root_obj, "matrix_world")
        else Vector((0.0, 0.0, 0.0))
    )
    inv_parent_rot = (
        head_or_root_obj.parent.matrix_world.to_3x3().inverted()
        if getattr(head_or_root_obj, "parent", None) is not None
        else None
    )

    for cue in look_cues:
        sf = max(1, int(round(cue.at_sec * fps)) + 1)
        df = max(2, int(round(cue.duration_sec * fps)))
        world_dir = Vector(
            (
                cue.target_xyz[0] - origin.x,
                cue.target_xyz[1] - origin.y,
                cue.target_xyz[2] - (origin.z if origin.z > 0.2 else eye_height_z),
            )
        )
        local_dir = (inv_parent_rot @ world_dir) if inv_parent_rot is not None else world_dir
        horiz = max(1e-4, math.hypot(local_dir.x, local_dir.y))

        if getattr(head_or_root_obj, "parent", None) is not None:
            yaw = max(-0.82, min(0.82, math.atan2(local_dir.x, -local_dir.y)))
        else:
            yaw = max(-0.55, min(0.55, math.atan2(local_dir.x, max(0.25, abs(local_dir.y))) * 0.45))
        pitch = max(-0.35, min(0.35, -math.atan2(local_dir.z, horiz)))

        head_or_root_obj.keyframe_insert(data_path="rotation_euler", frame=max(1, sf - 2))
        head_or_root_obj.rotation_euler = (base_rot[0] + pitch, base_rot[1], base_rot[2] + yaw)
        head_or_root_obj.keyframe_insert(data_path="rotation_euler", frame=sf + df)


def apply_procedural_expressions(
    char_rig: dict[str, Any],
    expression_cues: tuple[ExpressionCueSpec, ...],
    fps: int = 24,
) -> None:
    """Animate procedural brows and jaw on fallback PS2 characters across expression cues."""
    brows = char_rig.get("brows", ())
    jaw = char_rig.get("jaw")
    for cue in expression_cues:
        cf = max(1, int(round(cue.at_sec * fps)) + 1)
        intensity = cue.intensity
        for idx, brow in enumerate(brows):
            side = -1.0 if idx == 0 else 1.0
            if cue.expression == "curious":
                brow.rotation_euler = (0.0, side * math.radians(10.0 * intensity), 0.0)
            elif cue.expression == "stern":
                brow.rotation_euler = (0.0, side * math.radians(-16.0 * intensity), 0.0)
            elif cue.expression == "shocked":
                brow.rotation_euler = (0.0, side * math.radians(18.0 * intensity), 0.0)
            elif cue.expression == "smirk":
                brow.rotation_euler = (0.0, side * math.radians(12.0 * intensity if idx == 1 else -6.0 * intensity), 0.0)
            else:
                brow.rotation_euler = (0.0, side * math.radians(-6.0), 0.0)
            brow.keyframe_insert(data_path="rotation_euler", frame=cf)
        if jaw is not None and cue.expression == "shocked":
            jaw.rotation_euler = (math.radians(16.0 * intensity), 0.0, 0.0)
            jaw.keyframe_insert(data_path="rotation_euler", frame=cf)


def _create_bmesh_loft(
    name: str,
    rings: list[tuple[float, float, float, float]],
    segments: int,
    mat: Any,
    parent: Any,
    location: tuple[float, float, float] = (0.0, 0.0, 0.0),
    rot_deg: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> Any:
    """Create a sculpted faceted anatomical mesh by lofting elliptical rings `(z, y_off, rx, ry)`."""
    bm = bmesh.new()
    ring_verts: list[list[Any]] = []
    for z_val, y_off, rx, ry in rings:
        verts = []
        for s in range(segments):
            ang = (2.0 * math.pi * s) / segments
            verts.append(bm.verts.new((math.cos(ang) * rx, y_off + math.sin(ang) * ry, z_val)))
        ring_verts.append(verts)

    for r_idx in range(len(ring_verts) - 1):
        v_a = ring_verts[r_idx]
        v_b = ring_verts[r_idx + 1]
        for s in range(segments):
            s_next = (s + 1) % segments
            bm.faces.new((v_a[s], v_a[s_next], v_b[s_next], v_b[s]))

    bm.faces.new(list(reversed(ring_verts[0])))
    bm.faces.new(ring_verts[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.location = location
    obj.rotation_euler = tuple(math.radians(a) for a in rot_deg)
    shade_flat(obj)
    obj.data.materials.append(mat)
    obj.parent = parent
    return obj


def _create_streetwear_back_graphic_material(name: str, base_rgba: tuple[float, float, float, float]) -> Any:
    """Create a cream streetwear tee material with a crisp blue graphic emblem & text on the back."""
    w, h = 160, 160
    img_name = f"{name}_Print"
    existing = bpy.data.images.get(img_name)
    if existing is not None:
        bpy.data.images.remove(existing)
    img = bpy.data.images.new(name=img_name, width=w, height=h, alpha=False)
    pixels: list[float] = [base_rgba[0], base_rgba[1], base_rgba[2], 1.0] * (w * h)

    cobalt = (0.12, 0.34, 0.86)
    sky = (0.42, 0.72, 0.98)

    def _rect(x0: int, y0: int, x1: int, y1: int, rgb: tuple[float, float, float]) -> None:
        for yy in range(max(0, y0), min(h, y1)):
            for xx in range(max(0, x0), min(w, x1)):
                idx = (yy * w + xx) * 4
                pixels[idx : idx + 3] = rgb

    # Stylized monitor/emblem graphic on back (+Y side of torso UV/generated coords)
    _rect(46, 56, 114, 108, cobalt)
    _rect(52, 62, 108, 102, sky)
    _rect(64, 70, 96, 94, (0.94, 0.96, 1.0))
    _rect(44, 114, 116, 122, cobalt)
    _rect(52, 42, 108, 48, cobalt)
    img.pixels.foreach_set(pixels)
    img.pack()

    mat, nt, bsdf = _new_principled_material(name)
    set_bsdf_input(bsdf, ("Roughness",), 0.84)
    set_bsdf_input(bsdf, ("Specular IOR Level", "Specular"), 0.14)

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    tex_coord.location = (-780, 0)
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    sep.location = (-560, -140)
    gt = nt.nodes.new("ShaderNodeMath")
    gt.operation = "GREATER_THAN"
    gt.location = (-340, -140)
    gt.inputs[1].default_value = 0.56

    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.location = (-460, 120)
    tex.image = img
    tex.interpolation = "Closest"
    tex.projection = "FLAT"

    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.location = (-120, 60)
    mix.inputs[6].default_value = base_rgba

    # Map Generated X/Z into image XY on the +Y back panel
    comb = nt.nodes.new("ShaderNodeCombineXYZ")
    comb.location = (-600, 120)
    nt.links.new(tex_coord.outputs["Generated"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["X"], comb.inputs["X"])
    nt.links.new(sep.outputs["Z"], comb.inputs["Y"])
    nt.links.new(comb.outputs["Vector"], tex.inputs["Vector"])
    nt.links.new(sep.outputs["Y"], gt.inputs[0])
    nt.links.new(gt.outputs["Value"], mix.inputs[0])
    nt.links.new(tex.outputs["Color"], mix.inputs[7])
    nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
    return mat


def _create_pixel_eye_material(name: str, iris_rgb: tuple[float, float, float] = (0.18, 0.14, 0.10)) -> Any:
    """Create a 128x128 Closest-filtered eye texture with iris, pupil, and crisp white catchlight."""
    w, h = 128, 128
    img_name = f"{name}_Tex"
    existing = bpy.data.images.get(img_name)
    if existing is not None:
        bpy.data.images.remove(existing)
    img = bpy.data.images.new(name=img_name, width=w, height=h, alpha=False)
    pixels: list[float] = [0.94, 0.93, 0.91, 1.0] * (w * h)

    for y in range(h):
        for x in range(w):
            dx = (x - 64) / 64.0
            dy = (y - 64) / 64.0
            d2 = dx * dx + dy * dy
            idx = (y * w + x) * 4
            if d2 < 0.14:
                pixels[idx : idx + 3] = (0.04, 0.04, 0.05)
            elif d2 < 0.34:
                pixels[idx : idx + 3] = iris_rgb
            if (x - 76) ** 2 + (y - 78) ** 2 < 81:
                pixels[idx : idx + 3] = (1.0, 1.0, 1.0)

    img.pixels.foreach_set(pixels)
    img.pack()
    mat, nt, bsdf = _new_principled_material(name)
    set_bsdf_input(bsdf, ("Roughness",), 0.24)
    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    tex_coord.location = (-560, 0)
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    sep.location = (-380, 0)
    comb = nt.nodes.new("ShaderNodeCombineXYZ")
    comb.location = (-220, 0)
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.location = (-40, 40)
    tex.image = img
    tex.interpolation = "Closest"
    nt.links.new(tex_coord.outputs["Generated"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["X"], comb.inputs["X"])
    nt.links.new(sep.outputs["Z"], comb.inputs["Y"])
    nt.links.new(comb.outputs["Vector"], tex.inputs["Vector"])
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    return mat


def build_faceted_ps2_character(
    name: str,
    location: tuple[float, float, float],
    facing_deg: float = 0.0,
    posture: str = "seated",
    hair_style: str = "bun",
    has_glasses: bool = False,
    skin_rgba: tuple[float, float, float, float] = (0.76, 0.56, 0.44, 1.0),
    hair_rgba: tuple[float, float, float, float] = (0.10, 0.08, 0.07, 1.0),
    top_rgba: tuple[float, float, float, float] = (0.32, 0.34, 0.38, 1.0),
    bottom_rgba: tuple[float, float, float, float] = (0.14, 0.15, 0.18, 1.0),
    dialogue_beats: tuple[tuple[float, float], ...] = (),
    fps: int = 24,
    back_graphic: bool = False,
    end_frame: int = 240,
    expression_cues: tuple[ExpressionCueSpec, ...] = (),
    look_cues: tuple[LookCueSpec, ...] = (),
) -> dict[str, Any]:
    """Build a textured faceted PS2 narrative character with anatomical lofting, catchlight eyes, blinks, expressions, and gaze."""
    skin_dark = (skin_rgba[0] * 0.88, skin_rgba[1] * 0.85, skin_rgba[2] * 0.84, 1.0)
    skin_mat = create_retro_pixel_material(f"{name}_Skin", skin_dark, skin_rgba, pixel_res=128.0, noise_scale=6.5, roughness=0.66)
    hair_light = (min(1.0, hair_rgba[0] * 1.45 + 0.04), min(1.0, hair_rgba[1] * 1.35 + 0.03), min(1.0, hair_rgba[2] * 1.3 + 0.02), 1.0)
    hair_mat = create_retro_pixel_material(f"{name}_Hair", hair_rgba, hair_light, pixel_res=128.0, noise_scale=9.5, roughness=0.78)
    if back_graphic:
        top_mat = _create_streetwear_back_graphic_material(f"{name}_TopGraphic", top_rgba)
    else:
        top_dark = (top_rgba[0] * 0.84, top_rgba[1] * 0.84, top_rgba[2] * 0.86, 1.0)
        top_mat = create_retro_pixel_material(f"{name}_Top", top_dark, top_rgba, pixel_res=128.0, noise_scale=7.5, roughness=0.78)
    bottom_dark = (bottom_rgba[0] * 0.80, bottom_rgba[1] * 0.80, bottom_rgba[2] * 0.82, 1.0)
    bottom_mat = create_retro_pixel_material(f"{name}_Bottom", bottom_dark, bottom_rgba, pixel_res=128.0, noise_scale=7.0, roughness=0.82)
    eye_tex_mat = _create_pixel_eye_material(f"{name}_EyeTex")
    eye_white = create_stylized_diffuse_material(f"{name}_EyeWhite", (0.94, 0.94, 0.92, 1.0), roughness=0.35)
    metal_mat = create_stylized_diffuse_material(f"{name}_Metal", (0.76, 0.78, 0.82, 1.0), roughness=0.28, specular=0.65)
    lip_mat = create_stylized_diffuse_material(
        f"{name}_Lip",
        (skin_rgba[0] * 0.82, skin_rgba[1] * 0.68, skin_rgba[2] * 0.65, 1.0),
        roughness=0.58,
    )

    bpy.ops.object.empty_add(type="PLAIN_AXES", location=location)
    root = bpy.context.active_object
    root.name = name
    root.rotation_euler = (0.0, 0.0, math.radians(facing_deg))

    def _part(
        pname: str,
        ptype: str,
        loc: tuple[float, float, float],
        scale: tuple[float, float, float],
        mat: Any,
        parent: Any,
        rot_deg: tuple[float, float, float] = (0.0, 0.0, 0.0),
        verts: int = 8,
    ) -> Any:
        if ptype == "cube":
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
        elif ptype == "uv":
            bpy.ops.mesh.primitive_uv_sphere_add(segments=verts, ring_count=7, radius=0.5, location=loc)
        elif ptype == "ico":
            bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=0.5, location=loc)
        elif ptype == "cone":
            bpy.ops.mesh.primitive_cone_add(vertices=verts, radius1=0.5, radius2=0.04, depth=1.0, location=loc)
        else:
            bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=0.5, depth=1.0, location=loc)
        obj = bpy.context.active_object
        obj.name = f"{name}_{pname}"
        obj.scale = scale
        obj.rotation_euler = tuple(math.radians(a) for a in rot_deg)
        shade_flat(obj)
        obj.data.materials.append(mat)
        obj.parent = parent
        return obj

    pelvis_z = 0.56 if posture == "seated" else 0.88
    # Tapered anatomical legs + sneakers
    for side in (-1.0, 1.0):
        tag = "L" if side < 0 else "R"
        if posture == "seated":
            _create_bmesh_loft(
                f"{name}_Thigh_{tag}",
                [(0.0, 0.0, 0.085, 0.085), (-0.18, 0.0, 0.075, 0.075), (-0.36, 0.0, 0.062, 0.062)],
                8,
                bottom_mat,
                root,
                location=(side * 0.11, -0.02, pelvis_z - 0.03),
                rot_deg=(-90.0, 0.0, 0.0),
            )
            _create_bmesh_loft(
                f"{name}_Shin_{tag}",
                [(0.0, 0.0, 0.062, 0.062), (-0.22, 0.0, 0.056, 0.058), (-0.43, 0.0, 0.046, 0.048)],
                8,
                bottom_mat,
                root,
                location=(side * 0.11, -0.37, pelvis_z - 0.04),
            )
            _part(f"Shoe_{tag}", "cube", (side * 0.11, -0.41, 0.045), (0.11, 0.21, 0.08), eye_white, root)
        else:
            _create_bmesh_loft(
                f"{name}_Leg_{tag}",
                [(0.0, 0.0, 0.082, 0.082), (-0.40, 0.0, 0.066, 0.068), (-0.80, 0.0, 0.048, 0.050)],
                8,
                bottom_mat,
                root,
                location=(side * 0.11, 0.0, pelvis_z),
            )
            _part(f"Shoe_{tag}", "cube", (side * 0.11, -0.05, 0.045), (0.11, 0.22, 0.08), eye_white, root)

    # Upper body pivot (allows leaning forward onto pillow)
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=(0.0, 0.0, pelvis_z))
    torso_pivot = bpy.context.active_object
    torso_pivot.name = f"{name}_TorsoPivot"
    torso_pivot.parent = root

    # Sculpted anatomical torso (hips -> waist -> broad chest/shoulders -> collar)
    if back_graphic:
        torso_rings = [
            (0.0, 0.0, 0.19, 0.13),
            (0.16, 0.0, 0.18, 0.125),
            (0.40, -0.01, 0.225, 0.145),
            (0.51, 0.0, 0.18, 0.11),
            (0.55, 0.0, 0.085, 0.08),
        ]
    else:
        torso_rings = [
            (0.0, 0.0, 0.165, 0.115),
            (0.18, 0.0, 0.145, 0.10),
            (0.41, -0.01, 0.195, 0.125),
            (0.51, 0.0, 0.165, 0.105),
            (0.55, 0.0, 0.075, 0.075),
        ]
    _create_bmesh_loft(f"{name}_Torso", torso_rings, 10, top_mat, torso_pivot)
    _create_bmesh_loft(
        f"{name}_Neck",
        [(0.53, 0.0, 0.054, 0.054), (0.65, -0.01, 0.048, 0.048)],
        8,
        skin_mat,
        torso_pivot,
    )

    # Blazer collar lapels for formal character or crew-neck collar ring for streetwear
    if not back_graphic:
        for side in (-1.0, 1.0):
            _part(f"Lapel_{'L' if side < 0 else 'R'}", "cube", (side * 0.052, -0.092, 0.47), (0.036, 0.012, 0.14), top_mat, torso_pivot, rot_deg=(-8.0, side * 20.0, side * -8.0))
    else:
        _part("CrewCollar", "cyl", (0.0, -0.005, 0.545), (0.145, 0.145, 0.032), top_mat, torso_pivot, verts=10)

    # Articulated Tapered Arms (shoulder sleeve -> forearm -> sculpted hand!)
    arms: list[Any] = []
    for side in (-1.0, 1.0):
        tag = "L" if side < 0 else "R"
        shoulder_loc = (side * (0.21 if back_graphic else 0.19), 0.0, 0.45)
        upper_rot = (-28.0, 0.0, side * -10.0) if posture == "seated" else (0.0, 0.0, side * -12.0)
        upper = _create_bmesh_loft(
            f"{name}_UpperArm_{tag}",
            [(0.0, 0.0, 0.068 if back_graphic else 0.055, 0.068 if back_graphic else 0.055), (-0.24, 0.0, 0.046, 0.046)],
            8,
            top_mat,
            torso_pivot,
            location=shoulder_loc,
            rot_deg=upper_rot,
        )
        forearm = _create_bmesh_loft(
            f"{name}_Forearm_{tag}",
            [(0.0, 0.0, 0.042, 0.042), (-0.21, 0.0, 0.030, 0.030)],
            8,
            skin_mat,
            upper,
            location=(0.0, 0.0, -0.23),
            rot_deg=(-46.0 if posture == "seated" else -8.0, 0.0, 0.0),
        )
        _part(f"Hand_{tag}", "cube", (0.0, -0.01, -0.23), (0.052, 0.038, 0.078), skin_mat, forearm)
        arms.append(upper)

    # Sculpted Faceted Head + Cheekbones + Ears + Jaw + Eyes + Hair
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=(0.0, -0.01, 0.64))
    head_pivot = bpy.context.active_object
    head_pivot.name = f"{name}_HeadPivot"
    head_pivot.parent = torso_pivot

    skull_rings = [
        (0.01, -0.015, 0.062, 0.072),
        (0.06, -0.005, 0.088, 0.098),
        (0.13, 0.0, 0.098, 0.110),
        (0.20, 0.005, 0.092, 0.105),
        (0.25, 0.01, 0.060, 0.070),
    ]
    _create_bmesh_loft(f"{name}_Skull", skull_rings, 10, skin_mat, head_pivot)
    _part("Nose", "cone", (0.0, -0.100, 0.115), (0.026, 0.038, 0.042), skin_mat, head_pivot, rot_deg=(-80.0, 0.0, 0.0), verts=5)

    for side in (-1.0, 1.0):
        _part(f"Ear_{'L' if side < 0 else 'R'}", "cube", (side * 0.098, 0.01, 0.12), (0.022, 0.042, 0.056), skin_mat, head_pivot, rot_deg=(0.0, 0.0, side * 10.0))

    # Animated Jaw + Lip Strip (tucked flush into chin contour)
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=(0.0, -0.025, 0.048))
    jaw_pivot = bpy.context.active_object
    jaw_pivot.name = f"{name}_JawPivot"
    jaw_pivot.parent = head_pivot
    _part("Jaw", "cube", (0.0, -0.036, -0.010), (0.066, 0.058, 0.028), skin_mat, jaw_pivot)
    _part("LowerLip", "cube", (0.0, -0.064, 0.002), (0.044, 0.012, 0.010), lip_mat, jaw_pivot)

    if dialogue_beats:
        jaw_pivot.rotation_euler = (0.0, 0.0, 0.0)
        jaw_pivot.keyframe_insert(data_path="rotation_euler", frame=1)
        for start_sec, end_sec in dialogue_beats:
            sf = max(1, int(round(start_sec * fps)) + 1)
            ef = max(sf + 2, int(round(end_sec * fps)))
            jaw_pivot.rotation_euler = (0.0, 0.0, 0.0)
            jaw_pivot.keyframe_insert(data_path="rotation_euler", frame=max(1, sf - 1))
            for step_f in range(sf, ef, 3):
                angle = 13.0 if ((step_f - sf) // 3) % 2 == 0 else 3.0
                jaw_pivot.rotation_euler = (math.radians(angle), 0.0, 0.0)
                jaw_pivot.keyframe_insert(data_path="rotation_euler", frame=step_f)
            jaw_pivot.rotation_euler = (0.0, 0.0, 0.0)
            jaw_pivot.keyframe_insert(data_path="rotation_euler", frame=ef)

    brows: list[Any] = []
    eyelids: list[Any] = []
    for side in (-1.0, 1.0):
        tag = "L" if side < 0 else "R"
        _part(f"Eye_{tag}", "cube", (side * 0.038, -0.098, 0.142), (0.036, 0.016, 0.024), eye_tex_mat, head_pivot)
        lid = _part(f"Eyelid_{tag}", "cube", (side * 0.038, -0.100, 0.153), (0.038, 0.020, 0.004), skin_mat, head_pivot)
        eyelids.append(lid)
        brow = _part(f"Brow_{tag}", "cube", (side * 0.040, -0.101, 0.166), (0.044, 0.016, 0.010), hair_mat, head_pivot, rot_deg=(0.0, side * -6.0, 0.0))
        brows.append(brow)

    # Full-range 3-frame eye blinks across 1..end_frame
    for lid in eyelids:
        lid.scale = (0.038, 0.020, 0.004)
        lid.keyframe_insert(data_path="scale", frame=1)
        for blink_f in range(36, max(end_frame, 37) + 1, 68):
            lid.scale = (0.038, 0.020, 0.004)
            lid.keyframe_insert(data_path="scale", frame=max(1, blink_f - 1))
            lid.scale = (0.038, 0.020, 0.026)
            lid.keyframe_insert(data_path="scale", frame=blink_f)
            lid.scale = (0.038, 0.020, 0.004)
            lid.keyframe_insert(data_path="scale", frame=blink_f + 2)

    if has_glasses:
        for side in (-1.0, 1.0):
            _part(f"GlassRim_{'L' if side < 0 else 'R'}", "cyl", (side * 0.040, -0.112, 0.142), (0.048, 0.008, 0.034), metal_mat, head_pivot, rot_deg=(90.0, 0.0, 0.0), verts=10)
        _part("GlassBridge", "cube", (0.0, -0.112, 0.145), (0.028, 0.008, 0.006), metal_mat, head_pivot)

    if hair_style == "bun":
        _create_bmesh_loft(
            f"{name}_HairCap",
            [(0.155, 0.01, 0.106, 0.116), (0.215, 0.014, 0.100, 0.110), (0.262, 0.018, 0.070, 0.078)],
            10,
            hair_mat,
            head_pivot,
        )
        _part("HairBun", "ico", (0.0, 0.118, 0.205), (0.095, 0.095, 0.095), hair_mat, head_pivot)
        _part("PearlNecklace", "cyl", (0.0, -0.008, 0.56), (0.125, 0.125, 0.022), eye_white, torso_pivot, verts=12)
    else:
        _create_bmesh_loft(
            f"{name}_HairCap",
            [(0.15, 0.01, 0.104, 0.114), (0.22, 0.015, 0.098, 0.108), (0.26, 0.02, 0.068, 0.075)],
            10,
            hair_mat,
            head_pivot,
        )
        # Layered spiky PS2 hair tufts framing forehead, sides, and crown
        spikes = (
            (-0.06, -0.09, 0.22, (-35.0, 16.0, 0.0)),
            (0.06, -0.09, 0.22, (-35.0, -16.0, 0.0)),
            (0.0, -0.08, 0.24, (-28.0, 0.0, 0.0)),
            (-0.10, -0.02, 0.21, (-8.0, 32.0, 0.0)),
            (0.10, -0.02, 0.21, (-8.0, -32.0, 0.0)),
            (-0.08, 0.06, 0.23, (26.0, 28.0, 0.0)),
            (0.08, 0.06, 0.23, (26.0, -28.0, 0.0)),
            (0.0, 0.10, 0.21, (48.0, 0.0, 0.0)),
            (0.0, 0.01, 0.27, (4.0, 0.0, 0.0)),
        )
        for idx, (sx, sy, sz, srot) in enumerate(spikes):
            _part(f"HairSpike_{idx}", "cone", (sx, sy, sz), (0.072, 0.072, 0.145), hair_mat, head_pivot, rot_deg=srot, verts=5)
        if back_graphic:
            _part("SilverChain", "cyl", (0.0, -0.01, 0.545), (0.155, 0.155, 0.014), metal_mat, torso_pivot, verts=12)

    rig = {
        "root": root,
        "torso": torso_pivot,
        "head": head_pivot,
        "jaw": jaw_pivot,
        "brows": tuple(brows),
        "eyelids": tuple(eyelids),
        "arms": tuple(arms),
        "target_location": (location[0], location[1], location[2] + pelvis_z + 0.62),
    }
    if expression_cues:
        apply_procedural_expressions(rig, expression_cues, fps=fps)
    if look_cues:
        apply_gaze_look_cues(head_pivot, look_cues, fps=fps)
    return rig


def apply_character_life_layer(
    rig: dict[str, Any],
    fps: int,
    end_frame: int,
    phase_offset: float = 0.0,
    breath_amp: float = 0.022,
    sway_deg: float = 1.8,
    head_drift_deg: float = 2.5,
    arm_sway_deg: float = 3.0,
    skip_breathing_ranges: tuple[tuple[int, int], ...] = (),
    animate_arms: bool = True,
    animate_head: bool = True,
    animate_torso_rot: bool = True,
) -> None:
    """Attach organic continuous breathing, weight shift, arm counter-sway, and micro head drift to an R6/R15 rig."""
    torso = rig.get("torso_pivot") or rig.get("torso")
    head = rig.get("head_pivot") or rig.get("head")
    arms_val = rig.get("arms")
    arm_l = rig.get("arm_l") or (arms_val.get("L") if isinstance(arms_val, dict) else (arms_val[0] if isinstance(arms_val, (list, tuple)) and len(arms_val) > 0 else None))
    arm_r = rig.get("arm_r") or (arms_val.get("R") if isinstance(arms_val, dict) else (arms_val[1] if isinstance(arms_val, (list, tuple)) and len(arms_val) > 1 else None))

    def _in_skip(frame: int) -> bool:
        return any(a <= frame <= b for a, b in skip_breathing_ranges)

    base_torso_scale = tuple(torso.scale) if torso is not None else (1.0, 1.0, 1.0)
    base_torso_rot = tuple(torso.rotation_euler) if torso is not None else (0.0, 0.0, 0.0)
    base_head_rot = tuple(head.rotation_euler) if head is not None else (0.0, 0.0, 0.0)
    base_al_rot = tuple(arm_l.rotation_euler) if arm_l is not None else (0.0, 0.0, 0.0)
    base_ar_rot = tuple(arm_r.rotation_euler) if arm_r is not None else (0.0, 0.0, 0.0)

    step = max(6, int(round(fps * 0.40)))
    frames = sorted(set(list(range(1, end_frame + 1, step)) + [end_frame]))
    for f in frames:
        if _in_skip(f):
            continue
        t_sec = (f - 1) / float(max(1, fps))
        cyc = math.sin(2.0 * math.pi * t_sec / 2.4 + phase_offset)
        cyc_slow = math.cos(2.0 * math.pi * t_sec / 3.8 + phase_offset * 0.7)
        if torso is not None:
            torso.scale = (
                base_torso_scale[0] * (1.0 - breath_amp * 0.25 * cyc),
                base_torso_scale[1] * (1.0 - breath_amp * 0.15 * cyc),
                base_torso_scale[2] * (1.0 + breath_amp * (0.5 + 0.5 * cyc)),
            )
            torso.keyframe_insert(data_path="scale", frame=f)
            if animate_torso_rot:
                torso.rotation_euler = (
                    base_torso_rot[0] + math.radians(sway_deg * cyc),
                    base_torso_rot[1] + math.radians(sway_deg * 0.55 * cyc_slow),
                    base_torso_rot[2],
                )
                torso.keyframe_insert(data_path="rotation_euler", frame=f)
        if head is not None and animate_head:
            head.rotation_euler = (
                base_head_rot[0] + math.radians(head_drift_deg * 0.65 * cyc),
                base_head_rot[1],
                base_head_rot[2] + math.radians(head_drift_deg * cyc_slow),
            )
            head.keyframe_insert(data_path="rotation_euler", frame=f)
        if arm_l is not None and animate_arms:
            arm_l.rotation_euler = (
                base_al_rot[0] + math.radians(arm_sway_deg * cyc_slow),
                base_al_rot[1],
                base_al_rot[2] - math.radians(abs(cyc) * 1.4),
            )
            arm_l.keyframe_insert(data_path="rotation_euler", frame=f)
        if arm_r is not None and animate_arms:
            arm_r.rotation_euler = (
                base_ar_rot[0] - math.radians(arm_sway_deg * cyc_slow),
                base_ar_rot[1],
                base_ar_rot[2] + math.radians(abs(cyc) * 1.4),
            )
            arm_r.keyframe_insert(data_path="rotation_euler", frame=f)


def compute_blink_ranges(
    end_frame: int,
    fps: int,
    seed: int = 0,
    avoid_ranges: tuple[tuple[int, int], ...] = (),
) -> list[tuple[int, int]]:
    """Return staggered 3-frame blink intervals every ~2.6-3.4s avoiding dramatic impact frames."""
    ranges: list[tuple[int, int]] = []
    cur = int(round(fps * (1.2 + (seed % 5) * 0.35)))
    idx = 0
    while cur + 3 < end_frame:
        if not any(a - 4 <= cur <= b + 4 for a, b in avoid_ranges):
            ranges.append((cur, cur + 2))
        gap_s = 2.6 + ((seed * 3 + idx * 7) % 9) * 0.1
        cur += max(24, int(round(fps * gap_s)))
        idx += 1
    return ranges
