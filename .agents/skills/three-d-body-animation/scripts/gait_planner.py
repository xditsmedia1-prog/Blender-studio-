"""Procedural gait planner (numpy only, no Blender): walk, run, jump, from morphology + gait parameters.

Plan in the character's ROOT-LOCAL frame, axes  lat (+ = character's left), fwd (+ = facing), up.
The body travels at constant speed (start ramp); each foot lands 'lead' x step ahead of the body at its strike and stays
planted until it lifts (no slide); swings roll off the ball and land on the heel with the same pivots as the stance roll;
the body is then lowered wherever a leg would over-extend (fix_extension); arms and head are derived from the body.

    from gait_planner import Morph, plan, GAIT_DEFAULTS
    m = Morph(leg=0.9, hip_half=0.09, ankle_h=0.07, heel=(-0.08, -0.07), ball=(0.12, -0.06))
    p = plan("walk", m, frames=120, fps=24, overrides={"start": 12})
    p["foot"]["l"]["ctrl"]  -> (n,3) ankle-control position (lat, fwd, up) relative to its rest position
    p["foot"]["l"]["pitch"] -> deg, + = toe down, applied to the foot control about the lat axis through the ankle
    p["foot"]["l"]["roll"]  -> deg, foot-roll property during stance (>0 heel lifts on the ball, <0 toe up on the heel)
    p["foot"]["l"]["toe"]   -> deg, toe flex relative to the foot (about lat; negative = toes up) in early swing
    p["body"] -> offset (n,3), yaw/roll/lean (deg: + = turn left / top toward left / forward), squash (1 = none)
    p["arm"][side] -> swing (deg, + = forward), bend (elbow, deg);  p["head"] -> yaw/roll/pitch counter-motion (deg)

Parameters are ratios of the leg length (hip->ankle) unless stated; defaults come from human mocap ranges
(see references/mocap-locomotion.md) and are meant to be overridden per character / style.
CLI:  python gait_planner.py walk|run|jump [frames] [fps] [--leg 0.9] [--set '{...}']   -> prints a summary of the plan."""
import math, sys, json
import numpy as np

GAIT_DEFAULTS = {
    # walk: double support at every strike, bob low just after the strike, high at mid-stance (2nd harmonic)
    "walk": dict(step=0.75, step_s=0.55, duty=0.60, lift=0.10, strike=-18.0, toe_off=35.0, flat_in=0.12, peel=0.20,
                 bob=0.022, bob_low=0.10, sway=0.035, roll=-3.0, yaw=5.0, lean=3.0, arm=18.0, elbow=(15.0, 25.0),
                 head_keep=0.7, squash=0.0, lead=0.5, start=10),
    # run: flight phase (duty < 0.5), bob LOW at mid-stance and HIGH in flight, strong lean, bent elbows
    "run": dict(step=1.20, step_s=0.33, duty=0.36, lift=0.30, strike=-4.0, toe_off=30.0, flat_in=0.15, peel=0.30,
                bob=0.045, bob_low=0.18, sway=0.015, roll=-2.0, yaw=8.0, lean=12.0, arm=32.0, elbow=(80.0, 15.0),
                head_keep=0.8, squash=0.0, lead=0.22, start=10),
    # jump (both feet): idle -> anticipation crouch -> push (heels peel) -> ballistic flight -> landing absorb -> recover
    "jump": dict(dist=0.9, apex=0.45, g_scale=1.0, crouch=0.28, antic_s=0.35, push_s=0.12, land_depth=0.30,
                 land_s=0.18, recover_s=0.45, tuck=0.25, push_rise=0.05, toe_off=35.0, land_pitch=-8.0, lean=18.0, arm_back=-45.0,
                 arm_up=120.0, start=12, count=1, gap_s=0.5),
}


class Morph:
    """leg: thigh + shin length (m); hip_half: half distance between hip joints; ankle_h: ankle height at rest;
    heel / ball: (fwd, up) offsets of the heel and ball ground pivots relative to the ankle (m);
    hip_h: hip joint height above the ankle at rest (default = leg, i.e. straight legs at rest)."""
    def __init__(self, leg, hip_half, ankle_h, heel, ball, hip_h=None):
        self.leg, self.hip_half, self.ankle_h = leg, hip_half, ankle_h
        self.heel, self.ball = np.array(heel, float), np.array(ball, float)
        self.hip_h = leg if hip_h is None else hip_h


