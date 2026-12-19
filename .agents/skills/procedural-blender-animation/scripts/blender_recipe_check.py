"""Micro-fixture: verify the Blender API recipes cited by this suite on the local version.

Run headless (CPU only, nothing is rendered) through `terminal`:
  "<blender>" --background --factory-startup --disable-autoexec --python-exit-code 2 --python blender_recipe_check.py -- --workdir "<new_scratch_dir>"

It builds a throwaway scene in memory, writes only inside --workdir (which must
not exist yet), and prints one JSON report. Each recipe states the behaviour
the documentation relies on; the report says whether this Blender build
behaves that way. A FAIL means: re-read the official API docs for this version
before using the recipe, do not patch around it blindly.

Recipes:
  reparent_keep_world      parent assignment with matrix_parent_inverse keeps the world matrix
  naive_parent_moves       plain `child.parent = p` (no inverse) moves a child under a transformed parent
  world_to_camera_view     a point on the camera axis projects to (0.5, 0.5) with positive depth
  action_fcurves_access    a keyed object's F-curves are reached through the slot's channel bag; on
                           Blender 5.0+ `action.fcurves` is also asserted to be absent
  wind_effector            effector_add(type='WIND') creates an object whose field type is WIND, and a
                           bare empty from bpy.data.objects.new has no usable field (None or type NONE)
  cloth_bake_in_memory     a small cloth bakes with ptcache.bake_all and the cache reports is_baked
  simplify_properties      Simplify / culling / texture-limit properties exist under the expected names
  pack_copy_reopen         pack_all + save_as_mainfile(copy=True) gives a file that reopens with no
                           external image even after the source texture is deleted (checked by
                           blender_scene_audit.py in a separate Blender process)
  cloth_cache_after_reopen the in-memory cloth bake is still reported baked by that reopened audit
  audit_flags_missing_texture  the audit FAILs (exit 1) a copy whose texture was unpacked then deleted
Exit code: 0 if every recipe behaves as documented, 1 otherwise, 2 usage error.
"""
import json
import math
import os
import subprocess
import sys

import bpy
from mathutils import Matrix, Vector

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
if '--workdir' not in argv:
    print(json.dumps({'status': 'ERROR', 'error': '--workdir is required'}))
    sys.stdout.flush()
    os._exit(2)
WORK = os.path.abspath(argv[argv.index('--workdir') + 1])
if os.path.exists(WORK):
    print(json.dumps({'status': 'ERROR', 'error': f'workdir exists, choose a new one: {WORK}'}))
    sys.stdout.flush()
    os._exit(2)
os.makedirs(WORK)
HERE = os.path.dirname(os.path.abspath(__file__))
results = {}


def record(name, ok, **detail):
    results[name] = dict(status='PASS' if ok else 'FAIL', **detail)


def safe(name, fn):
    try:
        fn()
    except Exception as exc:  # report, never hide
        record(name, False, error=f'{type(exc).__name__}: {exc}')


sc = bpy.context.scene
for ob in list(bpy.data.objects):
    bpy.data.objects.remove(ob, do_unlink=True)
coll = sc.collection


def new_empty(name, matrix):
    ob = bpy.data.objects.new(name, None)
    coll.objects.link(ob)
    ob.matrix_world = matrix
    return ob


def mats_close(a, b, tol=1e-5):
    return max(abs(a[i][j] - b[i][j]) for i in range(4) for j in range(4)) < tol


P_MAT = Matrix.LocRotScale(Vector((1.0, -2.0, 0.5)), Matrix.Rotation(0.7, 3, 'Z').to_quaternion(),
                           Vector((1.5, 1.5, 1.5)))
C_MAT = Matrix.Translation((3.0, 1.0, 0.2))


def reparent():
    parent = new_empty('parent', P_MAT)
    child = new_empty('child_keep', C_MAT)
    bpy.context.view_layer.update()
    before = child.matrix_world.copy()
    child.parent = parent
    child.matrix_parent_inverse = parent.matrix_world.inverted()
    bpy.context.view_layer.update()
    record('reparent_keep_world', mats_close(before, child.matrix_world),
           recipe='child.parent = p; child.matrix_parent_inverse = p.matrix_world.inverted()')
    naive = new_empty('child_naive', C_MAT)
    bpy.context.view_layer.update()
    b2 = naive.matrix_world.copy()
    naive.parent = parent
    bpy.context.view_layer.update()
    record('naive_parent_moves', not mats_close(b2, naive.matrix_world),
           meaning='plain parent assignment changes the world transform under a transformed parent')


