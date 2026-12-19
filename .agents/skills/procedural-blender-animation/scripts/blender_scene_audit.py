"""Read-only audit of a .blend for delivery and quality gates (no rendering).

Run headless through `terminal` (autoexec off: the audited file's scripts and
Python drivers are never run; Python errors give exit 2, not a silent 0):
  "<blender>" --background --factory-startup --disable-autoexec "<scene.blend>" \
      --python-exit-code 2 --python blender_scene_audit.py -- \
      --report "<new_report.json>" [--expect-packed] [--expect-no-scripts] \
      [--expect-fps 24] [--expect-frames 120] [--expect-resolution 1920x1080] [--evaluated] \
      [--prominence 0.02]

Reports scene facts that gates depend on: Blender version, render settings,
frame range, colour management, external files of every kind Blender tracks
(images including UDIM tiles, volumes, sounds, fonts, movie clips, Alembic/USD
cache files, libraries, fluid and point-cache directories, Geometry Nodes disk
bakes and any other path from `bpy.utils.blend_paths`), text blocks, drivers on
every datablock (embedded node trees included), simulation cache state, camera,
lights, world environment, unmodified box/plane meshes (listing those whose
projected bounding box covers at least --prominence of the active camera frame
at the current frame) and texture-less flat materials.

Check statuses: PASS, FAIL, or UNVERIFIED when the audit cannot observe the
fact (an image/volume/clip/cache sequence of which only the stored frame path is
checked, a Geometry Nodes simulation or bake whose baked state this API does not
expose, an unknown cache schema). UNVERIFIED is never a PASS.
`--expect-*` options turn facts into checks; everything else is reported as
facts or advisories for a human decision. Missing external files always FAIL.
The audit never saves the file and never renders: it cannot judge how the image
looks.  Without a saved .blend on the command line the audit refuses to run.
Exit codes: 0 PASS, 1 FAIL or UNVERIFIED, 2 usage or runtime error (a
JSON object with status ERROR is printed, and written to --report when possible).
"""
import json
import math
import os
import re
import sys

import bpy
from mathutils import Vector


class UsageError(ValueError):
    pass


def _value(argv, i, flag):
    if i + 1 >= len(argv) or argv[i + 1].startswith('--'):
        raise UsageError(f'{flag} needs a value')
    return argv[i + 1]


def _float(flag, text, low=None, high=None, positive=False):
    try:
        v = float(text)
    except ValueError:
        raise UsageError(f'{flag} expects a number, got {text!r}') from None
    if not math.isfinite(v) or (positive and v <= 0) or (low is not None and v < low) or \
            (high is not None and v > high):
        raise UsageError(f'{flag} out of range: {text!r}')
    return v


def _positive_int(flag, text):
    try:
        v = int(text)
    except ValueError:
        raise UsageError(f'{flag} expects an integer, got {text!r}') from None
    if v <= 0:
        raise UsageError(f'{flag} must be > 0, got {v}')
    return v


def _args():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    opts = {'report': None, 'packed': False, 'no_scripts': False, 'fps': None, 'frames': None,
            'resolution': None, 'evaluated': False, 'screen_min': 0.02}
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == '--report':
            opts['report'] = _value(argv, i, a); i += 1
            if os.path.exists(opts['report']):
                raise UsageError(f'report exists, choose a new path: {opts["report"]}')
        elif a == '--expect-packed':
            opts['packed'] = True
        elif a == '--expect-no-scripts':
            opts['no_scripts'] = True
        elif a == '--expect-fps':
            opts['fps'] = _float(a, _value(argv, i, a), positive=True); i += 1
        elif a == '--expect-frames':
            opts['frames'] = _positive_int(a, _value(argv, i, a)); i += 1
        elif a == '--expect-resolution':
            m = re.fullmatch(r'(\d+)[xX](\d+)', _value(argv, i, a))
            if not m or int(m.group(1)) <= 0 or int(m.group(2)) <= 0:
                raise UsageError(f'{a} expects WIDTHxHEIGHT with positive integers, got {argv[i + 1]!r}')
            opts['resolution'] = (int(m.group(1)), int(m.group(2))); i += 1
        elif a == '--evaluated':
            opts['evaluated'] = True
        elif a == '--prominence':
            opts['screen_min'] = _float(a, _value(argv, i, a), low=0.0, high=1.0); i += 1
        else:
            raise UsageError(f'unknown argument {a!r}')
        i += 1
    return opts


# --- drivers -------------------------------------------------------------------------------

