"""Qualification of a control rig built by humanoid_control_rig.py (reads the armature prop 'control_rig_map').

  blender -b --python qualify_control_rig.py -- <rig.blend> [--armature NAME] [--json report.json]

Prints 'TEST <name> PASS|REVISE <measure>' lines and 'SUMMARY n/m'. Tolerances scale with the character height.
Covers: rest equivalence, leg IK reach / knee side / continuity (<97 % extension; the pop above is reported as a limit),
foot roll pivots + toes flat, feet planted when the torso moves, arm FK<->IK snapping both ways (bent, twisted, raised,
near straight), animated switch at sub-frames, elbow follows its pole on 4 sides."""
import bpy, sys, json, math
from mathutils import Vector, Matrix, Euler, Quaternion

a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
opt = {a[i]: a[i + 1] for i in range(1, len(a) - 1, 2)}
bpy.ops.wm.open_mainfile(filepath=a[0])
arm = bpy.data.objects[opt["--armature"]] if "--armature" in opt else next(o for o in bpy.data.objects if "control_rig_map" in o)
M = json.loads(arm["control_rig_map"]); FWD = Vector(arm["control_rig_forward"]); P = arm.pose.bones; vl = bpy.context.view_layer
ns = {"__name__": "rt"}; exec(bpy.data.texts["rig_tools.py"].as_string(), ns)
if arm.animation_data: arm.animation_data.action = None      # keep the drivers (animation_data_clear would delete them)
AW = arm.matrix_world
def upd(): arm.update_tag(); vl.update()
def W(n, tail=False): return AW @ (P[n].tail if tail else P[n].head)
def WM(n): return AW @ P[n].matrix
def reset():
    for b in P:
        if b.name.startswith("MCH_") or "IK" in b.constraints: continue   # IK bones hold the solver start state
        b.location = (0, 0, 0); b.rotation_quaternion = (1, 0, 0, 0); b.scale = (1, 1, 1)
        if b.rotation_mode != "QUATERNION": b.rotation_euler = (0, 0, 0)
    for s in "lr": P[f"CTRL_foot_{s}"]["roll"] = 0.0; P["CTRL_root"][f"arm_ik_{s}"] = 0.0
    upd()
res = {}
def rep(k, ok, val): res[k] = ("PASS" if ok else "REVISE", val); print(f"TEST {k:42s} {'PASS' if ok else 'REVISE'}  {val}")
reset()
H = (W(M["head"]) - Vector((0, 0, arm.get("control_rig_ground", 0.0)))).length
TOL = 0.001 * H                     # ~2 mm on a 1.8 m character
rest = {b.name: (AW @ b.matrix_local) for b in arm.data.bones if b.use_deform}
dev = max((WM(n).translation - Mr.translation).length for n, Mr in rest.items())
rep("rest pose = original skeleton", dev < TOL, f"{dev*1000:.3f} mm")

def setw(n, Mw): P[n].matrix = AW.inverted() @ Mw; upd()
# legs
for s in "lr":
    th, ca, ft = M[f"thigh_{s}"], M[f"calf_{s}"], M[f"foot_{s}"]
    L1 = (W(ca) - W(th)).length; L2 = (W(ft) - W(ca)).length
    base = WM(f"CTRL_foot_{s}").copy(); worst, side, jump, pop, prev, prevr = 0, 1, 0, 0, None, 0
    lat = FWD.cross(Vector((0, 0, 1)))
    for i in range(401):
        t = i / 400
        off = lat * 0.09 * H * math.sin(4 * math.pi * t) + FWD * 0.19 * H * math.cos(2 * math.pi * t) + Vector((0, 0, 0.17 * H * max(0, math.sin(2 * math.pi * t)) - 0.02 * H))
        setw(f"CTRL_foot_{s}", Matrix.Translation(off) @ base)
        hip, knee, ank = W(th), W(ca), W(f"MCH_ankle_{s}")
        ratio = (ank - hip).length / (L1 + L2)
        if ratio < 0.995: worst = max(worst, (W(ca, True) - ank).length)
        d = (ank - hip).normalized(); o = knee - (hip + d * (knee - hip).dot(d))
        if o.length > 0.005 * H: side = min(side, o.normalized().dot(FWD))
        if prev is not None:
            st = (knee - prev).length
            if ratio < 0.97 and prevr < 0.97: jump = max(jump, st)
            else: pop = max(pop, st)
        prev, prevr = knee.copy(), ratio
    rep(f"leg_{s} IK reaches reachable targets", worst < TOL, f"{worst*1000:.2f} mm")
    rep(f"leg_{s} knee bends forward", side > 0.5, f"min cos {side:.2f}")
    rep(f"leg_{s} knee continuity (<97 % extension)", jump < 0.008 * H, f"max step {jump*1000:.1f} mm (foot step {0.003*H*1000:.1f} mm)")
    print(f"     info leg_{s}: knee step near full extension {pop*1000:.1f} mm (limit: keep animation below ~97 %)")
    reset()