def projection():
    from bpy_extras.object_utils import world_to_camera_view
    cam_data = bpy.data.cameras.new('cam')
    cam = bpy.data.objects.new('cam', cam_data)
    coll.objects.link(cam)
    cam.location = (0.0, -10.0, 1.0)
    cam.rotation_euler = (math.radians(90), 0.0, 0.0)
    sc.camera = cam
    bpy.context.view_layer.update()
    co = world_to_camera_view(sc, cam, Vector((0.0, 0.0, 1.0)))
    ok = abs(co.x - 0.5) < 1e-4 and abs(co.y - 0.5) < 1e-4 and co.z > 0
    record('world_to_camera_view', ok, ndc=[round(co.x, 6), round(co.y, 6), round(co.z, 6)])


def fcurves():
    ob = new_empty('keyed', Matrix.Identity(4))
    ob.location = (0, 0, 0)
    ob.keyframe_insert('location', frame=1)
    ob.location = (1, 0, 0)
    ob.keyframe_insert('location', frame=10)
    ad = ob.animation_data
    act = ad.action
    legacy = None
    try:
        legacy = len(act.fcurves)
    except AttributeError:
        legacy = None
    layered = None
    try:
        from bpy_extras import anim_utils
        bag = anim_utils.action_get_channelbag_for_slot(act, ad.action_slot)
        layered = len(bag.fcurves) if bag is not None else None
    except (ImportError, AttributeError):
        layered = None
    # Documented claim: the channel bag path works; from 5.0 the legacy `action.fcurves` is gone.
    ok = layered == 3 and (legacy is None if bpy.app.version >= (5, 0, 0) else True)
    record('action_fcurves_access', ok,
           legacy_action_fcurves=legacy, channelbag_fcurves=layered,
           rule='test which access path exists on this version; do not chain `a or b` on collections')


def wind():
    bpy.ops.object.effector_add(type='WIND', location=(0, 0, 0))
    ob = bpy.context.active_object
    plain = bpy.data.objects.new('plain_empty', None)
    coll.objects.link(plain)
    plain_field = getattr(plain, 'field', None)
    bare_has_no_field = plain_field is None or plain_field.type == 'NONE'
    record('wind_effector', ob is not None and ob.field is not None and ob.field.type == 'WIND' and bare_has_no_field,
           plain_empty_field=None if plain_field is None else plain_field.type,
           meaning='create force fields with the operator; a bare empty has no usable WIND field')


def cloth():
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=6, y_subdivisions=6, size=1.0, location=(0, 0, 2))
    ob = bpy.context.active_object
    md = ob.modifiers.new('cloth', 'CLOTH')
    md.point_cache.frame_start = 1
    md.point_cache.frame_end = 12
    sc.frame_start, sc.frame_end = 1, 12
    bpy.context.view_layer.update()
    with bpy.context.temp_override(scene=sc):
        bpy.ops.ptcache.free_bake_all()
        bpy.ops.ptcache.bake_all(bake=True)
    sc.frame_set(1)
    z1 = (ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.vertices[0].co + Vector()).z
    sc.frame_set(12)
    dg = bpy.context.evaluated_depsgraph_get()
    z12 = ob.evaluated_get(dg).data.vertices[0].co.z
    record('cloth_bake_in_memory', md.point_cache.is_baked and z12 < z1 - 1e-3,
           is_baked=md.point_cache.is_baked, vertex0_local_z=[round(z1, 4), round(z12, 4)])


def simplify():
    names = {'render.use_simplify': hasattr(sc.render, 'use_simplify'),
             'render.simplify_subdivision_render': hasattr(sc.render, 'simplify_subdivision_render'),
             'cycles.texture_limit_render': hasattr(sc, 'cycles') and hasattr(sc.cycles, 'texture_limit_render'),
             'cycles.use_camera_cull': hasattr(sc, 'cycles') and hasattr(sc.cycles, 'use_camera_cull'),
             'cycles.use_distance_cull': hasattr(sc, 'cycles') and hasattr(sc.cycles, 'use_distance_cull')}
    record('simplify_properties', all(names.values()), properties=names)