def _all_ids():
    """Every ID in bpy.data plus embedded node trees, each once (pointer-deduplicated)."""
    seen, out = set(), []

    def add(idb):
        if idb is None or not isinstance(idb, bpy.types.ID):
            return
        key = idb.as_pointer()
        if key not in seen:
            seen.add(key)
            out.append(idb)

    for attr in dir(bpy.data):
        if attr.startswith('_') or attr == 'all_ids':
            continue
        pool = getattr(bpy.data, attr, None)
        if not isinstance(pool, bpy.types.bpy_prop_collection):
            continue
        for idb in pool:
            if isinstance(idb, bpy.types.ID):
                add(idb)
                add(getattr(idb, 'node_tree', None))  # embedded: materials, worlds, lights, textures...
    return out


def _drivers():
    """Classify drivers without evaluating them: only the stored expression text is read."""
    total, python, simple, examples = 0, 0, 0, []
    for idb in _all_ids():
        ad = getattr(idb, 'animation_data', None)
        if ad is None:
            continue
        for fc in ad.drivers:
            total += 1
            drv = fc.driver
            if drv.type != 'SCRIPTED':
                continue
            # Missing attribute = cannot prove the expression avoids Python: count it as Python.
            if getattr(drv, 'is_simple_expression', False):
                simple += 1
                continue
            python += 1
            if len(examples) < 20:
                examples.append({'id_type': idb.bl_rna.identifier, 'id': idb.name_full,
                                 'data_path': fc.data_path, 'expression': drv.expression})
    return total, python, simple, examples


# --- external files ------------------------------------------------------------------------

def _norm(path):
    return os.path.normcase(os.path.normpath(os.path.abspath(path)))


def _bundled_roots():
    """Blender's own resource folders (e.g. bundled asset libraries), not the user's project."""
    roots = set()
    for kind in ('LOCAL', 'SYSTEM'):
        try:
            r = bpy.utils.resource_path(kind)
        except Exception:
            r = ''
        if r:
            roots.add(r)
    return [_norm(r) for r in roots if r]


def _point_caches(md):
    pc = getattr(md, 'point_cache', None)
    if pc is not None:
        yield pc
    if md.type == 'DYNAMIC_PAINT' and md.canvas_settings is not None:
        for surface in md.canvas_settings.canvas_surfaces:
            yield surface.point_cache


