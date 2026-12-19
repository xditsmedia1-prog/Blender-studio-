"""Apply a gait_planner plan (walk / run / jump) to ANY control rig described by a JSON control map
(rigid / toy / no-knee characters, custom rigs). For rigs built by humanoid_control_rig.py use apply_gait_rig.py.

  blender -b --python apply_gait_controls.py -- <rig.blend> <out.blend> <walk|run|jump> --controls <map.json>
        [--frames 120] [--fps 24] [--set '{"step":0.9}'] [--preview <dir>]

Control map (bone names of the armature; 'l' = character's left):
{
  "armature": "RIG",                      # optional (first armature otherwise)
  "root": "CTRL_root", "body": "CTRL_body", "head": "CTRL_head",
  "foot": {"l": "...", "r": "..."},        # foot controls (pose matrix written in world space)
  "roll_prop": "roll",                    # custom prop on the foot control: >0 heel lifts on the ball, <0 toe up on the heel
  "pivots": {"l": {"heel": "...", "ball": "..."}, "r": {...}},   # bones whose HEAD is the ground pivot
  "hip": {"l": "...", "r": "..."},          # bones whose HEAD is the hip joint (follow the body)
  "ankle": {"l": "...", "r": "..."},        # bones whose HEAD is the ankle (follow the foot)
  "arms": {"l": ["upper", "lower", "hand"], "r": [...]},       # FK chain (optional)
  "overlap": ["antenna_or_tail_bone", ...], # optional: spring follow-through of the body motion
  "squash": true,                          # scale the body control with the bob (squash & stretch)
  "max_extension": 1.0,                    # leg length ratio never exceeded (no-knee stretchy legs: 1.0)
  "arm_out": 15                            # natural outward hang of the arms (deg)
}
Morphology is measured from the rest pose: leg = |hip - ankle|, heel / ball pivots, hip width, facing = heel -> ball.
Prints 'GAIT {...}'. Probe with locomotion_probes.py --controls <map.json> (add "foot_meshes" to the map)."""
import bpy, sys, os, json, math
from mathutils import Vector, Matrix
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gait_planner import Morph, plan, summary, spring

a = sys.argv[sys.argv.index("--") + 1:]
SRC, DST, KIND = a[0], a[1], a[2]
opt = {a[i]: a[i + 1] for i in range(3, len(a) - 1, 2)}
C = json.load(open(opt["--controls"])); N = int(opt.get("--frames", 120)); FPS = int(opt.get("--fps", 24))
OVR = json.loads(opt.get("--set", "{}"))
bpy.ops.wm.open_mainfile(filepath=SRC)
arm = bpy.data.objects[C["armature"]] if C.get("armature") else next(o for o in bpy.data.objects if o.type == "ARMATURE")
P = arm.pose.bones; B = arm.data.bones; AW = arm.matrix_world; AWi = AW.inverted(); vl = bpy.context.view_layer
if arm.animation_data: arm.animation_data.action = None
sc = bpy.context.scene; sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, N
RP = C.get("roll_prop", "roll")


def RW(n): return AW @ B[n].matrix_local
def CW(n): return AW @ P[n].matrix
def head_rest(n): return AW @ B[n].head_local
def upd(): arm.update_tag(); vl.update()
def setw(n, Mw): P[n].matrix = AWi @ Mw; upd()
def rot(axis, deg): return Matrix.Rotation(math.radians(deg), 4, axis)
def about(n, axis, deg, pivot=None):
    Mw = CW(n); pv = Mw.translation if pivot is None else pivot
    setw(n, Matrix.Translation(pv) @ rot(axis, deg) @ Matrix.Translation(-pv) @ Mw)


