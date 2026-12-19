"""Transfer a motion capture onto ANY control rig through its FEATURES (mocap_features.py JSON) - for characters whose
skeleton does not match the capture (toy, robot, no knee, short legs, big head). Uses the same control map as
apply_gait_controls.py.

  blender -b --python retarget_features_controls.py -- <rig.blend> <features.json> <out.blend> --controls <map.json>
      [--frames 120] [--fps 24] [--speed 1.0] [--loop 0|1] [--start 0] [--set '{...}'] [--preview <dir> [--view 3q|side]]

What is transferred (source -> target, in character axes lat / fwd / up):
  * positions scaled by k = target leg / source leg, each point relative to its own rest position (hip width, stance
    width and ankle height of the target are kept): body <- pelvis, feet <- ankles;
  * body rotation <- mix of pelvis and chest world deltas (euler per axis, multipliers); head <- head world delta;
  * arms: upper-arm and forearm world DIRECTIONS (3D, overhead included), kept clear of the body / head (arm_clear);
  * feet: source contacts (low + slow). During a contact the foot is planted where it struck and pitches about the
    heel (toe up) or the ball (heel up) like a foot roll; in the air it follows the scaled ankle and pitches about it.
    Plant <-> air transitions blend the offset over a few frames; the shoe never goes under the ground; a leg never
    exceeds max_extension (air: foot pulled toward the hip; ground: body lowered);
  * cartoon amplification (all optional): 'vbody' scales the body's vertical motion around its neutral height (loop:
    mean, one-shot: first frame) (bob / crouch), 'vair' scales the
    airborne height (flight) - small characters scaled by leg length otherwise barely leave the ground; squash on
    landing / push, stretch with vertical speed; overlap bones lag the body (spring).
Time: --speed > 1 plays faster. --loop 1 for a cyclic clip whose last frame repeats the first (travel accumulates).
--start N: frames of hold on the first pose before the clip (non-loop); the last pose is held after the clip.

--set keys (defaults): {"k": auto, "vbody": 1.0, "vair": 1.0, "lean": 1.0, "yaw": 0.7, "roll": 0.7, "chest_mix": 0.6,
  "head": 0.6, "foot_pitch": 0.6, "pitch_max": 40, "squash": 0.0, "stretch": 0.0, "arm_out_min": 10, "arm_up_out": 1.0,
  "blend_frames": 3, "head_follow": 0.8, "contact_lead": 0.6, "contact_h": 0.06, "contact_v": 0.8, "max_extension": map or 0.98, "min_extension": map or 0,
  "fwd_scale": 1.0, "swing_lift": 1.0}   min_extension: shortest leg allowed (ratio of its rest length) - REQUIRED for legs without a knee
Prints 'RETARGET {...}'. Probe with locomotion_probes.py --controls <map.json>."""
import bpy, sys, os, json, math
from mathutils import Vector, Matrix, Quaternion
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

a = sys.argv[sys.argv.index("--") + 1:]
SRC, FEAT, DST = a[0], a[1], a[2]
opt = {a[i]: a[i + 1] for i in range(3, len(a) - 1, 2)}
C = json.load(open(opt["--controls"])); FE = json.load(open(FEAT)); D = FE["data"]
N = int(opt.get("--frames", 120)); FPS = int(opt.get("--fps", 24)); SPEED = float(opt.get("--speed", 1.0))
LOOP = opt.get("--loop", "0") == "1"; START = int(opt.get("--start", 0))
S = {"vbody": 1.0, "vair": 1.0, "lean": 1.0, "yaw": 0.7, "roll": 0.7, "chest_mix": 0.6, "head": 0.6, "foot_pitch": 0.6,
     "pitch_max": 40.0, "squash": 0.0, "stretch": 0.0, "arm_out_min": 10.0, "arm_up_out": 1.0, "blend_frames": 3, "head_follow": 0.8, "contact_lead": 0.6, "min_extension": C.get("min_extension", 0.0), "swing_lift": 1.0, "smooth_iter": 2,
     "contact_h": 0.06, "contact_v": 0.8, "max_extension": C.get("max_extension", 0.98), "fwd_scale": 1.0}