def pack():
    tex_path = os.path.join(WORK, 'checker.png')
    img = bpy.data.images.new('checker_src', 16, 16)
    img.generated_type = 'UV_GRID'
    img.filepath_raw = tex_path
    img.file_format = 'PNG'
    img.save()
    loaded = bpy.data.images.load(tex_path)
    mat = bpy.data.materials.new('textured')
    if hasattr(mat, 'use_nodes'):
        mat.use_nodes = True
    node = mat.node_tree.nodes.new('ShaderNodeTexImage')
    node.image = loaded
    bpy.ops.mesh.primitive_cube_add(location=(5, 0, 0))
    bpy.context.active_object.data.materials.append(mat)
    bpy.data.images.remove(img)
    src = os.path.join(WORK, 'source.blend')
    packed = os.path.join(WORK, 'packed_copy.blend')
    bpy.ops.wm.save_as_mainfile(filepath=src)
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=packed, copy=True, compress=True)
    still_source = os.path.normcase(bpy.data.filepath) == os.path.normcase(src)
    os.remove(tex_path)
    report = os.path.join(WORK, 'packed_audit.json')
    audit = os.path.join(HERE, 'blender_scene_audit.py')
    proc = subprocess.run([bpy.app.binary_path, '--background', '--factory-startup', '--disable-autoexec', packed,
                           '--python-exit-code', '2', '--python', audit,
                           '--', '--report', report, '--expect-packed', '--expect-no-scripts'],
                          capture_output=True, text=True, timeout=300)
    data = json.load(open(report, encoding='utf-8')) if os.path.exists(report) else {}
    imgs = data.get('facts', {}).get('images', {})
    ok = (still_source and proc.returncode == 0 and data.get('status') == 'PASS'
          and imgs.get('packed', 0) >= 1 and not imgs.get('external_missing'))
    record('pack_copy_reopen', ok, current_file_unchanged_by_copy=still_source,
           reopen_exit_code=proc.returncode, audit_status=data.get('status'), images=imgs)
    cloth = [c for c in data.get('facts', {}).get('caches', []) if c.get('modifier') == 'CLOTH']
    record('cloth_cache_after_reopen', bool(cloth) and all(c.get('baked') is True for c in cloth),
           caches=cloth, meaning='an in-memory cloth bake saved in the .blend is still baked after reopen')
    broken = os.path.join(WORK, 'unpacked_missing.blend')
    bpy.ops.file.unpack_all(method='REMOVE')
    loaded.filepath = tex_path
    bpy.ops.wm.save_as_mainfile(filepath=broken, copy=True)
    report2 = os.path.join(WORK, 'missing_audit.json')
    proc2 = subprocess.run([bpy.app.binary_path, '--background', '--factory-startup', '--disable-autoexec', broken,
                            '--python-exit-code', '2', '--python', audit, '--', '--report', report2],
                           capture_output=True, text=True, timeout=300)
    data2 = json.load(open(report2, encoding='utf-8')) if os.path.exists(report2) else {}
    record('audit_flags_missing_texture', proc2.returncode == 1 and data2.get('status') == 'FAIL',
           exit_code=proc2.returncode, missing=data2.get('facts', {}).get('images', {}).get('external_missing'))


for name, fn in (('reparent_keep_world', reparent), ('world_to_camera_view', projection),
                 ('action_fcurves_access', fcurves), ('wind_effector', wind),
                 ('cloth_bake_in_memory', cloth), ('simplify_properties', simplify),
                 ('pack_copy_reopen', pack)):
    safe(name, fn)

status = 'PASS' if results and all(r['status'] == 'PASS' for r in results.values()) else 'FAIL'
print('RECIPE_REPORT ' + json.dumps({'status': status, 'blender_version': bpy.app.version_string,
                                     'workdir': WORK, 'rendered': False, 'recipes': results}, indent=2))
sys.stdout.flush()
os._exit(0 if status == 'PASS' else 1)