def _external_files():
    """Inventory of every file-backed dependency; `verified` False = only partly observable."""
    roots = _bundled_roots()
    entries, known = [], set()

    def add(cls, name, path, packed=False, required=True, verified=True, note=None, is_dir=False):
        if path:
            known.add(_norm(path))
        bundled = bool(path) and any(_norm(path).startswith(r + os.sep) for r in roots)
        exists = bool(path) and (os.path.isdir(path) if is_dir else os.path.exists(path))
        e = {'class': cls, 'name': name, 'path': path, 'packed': packed, 'bundled_with_blender': bundled,
             'exists': exists, 'required': required, 'verified': verified}
        if note:
            e['note'] = note
        entries.append(e)

    def abspath(fp, lib=None):
        return os.path.normpath(bpy.path.abspath(fp, library=lib)) if fp else ''

    for img in bpy.data.images:
        if img.type in ('RENDER_RESULT', 'COMPOSITING') or img.source in ('GENERATED', 'VIEWER'):
            continue
        packed = img.packed_file is not None or len(getattr(img, 'packed_files', ())) > 0
        path = abspath(img.filepath, img.library)
        if packed:
            add('image', img.name_full, path, packed=True)
        elif img.source == 'TILED' and ('<UDIM>' in path or '<UVTILE>' in path):
            known.add(_norm(path))
            for tile in img.tiles:
                n = tile.number
                tp = path.replace('<UDIM>', str(n)).replace(
                    '<UVTILE>', f'u{(n - 1001) % 10 + 1}_v{(n - 1001) // 10 + 1}')
                add('image', f'{img.name_full} tile {n}', tp)
        elif img.source in ('SEQUENCE', 'TILED'):
            add('image', img.name_full, path, verified=False,
                note=f'{img.source.lower()} image: only the stored path is checked, not every frame or tile')
        else:
            add('image', img.name_full, path)
    seq_note = 'sequence: only the stored frame path is checked, not every frame'
    for vol in bpy.data.volumes:
        add('volume', vol.name_full, abspath(vol.filepath, vol.library), packed=vol.packed_file is not None,
            verified=not vol.is_sequence, note=seq_note if vol.is_sequence else None)
    for snd in bpy.data.sounds:
        add('sound', snd.name_full, abspath(snd.filepath, snd.library), packed=snd.packed_file is not None)
    for font in bpy.data.fonts:
        if font.filepath == '<builtin>':
            continue
        add('font', font.name_full, abspath(font.filepath, font.library), packed=font.packed_file is not None)
    for clip in bpy.data.movieclips:
        seq = clip.source == 'SEQUENCE'
        add('movieclip', clip.name_full, abspath(clip.filepath, clip.library), verified=not seq,
            note=seq_note if seq else None)
    for cf in bpy.data.cache_files:
        add('cache_file', cf.name_full, abspath(cf.filepath, cf.library), verified=not cf.is_sequence,
            note=seq_note if cf.is_sequence else None)
    for lib in bpy.data.libraries:
        add('library', lib.name_full, abspath(lib.filepath), packed=lib.packed_file is not None)
    stem = os.path.splitext(os.path.basename(bpy.data.filepath))[0]
    for ob in bpy.data.objects:
        for md in ob.modifiers:
            for pc in _point_caches(md):
                if pc.use_external:
                    add('point_cache', f'{ob.name}/{md.name}', abspath(pc.filepath, ob.library),
                        required=pc.is_baked, is_dir=True)
                elif pc.use_disk_cache:
                    add('point_cache', f'{ob.name}/{md.name}', abspath('//blendcache_' + stem, ob.library),
                        required=pc.is_baked, is_dir=True)
            if md.type == 'FLUID' and md.fluid_type == 'DOMAIN':
                ds = md.domain_settings
                add('fluid_cache', f'{ob.name}/{md.name}', abspath(ds.cache_directory, ob.library),
                    required=bool(getattr(ds, 'has_cache_baked_any', True)), is_dir=True,
                    note='fluid caches always live on disk; they cannot be packed')
            if md.type == 'NODES':
                for bake in getattr(md, 'bakes', ()):
                    target = bake.bake_target if bake.bake_target != 'INHERIT' else md.bake_target
                    if target != 'DISK':
                        continue
                    d = bake.directory if bake.use_custom_path else md.bake_directory
                    add('geometry_nodes_bake', f'{ob.name}/{md.name}/{bake.bake_id}', abspath(d, ob.library),
                        verified=False, is_dir=True,
                        note='disk bake: whether it holds baked data is not exposed by this API')
        for ps in ob.particle_systems:
            pc = ps.point_cache
            if pc.use_external or pc.use_disk_cache:
                path = pc.filepath if pc.use_external else '//blendcache_' + stem
                add('point_cache', f'{ob.name}/{ps.name}', abspath(path, ob.library), required=pc.is_baked,
                    is_dir=True)
    for sc in bpy.data.scenes:
        rbw = sc.rigidbody_world
        pc = rbw.point_cache if rbw is not None else None
        if pc is not None and (pc.use_external or pc.use_disk_cache):
            path = pc.filepath if pc.use_external else '//blendcache_' + stem
            add('point_cache', f'{sc.name}/rigid_body_world', abspath(path), required=pc.is_baked, is_dir=True)
    # Anything else Blender itself tracks (sequencer strips, modifier caches, ...).
    for path in bpy.utils.blend_paths(absolute=True, packed=False, local=False):
        if _norm(path) in known:
            continue
        tokens = '#' in os.path.basename(path) or '<UDIM>' in path or '<UVTILE>' in path
        add('other', '', os.path.normpath(path), verified=not tokens,
            note='path tracked by Blender (bpy.utils.blend_paths)' + ('; frame/tile tokens not expanded'
                                                                     if tokens else ''))
    return entries


# --- simulation caches ---------------------------------------------------------------------

def _has_sim_nodes(tree, seen=None):
    seen = set() if seen is None else seen
    if tree is None or tree.as_pointer() in seen:
        return False
    seen.add(tree.as_pointer())
    for node in tree.nodes:
        if node.type in ('SIMULATION_OUTPUT', 'BAKE'):
            return True
        if getattr(node, 'node_tree', None) is not None and _has_sim_nodes(node.node_tree, seen):
            return True
    return False


def _pc_entry(where, kind, pc):
    return dict(where, modifier=kind, baked=bool(pc.is_baked), state='baked' if pc.is_baked else 'unbaked',
                frames=[pc.frame_start, pc.frame_end], disk=bool(pc.use_disk_cache))


