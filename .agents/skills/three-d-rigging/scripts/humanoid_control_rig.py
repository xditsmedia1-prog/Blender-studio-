"""Generic humanoid CONTROL RIG on top of an existing skinned skeleton (deform bones and weights untouched).

  blender -b --python humanoid_control_rig.py -- <in.blend> <out.blend> [--map auto|ue|mixamo|<map.json>] [--armature NAME]

Builds (prefixes: CTRL_ animator controls, MCH_ mechanism):
  CTRL_root            master / placement; props arm_ik_l / arm_ik_r (0 FK .. 1 IK)
  CTRL_torso           centre of gravity; hips (pelvis) and the first spine bone both hang from it -> hips rotate alone
  spine / neck / head / clavicles / fingers: FK = the deform bones themselves
  legs  IK: CTRL_foot_<s> (ankle pivot, prop 'roll' deg: <0 heel pivot toe-up, >0 heel lift on the ball), CTRL_toe_<s>,
        CTRL_knee_<s> pole (follows the foot); knee locked to its measured hinge axis
  arms  FK chain CTRL_FK_* + IK chain MCH_IK_* -> CTRL_IK_hand_<s>, CTRL_elbow_<s> pole (follows the chest);
        deform arm bones blend FK/IK with COPY_TRANSFORMS; snap operators in text block 'rig_tools.py' (sidebar 'Rig')
The role->bone map is stored on the armature (prop 'control_rig_map') for the qualification / retarget / gait scripts.
Print line 'RIG_REPORT {...}' : pole angles, hinge axes, rest deviation (must be ~0)."""
import bpy, sys, json, math, re
from mathutils import Vector, Matrix, Quaternion

PRESETS = {
    "ue": {"root": "root", "pelvis": "pelvis", "spine": ["spine_01", "spine_02", "spine_03"], "neck": "neck_01", "head": "head",
           **{f"{r}_{s}": f"{b}_{s}" for s in "lr" for r, b in (("clavicle", "clavicle"), ("upperarm", "upperarm"), ("lowerarm", "lowerarm"),
                                                               ("hand", "hand"), ("thigh", "thigh"), ("calf", "calf"), ("foot", "foot"), ("toe", "ball"))}},
    "mixamo": {"root": None, "pelvis": "mixamorig:Hips", "spine": ["mixamorig:Spine", "mixamorig:Spine1", "mixamorig:Spine2"],
               "neck": "mixamorig:Neck", "head": "mixamorig:Head",
               **{f"{r}_{s}": f"mixamorig:{S}{b}" for s, S in (("l", "Left"), ("r", "Right")) for r, b in
                  (("clavicle", "Shoulder"), ("upperarm", "Arm"), ("lowerarm", "ForeArm"), ("hand", "Hand"), ("thigh", "UpLeg"),
                   ("calf", "Leg"), ("foot", "Foot"), ("toe", "ToeBase"))}},
}


def resolve_map(arm, spec):
    names = {b.name.lower(): b.name for b in arm.data.bones}
    def fix(m):
        out = {}
        for k, v in m.items():
            if v is None: out[k] = None
            elif isinstance(v, list): out[k] = [names.get(x.lower()) for x in v]
            else: out[k] = names.get(v.lower())
        return out
    if spec not in ("auto", None) and spec in PRESETS: return fix(PRESETS[spec])
    if spec not in ("auto", None): return fix(json.load(open(spec)))
    best = max(PRESETS, key=lambda p: sum(1 for v in PRESETS[p].values() for x in (v if isinstance(v, list) else [v]) if x and x.lower() in names))
    return fix(PRESETS[best])


