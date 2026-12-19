"""Extract locomotion features from a motion-capture clip (FBX / BVH / GLB) -> JSON for cycle_fit.py.

  blender -b --python mocap_features.py -- <clip.fbx|bvh|glb> <out.json> [--map auto|mixamo|ue|map.json]

World-space per frame: hips position + rotation delta from rest (deg, character axes: x = pitch about lat, y = roll
about the facing axis, z = yaw about up),
chest / head deltas, ankle / ball / toe-tip positions, foot pitch (deg, + = toe down vs rest), upper-arm swing in the
sagittal plane (deg, + = forward), elbow angle. Also fps, frame range, leg length (hip->ankle at rest), facing axis.
Mapping presets match three-d-rigging/scripts/humanoid_control_rig.py (role -> bone name)."""
import bpy, sys, json, math, os
from mathutils import Vector

PRESETS = {
    "mixamo": {"pelvis": "mixamorig:Hips", "chest": "mixamorig:Spine2", "head": "mixamorig:Head",
               **{f"{r}_{s}": f"mixamorig:{S}{b}" for s, S in (("l", "Left"), ("r", "Right")) for r, b in
                  (("upperarm", "Arm"), ("lowerarm", "ForeArm"), ("hand", "Hand"), ("thigh", "UpLeg"), ("calf", "Leg"),
                   ("foot", "Foot"), ("toe", "ToeBase"), ("toe_end", "Toe_End"))}},
    "ue": {"pelvis": "pelvis", "chest": "spine_03", "head": "head",
           **{f"{r}_{s}": f"{b}_{s}" for s in "lr" for r, b in (("upperarm", "upperarm"), ("lowerarm", "lowerarm"), ("hand", "hand"),
                                                               ("thigh", "thigh"), ("calf", "calf"), ("foot", "foot"), ("toe", "ball"), ("toe_end", "ball_leaf"))}},
    "bvh": {"pelvis": "Hips", "chest": "Spine1", "head": "Head",
            **{f"{r}_{s}": f"{S}{b}" for s, S in (("l", "Left"), ("r", "Right")) for r, b in
               (("upperarm", "Arm"), ("lowerarm", "ForeArm"), ("hand", "Hand"), ("thigh", "UpLeg"), ("calf", "Leg"), ("foot", "Foot"),
                ("toe", "ToeBase"), ("toe_end", "ToeBase_End"))}},
}
a = sys.argv[sys.argv.index("--") + 1:]; opt = {a[i]: a[i + 1] for i in range(2, len(a) - 1, 2)}
bpy.ops.wm.read_factory_settings(use_empty=True)
ext = os.path.splitext(a[0])[1].lower()
if ext == ".fbx": bpy.ops.import_scene.fbx(filepath=a[0], automatic_bone_orientation=False)
elif ext == ".bvh": bpy.ops.import_anim.bvh(filepath=a[0], update_scene_fps=True, update_scene_duration=True)
else: bpy.ops.import_scene.gltf(filepath=a[0])
sc = bpy.context.scene; A = next(o for o in bpy.data.objects if o.type == "ARMATURE")
names = {b.name.lower(): b.name for b in A.data.bones}
spec = opt.get("--map", "auto")
if spec in PRESETS: preset = PRESETS[spec]
elif spec != "auto": preset = json.load(open(spec))
else: preset = max(PRESETS.values(), key=lambda p: sum(1 for v in p.values() if v.lower() in names))
MAP = {k: names.get(v.lower()) for k, v in preset.items()}
miss = [k for k, v in MAP.items() if v is None and not k.startswith("toe_end")]
assert not miss, f"unmapped roles {miss}; pass --map map.json"
act = A.animation_data.action; F0, F1 = int(act.frame_range[0]), int(act.frame_range[1])
Mw = A.matrix_world; Pb = A.pose.bones
def w(r, tail=False): pb = Pb[MAP[r]]; return Mw @ (pb.tail if tail else pb.head)
def wr(r, tail=False): b = A.data.bones[MAP[r]]; return Mw @ (b.tail_local if tail else b.head_local)
def R(r): x = (Mw @ Pb[MAP[r]].matrix).to_3x3(); x.normalize(); return x
def R0(r): x = (Mw @ A.data.bones[MAP[r]].matrix_local).to_3x3(); x.normalize(); return x
toe_r = "toe_end" if MAP.get("toe_end_l") else "toe"
fwd = (wr(f"{toe_r}_l", toe_r == "toe") - wr("foot_l")); fwd.z = 0; fwd.normalize()
leg = (wr("thigh_l") - wr("foot_l")).length
from mathutils import Matrix
LATV = Vector((0, 0, 1)).cross(fwd).normalized(); C = Matrix((LATV, fwd, Vector((0, 0, 1)))).transposed()   # columns lat, fwd, up
def eul(Rd):
    """rotation delta in CHARACTER axes: x = about lat (+ = lean forward), y = about fwd, z = about up (+ = turn left)"""
    # (lat, fwd, up) is a LEFT-handed frame: conjugating by it flips every rotation sense, hence the minus signs
    # (checked on a capture: spine tilted 10 deg toward the travel direction -> x = +10). Rebuild the world delta with
    # rotation_from_features() below, never by feeding these angles to a right-handed Euler directly.
    e = (C.transposed() @ Rd @ C).to_euler("ZXY"); return [-math.degrees(e.x), -math.degrees(e.y), -math.degrees(e.z)]