UP = Vector((0, 0, 1))
FWD = (head_rest(C["pivots"]["l"]["ball"]) - head_rest(C["pivots"]["l"]["heel"])); FWD.z = 0; FWD.normalize()
LAT = UP.cross(FWD).normalized()                  # character's left
if (head_rest(C["hip"]["l"]) - head_rest(C["hip"]["r"])).dot(LAT) < 0: LAT = -LAT    # trust the l/r labels
def comp(v): return Vector((v.dot(LAT), v.dot(FWD), v.dot(UP)))
def vec(c): return LAT * c[0] + FWD * c[1] + UP * c[2]
ank = {s: head_rest(C["ankle"][s]) for s in "lr"}; hip = {s: head_rest(C["hip"][s]) for s in "lr"}
leg = (hip["l"] - ank["l"]).length
ground = min(head_rest(C["pivots"][s][k]).z for s in "lr" for k in ("heel", "ball"))
heel = comp(head_rest(C["pivots"]["l"]["heel"]) - ank["l"]); ball = comp(head_rest(C["pivots"]["l"]["ball"]) - ank["l"])
morph = Morph(leg, abs((hip["l"] - hip["r"]).dot(LAT)) / 2, ank["l"].z - ground, (heel[1], heel[2]), (ball[1], ball[2]),
              hip_h=(hip["l"] - ank["l"]).dot(UP))
p = plan(KIND, morph, N + 1, FPS, OVR, max_extension=C.get("max_extension"))
print("GAIT", json.dumps({**summary(p), "leg": round(leg, 4)}))

ctrls = [C["root"], C["body"], C.get("head")] + [C["foot"][s] for s in "lr"] + [b for s in "lr" for b in C.get("arms", {}).get(s, [])] + C.get("overlap", [])
ctrls = [c for c in ctrls if c]


def reset():
    for n in ctrls:
        b = P[n]; b.location = (0, 0, 0); b.scale = (1, 1, 1)
        if b.rotation_mode == "QUATERNION": b.rotation_quaternion = (1, 0, 0, 0)
        else: b.rotation_euler = (0, 0, 0)
    for s in "lr": P[C["foot"][s]][RP] = 0.0
    upd()


# elbow bend sign per side: rotating the lower arm about LAT by + bends the hand toward FWD?
bend_sgn = {}
for s in "lr":
    ch = C.get("arms", {}).get(s)
    if not ch: continue
    reset(); about(ch[1], LAT, 20)
    bend_sgn[s] = 1.0 if (CW(ch[2]).translation - CW(ch[1]).translation).dot(FWD) > 0 else -1.0
reset()
# overlap (antenna, tail, ears...): lags behind the body's lean / roll / vertical acceleration, then catches up
bs_ = p["body"]; drv_x = bs_["lean"] + 25.0 * bs_["offset"][:, 2] / max(leg, 1e-6); drv_y = bs_["roll"] + 25.0 * bs_["offset"][:, 0] / max(leg, 1e-6)
ovl_x = (spring(drv_x, FPS, 3.2, 0.22) - drv_x) * 2.0; ovl_y = (spring(drv_y, FPS, 3.2, 0.22) - drv_y) * 2.0
prevq = {}
for f in range(1, N + 1):
    i = f; reset()
    b = p["body"]; o = b["offset"][i]; T0 = RW(C["body"])
    Rb = rot(UP, b["yaw"][i]) @ rot(FWD, -b["roll"][i]) @ rot(LAT, b["lean"][i])
    R3 = Rb.to_3x3() @ T0.to_3x3()
    if C.get("squash") and abs(b["squash"][i] - 1) > 1e-6:    # squash & stretch along world up, volume kept
        sq = b["squash"][i]; k = 1 / math.sqrt(sq)
        R3 = Matrix(((k, 0, 0), (0, k, 0), (0, 0, sq))) @ R3
    Mb = Matrix.Translation(T0.translation + vec(o)) @ R3.to_4x4()
    setw(C["body"], Mb)
    if C.get("head"):
        h = p["head"]
        for axis, val in ((UP, h["yaw"][i]), (FWD, -h["roll"][i]), (LAT, h["pitch"][i])): about(C["head"], axis, val)
    for s in "lr":
        F = p["foot"][s]; R0 = RW(C["foot"][s]); A0 = ank[s]
        # plan positions are ankle offsets: move the control by the ankle offset, pitch about the ankle
        Mf = Matrix.Translation(vec(F["ctrl"][i])) @ Matrix.Translation(A0) @ rot(LAT, F["pitch"][i]) @ Matrix.Translation(-A0) @ R0
        setw(C["foot"][s], Mf); P[C["foot"][s]][RP] = float(F["roll"][i]); upd()
    chest = CW(C["body"]).to_3x3() @ RW(C["body"]).to_3x3().inverted(); chest.normalize()
    for s, side in (("l", 1), ("r", -1)):
        ch = C.get("arms", {}).get(s)
        if not ch: continue
        A = p["arm"][s]; out = C.get("arm_out", 12.0)
        down = chest @ (rot(FWD, -side * out).to_3x3() @ -UP)
        target = rot(chest @ LAT, -A["swing"][i]).to_3x3() @ down
        cur = (CW(ch[1]).translation - CW(ch[0]).translation).normalized()
        q = cur.rotation_difference(target.normalized()); about(ch[0], q.axis, math.degrees(q.angle))
        about(ch[1], chest @ LAT, bend_sgn[s] * float(A["bend"][i]))
    for n in C.get("overlap", []):
        about(n, chest @ LAT, float(ovl_x[i])); about(n, chest @ FWD, -float(ovl_y[i]))
    upd()
    for n in ctrls:
        bb = P[n]
        if bb.rotation_mode == "QUATERNION":
            qq = bb.rotation_quaternion.copy()
            if n in prevq and prevq[n].dot(qq) < 0: qq.negate(); bb.rotation_quaternion = qq
            prevq[n] = qq.copy(); bb.keyframe_insert("rotation_quaternion", frame=f)
        else: bb.keyframe_insert("rotation_euler", frame=f)
        bb.keyframe_insert("location", frame=f); bb.keyframe_insert("scale", frame=f)
    for s in "lr": P[C["foot"][s]].keyframe_insert(f'["{RP}"]', frame=f)
