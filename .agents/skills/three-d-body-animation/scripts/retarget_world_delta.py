"""Retarget a mocap clip onto a control rig (humanoid_control_rig.py) by WORLD-SPACE ROTATION DELTAS.

  blender -b --python retarget_world_delta.py -- <rig.blend> <clip.fbx|bvh|glb> <out.blend>
          [--src_map auto|mixamo|ue|bvh|map.json] [--drop 0.025] [--clamp 1] [--lock_feet 1]

Valid when both rest poses are similar (T-pose vs T-pose, A vs A); otherwise pose the target to the source rest first.
  torso / spine / neck / head / clavicles / FK arms: R_tgt = R_src(f) . R_src_rest^-1 . R_tgt_rest   (world)
  feet (IK): CTRL_foot position = tgt_rest + (src - src_rest) * K, K = target / source hip height; rotation by delta;
             knee pole placed on the SOURCE knee's bend plane; toes by delta
  --drop: lower the torso (fraction of leg, default 0.025) so standing legs are not locked straight (IK pop zone)
  --clamp: lift a foot when heel / ball / toe tip would go under the ground (longer target feet push through otherwise);
           a MOVING foot gets a clearance that grows with its speed, or the clamped toe visibly scrapes the floor
  --lock_feet: while the SOURCE ball is in contact (low + slow), the target BALL keeps the horizontal position it had at
           touch-down (the heel may still peel), released over 3 frames: removes the slide of the capture and of the scaling
The scene keeps the source frame rate (no resampling). Prints 'RETARGET {...}' with K, max leg extension, min toe z."""
import bpy, sys, os, json, math
from mathutils import Vector, Matrix

SRC_PRESETS = {
    "mixamo": {"pelvis": "mixamorig:Hips", "spine": ["mixamorig:Spine", "mixamorig:Spine1", "mixamorig:Spine2"], "neck": "mixamorig:Neck",
               "head": "mixamorig:Head", **{f"{r}_{s}": f"mixamorig:{S}{b}" for s, S in (("l", "Left"), ("r", "Right")) for r, b in
               (("clavicle", "Shoulder"), ("upperarm", "Arm"), ("lowerarm", "ForeArm"), ("hand", "Hand"), ("thigh", "UpLeg"),
                ("calf", "Leg"), ("foot", "Foot"), ("toe", "ToeBase"))}},
    "ue": {"pelvis": "pelvis", "spine": ["spine_01", "spine_02", "spine_03"], "neck": "neck_01", "head": "head",
           **{f"{r}_{s}": f"{b}_{s}" for s in "lr" for r, b in (("clavicle", "clavicle"), ("upperarm", "upperarm"), ("lowerarm", "lowerarm"),
                                                               ("hand", "hand"), ("thigh", "thigh"), ("calf", "calf"), ("foot", "foot"), ("toe", "ball"))}},
    "bvh": {"pelvis": "Hips", "spine": ["Spine", "Spine1"], "neck": "Neck", "head": "Head",
            **{f"{r}_{s}": f"{S}{b}" for s, S in (("l", "Left"), ("r", "Right")) for r, b in
               (("clavicle", "Shoulder"), ("upperarm", "Arm"), ("lowerarm", "ForeArm"), ("hand", "Hand"), ("thigh", "UpLeg"),
                ("calf", "Leg"), ("foot", "Foot"), ("toe", "ToeBase"))}},
}
a = sys.argv[sys.argv.index("--") + 1:]; RIG, CLIP, OUT = a[0], a[1], a[2]
opt = {a[i]: a[i + 1] for i in range(3, len(a) - 1, 2)}
DROPF = float(opt.get("--drop", 0.025)); CLAMP = opt.get("--clamp", "1") == "1"; LOCK = opt.get("--lock_feet", "1") == "1"
bpy.ops.wm.open_mainfile(filepath=RIG)
sc = bpy.context.scene; vl = bpy.context.view_layer
tgt = next(o for o in bpy.data.objects if "control_rig_map" in o); TM = json.loads(tgt["control_rig_map"]); P = tgt.pose.bones
TW = tgt.matrix_world; TWi = TW.inverted(); GZ = tgt.get("control_rig_ground", 0.0)
before = set(bpy.data.objects)
ext = os.path.splitext(CLIP)[1].lower()
if ext == ".fbx": bpy.ops.import_scene.fbx(filepath=CLIP, automatic_bone_orientation=False)
elif ext == ".bvh": bpy.ops.import_anim.bvh(filepath=CLIP)
else: bpy.ops.import_scene.gltf(filepath=CLIP)
src = next(o for o in bpy.data.objects if o not in before and o.type == "ARMATURE"); src.name = "MOCAP_SOURCE"
names = {b.name.lower(): b.name for b in src.data.bones}
spec = opt.get("--src_map", "auto")
pre = SRC_PRESETS[spec] if spec in SRC_PRESETS else json.load(open(spec)) if spec != "auto" else \
    max(SRC_PRESETS.values(), key=lambda p: sum(1 for v in p.values() for x in (v if isinstance(v, list) else [v]) if x.lower() in names))