S.update(json.loads(opt.get("--set", "{}")))

bpy.ops.wm.open_mainfile(filepath=SRC)
arm = bpy.data.objects[C["armature"]] if C.get("armature") else next(o for o in bpy.data.objects if o.type == "ARMATURE")
P = arm.pose.bones; B = arm.data.bones; AW = arm.matrix_world; AWi = AW.inverted(); vl = bpy.context.view_layer
if arm.animation_data: arm.animation_data.action = None
sc = bpy.context.scene; sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, N


def RW(n): return AW @ B[n].matrix_local
def CW(n): return AW @ P[n].matrix
def head_rest(n): return AW @ B[n].head_local
def upd(): arm.update_tag(); vl.update()
def setw(n, Mw): P[n].matrix = AWi @ Mw; upd()
def rot(axis, deg): return Matrix.Rotation(math.radians(deg), 4, axis)


# ---------------- target frame & morphology ----------------
UP = Vector((0, 0, 1))
FWD = head_rest(C["pivots"]["l"]["ball"]) - head_rest(C["pivots"]["l"]["heel"]); FWD.z = 0; FWD.normalize()
LAT = UP.cross(FWD).normalized()
if (head_rest(C["hip"]["l"]) - head_rest(C["hip"]["r"])).dot(LAT) < 0: LAT = -LAT
def vec(c): return LAT * c[0] + FWD * c[1] + UP * c[2]
ank0 = {s: head_rest(C["ankle"][s]) for s in "lr"}; hip0 = {s: head_rest(C["hip"][s]) for s in "lr"}
LEG = (hip0["l"] - ank0["l"]).length
GROUND = min(head_rest(C["pivots"][s][k]).z for s in "lr" for k in ("heel", "ball"))
K = S.get("k") or LEG / FE["leg"]

# ---------------- source frame ----------------
sf = Vector(FE["forward"]); su = Vector((0, 0, 1)); sl = su.cross(sf).normalized()
def scomp(v): v = Vector(v); return Vector((v.dot(sl), v.dot(sf), v.dot(su)))
rest = FE.get("rest", {})
s_hip0 = scomp(rest["hips"]) if rest else scomp(D[0]["hips"])
s_ank0 = {s: scomp(rest[f"ank_{s}"]) if rest else scomp(D[0][f"ank_{s}"]) for s in "lr"}
s_ball0 = {s: scomp(rest[f"ball_{s}"]) if rest else scomp(D[0][f"ball_{s}"]) for s in "lr"}
s_ground = min(min(scomp(d[f"ball_{s}"]).z for d in D) for s in "lr")
s_ank_h = {s: min(scomp(d[f"ank_{s}"]).z for d in D) - s_ground for s in "lr"}   # ankle height when planted
SFPS = FE["fps"]; NS = len(D); PERIOD = (NS - 1) if LOOP else NS
travel = scomp(D[-1]["hips"]) - scomp(D[0]["hips"]) if LOOP else Vector()


def sample(key, t, kind="vec"):
    """source value at source-frame time t (0-based float); loops add the travel for positions"""
    if LOOP:
        cyc = math.floor(t / PERIOD); u = t - cyc * PERIOD
    else:
        cyc = 0; u = min(max(t, 0.0), NS - 1.0)
    i0 = int(math.floor(u)); i1 = min(i0 + 1, NS - 1); w = u - i0
    v0, v1 = D[i0][key], D[i1][key]
    if kind == "scalar": return v0 * (1 - w) + v1 * w
    v = [x * (1 - w) + y * w for x, y in zip(v0, v1)]
    if kind == "pos":
        p = scomp(v)
        if LOOP: p += travel * cyc
        return p
    return Vector(v)