# foot roll
for s in "lr":
    fp = P[f"CTRL_foot_{s}"]; ball = W(f"MCH_ballpiv_{s}").copy(); heel = W(f"MCH_heel_{s}").copy()
    toe = M.get(f"toe_{s}"); toe_rest = WM(toe).to_3x3().copy() if toe else None
    fdir0 = (W(M[f"foot_{s}"], True) - W(M[f"foot_{s}"])).normalized()
    fp["roll"] = 35.0; upd()
    fdir = (W(M[f"foot_{s}"], True) - W(M[f"foot_{s}"])).normalized()
    rep(f"foot_{s} roll>0 pivots on the ball", (W(f"MCH_ballpiv_{s}") - ball).length < TOL, f"ball moved {(W(f'MCH_ballpiv_{s}')-ball).length*1000:.2f} mm")
    rep(f"foot_{s} roll>0 = heel up (toe down)", fdir.z < fdir0.z - 0.2, f"foot dir z {fdir0.z:.2f} -> {fdir.z:.2f}")
    if toe:
        flat = max(abs(x - y) for ca, cb in zip(WM(toe).to_3x3(), toe_rest) for x, y in zip(ca, cb))
        rep(f"foot_{s} toes stay flat on roll", flat < 0.01, f"max dev {flat:.4f}")
    fp["roll"] = -15.0; upd()
    fdir = (W(M[f"foot_{s}"], True) - W(M[f"foot_{s}"])).normalized()
    rep(f"foot_{s} roll<0 = toe up on the heel", fdir.z > fdir0.z + 0.1 and (W(f"MCH_heel_{s}") - heel).length < TOL, f"foot dir z {fdir.z:.2f}")
    reset()
# torso moves, feet planted
f0 = {s: W(M[f"foot_{s}"]).copy() for s in "lr"}
setw("CTRL_torso", Matrix.Translation((0.03 * H, 0, -0.06 * H)) @ WM("CTRL_torso") @ Euler((0.1, 0.05, 0.3)).to_matrix().to_4x4())
d = max((W(M[f"foot_{s}"]) - f0[s]).length for s in "lr")
rep("feet planted when the torso moves", d < TOL, f"{d*1000:.3f} mm"); reset()
# arms
def state(s): return {p: WM(M[f"{p}_{s}"]).copy() for p in ("upperarm", "lowerarm", "hand")}
def diff(x, y):
    dp = max((x[k].translation - y[k].translation).length for k in x)
    dr = max(math.degrees(min(q, 2 * math.pi - q)) for q in (x[k].to_quaternion().rotation_difference(y[k].to_quaternion()).angle for k in x))
    return dp, dr
POSES = {"bent": ((0.3, 0.2, -1.1), 1.2, (0.3, 0, 0.2)), "twisted": ((1.2, -0.4, -0.6), 0.9, (-0.4, 0.3, 0)),
         "raised": ((0.2, 0.6, 1.3), 1.6, (0, 0.5, 0)), "near_straight": ((0, 0, -1.2), 0.06, (0, 0, 0))}