def _caches():
    found = []
    for ob in bpy.data.objects:
        where = {'object': ob.name}
        for md in ob.modifiers:
            for pc in _point_caches(md):
                found.append(_pc_entry(where, md.type, pc))
            if md.type == 'FLUID' and md.fluid_type == 'DOMAIN':
                ds = md.domain_settings
                cdir = bpy.path.abspath(ds.cache_directory)
                files = sum(len(f) for _, _, f in os.walk(cdir)) if os.path.isdir(cdir) else 0
                e = dict(where, modifier='FLUID_DOMAIN', cache_type=ds.cache_type,
                         cache_directory_exists=os.path.isdir(cdir), cache_files_on_disk=files,
                         frames=[ds.cache_frame_start, ds.cache_frame_end])
                if not hasattr(ds, 'has_cache_baked_data'):
                    e['state'] = 'unknown'
                    e['note'] = 'this Blender API exposes no baked flag for fluid domains'
                elif ds.cache_type == 'REPLAY':
                    e['state'] = 'unbaked'
                    e['note'] = 'replay cache: simulated during playback, not a bake'
                else:
                    e['baked_data'] = bool(ds.has_cache_baked_data)
                    e['state'] = 'baked' if ds.has_cache_baked_data and files else 'unbaked'
                found.append(e)
            if md.type == 'NODES' and _has_sim_nodes(md.node_group):
                found.append(dict(where, modifier='NODES', node_group=md.node_group.name, state='unknown',
                                  bakes=[{'bake_id': b.bake_id, 'target': b.bake_target, 'mode': b.bake_mode}
                                         for b in getattr(md, 'bakes', ())],
                                  note='simulation/bake nodes: baked state not exposed by this API; not observed'))
        for ps in ob.particle_systems:
            if ps.settings.type == 'HAIR' and not ps.use_hair_dynamics:
                continue  # static hair has no simulation to bake
            found.append(_pc_entry(where, 'PARTICLES', ps.point_cache))
    for sc in bpy.data.scenes:
        rbw = sc.rigidbody_world
        if rbw is not None and rbw.point_cache is not None:
            found.append(_pc_entry({'scene': sc.name}, 'RIGID_BODY_WORLD', rbw.point_cache))
    return found


def _images():
    out = {'file_images': 0, 'packed': 0, 'external_present': [], 'external_missing': [], 'generated': 0}
    for img in bpy.data.images:
        if img.type in ('RENDER_RESULT', 'COMPOSITING'):
            continue
        if img.source == 'GENERATED':
            out['generated'] += 1
            continue
        out['file_images'] += 1
        if img.packed_file is not None:
            out['packed'] += 1
            continue
        path = bpy.path.abspath(img.filepath, library=img.library)
        (out['external_present'] if os.path.exists(path) else out['external_missing']).append(img.name)
    return out


def _screen_fraction(o, scene, cam):
    """Fraction of the camera frame covered by the object's projected bounding box (0 if unseen)."""
    from bpy_extras.object_utils import world_to_camera_view
    pts = [world_to_camera_view(scene, cam, o.matrix_world @ Vector(c)) for c in o.bound_box]
    front = [p for p in pts if p.z > 0]
    if not front:
        return 0.0
    if len(front) < len(pts):  # straddles the camera plane: treat as covering what it spans in front
        pass
    x0 = max(0.0, min(p.x for p in front)); x1 = min(1.0, max(p.x for p in front))
    y0 = max(0.0, min(p.y for p in front)); y1 = min(1.0, max(p.y for p in front))
    return max(0.0, x1 - x0) * max(0.0, y1 - y0)