# per-source-frame contact flags (low + slow), from ankle AND ball
cont = {s: [] for s in "lr"}
for i, d in enumerate(D):
    for s in "lr":
        an = scomp(d[f"ank_{s}"]); bl = scomp(d[f"ball_{s}"])
        h = min(an.z - s_ground - s_ank_h[s], bl.z - s_ground)
        j = min(i + 1, NS - 1); k0 = max(i - 1, 0)
        v = (scomp(D[j][f"ball_{s}"]) - scomp(D[k0][f"ball_{s}"])).to_2d().length * SFPS / max(1, j - k0)
        cont[s].append(h < S["contact_h"] * FE["leg"] and v < S["contact_v"] * FE["leg"])
def contact(s, t):
    u = (t % PERIOD) if LOOP else min(max(t, 0), NS - 1)
    return cont[s][int(round(u)) % NS] if LOOP else cont[s][int(round(u))]


def airborne(t):
    """height of the lowest source foot above its planted height (0 when any foot is on the ground)"""
    hs = []
    for s in "lr":
        an = sample(f"ank_{s}", t, "pos"); bl = sample(f"ball_{s}", t, "pos")
        hs.append(max(0.0, min(an.z - s_ground - s_ank_h[s], bl.z - s_ground)))
    return min(hs)


# ---------------- precompute body path (numbers only) ----------------
def tsrc(f):
    t_out = (f - 1 - (0 if LOOP else START)) / FPS
    return t_out * SPEED * SFPS
frames = range(1, N + 1)
body_off, body_z = {}, {}
_dz = [scomp(d["hips"]).z - s_hip0.z for d in D]
REF_DZ = sum(_dz) / len(_dz) if LOOP else _dz[0]
for f in frames:
    t = tsrc(f); hp = sample("hips", t, "pos"); d = hp - s_hip0
    air = airborne(t)
    # vertical: the neutral height (loop: mean, one-shot: first frame) is scaled by K only; vbody amplifies the
    # deviation from it (bob / crouch), vair the airborne height
    dz = d.z - air - REF_DZ
    off = Vector((d.x * K, d.y * K * S["fwd_scale"], REF_DZ * K + dz * K * S["vbody"] + air * K * S["vair"]))
    body_off[f] = off
# squash / stretch from the body's vertical motion
zs = [body_off[f].z for f in frames]
vz = [(zs[min(i + 1, N - 1)] - zs[max(i - 1, 0)]) * FPS / 2 for i in range(N)]
az = [(zs[min(i + 1, N - 1)] - 2 * zs[i] + zs[max(i - 1, 0)]) * FPS * FPS for i in range(N)]
vmax = max(1e-6, max(abs(v) for v in vz)); amax = max(1e-6, max(max(0.0, x) for x in az))
sq_raw = [1 + S["stretch"] * min(1.0, abs(vz[i]) / vmax) - S["squash"] * min(1.0, max(0.0, az[i]) / amax) for i in range(N)]
sq = [sum(sq_raw[max(0, i - 1):i + 2]) / len(sq_raw[max(0, i - 1):i + 2]) for i in range(N)]

ctrls = [C["root"], C["body"], C.get("head")] + [C["foot"][s] for s in "lr"] + \
        [b for s in "lr" for b in C.get("arms", {}).get(s, [])] + C.get("overlap", [])
ctrls = [c for c in ctrls if c]
RP = C.get("roll_prop", "roll")


def reset():
    for n in ctrls:
        b = P[n]; b.location = (0, 0, 0); b.scale = (1, 1, 1)
        if b.rotation_mode == "QUATERNION": b.rotation_quaternion = (1, 0, 0, 0)
        else: b.rotation_euler = (0, 0, 0)
    for s in "lr":
        if RP in P[C["foot"][s]]: P[C["foot"][s]][RP] = 0.0
    upd()


def body_rot(t):
    h = sample("hips_rot", t); c = sample("chest_rot", t); m = S["chest_mix"]
    e = [h[i] * (1 - m) + c[i] * m for i in range(3)]
    return rot(UP, S["yaw"] * e[2]) @ rot(LAT, S["lean"] * e[0]) @ rot(FWD, S["roll"] * e[1])


