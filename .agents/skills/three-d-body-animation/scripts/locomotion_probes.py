"""Locomotion probes on an animated control rig (humanoid_control_rig.py naming, prop 'control_rig_map').

  blender -b --python locomotion_probes.py -- <anim.blend> [--frames a-b] [--json out.json] [--controls map.json]
  (--controls: generic rig of apply_gait_controls.py; the map needs "foot_meshes": {"l": [objects], "r": [...]})

Per foot, on the EVALUATED skinned mesh (vertices weighted > 0.5 to the foot / toe bones):
  sole penetration (min z below the ground), planted slide (horizontal motion of the vertices touching the ground between
  consecutive frames), floor scraping (touching vertices moving > ~0.5 body height / s), max lift; per leg: extension ratio (hip->ankle / thigh+shin, keep < ~0.97 to avoid IK pops);
  knee direction (cos with the facing direction, must stay > 0). Prints 'PROBE ... PASS|REVISE'."""
import bpy, sys, json, math
import numpy as np
from mathutils import Vector

a = sys.argv[sys.argv.index("--") + 1:]; opt = {a[i]: a[i + 1] for i in range(1, len(a) - 1, 2)}
bpy.ops.wm.open_mainfile(filepath=a[0])
sc = bpy.context.scene
CM = json.load(open(opt["--controls"])) if "--controls" in opt else None
if CM:      # generic rig (apply_gait_controls.py map): rigid foot meshes, hip / ankle bones, no knee check
    arm = bpy.data.objects[CM["armature"]] if CM.get("armature") else next(o for o in bpy.data.objects if o.type == "ARMATURE")
    P = arm.pose.bones; AW = arm.matrix_world
    GZ = min((AW @ arm.data.bones[CM["pivots"][s][k]].head_local).z for s in "lr" for k in ("heel", "ball"))
    FWD = (AW @ arm.data.bones[CM["pivots"]["l"]["ball"]].head_local) - (AW @ arm.data.bones[CM["pivots"]["l"]["heel"]].head_local); FWD.z = 0; FWD.normalize()
    feet_objs = {s: CM["foot_meshes"][s] for s in "lr"}
    H = max((o.matrix_world @ Vector(c)).z for o in bpy.data.objects if o.type == "MESH" and o.visible_get() for c in o.bound_box) - GZ
    hipb = {s: CM["hip"][s] for s in "lr"}; ankb = {s: CM["ankle"][s] for s in "lr"}; kneeb = None
    L = {s: (arm.data.bones[hipb[s]].head_local - arm.data.bones[ankb[s]].head_local).length for s in "lr"}
    idx = {(s, on): None for s in "lr" for on in feet_objs[s]}
else:
    arm = next(o for o in bpy.data.objects if "control_rig_map" in o)
    M = json.loads(arm["control_rig_map"]); FWD = Vector(arm["control_rig_forward"]); GZ = arm.get("control_rig_ground", 0.0)
    P = arm.pose.bones; AW = arm.matrix_world
    meshes = [o for o in bpy.data.objects if o.type == "MESH" and any(md.type == "ARMATURE" and md.object == arm for md in o.modifiers)]
    H = max((o.matrix_world @ v.co).z for o in meshes for v in o.data.vertices) - GZ
    idx = {}
    for s in "lr":
        groups = [M[f"foot_{s}"]] + ([M[f"toe_{s}"]] if M.get(f"toe_{s}") else [])
        for o in meshes:
            gi = [o.vertex_groups[g].index for g in groups if g in o.vertex_groups]
            sel = [v.index for v in o.data.vertices if any(e.group in gi and e.weight > 0.5 for e in v.groups)]
            if sel: idx[(s, o.name)] = np.array(sel)
    hipb = {s: M[f"thigh_{s}"] for s in "lr"}; ankb = {s: M[f"foot_{s}"] for s in "lr"}; kneeb = {s: M[f"calf_{s}"] for s in "lr"}
    L = {s: (P[M[f"calf_{s}"]].head - P[M[f"thigh_{s}"]].head).length + (P[M[f"foot_{s}"]].head - P[M[f"calf_{s}"]].head).length for s in "lr"}
