"""Neutral Blender contact exercise. Run with --background --factory-startup.

Creates one moving plate and a rigid block, no character or production assets.
Exports evaluated surface points/normals and vertex-to-plane clearances.
It is a contact-export smoke test, not a demonstration of animation quality.
"""
import argparse
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector


def export_case(plate, block, mode, frames):
    block.location = (0, 0, 0.05)
    block.rotation_euler = (0, 0, 0)
    if mode == 'sliding':
        block.location.x = 0.02
    elif mode == 'reversed':
        block.rotation_euler.x = math.pi
    elif mode == 'penetrating':
        block.location.z = 0.03
    rows = []
    for frame in frames:
        bpy.context.scene.frame_set(frame)
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        target = plate.evaluated_get(dg)
        hand = block.evaluated_get(dg)
        anchor = target.matrix_world @ Vector((0, 0, 0))
        target_normal = (target.matrix_world.to_3x3().inverted().transposed() @ Vector((0, 0, 1))).normalized()
        point = hand.matrix_world @ Vector((0, 0, -0.05))
        normal = (hand.matrix_world.to_3x3().inverted().transposed() @ Vector((0, 0, -1))).normalized()
        mesh = hand.to_mesh()
        try:
            clearance = min((hand.matrix_world @ v.co - anchor).dot(target_normal) for v in mesh.vertices)
        finally:
            hand.to_mesh_clear()
        rows.append({'frame': frame, 'active': True, 'contact_id': 'block_on_plate',
                     'point': list(point), 'anchor': list(anchor),
                     'normal': list(normal), 'expected_normal': list(-target_normal),
                     'min_clearance': clearance})
    return {
        'schema_version': 1, 'units': 'm', 'fps': 24,
        'position_tolerance': 0.002, 'angle_tolerance_degrees': 10,
        'penetration_tolerance': 0.001, 'require_clearance': True,
        'source': {'scene': 'neutral_contact.blend', 'mode': mode,
                   'geometry': 'evaluated rigid block vertices versus moving infinite plate plane',
                   'limitations': 'not arbitrary mesh-mesh collision, no fingers, no render'},
        'samples': rows,
    }


def main():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', type=Path, required=True)
    args = parser.parse_args(argv)
    folder = args.output_dir.resolve()
    if folder.exists():
        raise FileExistsError('Use a new exercise directory; no existing outputs are overwritten')
    folder.mkdir(parents=True)
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    scene = bpy.context.scene
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = 1.0
    scene.render.fps = 24
    scene.frame_start, scene.frame_end = 1, 9
    bpy.ops.mesh.primitive_plane_add(size=1)
    plate = bpy.context.object
    plate.name = 'ContactPlate'
    for frame, x, rx, ry in ((1, 0, 0, 0), (5, 0.1, 0.1, 0.08), (9, 0.2, 0.2, 0.15)):
        plate.location = (x, 0, 0)
        plate.rotation_euler = (rx, ry, 0)
        plate.keyframe_insert(data_path='location', frame=frame)
        plate.keyframe_insert(data_path='rotation_euler', frame=frame)
    bpy.ops.mesh.primitive_cube_add(size=0.1)
    block = bpy.context.object
    block.name = 'ContactBlock'
    block.parent = plate
    block.location = (0, 0, 0.05)
    frames = list(range(1, 10))
    summary = {'blender_version': bpy.app.version_string, 'frames': frames, 'cases': [],
               'purpose': 'evaluated neutral geometry contact audit; not a rendered quality benchmark'}
    for mode in ('baseline', 'sliding', 'reversed', 'penetrating'):
        data = export_case(plate, block, mode, frames)
        path = folder / (mode + '.json')
        path.write_text(json.dumps(data, indent=2, allow_nan=False), encoding='utf-8')
        summary['cases'].append({'mode': mode, 'track': path.name})
    block.location = (0, 0, 0.05)
    block.rotation_euler = (0, 0, 0)
    scene.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=str(folder / 'neutral_contact.blend'))
    (folder / 'exercise_manifest.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
    print('CONTACT_EXERCISE ' + json.dumps(summary))


if __name__ == '__main__':
    main()
