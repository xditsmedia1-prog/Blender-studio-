"""Re-applicable staging script (skeleton): cameras, shot markers and render timing from the shared timeline.

Run inside Blender on ANY version of the model that respects the frozen scene interface:

    blender model.blend --background --python staging_script.py -- --timeline timeline.json [--save out.blend]

Contract (see the three-d-mise-en-scene skill):
- Creates or replaces only objects inside the DIRECTING collection (cameras, rigs, light cues, FX helpers)
  and scene timing/render settings. It never edits geometry, materials or the objects it did not create.
- Idempotent: running it twice gives the same scene; running it on a newer look gives the same staging.
- Takes reference subject objects by their frozen interface names; it fails loudly when a name is missing.
- Fill TAKES with your camera designs (position, target, lens per screen time); the example values are
  placeholders to replace, not recommendations.
Requirements: Blender's bundled Python only (bpy, mathutils, argparse, json).
"""
import argparse
import json
import sys

import bpy
from mathutils import Vector

COLLECTION = 'DIRECTING'

# take name -> function(t_screen) -> (camera position, target position, lens_mm). Placeholders.
TAKES = {
    'wide_static': lambda t: ((0.0, -8.0, 1.5), (0.0, 0.0, 0.5), 35.0),
}
# Subject objects the staging aims at must exist under these frozen interface names.
REQUIRED_OBJECTS = ()


def args():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    parser = argparse.ArgumentParser(prog='staging_script.py')
    parser.add_argument('--timeline', required=True, help='shared timeline written by edl_check.py')
    parser.add_argument('--save', help='optional copy of the staged scene (absolute path)')
    return parser.parse_args(argv)


def directing_collection(scene):
    coll = bpy.data.collections.get(COLLECTION)
    if coll is None:
        coll = bpy.data.collections.new(COLLECTION)
        scene.collection.children.link(coll)
    for ob in list(coll.objects):   # idempotent: remove only what this script created
        bpy.data.objects.remove(ob, do_unlink=True)
    return coll


def aim(cam_ob, target):
    direction = Vector(target) - cam_ob.location
    cam_ob.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()


def main():
    opts = args()
    with open(opts.timeline, encoding='utf-8') as stream:
        tl = json.load(stream)
    scene = bpy.context.scene
    missing = [name for name in REQUIRED_OBJECTS if name not in bpy.data.objects]
    if missing:
        raise SystemExit(f'frozen scene interface broken, missing objects: {missing}')
    scene.render.fps = int(tl['fps'])
    scene.frame_start, scene.frame_end = tl['frame_start'], tl['frame_end']
    coll = directing_collection(scene)
    for marker in [m for m in scene.timeline_markers if m.name.startswith('DIR_')]:
        scene.timeline_markers.remove(marker)
    fps = float(tl['fps'])
    for shot in tl['shots']:
        take = TAKES.get(shot['take'])
        if take is None:
            if shot['take'] == 'black':
                continue
            raise SystemExit(f"take {shot['take']!r} of {shot['id']} is not defined in TAKES")
        data = bpy.data.cameras.new(f"DIR_{shot['id']}")
        cam = bpy.data.objects.new(f"DIR_{shot['id']}", data)
        coll.objects.link(cam)
        for frame in range(shot['frame_start'], shot['frame_end'] + 1):
            pos, target, lens = take((frame - 1) / fps)
            cam.location = pos
            aim(cam, target)
            data.lens = lens
            cam.keyframe_insert('location', frame=frame)
            cam.keyframe_insert('rotation_euler', frame=frame)
            data.keyframe_insert('lens', frame=frame)
        marker = scene.timeline_markers.new(f"DIR_{shot['id']}", frame=shot['frame_start'])
        marker.camera = cam   # camera switch at the cut
    # Light cues, FX helpers and per-shot render settings go here, created inside COLLECTION only.
    if opts.save:
        bpy.ops.wm.save_as_mainfile(filepath=opts.save, copy=True)
    print(f"staging applied: {len(tl['shots'])} shots, frames {tl['frame_start']}-{tl['frame_end']}")


main()