SM = {k: ([names.get(x.lower()) for x in v] if isinstance(v, list) else names.get(v.lower())) for k, v in pre.items()}
act = src.animation_data.action; F0, F1 = int(act.frame_range[0]), int(act.frame_range[1])
sc.frame_start, sc.frame_end = F0, F1          # the importer sets the scene to the clip's frame rate: keep it (no resampling)
SW = src.matrix_world; S = src.pose.bones
def s_rest(n): return SW @ src.data.bones[n].matrix_local
def s_cur(n): return SW @ S[n].matrix
def t_rest(n): return TW @ tgt.data.bones[n].matrix_local
def n3(Mx): R = Mx.to_3x3(); R.normalize(); return R
def upd(): tgt.update_tag(); vl.update()
def setw(n, Mw): P[n].matrix = TWi @ Mw; upd()
def delta(sn, tn): return n3(s_cur(sn)) @ n3(s_rest(sn)).inverted() @ n3(t_rest(tn))
sc.frame_set(F0)
src_ground = min(s_rest(SM[f"toe_{s}"]).translation.z for s in "lr")
K = (t_rest(TM["thigh_l"]).translation.z - GZ) / (s_rest(SM["thigh_l"]).translation.z - src_ground)
L = (t_rest(TM["thigh_l"]).translation - t_rest(TM["foot_l"]).translation).length
DROP = DROPF * L
ROT = [(SM["spine"][i], TM["spine"][i]) for i in range(min(len(SM["spine"]), len(TM["spine"])))]
ROT += [(SM["neck"], TM["neck"]), (SM["head"], TM["head"])]
for s in "lr":
    if SM.get(f"clavicle_{s}") and TM.get(f"clavicle_{s}"): ROT.append((SM[f"clavicle_{s}"], TM[f"clavicle_{s}"]))
    ROT += [(SM[f"upperarm_{s}"], f"CTRL_FK_upperarm_{s}"), (SM[f"lowerarm_{s}"], f"CTRL_FK_lowerarm_{s}"), (SM[f"hand_{s}"], f"CTRL_FK_hand_{s}")]
def mapped(v, sr, tr): return tr + (v - sr) * K
def reset():
    for b in P:
        if b.name.startswith("MCH_") or "IK" in b.constraints: continue
        b.location = (0, 0, 0); b.scale = (1, 1, 1)
        if b.rotation_mode == "QUATERNION": b.rotation_quaternion = (1, 0, 0, 0)
        else: b.rotation_euler = (0, 0, 0)
    for s in "lr": P[f"CTRL_foot_{s}"]["roll"] = 0.0; P["CTRL_root"][f"arm_ik_{s}"] = 0.0
    upd()
for s in "lr":   # mocap elbows also twist a little: key the FK forearm as a quaternion (its hinge lock is a UI lock only)
    P[f"CTRL_FK_lowerarm_{s}"].rotation_mode = "QUATERNION"