# foot pivots in the foot control's rest space
Ff = {s: RW(C["foot"][s]) for s in "lr"}
loc_piv = {s: {k: Ff[s].inverted() @ head_rest(C["pivots"][s][k]) for k in ("heel", "ball")} for s in "lr"}
loc_ank = {s: Ff[s].inverted() @ ank0[s] for s in "lr"}
tip_pts = {s: [loc_piv[s]["heel"], loc_piv[s]["ball"]] for s in "lr"}


def foot_matrix(s, flat_pos, pitch, pivot):
    """flat_pos: world translation offset of the flat foot; pitch deg (+ toe down) about pivot ('ankle'|'heel'|'ball')"""
    M0 = Matrix.Translation(flat_pos) @ Ff[s]
    pv = M0 @ (loc_ank[s] if pivot == "ankle" else loc_piv[s][pivot])
    return Matrix.Translation(pv) @ rot(LAT, pitch) @ Matrix.Translation(-pv) @ M0


state = {s: {"planted": None, "blend": Vector(), "left": 0, "prev_contact": None} for s in "lr"}
prevq = {}
bend_axis_cache = {}
bs_lean, bs_roll = [], []
report = {"frames": N, "k": round(K, 4), "contact_frames": {"l": 0, "r": 0}, "ext_fixed": 0, "pulled": 0}
def constrain(f, Mb, feet, T0, final=False):
    # ---- leg length window [min_extension, max_extension] x leg ----
    # A capture folds the knee (heel kicked up to the seat, knee drive, jump tuck); a leg WITHOUT a knee cannot: the
    # scaled ankle then rises straight to the hip and the leg collapses, the shoe going into the leg / body.
    # Planted legs move the body (lower if too long, raise if too short); airborne feet move along the hip->ankle line.
    Lmax = S["max_extension"] * LEG; Lmin = S["min_extension"] * LEG
    hip_w = {s: Mb @ (T0.inverted() @ hip0[s]) for s in "lr"}
    shift = 0.0
    clear = 0.06 * LEG                                                  # an airborne foot never skims the floor
    for s in "lr":
        Mf, c = feet[s]
        dvec = hip_w[s] - Mf @ loc_ank[s]; dxy = dvec.to_2d().length
        if not c:
            # swing foot passing under the hip: if even at its lowest allowed height it cannot keep the leg >= Lmin,
            # raise the body (a kneeless leg cannot fold: the body has to make room, like a waddle)
            if dvec.length < Lmin and dxy < Lmin:
                room = min((Mf @ p).z for p in tip_pts[s]) - GROUND - clear       # how much the foot may still go down
                need_v = math.sqrt(Lmin * Lmin - dxy * dxy)
                deficit = need_v - (dvec.z + max(0.0, room))
                if deficit > 0: shift = max(shift, deficit); report["raised"] = report.get("raised", 0) + 1
            continue
        if dvec.length > Lmax and dxy < Lmax:
            shift = min(shift, math.sqrt(Lmax * Lmax - dxy * dxy) - dvec.z); report["ext_fixed"] += 1
        elif dvec.length < Lmin and dxy < Lmin:
            shift = max(shift, math.sqrt(Lmin * Lmin - dxy * dxy) - dvec.z); report["comp_fixed"] = report.get("comp_fixed", 0) + 1
    if shift: Mb = Matrix.Translation(UP * shift) @ Mb; hip_w = {s: v + UP * shift for s, v in hip_w.items()}
    for s in "lr":
        Mf, c = feet[s]; anw = Mf @ loc_ank[s]; dvec = hip_w[s] - anw
        if dvec.length > Lmax:          # pull the foot toward the hip
            feet[s][0] = Matrix.Translation(dvec.normalized() * (dvec.length - Lmax)) @ Mf; report["pulled"] += 1
        elif dvec.length < Lmin and not c:   # push the foot DOWN (keeps its fore-aft path: no flip under the hip)
            dxy = dvec.to_2d().length
            down = dvec.z - math.sqrt(max(0.0, Lmin * Lmin - dxy * dxy))  # < 0: amount to lower the foot
            Mn = Matrix.Translation(UP * min(0.0, down)) @ Mf
            low = min((Mn @ p).z for p in tip_pts[s]) - GROUND - clear
            if low < 0: Mn = Matrix.Translation(UP * -low) @ Mn
            # the floor stopped the push (low body, pitched shoe): finish it horizontally, away from the hip (else back)
            d2 = hip_w[s] - Mn @ loc_ank[s]
            if d2.length < Lmin:
                if d2.dot(FWD) <= 0.2 * LEG: continue_h = False      # under / ahead of the hip: the body raise handles it
                else: continue_h = True
                hv = -FWD
                # move x along hv so that |d2 - hv x| = Lmin  (positive root)
                hd = hv.dot(d2); need = hd + math.sqrt(max(0.0, hd * hd + Lmin * Lmin - d2.length_squared))
                if continue_h: Mn = Matrix.Translation(hv * max(0.0, need)) @ Mn
            feet[s][0] = Mn; report["pushed"] = report.get("pushed", 0) + 1
    for s in "lr":
        r_ = (hip_w[s] - feet[s][0] @ loc_ank[s]).length / LEG
        if final and Lmin and r_ < S["min_extension"] - 0.01: report.setdefault("short", []).append([f, s, int(feet[s][1]), round(r_, 2)])
    return Mb, feet