def rotation_from_features(xyz, lat, fwd):
    """inverse of eul(): world rotation delta (3x3) from the [x, y, z] degrees stored in the JSON"""
    from mathutils import Euler, Matrix as M3
    Cm = M3((lat, fwd, Vector((0, 0, 1)))).transposed()
    E = Euler([-math.radians(v) for v in xyz], "ZXY").to_matrix()
    return Cm @ E @ Cm.transposed()
def pitch(v): return math.degrees(math.atan2(-v.z, max(1e-9, v.to_2d().length)))
rest_fp = {s: pitch(wr(f"toe_{s}") - wr(f"foot_{s}")) for s in "lr"}
out = {"fps": sc.render.fps / sc.render.fps_base, "frames": [F0, F1], "leg": leg, "forward": list(fwd), "map": MAP, "data": [],
       "rest": {"hips": list(wr("pelvis")), **{f"{k}_{s}": list(wr(f"{r}_{s}")) for s in "lr" for k, r in (("ank", "foot"), ("ball", "toe"))}}}
for f in range(F0, F1 + 1):
    sc.frame_set(f); d = {"f": f, "hips": list(w("pelvis")), "hips_rot": eul(R("pelvis") @ R0("pelvis").inverted()),
                          "chest_rot": eul(R("chest") @ R0("chest").inverted()), "head_rot": eul(R("head") @ R0("head").inverted())}
    for r in ("pelvis", "chest", "head"):        # exact world rotation deltas (quaternion w, x, y, z) for retargeting
        d[f"{r}_q"] = list((R(r) @ R0(r).inverted()).to_quaternion())
    for s in "lr":
        d[f"ank_{s}"] = list(w(f"foot_{s}")); d[f"ball_{s}"] = list(w(f"toe_{s}"))
        d[f"tip_{s}"] = list(w(f"toe_end_{s}") if MAP.get(f"toe_end_{s}") else w(f"toe_{s}", True))
        d[f"fpitch_{s}"] = pitch(w(f"toe_{s}") - w(f"foot_{s}")) - rest_fp[s]
        ua = (w(f"lowerarm_{s}") - w(f"upperarm_{s}")).normalized(); fa = (w(f"hand_{s}") - w(f"lowerarm_{s}")).normalized()
        d[f"arm_{s}"] = math.degrees(math.atan2(ua.dot(fwd), -ua.z)); d[f"elbow_{s}"] = math.degrees(ua.angle(fa))
        d[f"ua_{s}"] = list(ua); d[f"fa_{s}"] = list(fa)          # world directions upper arm / forearm (3D arm transfer)
    out["data"].append(d)
json.dump(out, open(a[1], "w"))
print("FEATURES", a[1], "frames", F0, F1, "fps", out["fps"], "leg %.3f" % leg, "forward", [round(x, 2) for x in fwd])