prevq = {}; meas = {"ext": 0.0, "toe_min": 9.0}; prev_ank = {}; prev_ball = {}; lock = {"l": None, "r": None}
release = {s: (Vector((0, 0)), 0) for s in "lr"}
Ls = (s_rest(SM["thigh_l"]).translation - s_rest(SM["foot_l"]).translation).length
heel_off = {s: tgt.data.bones[f"MCH_heel_{s}"].head_local for s in "lr"}
for f in range(F0, F1 + 1):
    sc.frame_set(f); reset()
    pos = mapped(s_cur(SM["pelvis"]).translation, s_rest(SM["pelvis"]).translation, t_rest("CTRL_torso").translation) - Vector((0, 0, DROP))
    setw("CTRL_torso", Matrix.Translation(pos) @ delta(SM["pelvis"], "CTRL_torso").to_4x4())
    for sn, tn in ROT:
        head = (TW @ P[tn].matrix).translation.copy(); setw(tn, Matrix.Translation(head) @ delta(sn, tn).to_4x4())
    for s in "lr":
        ank = mapped(s_cur(SM[f"foot_{s}"]).translation, s_rest(SM[f"foot_{s}"]).translation, t_rest(TM[f"foot_{s}"]).translation)
        if LOCK:   # lock the BALL (contact point), not the ankle: the heel can still peel while the toes stay put
            Rf = delta(SM[f"foot_{s}"], f"CTRL_foot_{s}").to_4x4()
            ball_t = (Matrix.Translation(ank) @ Rf) @ (t_rest(f"CTRL_foot_{s}").inverted() @ t_rest(f"MCH_ballpiv_{s}").translation)
            sb = s_cur(SM[f"toe_{s}"]).translation; spd = (sb - prev_ball[s]).length * sc.render.fps if s in prev_ball else 0.0
            contact = (sb.z - src_ground) < 0.04 * Ls and spd < 0.5 * Ls
            if contact:
                if lock[s] is None: lock[s] = ball_t.xy.copy()
                dv = lock[s] - ball_t.xy; ank.x += dv.x; ank.y += dv.y; release[s] = (dv, 3)
            else:
                lock[s] = None; dv, kk = release[s]
                if kk > 0: ank.x += dv.x * kk / 4; ank.y += dv.y * kk / 4; release[s] = (dv, kk - 1)
            prev_ball[s] = sb.copy()
        setw(f"CTRL_foot_{s}", Matrix.Translation(ank) @ delta(SM[f"foot_{s}"], f"CTRL_foot_{s}").to_4x4())
        if TM.get(f"toe_{s}") and SM.get(f"toe_{s}"):
            h = (TW @ P[f"CTRL_toe_{s}"].matrix).translation.copy(); setw(f"CTRL_toe_{s}", Matrix.Translation(h) @ delta(SM[f"toe_{s}"], f"CTRL_toe_{s}").to_4x4())
        hs, ks, as_ = s_cur(SM[f"thigh_{s}"]).translation, s_cur(SM[f"calf_{s}"]).translation, s_cur(SM[f"foot_{s}"]).translation
        ax = (as_ - hs).normalized(); bend = ks - (hs + ax * (ks - hs).dot(ax))
        fwd_f = delta(SM[f"foot_{s}"], f"CTRL_foot_{s}") @ Vector((0, 1, 0))
        dirn = bend.normalized() if bend.length > 0.01 * L else fwd_f.normalized()      # straight source leg: knee forward
        hip_t = (TW @ P[TM[f"thigh_{s}"]].head)
        setw(f"CTRL_knee_{s}", Matrix.Translation(hip_t + (ank - hip_t) * 0.5 + dirn * 0.55 * L) @ (TW @ P[f"CTRL_knee_{s}"].matrix).to_3x3().to_4x4())
        if CLAMP:
            Fm = (TW @ P[TM[f"foot_{s}"]].matrix) @ (TW @ tgt.data.bones[TM[f"foot_{s}"]].matrix_local).inverted()
            pts = [Fm @ (TW @ heel_off[s])]
            if TM.get(f"toe_{s}"): pts += [TW @ P[TM[f"toe_{s}"]].head, TW @ P[TM[f"toe_{s}"]].tail]
            sp = (s_cur(SM[f"foot_{s}"]).translation - prev_ank[s]).length * sc.render.fps if s in prev_ank else 0.0
            clear = 0.015 * L * min(1.0, max(0.0, (sp - 0.2 * L) / (0.6 * L)))          # moving foot: no scraping
            low = min(p.z for p in pts) - GZ - clear
            if low < 0: setw(f"CTRL_foot_{s}", Matrix.Translation(Vector((0, 0, -low))) @ (TW @ P[f"CTRL_foot_{s}"].matrix))
        hip = TW @ P[TM[f"thigh_{s}"]].head; an = TW @ P[TM[f"foot_{s}"]].head
        L1 = (TW @ P[TM[f"calf_{s}"]].head - hip).length; L2 = (an - TW @ P[TM[f"calf_{s}"]].head).length
        meas["ext"] = max(meas["ext"], (an - hip).length / (L1 + L2))
        if TM.get(f"toe_{s}"): meas["toe_min"] = min(meas["toe_min"], (TW @ P[TM[f"toe_{s}"]].tail).z - GZ)
    for b in P:
        if b.name.startswith("MCH_") or "IK" in b.constraints or b.name.endswith("_out"): continue
        if b.rotation_mode == "QUATERNION":
            q = b.rotation_quaternion.copy()
            if b.name in prevq and prevq[b.name].dot(q) < 0: q.negate(); b.rotation_quaternion = q
            prevq[b.name] = q.copy(); b.keyframe_insert("rotation_quaternion", frame=f)
        else: b.keyframe_insert("rotation_euler", frame=f)
        b.keyframe_insert("location", frame=f)
    for s in "lr": P[f"CTRL_foot_{s}"].keyframe_insert('["roll"]', frame=f)
    prev_ank = {s: s_cur(SM[f"foot_{s}"]).translation.copy() for s in "lr"}
src.hide_render = True
print("RETARGET", json.dumps({"K": round(K, 4), "fps": sc.render.fps, "frames": [F0, F1], "max_leg_extension": round(meas["ext"], 3), "min_toe_z": round(meas["toe_min"], 4)}))
bpy.ops.wm.save_as_mainfile(filepath=OUT)
