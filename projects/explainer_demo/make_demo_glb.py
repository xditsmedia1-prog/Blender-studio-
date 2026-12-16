"""Generate a lightweight animated character .glb fixture (`assets/demo_bot.glb`) via Blender."""

from __future__ import annotations

import math
import pathlib
import sys

import bpy

ROOT = pathlib.Path(__file__).resolve().parents[2]
SRC_ROOT = str(ROOT / "src")
if SRC_ROOT not in sys.path:
    sys.path.insert(0, SRC_ROOT)

from blender_cinema.bpy_materials import create_emissive_material, create_stylized_diffuse_material


def clear_scene() -> None:
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)


def build_and_export_demo_bot(out_glb: pathlib.Path) -> None:
    clear_scene()
    out_glb.parent.mkdir(parents=True, exist_ok=True)

    body_mat = create_stylized_diffuse_material("BotCobaltShell", (0.16, 0.44, 0.92, 1.0), roughness=0.45)
    trim_mat = create_stylized_diffuse_material("BotCoralAccent", (0.96, 0.42, 0.28, 1.0), roughness=0.55)
    visor_mat = create_emissive_material("BotCyanVisor", (0.22, 0.92, 1.0, 1.0), strength=2.2)

    bpy.ops.object.empty_add(type="PLAIN_AXES", location=(0.0, 0.0, 0.0))
    bot_root = bpy.context.active_object
    bot_root.name = "DemoBotRoot"

    # Torso, Head, Visor, Feet (intentional offset Z to test auto-grounding)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, 1.45))
    torso = bpy.context.active_object
    torso.name = "BotTorso"
    torso.scale = (0.58, 0.36, 0.72)
    torso.data.materials.append(body_mat)
    torso.parent = bot_root

    for side in (-0.18, 0.18):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(side, 0.0, 0.72))
        leg = bpy.context.active_object
        leg.name = f"BotLeg_{'L' if side < 0 else 'R'}"
        leg.scale = (0.18, 0.20, 0.68)
        leg.data.materials.append(trim_mat)
        leg.parent = bot_root

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, 2.08))
    head = bpy.context.active_object
    head.name = "BotHead"
    head.scale = (0.48, 0.42, 0.44)
    head.data.materials.append(body_mat)
    head.parent = bot_root

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, -0.21, 2.10))
    visor = bpy.context.active_object
    visor.name = "BotVisor"
    visor.scale = (0.34, 0.04, 0.14)
    visor.data.materials.append(visor_mat)
    visor.parent = bot_root

    # Animated waving right arm
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.44, 0.0, 1.52))
    arm_r = bpy.context.active_object
    arm_r.name = "BotArmRight"
    arm_r.scale = (0.16, 0.16, 0.56)
    arm_r.data.materials.append(trim_mat)
    arm_r.parent = bot_root

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-0.44, 0.0, 1.44))
    arm_l = bpy.context.active_object
    arm_l.name = "BotArmLeft"
    arm_l.scale = (0.16, 0.16, 0.54)
    arm_l.data.materials.append(trim_mat)
    arm_l.parent = bot_root

    # Keyframe a 30-frame idle bounce + wave cycle
    scene = bpy.context.scene
    scene.frame_start = 1
    scene.frame_end = 30
    for f, z_off, arm_deg in ((1, 0.0, 15.0), (15, 0.08, 65.0), (30, 0.0, 15.0)):
        bot_root.location = (0.0, 0.0, z_off)
        bot_root.keyframe_insert(data_path="location", frame=f)
        arm_r.rotation_euler = (0.0, math.radians(-arm_deg), 0.0)
        arm_r.keyframe_insert(data_path="rotation_euler", frame=f)

    bpy.ops.export_scene.gltf(filepath=str(out_glb), export_format="GLB", export_animations=True)
    print(f"EXPORTED_DEMO_GLB path={out_glb}")


if __name__ == "__main__":
    build_and_export_demo_bot(ROOT / "assets" / "demo_bot.glb")
