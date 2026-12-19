"""Apply a gait_planner plan (walk / run / jump) to a control rig made by three-d-rigging/scripts/humanoid_control_rig.py.

  blender -b --python apply_gait_rig.py -- <rig.blend> <out.blend> <walk|run|jump> [--frames 120] [--fps 24]
        [--set '{"step":0.8,"lift":0.12}'] [--arm_out 8] [--preview <dir>] [--hide_prefix name1,name2]

Keys CTRL_torso, spine/head (counter-rotation), CTRL_foot_* (+ 'roll'), FK arms; MCH_ bones and IK bones are never reset.
--preview renders a quick EEVEE check (ground grid, side 3/4 tracking camera) to <dir>/f_####.png.
--hide_prefix: comma-separated object-name prefixes of unskinned meshes to hide in the preview (helpers, gizmos).
Prints 'GAIT {...summary...}'. Run locomotion_probes.py on the result before showing it."""
import bpy, sys, os, json, math
from mathutils import Vector, Matrix
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gait_planner import Morph, plan, summary

a = sys.argv[sys.argv.index("--") + 1:]
SRC, DST, KIND = a[0], a[1], a[2]
opt = {a[i]: a[i + 1] for i in range(3, len(a) - 1, 2)}
N = int(opt.get("--frames", 120)); FPS = int(opt.get("--fps", 24)); OVR = json.loads(opt.get("--set", "{}"))
ARM_OUT = float(opt.get("--arm_out", 8))
bpy.ops.wm.open_mainfile(filepath=SRC)
arm = next(o for o in bpy.data.objects if "control_rig_map" in o)
M = json.loads(arm["control_rig_map"]); FWD = Vector(arm["control_rig_forward"]).normalized(); UP = Vector((0, 0, 1)); LAT = UP.cross(FWD).normalized()
P = arm.pose.bones; B = arm.data.bones; AW = arm.matrix_world; AWi = AW.inverted(); vl = bpy.context.view_layer
if arm.animation_data: arm.animation_data.action = None
sc = bpy.context.scene; sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, N


def RW(n): return AW @ B[n].matrix_local                    # rest, world
def CW(n): return AW @ P[n].matrix                          # current, world
def setw(n, Mw): P[n].matrix = AWi @ Mw; arm.update_tag(); vl.update()
def comp(v): return Vector((v.dot(LAT), v.dot(FWD), v.dot(UP)))
def vec(c): return LAT * c[0] + FWD * c[1] + UP * c[2]
def rot(axis, deg): return Matrix.Rotation(math.radians(deg), 4, axis)
def about(n, axis, deg, pivot=None):
    Mw = CW(n); pv = Mw.translation if pivot is None else pivot
    setw(n, Matrix.Translation(pv) @ rot(axis, deg) @ Matrix.Translation(-pv) @ Mw)


# morphology from the rig
ank = {s: RW(M[f"foot_{s}"]).translation for s in "lr"}
hip_half = abs((RW(M["thigh_l"]).translation - RW(M["thigh_r"]).translation).dot(LAT)) / 2
heel = comp(RW("MCH_heel_l").translation - ank["l"]); ball = comp(RW("MCH_ballpiv_l").translation - ank["l"])
L1 = (RW(M["calf_l"]).translation - RW(M["thigh_l"]).translation).length; L2 = (ank["l"] - RW(M["calf_l"]).translation).length
morph = Morph(L1 + L2, hip_half, ank["l"].z - arm.get("control_rig_ground", 0.0), (heel[1], heel[2]), (ball[1], ball[2]),
              hip_h=(RW(M["thigh_l"]).translation - ank["l"]).dot(UP))
p = plan(KIND, morph, N + 1, FPS, OVR)
print("GAIT", json.dumps(summary(p)))


def reset():
    for b in P:
        if b.name.startswith("MCH_") or "IK" in b.constraints: continue
        b.location = (0, 0, 0); b.scale = (1, 1, 1)
        if b.rotation_mode == "QUATERNION": b.rotation_quaternion = (1, 0, 0, 0)
        else: b.rotation_euler = (0, 0, 0)
    for s in "lr": P[f"CTRL_foot_{s}"]["roll"] = 0.0
    P["CTRL_root"]["arm_ik_l"] = 0.0; P["CTRL_root"]["arm_ik_r"] = 0.0
    arm.update_tag(); vl.update()


# elbow bend sign (FK forearm is a hinge on its local X)
reset(); lo = P["CTRL_FK_lowerarm_l"]; lo.rotation_mode = "XYZ"
sgn = {}
for s in "lr":
    lo = P[f"CTRL_FK_lowerarm_{s}"]; lo.rotation_mode = "XYZ"
    # with the arm hanging, a forward bend moves the hand toward FWD
    sh = CW(M[f"upperarm_{s}"]).translation
    setw(f"CTRL_FK_upperarm_{s}", Matrix.Translation(sh) @ (CW(f"CTRL_FK_upperarm_{s}").to_3x3().to_4x4()))
    d0 = (CW(M[f"hand_{s}"]).translation - CW(M[f"lowerarm_{s}"]).translation).normalized()
    dn = d0; q = dn.rotation_difference(-UP); about(f"CTRL_FK_upperarm_{s}", q.axis, math.degrees(q.angle))
    lo.rotation_euler = (0.4, 0, 0); arm.update_tag(); vl.update()
    sgn[s] = 1.0 if (CW(M[f"hand_{s}"]).translation - CW(M[f"lowerarm_{s}"]).translation).dot(FWD) > 0 else -1.0
    reset()