def main(SRC, DST, MAP="auto", ARM=None):
    bpy.ops.wm.open_mainfile(filepath=SRC)
    arm = bpy.data.objects[ARM] if ARM else next(o for o in bpy.data.objects if o.type == "ARMATURE")
    M = resolve_map(arm, MAP)
    need = ["pelvis", "spine", "head"] + [f"{r}_{s}" for s in "lr" for r in ("upperarm", "lowerarm", "hand", "thigh", "calf", "foot")]
    missing = [k for k in need if not M.get(k) or (isinstance(M[k], list) and not all(M[k]))]
    assert not missing, f"bone map incomplete: {missing}"
    vl = bpy.context.view_layer; vl.objects.active = arm
    for o in bpy.data.objects: o.select_set(o == arm)
    AW = arm.matrix_world.copy(); AWi = AW.inverted()
    rest_before = {b.name: b.matrix_local.copy() for b in arm.data.bones}
    B = arm.data.bones
    def W(n, tail=False): return AW @ (B[n].tail_local if tail else B[n].head_local)
    # ---- measure: up, forward, ground, heel from the skinned mesh ----
    up = Vector((0, 0, 1))
    fwd = Vector(((W(M["toe_l"]) if M.get("toe_l") else W(M["foot_l"], True)) - W(M["foot_l"])).to_tuple()); fwd.z = 0; fwd.normalize()
    lat = fwd.cross(up).normalized()          # character's right... sign irrelevant, used as an axis
    meshes = [o for o in bpy.data.objects if o.type == "MESH" and any(md.type == "ARMATURE" and md.object == arm for md in o.modifiers)]
    ground = min((o.matrix_world @ v.co).z for o in meshes for v in o.data.vertices) if meshes else 0.0
    heel = {}
    for s in "lr":
        ank = W(M[f"foot_{s}"]); best = None
        for o in meshes:
            g = o.vertex_groups.get(M[f"foot_{s}"])
            if not g: continue
            for v in o.data.vertices:
                if any(e.group == g.index and e.weight > 0.5 for e in v.groups):
                    p = o.matrix_world @ v.co
                    d = (p - ank).dot(fwd)
                    if best is None or d < best: best = d
        back = best if best is not None else -0.3 * ((W(M[f"foot_{s}"], True) - ank).length)
        heel[s] = ank + fwd * back; heel[s].z = ground
    # ---- edit bones ----
    bpy.ops.object.mode_set(mode="EDIT"); E = arm.data.edit_bones
    def L(v): return AWi @ v
    def new(n, h, t, parent=None, roll=0.0):
        b = E.new(n); b.head, b.tail = L(h), L(t); b.roll = roll; b.use_deform = False
        b.parent = E[parent] if parent else None; return b
    def copy_of(n, src, parent):
        s_ = E[src]; b = E.new(n); b.head, b.tail, b.roll = s_.head.copy(), s_.tail.copy(), s_.roll
        b.use_deform = False; b.parent = E[parent] if parent else None; return b
    size = (W(M["head"]) - Vector((0, 0, ground))).length
    rep_prebend = {}
    new("CTRL_root", Vector((W(M["pelvis"]).x, W(M["pelvis"]).y, ground)), Vector((W(M["pelvis"]).x, W(M["pelvis"]).y, ground)) + fwd * 0.25 * size)
    if M.get("root"): E[M["root"]].parent = E["CTRL_root"]
    ph = W(M["pelvis"]); new("CTRL_torso", ph, ph + fwd * 0.12 * size, "CTRL_root")
    E[M["pelvis"]].parent = E["CTRL_torso"]; E[M["pelvis"]].use_connect = False
    E[M["spine"][0]].parent = E["CTRL_torso"]; E[M["spine"][0]].use_connect = False
    for s in "lr":
        ank = W(M[f"foot_{s}"]); toe = W(M[f"toe_{s}"]) if M.get(f"toe_{s}") else W(M[f"foot_{s}"], True); toe_g = Vector((toe.x, toe.y, ground))
        flen = 0.12 * size
        new(f"CTRL_foot_{s}", ank, ank + fwd * flen, "CTRL_root")
        new(f"MCH_heel_{s}", heel[s], heel[s] + fwd * 0.05 * size, f"CTRL_foot_{s}")
        new(f"MCH_ballpiv_{s}", toe_g, toe_g + fwd * 0.05 * size, f"MCH_heel_{s}")
        copy_of(f"MCH_ankle_{s}", M[f"foot_{s}"], f"MCH_ballpiv_{s}")
        if M.get(f"toe_{s}"): copy_of(f"CTRL_toe_{s}", M[f"toe_{s}"], f"MCH_heel_{s}")
        knee = W(M[f"calf_{s}"]); leg = (W(M[f"thigh_{s}"]) - ank).length
        new(f"CTRL_knee_{s}", knee + fwd * 0.55 * leg, knee + fwd * 0.65 * leg, f"CTRL_foot_{s}")
        for part, par in (("upperarm", M.get(f"clavicle_{s}") or M["spine"][-1]), ("lowerarm", f"CTRL_FK_upperarm_{s}"), ("hand", f"CTRL_FK_lowerarm_{s}")):
            copy_of(f"CTRL_FK_{part}_{s}", M[f"{part}_{s}"], par)
        # elbow hinge: the FK and IK arm bones get a roll that puts their local X exactly on the hinge axis (imported
        # skeletons have arbitrary rolls); '_out' children keep the deform rest geometry and feed the deform bones
        dl = (W(M[f"hand_{s}"]) - W(M[f"lowerarm_{s}"])).normalized()
        hinge = dl.cross(fwd); hinge = hinge if hinge.length > 1e-3 else dl.cross(up)
        hinge_a = (AWi.to_3x3() @ hinge.normalized()).normalized()
        par = M.get(f"clavicle_{s}") or M["spine"][-1]
        u = copy_of(f"MCH_IK_upperarm_{s}", M[f"upperarm_{s}"], par)
        b = copy_of(f"MCH_IK_lowerarm_{s}", M[f"lowerarm_{s}"], f"MCH_IK_upperarm_{s}"); b.use_connect = True
        # a perfectly straight chain is a dead point for the IK solver (it stays straight and ignores the pole):
        # remembered here and fixed in pose mode by a small permanent bend on the MCH forearm (the solver's start state)
        if (u.tail - u.head).normalized().angle((b.tail - b.head).normalized()) < math.radians(3): rep_prebend[s] = True
        for part in ("upperarm", "lowerarm"):
            for pre in ("CTRL_FK", "MCH_IK"):
                bb = E[f"{pre}_{part}_{s}"]; bb.align_roll(hinge_a.cross((bb.tail - bb.head).normalized()))
                copy_of(f"{pre}_{part}_{s}_out", M[f"{part}_{s}"], f"{pre}_{part}_{s}")
        copy_of(f"CTRL_IK_hand_{s}", M[f"hand_{s}"], "CTRL_root")
        elb = W(M[f"lowerarm_{s}"]); alen = (W(M[f"hand_{s}"]) - W(M[f"upperarm_{s}"])).length
        new(f"CTRL_elbow_{s}", elb - fwd * 0.5 * alen, elb - fwd * 0.6 * alen, M["spine"][-1])
    bpy.ops.object.mode_set(mode="POSE")
    for n, Mr in rest_before.items():
        assert (B[n].matrix_local.translation - Mr.translation).length < 1e-5, f"rest moved: {n}"
    P = arm.pose.bones
    rep = {"map": M, "forward": tuple(round(x, 3) for x in fwd), "arm_straight_at_rest": rep_prebend}

    def drv(owner, path, idx, expr, var_path):
        fc = owner.driver_add(path, idx) if idx is not None else owner.driver_add(path)
        d = fc.driver; d.type = "SCRIPTED"; d.expression = expr
        v = d.variables.new(); v.name = "v"; v.type = "SINGLE_PROP"
        v.targets[0].id_type = "OBJECT"; v.targets[0].id = arm; v.targets[0].data_path = var_path

    def hinge_lock(pb, bend_axis_world):
        """lock IK to the local axis closest to the measured hinge (X or Z); returns that axis name or None"""
        R = (AW.to_3x3() @ pb.bone.matrix_local.to_3x3()); R.normalize()
        cx, cz = abs(R.col[0].dot(bend_axis_world)), abs(R.col[2].dot(bend_axis_world))
        if max(cx, cz) < 0.9: return None
        pb.lock_ik_y = True
        if cx >= cz: pb.lock_ik_z = True; return "X"
        pb.lock_ik_x = True; return "Z"

    def best_pole(tip, root_bone, target, pole):
        """bend the chain (target moved toward the chain root, away from the pole) then pick the pole angle that puts
        the middle joint on the pole side. A straight rest chain makes every angle equivalent, so never pick at rest."""
        con = P[tip].constraints["IK"]; T = P[target]; Rm = T.matrix.copy()
        r0 = P[root_bone].head.copy(); t0 = T.head.copy(); pv = P[pole].head.copy()
        ax = (t0 - r0).normalized(); pdir = (pv - (r0 + ax * (pv - r0).dot(ax))).normalized()
        T.matrix = Matrix.Translation(r0 + (t0 - r0) * 0.6 - pdir * 0.08 * (t0 - r0).length) @ Rm.to_3x3().to_4x4(); vl.update()
        best = None
        for deg in range(-180, 180):
            con.pole_angle = math.radians(deg); vl.update()
            mid = P[tip].head; a = T.head - P[root_bone].head; o = P[root_bone].head + a.normalized() * (mid - P[root_bone].head).dot(a.normalized())
            c = (mid - o).normalized().dot(pdir) if (mid - o).length > 1e-6 else -1
            if best is None or c > best[0]: best = (round(c, 4), deg)
        con.pole_angle = math.radians(best[1]); T.matrix = Rm; vl.update(); return best

    P["CTRL_root"]["arm_ik_l"] = 0.0; P["CTRL_root"]["arm_ik_r"] = 0.0
    toe_down_axis = up.cross(fwd).normalized()
    for s in "lr":
        P["CTRL_root"].id_properties_ui(f"arm_ik_{s}").update(min=0.0, max=1.0, description="0 = FK, 1 = IK")
        fp = P[f"CTRL_foot_{s}"]; fp["roll"] = 0.0
        fp.id_properties_ui("roll").update(min=-60.0, max=90.0, description="deg: <0 heel pivot (toe up), >0 heel lift on the ball")
        Xw = (AW.to_3x3() @ B[f"MCH_heel_{s}"].matrix_local.to_3x3()).col[0].normalized()
        sg = 1.0 if Xw.dot(toe_down_axis) > 0 else -1.0
        for n in (f"MCH_heel_{s}", f"MCH_ballpiv_{s}"): P[n].rotation_mode = "XYZ"
        drv(P[f"MCH_heel_{s}"], "rotation_euler", 0, f"{sg}*min(v,0)*0.0174533", f'pose.bones["CTRL_foot_{s}"]["roll"]')
        drv(P[f"MCH_ballpiv_{s}"], "rotation_euler", 0, f"{sg}*max(v,0)*0.0174533", f'pose.bones["CTRL_foot_{s}"]["roll"]')
        c = P[M[f"calf_{s}"]].constraints.new("IK"); c.name = "IK"; c.target = arm; c.subtarget = f"MCH_ankle_{s}"
        c.pole_target = arm; c.pole_subtarget = f"CTRL_knee_{s}"; c.chain_count = 2; c.use_stretch = False
        leg_dir = (W(M[f"foot_{s}"]) - W(M[f"calf_{s}"])).normalized()
        rep[f"knee_{s}_hinge"] = hinge_lock(P[M[f"calf_{s}"]], leg_dir.cross(fwd).normalized())
        thd = (W(M[f"calf_{s}"]) - W(M[f"thigh_{s}"])).normalized()
        if rep[f"knee_{s}_hinge"] and thd.angle(leg_dir) < math.radians(3):    # straight leg: IK start state, knee forward
            cb = P[M[f"calf_{s}"]]; cb.rotation_mode = "QUATERNION"; R3 = (AW.to_3x3() @ cb.bone.matrix_local.to_3x3())
            ax, other = ((1, 0, 0), R3.col[2]) if rep[f"knee_{s}_hinge"] == "X" else ((0, 0, 1), -R3.col[0])
            sgn = 1.0 if other.normalized().dot(-fwd) > 0 else -1.0
            cb.rotation_quaternion = Quaternion(ax, sgn * math.radians(4)); rep[f"knee_{s}_ik_start"] = sgn * 4
        c = P[M[f"foot_{s}"]].constraints.new("COPY_ROTATION"); c.target = arm; c.subtarget = f"MCH_ankle_{s}"
        if M.get(f"toe_{s}"):
            c = P[M[f"toe_{s}"]].constraints.new("COPY_ROTATION"); c.target = arm; c.subtarget = f"CTRL_toe_{s}"
        vl.update(); rep[f"leg_{s}_pole"] = best_pole(M[f"calf_{s}"], M[f"thigh_{s}"], f"CTRL_foot_{s}", f"CTRL_knee_{s}")
        c = P[f"MCH_IK_lowerarm_{s}"].constraints.new("IK"); c.name = "IK"; c.target = arm; c.subtarget = f"CTRL_IK_hand_{s}"
        c.pole_target = arm; c.pole_subtarget = f"CTRL_elbow_{s}"; c.chain_count = 2; c.use_stretch = False
        P[f"MCH_IK_lowerarm_{s}"].lock_ik_y = True; P[f"MCH_IK_lowerarm_{s}"].lock_ik_z = True; rep[f"elbow_{s}_hinge"] = "X (aligned)"
        # IK start state: 4 deg of elbow bend toward the pole (never reset MCH_ bones when clearing a pose)
        mch = P[f"MCH_IK_lowerarm_{s}"]; mch.rotation_mode = "QUATERNION"
        Zw = (AW.to_3x3() @ mch.bone.matrix_local.to_3x3()).col[2].normalized()     # +X rotation swings Y toward Z
        sgn = 1.0 if Zw.dot(fwd) > 0 else -1.0
        mch.rotation_quaternion = Quaternion((1, 0, 0), sgn * math.radians(4))
        rep[f"elbow_{s}_ik_start"] = sgn * 4
        fk = P[f"CTRL_FK_lowerarm_{s}"]; fk.rotation_mode = "XYZ"; fk.lock_rotation = (False, True, True)
        vl.update(); rep[f"arm_{s}_pole"] = best_pole(f"MCH_IK_lowerarm_{s}", f"MCH_IK_upperarm_{s}", f"CTRL_IK_hand_{s}", f"CTRL_elbow_{s}")
        for part in ("upperarm", "lowerarm", "hand"):
            c1 = P[M[f"{part}_{s}"]].constraints.new("COPY_TRANSFORMS"); c1.name = "FK"; c1.target = arm
            c1.subtarget = f"CTRL_FK_{part}_{s}_out" if part != "hand" else f"CTRL_FK_hand_{s}"
            c2 = P[M[f"{part}_{s}"]].constraints.new("COPY_TRANSFORMS"); c2.name = "IK"; c2.target = arm
            c2.subtarget = f"MCH_IK_{part}_{s}_out" if part != "hand" else f"CTRL_IK_hand_{s}"
            drv(c2, "influence", None, "v", f'pose.bones["CTRL_root"]["arm_ik_{s}"]')
    # ---- collections, shapes, locks ----
    deform_ctrl = set([M["pelvis"], M["neck"], M["head"]] + M["spine"] + [M.get(f"clavicle_{s}") for s in "lr"]) - {None}
    cols = {k: arm.data.collections.new(k) for k in ("Controls", "FK_arms", "IK_arms", "Body_FK", "Mechanism", "Deform")}
    for b in B:
        n = b.name
        k = "Mechanism" if n.startswith("MCH_") or n.endswith("_out") else "FK_arms" if n.startswith("CTRL_FK") else \
            "IK_arms" if n.startswith(("CTRL_IK", "CTRL_elbow")) else "Controls" if n.startswith("CTRL_") else \
            "Body_FK" if n in deform_ctrl else "Deform"
        cols[k].assign(b)
    cols["Mechanism"].is_visible = False; cols["Deform"].is_visible = False
    wc = bpy.data.collections.new("WGT_rig"); bpy.context.scene.collection.children.link(wc); wc.hide_render = True; wc.hide_viewport = True
    def wgt(name, pts):
        me = bpy.data.meshes.new(name); n = len(pts); me.from_pydata(pts, [(i, (i + 1) % n) for i in range(n)], [])
        o = bpy.data.objects.new(name, me); wc.objects.link(o); return o
    ring = wgt("WGT_ring", [(math.cos(a), 0, math.sin(a)) for a in (2 * math.pi * i / 32 for i in range(32))])
    flat = wgt("WGT_flat", [(math.cos(a), math.sin(a), 0) for a in (2 * math.pi * i / 32 for i in range(32))])
    box = wgt("WGT_box", [(-0.5, -0.4, 0), (0.5, -0.4, 0), (0.6, 1.3, 0), (-0.6, 1.3, 0)])
    dia = wgt("WGT_dia", [(0, 0, 1), (1, 0, 0), (0, 0, -1), (-1, 0, 0)])
    def shape(n, w, s, pal):
        pb = P[n]; pb.custom_shape = w; pb.custom_shape_scale_xyz = (s, s, s); pb.use_custom_shape_bone_size = False; pb.color.palette = pal
    shape("CTRL_root", flat, 0.25 * size, "THEME02"); shape("CTRL_torso", flat, 0.13 * size, "THEME09")
    for n in deform_ctrl: shape(n, ring, 0.07 * size, "THEME09")
    for s, pal in (("l", "THEME03"), ("r", "THEME04")):
        shape(f"CTRL_foot_{s}", box, 0.07 * size, pal); shape(f"CTRL_knee_{s}", dia, 0.02 * size, pal); shape(f"CTRL_elbow_{s}", dia, 0.02 * size, pal)
        shape(f"CTRL_IK_hand_{s}", flat, 0.04 * size, pal)
        if M.get(f"toe_{s}"): shape(f"CTRL_toe_{s}", ring, 0.03 * size, pal)
        for part in ("upperarm", "lowerarm", "hand"): shape(f"CTRL_FK_{part}_{s}", ring, 0.035 * size, pal)
        for n in (f"CTRL_knee_{s}", f"CTRL_elbow_{s}"): P[n].lock_rotation = (True, True, True); P[n].lock_rotation_w = True
    arm.data.display_type = "STICK"; arm.show_in_front = True
    arm["control_rig_map"] = json.dumps(M); arm["control_rig_forward"] = list(fwd); arm["control_rig_ground"] = ground
    t = bpy.data.texts.new("rig_tools.py"); t.write(TOOLS); t.use_module = True
    exec(compile(TOOLS, "rig_tools.py", "exec"), {"__name__": "rig_tools"})
    bpy.ops.object.mode_set(mode="OBJECT"); vl.update()
    dev = 0.0
    for n, Mr in rest_before.items():
        pm = P[n].matrix
        dev = max(dev, (pm.translation - Mr.translation).length, max(abs(a - b) for ca, cb in zip(pm.to_3x3(), Mr.to_3x3()) for a, b in zip(ca, cb)))
    rep["rest_max_dev"] = dev
    print("RIG_REPORT", json.dumps(rep))
    bpy.ops.wm.save_as_mainfile(filepath=DST)
    return rep