def _geometry(evaluated, screen_min):
    sc = bpy.context.scene
    cam = sc.camera
    meshes = [o for o in bpy.data.objects if o.type == 'MESH' and not o.hide_render]
    boxes, planes, odd_scale = [], [], []
    for o in meshes:
        me = o.data
        if not o.modifiers and len(me.vertices) == 8 and len(me.polygons) == 6:
            boxes.append(o.name)
        elif not o.modifiers and len(me.vertices) == 4 and len(me.polygons) == 1:
            planes.append(o.name)
        s = o.scale
        if min(s) < 0 or max(abs(s[0] - s[1]), abs(s[1] - s[2])) > 1e-6:
            odd_scale.append(o.name)
    prominent = []
    if cam is not None:
        for n in boxes + planes:
            frac = _screen_fraction(bpy.data.objects[n], sc, cam)
            if frac >= screen_min:
                prominent.append((n, round(frac, 4)))
        prominent.sort(key=lambda t: -t[1])
    info = {'render_meshes': len(meshes), 'unique_mesh_data': len({o.data.name for o in meshes}),
            'unmodified_boxes': len(boxes), 'unmodified_planes': len(planes),
            'prominent_boxes_or_planes_in_active_camera': prominent[:20],
            'prominence_threshold_frame_fraction': screen_min, 'prominence_frame': sc.frame_current,
            'non_uniform_or_negative_scale': len(odd_scale)}
    if evaluated:
        dg = bpy.context.evaluated_depsgraph_get()
        tris = 0
        for inst in dg.object_instances:
            ob = inst.object
            if ob.type != 'MESH' or ob.original.hide_render:
                continue
            me = ob.to_mesh()
            me.calc_loop_triangles()
            tris += len(me.loop_triangles)
            ob.to_mesh_clear()
        info['evaluated_triangles_including_instances'] = tris
    return info


def _materials():
    flat, textured = [], 0
    for m in bpy.data.materials:
        if m.users == 0:
            continue
        nt = m.node_tree if getattr(m, 'use_nodes', True) else None
        if nt is None:
            flat.append(m.name); continue
        types = {n.type for n in nt.nodes}
        if 'TEX_IMAGE' in types:
            textured += 1
        if len(nt.links) <= 1 and not types & {'TEX_IMAGE', 'TEX_NOISE', 'TEX_VORONOI', 'TEX_WAVE',
                                                'TEX_MUSGRAVE', 'TEX_GRADIENT', 'TEX_BRICK', 'GROUP'}:
            flat.append(m.name)
    return {'used_materials': sum(1 for m in bpy.data.materials if m.users), 'with_image_textures': textured,
            'flat_single_bsdf': len(flat), 'flat_examples': flat[:10]}


