"""Look at a motion capture before using it: render it as a stick figure (side + front ortho views, camera follows
the pelvis), every N frames -> <outdir>/side_000.png ... front_000.png (contiguous numbering, ready for ffmpeg tile).

  blender -b --python view_mocap_clip.py -- <clip.fbx|bvh|glb> <outdir_absolute> [step=2]
  ffmpeg -i <outdir>/side_%03d.png -vf "scale=240:240,tile=10x1" -frames:v 1 side_sheet.png

Bones are drawn as cylinders re-posed every frame from pose-bone head/tail (no bone parenting: robust to armature
scale / bone roll). Orange = Left*, blue = Right*, grey = centre. Skinned meshes are hidden.
Sizes scale with the skeleton's rest height; the side view looks across the dominant travel axis (X or Y).
Use an ABSOLUTE output dir: a relative render path does not resolve from an unsaved file."""
import bpy, sys, os, math
from mathutils import Vector, Matrix
a = sys.argv[sys.argv.index("--") + 1:]; clip, out = a[0], a[1]; step = int(a[2]) if len(a) > 2 else 2
bpy.ops.wm.read_factory_settings(use_empty=True)
ext = os.path.splitext(clip)[1].lower()
if ext == ".fbx": bpy.ops.import_scene.fbx(filepath=clip, automatic_bone_orientation=False)
elif ext == ".bvh": bpy.ops.import_anim.bvh(filepath=clip, update_scene_fps=True, update_scene_duration=True)
else: bpy.ops.import_scene.gltf(filepath=clip)
arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
for o in list(bpy.data.objects):
    if o.type == "MESH": o.hide_render = True
sc = bpy.context.scene; act = arm.animation_data.action; f0, f1 = map(int, act.frame_range)
# sizes are tuned for a ~1.8 m skeleton and scaled by the measured rest height (clips in cm or of small creatures)
_z = [(arm.matrix_world @ v).z for b in arm.data.bones for v in (b.head_local, b.tail_local)]
K = max(max(_z) - min(_z), 1e-3) / 1.8
hips = next((b for b in arm.pose.bones if b.name.lower().endswith(("hips", "pelvis"))), arm.pose.bones[0])
sc.frame_set(f0); _h0 = (arm.matrix_world @ hips.head).copy(); sc.frame_set(f1); _h1 = arm.matrix_world @ hips.head
TRAVEL_X = abs(_h1.x - _h0.x) > abs(_h1.y - _h0.y)     # side view looks across the travel axis (default: travel along Y)
mats = {}
def mat(col):
    k = str(col)
    if k not in mats: m = bpy.data.materials.new(k); m.diffuse_color = col; mats[k] = m
    return mats[k]
sticks = []
for b in arm.data.bones:
    if any(k in b.name for k in ("Thumb", "Index", "Middle", "Ring", "Pinky", "_End", "HeadTop")): continue
    r = K * (0.06 if ("Spine" in b.name or "Hips" in b.name or "pelvis" in b.name.lower()) else (0.07 if b.name.lower().endswith("head") else 0.025))
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=1, vertices=8, location=(0, 0, 0))
    c = bpy.context.object; c.data.transform(Matrix.Translation((0, 0, 0.5)))
    left = "Left" in b.name or b.name.endswith("_l"); right = "Right" in b.name or b.name.endswith("_r")
    col = (0.9, 0.35, 0.2, 1) if left else ((0.25, 0.45, 0.95, 1) if right else (0.85, 0.85, 0.85, 1))
    c.data.materials.append(mat(col)); sticks.append((c, b.name))
def pose_sticks():
    for c, n in sticks:
        pb = arm.pose.bones[n]; h = arm.matrix_world @ pb.head; t = arm.matrix_world @ pb.tail; d = t - h
        q = Vector((0, 0, 1)).rotation_difference(d.normalized())
        c.matrix_world = Matrix.Translation(h) @ q.to_matrix().to_4x4() @ Matrix.Diagonal((1, 1, max(d.length, 1e-4), 1))
bpy.ops.mesh.primitive_plane_add(size=40 * K); g = bpy.context.object; g.data.materials.append(mat((0.35, 0.37, 0.35, 1)))
for k in range(-20, 21):   # ground ticks every 0.5 m (x K) across the travel axis: travel and foot plants become readable
    loc = (k * 0.5 * K, 0, 0.001 * K) if TRAVEL_X else (0, k * 0.5 * K, 0.001 * K)
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc); t = bpy.context.object
    t.scale = (0.01 * K, 2 * K, 0.002 * K) if TRAVEL_X else (2 * K, 0.01 * K, 0.002 * K)
    t.data.materials.append(mat((0.1, 0.1, 0.1, 1)))
sc.render.engine = "BLENDER_WORKBENCH"; sc.display.shading.light = "STUDIO"; sc.display.shading.color_type = "MATERIAL"
sc.render.resolution_x, sc.render.resolution_y = 480, 480
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
cam.data.type = "ORTHO"; cam.data.ortho_scale = 2.6 * K
os.makedirs(out, exist_ok=True)
for view in ("side", "front"):
    n = 0
    for f in range(f0, f1 + 1, step):
        sc.frame_set(f); pose_sticks(); hp = arm.matrix_world @ hips.head
        across_y = (view == "side") != TRAVEL_X      # camera on +X looking along -X, else on -Y looking along +Y
        if across_y: cam.location = (hp.x + 6 * K, hp.y, 1.0 * K); cam.rotation_euler = (math.radians(90), 0, math.radians(90))
        else: cam.location = (hp.x, hp.y - 6 * K, 1.0 * K); cam.rotation_euler = (math.radians(90), 0, 0)
        sc.render.filepath = f"{out}/{view}_{n:03d}.png"; bpy.ops.render.render(write_still=True); n += 1
print("FRAMES", f0, f1)