TOOLS = r'''
import bpy
from mathutils import Vector, Matrix
def _arm():
    o = bpy.context.active_object
    return o if o and o.type == "ARMATURE" and "control_rig_map" in o else next(x for x in bpy.data.objects if "control_rig_map" in x)
def _upd(): bpy.context.view_layer.update()
def snap_fk_to_ik(s, ob=None):
    """FK controls take the current IK pose, then switch to FK"""
    ob = ob or _arm(); P = ob.pose.bones
    B = ob.data.bones
    for part in ("upperarm", "lowerarm"):   # FK so that its '_out' child lands on the IK '_out' child
        src, dst = f"MCH_IK_{part}_{s}_out", f"CTRL_FK_{part}_{s}"
        P[dst].matrix = P[src].matrix @ B[src].matrix_local.inverted() @ B[dst].matrix_local; _upd()
    P[f"CTRL_FK_hand_{s}"].matrix = P[f"CTRL_IK_hand_{s}"].matrix.copy(); _upd()
    P["CTRL_root"][f"arm_ik_{s}"] = 0.0; ob.update_tag(); _upd()
def snap_ik_to_fk(s, ob=None):
    """IK hand + elbow pole take the current FK pose, then switch to IK"""
    ob = ob or _arm(); P = ob.pose.bones
    sh = P[f"CTRL_FK_upperarm_{s}"].head; el = P[f"CTRL_FK_lowerarm_{s}"].head; wr = P[f"CTRL_FK_hand_{s}"].head
    P[f"CTRL_IK_hand_{s}"].matrix = P[f"CTRL_FK_hand_{s}"].matrix.copy(); _upd()
    ax = (wr - sh); mid = sh + ax.normalized() * (el - sh).dot(ax.normalized()); out = el - mid
    if out.length < 1e-4: out = P[f"CTRL_FK_lowerarm_{s}"].matrix.to_3x3() @ Vector((0, 0, 1))
    pb = P[f"CTRL_elbow_{s}"]; pb.matrix = Matrix.Translation(el + out.normalized() * (wr - sh).length * 0.6) @ pb.matrix.to_3x3().to_4x4(); _upd()
    P["CTRL_root"][f"arm_ik_{s}"] = 1.0; ob.update_tag(); _upd()
class RIG_OT_snap(bpy.types.Operator):
    bl_idname = "rig.snap_arm"; bl_label = "Snap arm"; bl_options = {"REGISTER", "UNDO"}
    side: bpy.props.StringProperty(default="l"); to: bpy.props.StringProperty(default="IK")
    def execute(self, ctx):
        (snap_ik_to_fk if self.to == "IK" else snap_fk_to_ik)(self.side); return {"FINISHED"}
class RIG_PT_panel(bpy.types.Panel):
    bl_space_type = "VIEW_3D"; bl_region_type = "UI"; bl_category = "Rig"; bl_label = "Rig controls"
    def draw(self, ctx):
        ob = _arm(); P = ob.pose.bones; L = self.layout
        for s, lab in (("l", "Left"), ("r", "Right")):
            b = L.box(); b.label(text=f"{lab} arm"); b.prop(P["CTRL_root"], f'["arm_ik_{s}"]', text="FK <-> IK", slider=True)
            r = b.row(); o = r.operator("rig.snap_arm", text="FK -> IK"); o.side = s; o.to = "IK"
            o = r.operator("rig.snap_arm", text="IK -> FK"); o.side = s; o.to = "FK"
            b.prop(P[f"CTRL_foot_{s}"], '["roll"]', text=f"{lab} foot roll", slider=True)
        c = L.box(); c.label(text="Layers")
        for col in ob.data.collections: c.prop(col, "is_visible", text=col.name)
for c in (RIG_OT_snap, RIG_PT_panel):
    try: bpy.utils.unregister_class(c)
    except Exception: pass
    bpy.utils.register_class(c)
'''

if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if len(a) < 2: sys.exit("usage: blender -b --python humanoid_control_rig.py -- in.blend out.blend [--map auto|ue|mixamo|map.json] [--armature NAME]")
    opt = {a[i]: a[i + 1] for i in range(2, len(a) - 1, 2)}
    main(a[0], a[1], opt.get("--map", "auto"), opt.get("--armature"))