def _audit(o):
    sc = bpy.context.scene
    r = sc.render
    fps = r.fps / r.fps_base
    frames = sc.frame_end - sc.frame_start + 1
    res = (int(r.resolution_x * r.resolution_percentage / 100), int(r.resolution_y * r.resolution_percentage / 100))
    render = {'engine': r.engine, 'resolution_set': [r.resolution_x, r.resolution_y],
              'resolution_percentage': r.resolution_percentage, 'output_resolution': list(res),
              'fps': fps, 'frame_start': sc.frame_start, 'frame_end': sc.frame_end, 'frames': frames,
              'motion_blur': r.use_motion_blur, 'film_transparent': r.film_transparent,
              'view_transform': sc.view_settings.view_transform, 'look': sc.view_settings.look,
              'exposure': sc.view_settings.exposure, 'use_simplify': r.use_simplify}
    if r.engine == 'CYCLES' and hasattr(sc, 'cycles'):
        cy = sc.cycles
        render['cycles'] = {k: getattr(cy, k, None) for k in ('samples', 'use_adaptive_sampling',
                            'adaptive_threshold', 'use_denoising', 'device', 'texture_limit_render')}
    drivers, scripted, simple, driver_examples = _drivers()
    world = sc.world
    env = []
    if world is not None and getattr(world, 'use_nodes', True) and world.node_tree:
        env = [n.image.name for n in world.node_tree.nodes if n.type == 'TEX_ENVIRONMENT' and n.image]
    cam = sc.camera
    external = _external_files()
    facts = {
        'blender_version': bpy.app.version_string, 'file': bpy.data.filepath, 'scene': sc.name,
        'python_autoexec_preference': bpy.context.preferences.filepaths.use_scripts_auto_execute,
        'render': render, 'images': _images(), 'external_files': external,
        'libraries': [bpy.path.abspath(lib.filepath) for lib in bpy.data.libraries],
        'text_blocks': [t.name for t in bpy.data.texts], 'drivers': drivers, 'scripted_drivers': scripted,
        'simple_expression_drivers': simple, 'python_driver_examples': driver_examples,
        'caches': _caches(), 'geometry': _geometry(o['evaluated'], o['screen_min']), 'materials': _materials(),
        'camera': {'active': cam.name if cam else None, 'lens_mm': cam.data.lens if cam and cam.type == 'CAMERA' else None,
                   'cameras_in_file': sum(1 for x in bpy.data.objects if x.type == 'CAMERA'),
                   'active_animated': bool(cam and cam.animation_data and cam.animation_data.action)},
        'lights': {t: sum(1 for x in bpy.data.lights if x.type == t) for t in ('POINT', 'SUN', 'SPOT', 'AREA')},
        'world_environment_images': env,
    }
    checks = []

    def check(name, status, detail):
        if status is True or status is False:
            status = 'PASS' if status else 'FAIL'
        checks.append({'check': name, 'status': status, 'detail': detail})

    def brief(e):
        out = {k: e[k] for k in ('class', 'name', 'path')}
        if 'note' in e:
            out['note'] = e['note']
        return out

    local = [e for e in external if not e['packed'] and not e['bundled_with_blender']]
    missing = [brief(e) for e in local if e['required'] and not e['exists']]
    unverified = [brief(e) for e in local if not e['verified'] and e['exists']]
    check('no_missing_external_files', 'FAIL' if missing else 'UNVERIFIED' if unverified else 'PASS',
          {'missing': missing, 'unverified': unverified, 'missing_images': facts['images']['external_missing']})
    if o['packed']:
        check('self_contained', not local,
              {'external_dependencies': [brief(e) for e in local],
               'external_images': facts['images']['external_present'], 'libraries': facts['libraries'],
               'note': 'packed images alone do not make a file self-contained; every class above is checked'})
    if o['no_scripts']:
        check('replays_without_scripts', not facts['text_blocks'] and scripted == 0,
              {'text_blocks': facts['text_blocks'], 'python_expression_drivers': scripted,
               'examples': driver_examples})
        unbaked = [c for c in facts['caches'] if c.get('state') == 'unbaked']
        unknown = [c for c in facts['caches'] if c.get('state') not in ('baked', 'unbaked')]
        check('simulation_caches_baked', 'FAIL' if unbaked else 'UNVERIFIED' if unknown else 'PASS',
              {'unbaked': unbaked, 'not_observed': unknown})
    if o['fps'] is not None:
        check('fps', abs(fps - o['fps']) < 1e-6, {'scene_fps': fps})
    if o['frames'] is not None:
        check('frame_count', frames == o['frames'], {'scene_frames': frames})
    if o['resolution'] is not None:
        check('output_resolution', tuple(res) == o['resolution'], {'output_resolution': list(res)})
    adv = []
    g = facts['geometry']
    if g['prominent_boxes_or_planes_in_active_camera']:
        names = ', '.join(n for n, _ in g['prominent_boxes_or_planes_in_active_camera'][:8])
        adv.append('unmodified boxes/planes cover >= {:.0%} of the active camera frame each (bounding box): confirm '
                   'each is an intended simple shape, ground/backdrop/volume, or a labelled proxy, not an '
                   'unfinished facade or prop: {}'.format(g['prominence_threshold_frame_fraction'], names))
    m = facts['materials']
    if m['used_materials'] and m['flat_single_bsdf'] / m['used_materials'] > 0.5:
        adv.append('over half of the used materials are a single untextured BSDF: confirm against the '
                   'surface criteria of the brief')
    statuses = {c['status'] for c in checks}
    status = 'FAIL' if 'FAIL' in statuses else 'UNVERIFIED' if 'UNVERIFIED' in statuses else 'PASS'
    return {'status': status, 'checks': checks, 'advisories': adv, 'facts': facts,
            'scope': 'file and settings facts only; no render, no visual judgement'}


def _error(message, report=None):
    payload = json.dumps({'status': 'ERROR', 'error': message,
                          'scope': 'the audit did not complete; nothing was checked'})
    if report and not os.path.exists(report):
        try:
            with open(report, 'x', encoding='utf-8') as stream:
                stream.write(payload + '\n')
        except OSError:
            pass
    print(payload)
    sys.stdout.flush()
    os._exit(2)


def main():
    report = None
    try:
        o = _args()
        report = o['report']
        if not bpy.data.filepath:
            raise UsageError('no saved .blend is loaded: pass the file before --python '
                             '(the factory startup scene is never audited)')
        result = _audit(o)
        payload = json.dumps(result, indent=2, default=str)
    except UsageError as exc:
        _error(f'usage: {exc}', report)
    except Exception as exc:  # fail closed: any crash is an ERROR with exit 2, never a silent 0
        _error(f'{type(exc).__name__}: {exc}', report)
    if report:
        try:
            with open(report, 'x', encoding='utf-8') as stream:
                stream.write(payload + '\n')
        except OSError as exc:
            _error(f'cannot write report: {type(exc).__name__}: {exc}')
    print(payload)
    sys.stdout.flush()
    os._exit(0 if result['status'] == 'PASS' else 1)


main()