PLAN = {}
for f in frames:
    t = tsrc(f); i = f - 1
    # ---- body ----
    T0 = RW(C["body"]); Rb = body_rot(t)
    R3 = Rb.to_3x3() @ T0.to_3x3()
    k_ = sq[i]; R3 = R3 @ Matrix.Diagonal((1 / math.sqrt(k_), k_, 1 / math.sqrt(k_)))   # bone Y = body up axis
    Mb = Matrix.Translation(T0.translation + vec(body_off[f])) @ R3.to_4x4()
    # ---- feet (computed before setting the body so the body can be lowered if a planted leg over-extends) ----
    feet = {}
    for s in "lr":
        an = sample(f"ank_{s}", t, "pos"); dA = an - s_ank0[s]
        air = airborne(t)
        dz = (an.z - s_ground - s_ank_h[s])
        # swing_lift: share of the source foot's own lift kept (heel kick / knee drive come from a knee; without one,
        # the full lift collapses the leg - keep ~0.4-0.6 and let the foot pitch tell the rest)
        swing_pos = vec(Vector((dA.x * K, dA.y * K * S["fwd_scale"], 0))) + UP * ((dz - air) * K * S["swing_lift"] + air * K * S["vair"])
        pitch = max(-S["pitch_max"], min(S["pitch_max"], S["foot_pitch"] * sample(f"fpitch_{s}", t, "scalar")))
        st = state[s]   # plant a little early (the shoe must not land sliding), lift on time
        c = contact(s, t) if st["planted"] is not None else (contact(s, t + S["contact_lead"]) or (f == 1 and contact(s, t)))
        pivot = "ball" if pitch > 0 else "heel"
        if not c and st["planted"] is None and contact(s, t + 2.0):
            # landing foot already touching the ground (target shoe bigger / lower than the source foot): plant now
            Mt = foot_matrix(s, swing_pos, pitch, "ankle")
            if min((Mt @ p).z for p in tip_pts[s]) - GROUND < 0.002 * LEG / 0.1: c = True
        if c:
            report["contact_frames"][s] += 1
            if st["planted"] is None:              # strike: plant where the swing put the foot (flat, on the ground)
                p = swing_pos.copy(); p.z = 0.0
                old = foot_matrix(s, swing_pos, pitch, "ankle"); new = foot_matrix(s, p, pitch, pivot)
                dd = old.translation - new.translation; p.x += dd.x; p.y += dd.y     # plant exactly under the landing shoe
                st["planted"] = p; st["blend"] = UP * dd.z; st["left"] = S["blend_frames"] if f > 1 else 0
            Mf = foot_matrix(s, st["planted"], pitch, pivot)
        else:
            if st["planted"] is not None:          # lift-off: same-frame offset between the two representations
                old = foot_matrix(s, st["planted"], pitch, pivot); new = foot_matrix(s, swing_pos, pitch, "ankle")
                st["blend"] = old.translation - new.translation; st["left"] = S["blend_frames"]; st["planted"] = None
            Mf = foot_matrix(s, swing_pos, pitch, "ankle")
        if f == 1: st["left"] = 0                   # first frame: nothing to blend from
        if st["left"] > 0:                          # offset decays (smoothstep) over blend_frames
            w = st["left"] / S["blend_frames"]; w = w * w * (3 - 2 * w); Mf = Matrix.Translation(st["blend"] * w) @ Mf; st["left"] -= 1
        # ground: lowest of heel / ball pivots never under the ground
        low = min((Mf @ p).z for p in tip_pts[s]) - GROUND
        if low < 0: Mf = Matrix.Translation(UP * -low) @ Mf
        feet[s] = [Mf, c]
    Mb, feet = constrain(f, Mb, feet, T0)
    PLAN[f] = [Mb, feet, T0]