def fix_extension(p, m, limit=0.95, fps=24):
    """keep every leg under 'limit' x its length (IK pop / locked knee):
    - foot on the ground (stance, roll pivots included): lower the body (smoothed, only lowers);
    - foot in the air: pull the foot target toward the hip socket instead (a trailing leg must not drag the body down)."""
    n = len(p["body"]["offset"]); need = np.zeros(n); off = p["body"]["offset"]; R = limit * m.leg
    def ankle(F, i):
        c = F["ctrl"][i].copy(); r = F["roll"][i]
        if r > 0: q = _rot_pivot(m.ball, r); c[1] += q[0]; c[2] += q[1]
        elif r < 0: q = _rot_pivot(m.heel, r); c[1] += q[0]; c[2] += q[1]
        return c
    for s, sg in (("l", 1), ("r", -1)):
        F = p["foot"][s]
        for i in range(n):
            if F["air"][i]: continue
            c = ankle(F, i); hip = np.array([off[i, 0] + sg * m.hip_half, off[i, 1], m.hip_h + off[i, 2]])
            d = hip - np.array([sg * m.hip_half, c[1], c[2]]); h2 = d[0] ** 2 + d[1] ** 2
            need[i] = max(need[i], d[2] if h2 >= R * R else d[2] - math.sqrt(R * R - h2))
    need = np.maximum(need, 0.0)
    k = max(1, int(0.08 * fps)); need = np.array([need[max(0, i - k): i + k + 1].max() for i in range(n)])
    need = np.convolve(np.pad(need, k, mode="edge"), np.ones(2 * k + 1) / (2 * k + 1), "valid")
    off[:, 2] -= need; p["body"]["drop"] = need
    for s, sg in (("l", 1), ("r", -1)):
        F = p["foot"][s]
        for i in range(n):
            if not F["air"][i]: continue
            hip = np.array([off[i, 0] + sg * m.hip_half, off[i, 1], m.hip_h + off[i, 2]]); a = np.array([sg * m.hip_half, *F["ctrl"][i][1:]])
            d = a - hip; L_ = np.linalg.norm(d)
            if L_ > R: a = hip + d / L_ * R; F["ctrl"][i][1:] = a[1:]
    return p


def spring(x, fps, hz=3.0, z=0.4, sub=8):
    """2nd-order follow-through of a 1D signal (overlap / lag)"""
    x = np.asarray(x, float); w = 2 * math.pi * hz; dt = 1 / fps / sub; p, v = x[0], 0.0; out = np.empty_like(x)
    for i in range(len(x)):
        a, b = x[max(i - 1, 0)], x[i]
        for k in range(sub):
            t = a + (b - a) * (k + 1) / sub; acc = w * w * (t - p) - 2 * z * w * v; v += acc * dt; p += v * dt
        out[i] = p
    return out


def _smooth(u): u = min(max(u, 0.0), 1.0); return u * u * (3 - 2 * u)


def _rot_pivot(off_fwd_up, pitch_deg):
    """ankle position (fwd, up) after rotating the foot by pitch about a ground pivot located at off (relative to ankle)"""
    a = math.radians(pitch_deg); f, u = -off_fwd_up[0], -off_fwd_up[1]          # ankle relative to the pivot
    # + pitch = toe down = rotation that sends fwd toward -up
    return np.array([off_fwd_up[0] + f * math.cos(a) + u * math.sin(a), off_fwd_up[1] - f * math.sin(a) + u * math.cos(a)])