f0, f1 = (map(int, opt["--frames"].split("-")) if "--frames" in opt else (sc.frame_start, sc.frame_end))
mn = {s: 9.0 for s in "lr"}; pen = {s: 0.0 for s in "lr"}; slide = {s: [] for s in "lr"}; scrape = {s: [] for s in "lr"}; lift = {s: 0.0 for s in "lr"}; ext = {s: 0.0 for s in "lr"}; knee = {s: 1.0 for s in "lr"}
prev = {}
TOUCH = 0.004 * H
for f in range(f0, f1 + 1):
    sc.frame_set(f); dg = bpy.context.evaluated_depsgraph_get()
    pts = {"l": [], "r": []}
    for (s, on), ii in idx.items():
        ob = bpy.data.objects[on].evaluated_get(dg); me = ob.to_mesh()
        co = np.empty(len(me.vertices) * 3); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
        if ii is not None: co = co[ii]
        Mw = np.array(ob.matrix_world); co = co @ Mw[:3, :3].T + Mw[:3, 3]; pts[s].append(co); ob.to_mesh_clear()
    for s in "lr":
        c = np.concatenate(pts[s]); z = c[:, 2] - GZ
        pen[s] = min(pen[s], z.min()); lift[s] = max(lift[s], z.min())
        if s in prev:
            touch = (z < TOUCH) & (prev[s][:, 2] - GZ < TOUCH)
            if touch.any():
                mv = np.linalg.norm((c[touch] - prev[s][touch])[:, :2], axis=1).max()
                # a touching vertex moving faster than ~0.5 body height / s is a foot dragging / scraping, not a plant
                (scrape[s] if mv * sc.render.fps > 0.5 * H else slide[s]).append(mv)
        prev[s] = c
        hip = AW @ P[hipb[s]].head; an = AW @ P[ankb[s]].head
        r_ = (an - hip).length / (L[s] * AW.to_scale()[0]); ext[s] = max(ext[s], r_); mn[s] = min(mn[s], r_)
        if kneeb:
            kn = AW @ P[kneeb[s]].head; d = (an - hip).normalized(); o = kn - (hip + d * (kn - hip).dot(d))
            if o.length > 0.003 * H: knee[s] = min(knee[s], o.normalized().dot(FWD))
res = {}
def rep(k, ok, v): res[k] = ("PASS" if ok else "REVISE", v); print(f"PROBE {k:34s} {'PASS' if ok else 'REVISE'}  {v}")
for s in "lr":
    rep(f"{s} sole penetration", pen[s] > -0.003 * H, f"{pen[s]*1000:.1f} mm")
    sl = max(slide[s]) if slide[s] else 0.0
    rep(f"{s} planted slide / frame", sl < 0.003 * H, f"max {sl*1000:.1f} mm, mean {np.mean(slide[s])*1000 if slide[s] else 0:.2f} mm")
    rep(f"{s} no floor scraping (fast + touching)", len(scrape[s]) == 0, f"{len(scrape[s])} frames, max {max(scrape[s])*1000 if scrape[s] else 0:.0f} mm")
    lim = (CM or {}).get("max_extension", 0.985) + (0.005 if CM else 0)
    rep(f"{s} leg extension", ext[s] < lim, f"max {ext[s]:.3f} (limit {lim:.3f})")
    if CM and CM.get("min_extension"): rep(f"{s} leg compression", mn[s] > CM["min_extension"] - 0.01, f"min {mn[s]:.2f} (limit {CM['min_extension']:.2f}; below it the foot enters the leg / body)")
    if kneeb: rep(f"{s} knee faces forward", knee[s] > 0.2, f"min cos {knee[s]:.2f}")
    print(f"      info {s}: max sole lift {lift[s]*1000:.0f} mm")
print("SUMMARY", sum(v[0] == "PASS" for v in res.values()), "/", len(res))
if "--json" in opt: json.dump(res, open(opt["--json"], "w"), indent=1)