# ---- pass B: smooth airborne foot paths (planted frames are anchors), then enforce the constraints again ----
def smooth_feet():
    for s in "lr":
        pos = {f: PLAN[f][1][s][0].translation.copy() for f in frames}
        air = [f for f in frames if not PLAN[f][1][s][1]]
        for _ in range(S["smooth_iter"]):
            new = {}
            for f in air:
                acc = Vector(); wsum = 0.0
                for d in range(-2, 3):
                    g = min(max(f + d, 1), N); w = (1.0, 0.75, 0.35)[abs(d)]
                    acc += pos[g] * w; wsum += w
                new[f] = acc / wsum
            pos.update(new)
        for f in air:
            Mf, c = PLAN[f][1][s]; PLAN[f][1][s][0] = Matrix.Translation(pos[f] - Mf.translation) @ Mf
def smooth_body():
    z = {f: PLAN[f][0].translation.z for f in frames}
    for f in frames:
        acc = 0.0; wsum = 0.0
        for d in range(-3, 4):
            g = min(max(f + d, 1), N); w = (1.0, 0.8, 0.5, 0.2)[abs(d)]; acc += z[g] * w; wsum += w
        sm = acc / wsum
        if sm > z[f]: PLAN[f][0] = Matrix.Translation(UP * (sm - z[f])) @ PLAN[f][0]   # only raise: constraints hold
for _ in range(2):
    smooth_body()
    smooth_feet()
    for f in frames:
        Mb, feet, T0 = PLAN[f]
        for s in "lr":   # floor first (smoothing may dip a foot), then the leg window
            Mf = feet[s][0]; low = min((Mf @ p).z for p in tip_pts[s]) - GROUND
            need = 0.0
            if not feet[s][1]:   # a MOVING airborne foot keeps a clearance growing with its speed (no floor scraping)
                pa = PLAN[max(f - 1, 1)][1][s][0].translation; pb = PLAN[min(f + 1, N)][1][s][0].translation
                v = (pb - pa).to_2d().length * FPS / max(1, min(f + 1, N) - max(f - 1, 1))
                need = 0.06 * LEG * min(1.0, v / (2.0 * LEG))
            if low < need: feet[s][0] = Matrix.Translation(UP * (need - low)) @ Mf
        PLAN[f][0], PLAN[f][1] = constrain(f, Mb, feet, T0, final=_ == 1)
        if os.environ.get("RFC_DEBUG") and str(f) in os.environ["RFC_DEBUG"].split(","):   # RFC_DEBUG=2,17 -> frames
            for s_ in "lr":
                Mf_ = PLAN[f][1][s_][0]; print("DBG", _, f, s_, "c", PLAN[f][1][s_][1], "low", round(min((Mf_ @ p).z for p in tip_pts[s_]) - GROUND, 4),
                                                 "ratio", round((PLAN[f][0] @ (T0.inverted() @ hip0[s_]) - Mf_ @ loc_ank[s_]).length / LEG, 3))