def _locomotion(kind, m, n, fps, P):
    L = m.leg; step = P["step"] * L
    # cadence: Froude scaling from a human leg, or an explicit 'step_frames' (small / toy characters: physical scaling
    # gives frantic 4-5 frame steps; a readable stylised cadence is usually 8-12 frames per step at 24 fps)
    per = int(P["step_frames"]) if P.get("step_frames") else max(4, int(round(P["step_s"] * fps * math.sqrt(L / 0.9))))
    cyc = 2 * per; stance = int(round(P["duty"] * cyc)); swing = cyc - stance
    f = np.arange(n, dtype=float)
    # body path first: constant speed after a start ramp; feet land 'lead' x step ahead of the body at each strike
    # (walk ~0.5: symmetric double support; run ~0.25: the foot lands nearly under the hips, flight covers the rest)
    v = step / per
    ramp = np.clip((f - P["start"]) / (per * 1.5), 0, 1); ramp = ramp * ramp * (3 - 2 * ramp)
    body_f = np.cumsum(np.concatenate([[0.0], v * ramp[1:]]))
    swings = {"l": [], "r": []}; plants = {"l": [(-1e9, 0.0)], "r": [(-1e9, 0.0)]}; last = {"l": 0.0, "r": 0.0}
    k, side = 0, "r"
    while P["start"] + k * per < n + cyc:
        a = P["start"] + k * per; b = a + swing; other = "l" if side == "r" else "r"
        tgt = float(np.interp(b, f, body_f, right=body_f[-1] + v * (b - f[-1]))) + P["lead"] * step
        swings[side].append((a, b, last[side], tgt)); plants[side].append((b, tgt)); last[side] = tgt
        side = other; k += 1
    feet = {}; dist = {}
    for s in "lr":
        ctrl = np.zeros((n, 3)); pitch = np.zeros(n); roll = np.zeros(n); d_arr = np.zeros(n); air = np.zeros(n, bool); toe = np.zeros(n)
        for i in range(n):
            fr = f[i]; sw = next((w for w in swings[s] if w[0] <= fr <= w[1]), None)
            lat = m.hip_half if s == "l" else -m.hip_half
            if sw:
                a, b, d0, d1 = sw; u = (fr - a) / (b - a)
                p0 = _rot_pivot(m.ball, P["toe_off"]) + [d0, 0]; p1 = _rot_pivot(m.heel, P["strike"]) + [d1, 0]
                us = 0.5 - 0.5 * math.cos(math.pi * u)
                fu = p0 + (p1 - p0) * us
                lift = P["lift"] * L * math.sin(math.pi * min(u * 1.1, 1.0)) ** 1.3
                ctrl[i] = [0, fu[0], fu[1] + lift]; pitch[i] = P["toe_off"] + (P["strike"] - P["toe_off"]) * _smooth(u)
                toe[i] = -pitch[i] * max(0.0, 1 - u / 0.45) if pitch[i] > 0 else 0.0    # toes leave the ground last
                d_arr[i] = d0 + (d1 - d0) * us; air[i] = True
            else:
                strike = max([b for b, _ in plants[s] if b <= fr], default=-1e9); d = [dd for b, dd in plants[s] if b <= fr][-1]
                nxt = min([w[0] for w in swings[s] if w[0] > fr], default=1e9)
                ctrl[i] = [0, d, 0]; d_arr[i] = d
                fi = P["flat_in"] * cyc; pe = P["peel"] * cyc
                r = 0.0
                if fr - strike < fi: r = P["strike"] * (1 - (fr - strike) / fi)
                if nxt - fr < pe: r = P["toe_off"] * ((1 - (nxt - fr) / pe) ** 1.5)
                roll[i] = r
            ctrl[i, 0] = 0.0
        feet[s] = dict(ctrl=ctrl, pitch=np.where(air, pitch, 0.0), roll=roll, air=air, dist=d_arr, toe=toe)
        dist[s] = d_arr
    walking = np.clip((f - (P["start"] - 4)) / (per * 1.2), 0, 1); walking = walking * walking * (3 - 2 * walking)
    # stance-side signal (+1 left stance only, -1 right stance only, 0 double support / flight)
    st = np.array([(0 if feet["l"]["air"][i] else 1) - (0 if feet["r"]["air"][i] else 1) for i in range(n)], float)
    st = np.convolve(np.pad(st, 3, mode="edge"), np.ones(7) / 7, "valid"); st = np.interp(f + 2, f, st)
    # step phase from the last strike (any foot)
    strikes = sorted(b for s in "lr" for b, _ in plants[s] if b > -1e8)
    u = np.array([((fr - max([x for x in strikes if x <= fr], default=fr - per / 2)) / per) % 1.0 for fr in f])
    bob = -P["bob"] * L * np.cos(2 * math.pi * (u - P["bob_low"])) * walking
    sep = np.clip((dist["r"] - dist["l"]) / step, -1, 1) * walking            # + when the right foot is ahead
    body = dict(offset=np.stack([P["sway"] * L * st, body_f, spring(bob, fps, 5.0, 0.5)], -1),
                yaw=P["yaw"] * sep, roll=P["roll"] * st * walking, lean=P["lean"] * walking,
                squash=1 + P["squash"] * (bob / max(P["bob"] * L, 1e-9)))
    arm = {}
    for s, sg in (("l", 1), ("r", -1)):
        sw = P["arm"] * sep * sg                      # left arm forward when the right foot is ahead
        base, extra = P["elbow"]; bend = base + extra * np.clip(sw / max(P["arm"], 1e-9), 0, 1)
        arm[s] = dict(swing=sw, bend=bend + (spring(sw, fps, 3.0, 0.35) - sw) * 0.6)
    head = dict(yaw=-P["head_keep"] * spring(body["yaw"], fps, 2.5, 0.4), roll=-P["head_keep"] * spring(body["roll"], fps, 2.4, 0.35),
                pitch=-0.6 * body["lean"] + 20 * (spring(bob / L, fps, 3.0, 0.3) - bob / L))
    return dict(kind=kind, frames=n, fps=fps, per=per, cycle=cyc, stance=stance, swing=swing, step=step,
                speed=step / per * fps, foot=feet, body=body, arm=arm, head=head,
                events=dict(swings={s: [list(map(float, w)) for w in swings[s]] for s in "lr"}))