prevq = {}
for f in range(1, N + 1):
    i = f; reset()
    b = p["body"]; o = b["offset"][i]
    T0 = RW("CTRL_torso")
    Rb = rot(UP, b["yaw"][i]) @ rot(FWD, -b["roll"][i]) @ rot(LAT, b["lean"][i])
    sq = b["squash"][i]
    setw("CTRL_torso", Matrix.Translation(T0.translation + vec(o)) @ Rb @ Matrix.Translation(-T0.translation) @ T0)
    # spine counter-rotation (shoulders against the hips), head stabilised
    for n in M["spine"]: about(n, UP, -0.6 * b["yaw"][i] / len(M["spine"]))
    h = p["head"]
    for axis, val in ((UP, h["yaw"][i]), (FWD, -h["roll"][i]), (LAT, h["pitch"][i])): about(M["head"], axis, val)
    # feet
    for s in "lr":
        F = p["foot"][s]; R0 = RW(f"CTRL_foot_{s}")
        c = F["ctrl"][i]
        setw(f"CTRL_foot_{s}", Matrix.Translation(R0.translation + vec(c)) @ rot(LAT, F["pitch"][i]) @ Matrix.Translation(-R0.translation) @ R0)
        P[f"CTRL_foot_{s}"]["roll"] = float(F["roll"][i]); arm.update_tag(); vl.update()
        if M.get(f"toe_{s}") and abs(F["toe"][i]) > 1e-6: about(f"CTRL_toe_{s}", LAT, float(F["toe"][i]))
    # arms: hang (slightly out), swing in the chest frame, elbow bend on the hinge
    chest = CW(M["spine"][-1]).to_3x3() @ RW(M["spine"][-1]).to_3x3().inverted()
    for s, side in (("l", 1), ("r", -1)):
        A = p["arm"][s]
        down = chest @ (rot(FWD, -side * ARM_OUT).to_3x3() @ -UP)
        target = rot(chest @ LAT, -A["swing"][i]).to_3x3() @ down
        cur = (CW(M[f"lowerarm_{s}"]).translation - CW(M[f"upperarm_{s}"]).translation).normalized()
        q = cur.rotation_difference(target.normalized()); about(f"CTRL_FK_upperarm_{s}", q.axis, math.degrees(q.angle))
        P[f"CTRL_FK_lowerarm_{s}"].rotation_euler = (sgn[s] * math.radians(A["bend"][i]), 0, 0)
    arm.update_tag(); vl.update()
    for bb in P:
        if bb.name.startswith("MCH_") or "IK" in bb.constraints or bb.name.endswith("_out"): continue
        if bb.rotation_mode == "QUATERNION":
            qq = bb.rotation_quaternion.copy()
            if bb.name in prevq and prevq[bb.name].dot(qq) < 0: qq.negate(); bb.rotation_quaternion = qq
            prevq[bb.name] = qq.copy(); bb.keyframe_insert("rotation_quaternion", frame=f)
        else: bb.keyframe_insert("rotation_euler", frame=f)
        bb.keyframe_insert("location", frame=f)
    for s in "lr": P[f"CTRL_foot_{s}"].keyframe_insert('["roll"]', frame=f)
arm["gait_plan"] = json.dumps(summary(p))
sc.frame_set(1)

if "--preview" in opt:
    out = opt["--preview"]; os.makedirs(out, exist_ok=True)
    hide = tuple(x.strip().lower() for x in opt.get("--hide_prefix", "").split(",") if x.strip())
    for o in list(bpy.data.objects):
        if hide and o.type == "MESH" and not any(md.type == "ARMATURE" for md in o.modifiers) and o.name.lower().startswith(hide): o.hide_render = True
    gz = arm.get("control_rig_ground", 0.0)
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 0, gz)); g = bpy.context.object; g.scale = (40, 40, 1)
    m = bpy.data.materials.new("grid"); m.use_nodes = True; nt = m.node_tree; bs = nt.nodes["Principled BSDF"]
    ck = nt.nodes.new("ShaderNodeTexChecker"); ck.inputs["Scale"].default_value = 80; ck.inputs["Color1"].default_value = (0.34, 0.37, 0.33, 1)
    ck.inputs["Color2"].default_value = (0.27, 0.30, 0.27, 1); nt.links.new(ck.outputs[0], bs.inputs["Base Color"]); g.data.materials.append(m)
    w = bpy.data.worlds.new("w"); w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (0.55, 0.63, 0.75, 1); sc.world = w
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN")); sun.data.energy = 3.0; sun.rotation_euler = (0.9, 0, 0.6); sc.collection.objects.link(sun)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam; cam.data.lens = 50
    tgt = bpy.data.objects.new("tgt", None); sc.collection.objects.link(tgt)
    H = (RW(M["head"]).translation.z - gz)
    for f in range(1, N + 1):
        sc.frame_set(f); pv = CW(M["pelvis"]).translation
        tgt.location = Vector((pv.x, pv.y, gz + 0.55 * H)); tgt.keyframe_insert("location", frame=f)
        cam.location = tgt.location + LAT * 2.6 * H + FWD * 1.3 * H + UP * 0.1 * H; cam.keyframe_insert("location", frame=f)
    c = cam.constraints.new("TRACK_TO"); c.target = tgt; c.track_axis = "TRACK_NEGATIVE_Z"; c.up_axis = "UP_Y"
    sc.render.engine = "BLENDER_EEVEE"; sc.render.resolution_x, sc.render.resolution_y = 640, 360
    sc.render.filepath = out + "/f_"; sc.render.image_settings.file_format = "PNG"
    bpy.ops.wm.save_as_mainfile(filepath=DST)
    bpy.ops.render.render(animation=True)
else:
    bpy.ops.wm.save_as_mainfile(filepath=DST)
print("DONE", DST)