for f in frames:
    reset(); t = tsrc(f); i = f - 1
    Mb, feet, T0 = PLAN[f]
    setw(C["body"], Mb)
    for s in "lr":
        setw(C["foot"][s], feet[s][0])
    # ---- head ----
    if C.get("head"):
        # head = body rotation x head_follow  +  source head-vs-chest motion x head  (a big head that stays level hides
        # the body lean: let it follow the body, keep only part of the human head stabilisation)
        hr = sample("head_rot", t); cr = sample("chest_rot", t); Hh = CW(C["head"]); pv = Hh.translation
        rel = [hr[j] - cr[j] for j in range(3)]; hf = S["head_follow"]
        e = [S["chest_mix"] * cr[j] + (1 - S["chest_mix"]) * sample("hips_rot", t)[j] for j in range(3)]
        target = rot(UP, S["yaw"] * (hf * e[2] + S["head"] * rel[2])) @ rot(LAT, S["lean"] * hf * e[0] + S["head"] * rel[0]) @                  rot(FWD, S["roll"] * (hf * e[1] + S["head"] * rel[1]))
        setw(C["head"], Matrix.Translation(pv) @ (target.to_3x3() @ RW(C["head"]).to_3x3()).to_4x4() @ Matrix.Diagonal(Hh.to_scale().to_4d()))
    # ---- arms: aim upper arm and forearm along the source directions ----
    body_R = CW(C["body"]).to_3x3().normalized() @ RW(C["body"]).to_3x3().inverted()
    for s, side in (("l", 1), ("r", -1)):
        ch = C.get("arms", {}).get(s)
        if not ch: continue
        for seg, key in ((0, f"ua_{s}"), (1, f"fa_{s}")):
            if key not in D[0]: break
            v = sample(key, t); v = vec(scomp(v)).normalized()
            # clearance in the body frame: never toward the body, and the higher the arm the more outward
            bl = body_R @ LAT * side; bu = body_R @ UP
            out = v.dot(bl); upc = v.dot(bu)
            need = max(math.sin(math.radians(S["arm_out_min"])), S["arm_up_out"] * max(0.0, upc))
            if out < need:
                v = (v + bl * (need - out)).normalized()
            Mw = CW(ch[seg]); cur = (CW(ch[seg + 1]).translation - Mw.translation).normalized() if seg + 1 < len(ch) else (Mw.to_3x3() @ Vector((0, 1, 0))).normalized()
            q = cur.rotation_difference(v); pv = Mw.translation
            setw(ch[seg], Matrix.Translation(pv) @ q.to_matrix().to_4x4() @ Matrix.Translation(-pv) @ Mw)
    bs_lean.append(Rb); upd()
    for n in ctrls:
        bb = P[n]
        if bb.rotation_mode == "QUATERNION":
            qq = bb.rotation_quaternion.copy()
            if n in prevq and prevq[n].dot(qq) < 0: qq.negate(); bb.rotation_quaternion = qq
            prevq[n] = qq.copy(); bb.keyframe_insert("rotation_quaternion", frame=f)
        else: bb.keyframe_insert("rotation_euler", frame=f)
        bb.keyframe_insert("location", frame=f); bb.keyframe_insert("scale", frame=f)
    for s in "lr":
        if RP in P[C["foot"][s]]: P[C["foot"][s]].keyframe_insert(f'["{RP}"]', frame=f)