def _jump(m, n, fps, P):
    """both-feet jump(s): idle -> anticipation crouch -> push (heels peel on the ball) -> ballistic flight (feet tuck)
    -> landing on the heels -> absorb -> recover. Feet leave / land with the same pivot geometry as the roll."""
    L = m.leg; g = 9.81 * P["g_scale"]; D = P["dist"] * L; rise = P["push_rise"] * L
    T = 2 * math.sqrt(2 * P["apex"] * L / g); fl = max(2, int(round(T * fps))); T = fl / fps; v0 = g * T / 2
    seq, t0 = [], P["start"]
    for k in range(P["count"]):
        a = t0; b = a + int(P["antic_s"] * fps); c = b + max(1, int(P["push_s"] * fps)); d = c + fl
        e = d + int(P["land_s"] * fps); r = e + int(P["recover_s"] * fps); seq.append((a, b, c, d, e, r)); t0 = r + int(P["gap_s"] * fps)
    off = np.zeros((n, 3)); lean = np.zeros(n); armsw = np.zeros(n); air = np.zeros(n, bool)
    fc = np.zeros((n, 3)); fp = np.zeros(n); fr_ = np.zeros(n); tf = np.zeros(n)
    p_off = _rot_pivot(m.ball, P["toe_off"]); p_on = _rot_pivot(m.heel, P["land_pitch"])
    for i in range(n):
        fr = float(i); k = max([j for j, w in enumerate(seq) if w[0] <= fr], default=-1)
        if k < 0: continue
        a, b, c, d, e, r = seq[k]; base = k * D
        if fr < b:                                   # anticipation
            u = _smooth((fr - a) / max(b - a, 1)); off[i] = [0, base, -P["crouch"] * L * u]; lean[i] = P["lean"] * u
            armsw[i] = P["arm_back"] * u; fc[i] = [0, base, 0]
        elif fr < c:                                 # push
            u = (fr - b) / max(c - b, 1); off[i] = [0, base + 0.1 * D * u, -P["crouch"] * L + (P["crouch"] * L + rise) * _smooth(u)]
            lean[i] = P["lean"] * (1 - 0.3 * u); armsw[i] = P["arm_back"] + (P["arm_up"] - P["arm_back"]) * _smooth(u)
            fc[i] = [0, base, 0]; fr_[i] = P["toe_off"] * u ** 1.5
        elif fr < d:                                 # flight
            tt = (fr - c) / fps; u = (fr - c) / max(d - c, 1); z = rise + v0 * tt - 0.5 * g * tt * tt
            off[i] = [0, base + 0.1 * D + 0.8 * D * u, z]; lean[i] = P["lean"] * 0.7 * (1 - u) + 4 * u; armsw[i] = P["arm_up"] * (1 - 0.6 * u)
            us = 0.5 - 0.5 * math.cos(math.pi * u)
            st = np.array([base + p_off[0], p_off[1]]); en = np.array([base + D + p_on[0], p_on[1]]); q = st + (en - st) * us
            fc[i] = [0, q[0], q[1] + (z - rise) + P["tuck"] * L * math.sin(math.pi * u)]
            fp[i] = P["toe_off"] + (P["land_pitch"] - P["toe_off"]) * _smooth(u); air[i] = True
            tf[i] = -fp[i] * max(0.0, 1 - u / 0.4) if fp[i] > 0 else 0.0
        elif fr < e:                                 # landing + absorb
            u = (fr - d) / max(e - d, 1); off[i] = [0, base + 0.9 * D + 0.1 * D * _smooth(u), rise * (1 - _smooth(u * 2)) - P["land_depth"] * L * math.sin(math.pi / 2 * min(u * 1.5, 1))]
            lean[i] = 6 + 8 * u; armsw[i] = P["arm_up"] * 0.4 * (1 - u) + 20 * u; fc[i] = [0, base + D, 0]
            fr_[i] = P["land_pitch"] * max(0.0, 1 - u * 3)
        elif fr < r:                                 # recover
            u = _smooth((fr - e) / max(r - e, 1)); off[i] = [0, base + D, -P["land_depth"] * L * (1 - u)]; lean[i] = 14 * (1 - u)
            armsw[i] = 20 * (1 - u); fc[i] = [0, base + D, 0]
        else:
            off[i] = [0, base + D, 0]; fc[i] = [0, base + D, 0]
    feet = {s: dict(ctrl=fc.copy(), pitch=fp.copy(), roll=fr_.copy(), air=air.copy(), toe=tf.copy()) for s in "lr"}
    body = dict(offset=off, yaw=np.zeros(n), roll=np.zeros(n), lean=spring(lean, fps, 4.0, 0.6), squash=np.ones(n))
    arm = {s: dict(swing=spring(armsw, fps, 3.5, 0.5), bend=20 + 0.15 * np.abs(armsw)) for s in "lr"}
    head = dict(yaw=np.zeros(n), roll=np.zeros(n), pitch=-0.5 * body["lean"])
    return dict(kind="jump", frames=n, fps=fps, foot=feet, body=body, arm=arm, head=head,
                events=dict(phases=[list(map(int, w)) for w in seq], flight_frames=fl, flight_s=round(T, 3)))