arm["gait_plan"] = json.dumps(summary(p)); arm["gait_controls"] = json.dumps(C)
sc.frame_set(1)
if "--preview" in opt:
    out = opt["--preview"]; os.makedirs(out, exist_ok=True)
    H = max((o.matrix_world @ Vector(c)).z for o in bpy.data.objects if o.type == "MESH" and o.visible_get() for c in o.bound_box) - ground
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 0, ground)); g = bpy.context.object; g.scale = (60 * H, 60 * H, 1)
    m = bpy.data.materials.new("grid"); m.use_nodes = True; nt = m.node_tree; bs = nt.nodes["Principled BSDF"]
    ck = nt.nodes.new("ShaderNodeTexChecker"); ck.inputs["Scale"].default_value = 120; ck.inputs["Color1"].default_value = (0.34, 0.37, 0.33, 1)
    ck.inputs["Color2"].default_value = (0.27, 0.30, 0.27, 1); nt.links.new(ck.outputs[0], bs.inputs["Base Color"]); g.data.materials.append(m)
    w = bpy.data.worlds.new("w"); w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (0.55, 0.63, 0.75, 1); sc.world = w
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN")); sun.data.energy = 3.0; sun.rotation_euler = (0.9, 0, 0.6); sc.collection.objects.link(sun)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam; cam.data.lens = 50
    tgt = bpy.data.objects.new("tgt", None); sc.collection.objects.link(tgt)
    for f in range(1, N + 1):
        sc.frame_set(f); pv = CW(C["body"]).translation
        tgt.location = Vector((pv.x, pv.y, ground + 0.5 * H)); tgt.keyframe_insert("location", frame=f)
        cam.location = tgt.location + LAT * 2.6 * H + FWD * 1.3 * H + UP * 0.1 * H; cam.keyframe_insert("location", frame=f)
    c = cam.constraints.new("TRACK_TO"); c.target = tgt; c.track_axis = "TRACK_NEGATIVE_Z"; c.up_axis = "UP_Y"
    sc.render.engine = "BLENDER_EEVEE"; sc.render.resolution_x, sc.render.resolution_y = 640, 360
    sc.render.filepath = out + "/f_"; sc.render.image_settings.file_format = "PNG"
    bpy.ops.wm.save_as_mainfile(filepath=DST); bpy.ops.render.render(animation=True)
else:
    bpy.ops.wm.save_as_mainfile(filepath=DST)
print("DONE", DST)