# overlap (antenna, ears, tail): spring lag of the body's rotation, keyed in a second pass
OV = C.get("overlap", [])
if OV:
    import numpy as np
    from gait_planner import spring
    sc.frame_set(1)
    lean = []; rollv = []
    for f in frames:
        sc.frame_set(f); Mb = CW(C["body"]); y = (Mb.to_3x3() @ Vector((0, 1, 0))).normalized()
        lean.append(math.degrees(math.atan2(y.dot(FWD), y.dot(UP)))); rollv.append(math.degrees(math.atan2(y.dot(LAT), y.dot(UP))))
    acc = np.gradient(np.gradient(np.array([body_off[f].z for f in frames]))) * FPS * FPS
    lean = np.array(lean); rollv = np.array(rollv)
    lag_x = (spring(lean, FPS, 3.0, 0.25) - lean) * 1.6 - np.clip(acc / max(1e-6, np.abs(acc).max()), -1, 1) * 8.0
    lag_y = (spring(rollv, FPS, 3.0, 0.25) - rollv) * 1.6
    for f in frames:
        sc.frame_set(f)
        for n in OV:
            Mw = CW(n); pv = Mw.translation; bR = CW(C["body"]).to_3x3().normalized()
            Mn = Matrix.Translation(pv) @ rot(bR @ LAT, -float(lag_x[f - 1])) @ rot(bR @ FWD, float(lag_y[f - 1])) @ Matrix.Translation(-pv) @ Mw
            setw(n, Mn); P[n].keyframe_insert("rotation_quaternion" if P[n].rotation_mode == "QUATERNION" else "rotation_euler", frame=f)

arm["retarget_features"] = json.dumps({"features": os.path.basename(FEAT), **{k: v for k, v in S.items()}})
print("RETARGET", json.dumps(report))
sc.frame_set(1)
if "--preview" in opt:
    out = opt["--preview"]; os.makedirs(out, exist_ok=True)
    H = max((o.matrix_world @ Vector(c)).z for o in bpy.data.objects if o.type == "MESH" and o.visible_get() and not o.name.startswith("WGT") for c in o.bound_box) - GROUND
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 0, GROUND)); g = bpy.context.object; g.scale = (60 * H, 60 * H, 1)
    m = bpy.data.materials.new("grid"); m.use_nodes = True; nt = m.node_tree; bsdf = nt.nodes["Principled BSDF"]
    ck = nt.nodes.new("ShaderNodeTexChecker"); ck.inputs["Scale"].default_value = 120; ck.inputs["Color1"].default_value = (0.34, 0.37, 0.33, 1)
    ck.inputs["Color2"].default_value = (0.27, 0.30, 0.27, 1); nt.links.new(ck.outputs[0], bsdf.inputs["Base Color"]); g.data.materials.append(m)
    w = bpy.data.worlds.new("w"); w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (0.55, 0.63, 0.75, 1); sc.world = w
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN")); sun.data.energy = 3.0; sun.rotation_euler = (0.9, 0, 0.6); sc.collection.objects.link(sun)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam; cam.data.lens = 50
    tgt = bpy.data.objects.new("tgt", None); sc.collection.objects.link(tgt)
    view = opt.get("--view", "3q")
    for f in frames:
        sc.frame_set(f); pv = CW(C["body"]).translation
        tgt.location = Vector((pv.x, pv.y, GROUND + 0.5 * H + 0.6 * max(0.0, body_off[f].z))); tgt.keyframe_insert("location", frame=f)
        if view == "side": cam.location = tgt.location + LAT * 2.4 * H + UP * 0.05 * H
        else: cam.location = tgt.location + LAT * 2.6 * H + FWD * 1.3 * H + UP * 0.1 * H
        cam.keyframe_insert("location", frame=f)
    c = cam.constraints.new("TRACK_TO"); c.target = tgt; c.track_axis = "TRACK_NEGATIVE_Z"; c.up_axis = "UP_Y"
    sc.render.engine = "BLENDER_EEVEE"; sc.render.resolution_x, sc.render.resolution_y = 640, 360
    sc.render.filepath = out + "/f_"; sc.render.image_settings.file_format = "PNG"
    bpy.ops.wm.save_as_mainfile(filepath=DST); bpy.ops.render.render(animation=True)
else:
    bpy.ops.wm.save_as_mainfile(filepath=DST)
print("DONE", DST)