def plan(kind, morph, frames=120, fps=24, overrides=None, max_extension=None):
    """max_extension: leg length ratio never exceeded (body lowered where needed). Default 0.95 (walk/run), 0.97 (jump)."""
    P = dict(GAIT_DEFAULTS[kind]); P.update(overrides or {})
    p = _jump(morph, frames, fps, P) if kind == "jump" else _locomotion(kind, morph, frames, fps, P)
    return fix_extension(p, morph, max_extension or (0.97 if kind == "jump" else 0.95), fps)


def summary(p):
    out = {"kind": p["kind"], "frames": p["frames"], "fps": p["fps"]}
    if p["kind"] != "jump":
        out.update(step_frames=p["per"], stance=p["stance"], swing=p["swing"], step_m=round(p["step"], 3), speed_m_s=round(p["speed"], 3),
                   flight_frames_per_step=max(0, p["per"] - p["stance"]))
    else:
        out.update(p["events"])
    b = p["body"]["offset"]
    out.update(bob_range=round(float(np.ptp(b[:, 2])), 4), body_drop_max=round(float(p["body"].get("drop", np.zeros(1)).max()), 4), sway_range=round(float(np.ptp(b[:, 0])), 4),
               max_foot_lift=round(float(max(p["foot"][s]["ctrl"][:, 2].max() for s in "lr")), 4))
    return out


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="Print a summary of a procedural gait plan for a reference morphology "
                                             "(typical adult human proportions unless overridden).")
    ap.add_argument("kind", nargs="?", default="walk", choices=sorted(GAIT_DEFAULTS))
    ap.add_argument("frames", nargs="?", type=int, default=120)
    ap.add_argument("fps", nargs="?", type=int, default=24)
    ap.add_argument("--leg", type=float, default=0.9, help="hip->ankle length (m)")
    ap.add_argument("--set", default="{}", help="JSON overrides of GAIT_DEFAULTS[kind], e.g. '{\"step\": 0.8}'")
    args = ap.parse_args()
    k = args.leg / 0.9      # scale the reference foot / hip geometry with the leg
    m = Morph(leg=args.leg, hip_half=0.09 * k, ankle_h=0.07 * k, heel=(-0.08 * k, -0.07 * k), ball=(0.12 * k, -0.06 * k))
    print(json.dumps(summary(plan(args.kind, m, args.frames, args.fps, json.loads(args.set))), indent=1))