for s in "lr":
    lo = P[f"CTRL_FK_lowerarm_{s}"]; hinge = 0 if not lo.lock_rotation[0] else 2
    sign = 1.0
    # pick the hinge sign that bends the forearm forward (toward FWD) for this side
    lo.rotation_mode = "XYZ"; e = [0, 0, 0]; e[hinge] = 0.5; lo.rotation_euler = e; upd()
    if (W(M[f"hand_{s}"]) - W(M[f"lowerarm_{s}"])).normalized().dot(FWD) < 0: sign = -1.0
    reset()
    for pn, (u, b_, h) in POSES.items():
        reset()
        P[f"CTRL_FK_upperarm_{s}"].rotation_quaternion = Euler(u).to_quaternion()
        e = [0, 0, 0]; e[hinge] = sign * b_; lo.rotation_euler = e
        P[f"CTRL_FK_hand_{s}"].rotation_quaternion = Euler(h).to_quaternion(); upd()
        fk = state(s); ns["snap_ik_to_fk"](s, arm); upd(); ik = state(s); dp, dr = diff(fk, ik)
        rep(f"arm_{s} FK->IK [{pn}]", dp < TOL and dr < 1.0, f"{dp*1000:.2f} mm / {dr:.2f} deg")
        hb = P[f"CTRL_IK_hand_{s}"]; setw(hb.name, Matrix.Translation(FWD * 0.04 * H + Vector((0, 0, 0.03 * H))) @ WM(hb.name))
        ik2 = state(s); ns["snap_fk_to_ik"](s, arm); upd(); fk2 = state(s); dp, dr = diff(ik2, fk2)
        rep(f"arm_{s} IK->FK [{pn}]", dp < TOL and dr < 1.0, f"{dp*1000:.2f} mm / {dr:.2f} deg")
# animated switch, sub-frames
reset(); s = "l"; lo = P[f"CTRL_FK_lowerarm_{s}"]
P[f"CTRL_FK_upperarm_{s}"].rotation_quaternion = Euler((0.3, 0.2, -1.1)).to_quaternion()
e = [0, 0, 0]; e[0 if not lo.lock_rotation[0] else 2] = 1.0; lo.rotation_euler = e; upd(); ns["snap_ik_to_fk"](s, arm)
sc = bpy.context.scene; cr = P["CTRL_root"]
cr["arm_ik_l"] = 0.0; cr.keyframe_insert('["arm_ik_l"]', frame=10); cr["arm_ik_l"] = 1.0; cr.keyframe_insert('["arm_ik_l"]', frame=14)
for b in (P[f"CTRL_FK_upperarm_{s}"], lo, P[f"CTRL_IK_hand_{s}"], P[f"CTRL_elbow_{s}"]):
    for f in (8, 16):
        b.keyframe_insert("location", frame=f); b.keyframe_insert("rotation_quaternion" if b.rotation_mode == "QUATERNION" else "rotation_euler", frame=f)
prev, mj = None, 0
for i in range(81):
    sc.frame_set(8 + i // 10, subframe=(i % 10) / 10); w = W(M[f"hand_{s}"]).copy()
    if prev is not None: mj = max(mj, (w - prev).length)
    prev = w
rep("arm_l FK/IK switch continuity (sub-frames)", mj < 0.5 * TOL, f"max wrist step {mj*1000:.3f} mm")
arm.animation_data.action = None; reset()
# elbow follows its pole
ns["snap_ik_to_fk"](s, arm); hb = P[f"CTRL_IK_hand_{s}"]
setw(hb.name, Matrix.Translation(FWD * 0.06 * H + Vector((0, 0, 0.1 * H))) @ WM(hb.name)); vals = []; ok = True
up = Vector((0, 0, 1))
for off in (-FWD, -up, FWD, up):
    sh, wr = W(f"MCH_IK_upperarm_{s}"), W(hb.name); el = W(f"MCH_IK_lowerarm_{s}")
    setw(f"CTRL_elbow_{s}", Matrix.Translation(el + off * 0.25 * H) @ Matrix.Translation(-W(f"CTRL_elbow_{s}")) @ WM(f"CTRL_elbow_{s}"))
    el2 = W(f"MCH_IK_lowerarm_{s}"); ax = (wr - sh).normalized(); po = W(f"CTRL_elbow_{s}")
    o1 = el2 - (sh + ax * (el2 - sh).dot(ax)); o2 = po - (sh + ax * (po - sh).dot(ax))
    c = o1.normalized().dot(o2.normalized()) if o1.length > 1e-6 else -1; vals.append(round(c, 2)); ok &= c > 0.9
rep("arm_l elbow follows its pole (4 sides)", ok, f"cos {vals}")
n_ok = sum(v[0] == "PASS" for v in res.values()); print(f"SUMMARY {n_ok}/{len(res)}")
if "--json" in opt: json.dump(res, open(opt["--json"], "w"), indent=1)
