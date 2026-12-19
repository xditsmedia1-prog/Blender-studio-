"""Analyse a mocap clip (JSON from mocap_features.py): classify the gait, find contacts, fit one cycle, and derive
gait_planner parameters (ratios of the leg length -> reusable on any character).

  python cycle_fit.py <features.json> [<out.json>]

walk / run: cycle between two strikes of the same foot (the last complete one = steadiest), duty factor, flight,
            bob / sway / yaw / roll / lean amplitudes and phases (phase 0 = strike of that foot), arm swing, elbow range,
            foot lift and pitch at strike / toe-off, normalised curves (64 samples).
jump:       anticipation, crouch depth, takeoff, flight time, apex, distance, landing absorption, effective gravity.
Prints a summary and 'PLANNER {...}' = overrides for gait_planner.plan(kind, morph, overrides=...)."""
import argparse, json, math, sys

_ap = argparse.ArgumentParser(description="Classify a mocap clip (walk / run / jump), fit one cycle and print "
                                          "gait_planner overrides ('PLANNER {...}').")
_ap.add_argument("features", help="JSON written by mocap_features.py")
_ap.add_argument("out", nargs="?", help="optional JSON report (full measures and normalised curves)")
_args = _ap.parse_args()
sys.argv = [sys.argv[0], _args.features] + ([_args.out] if _args.out else [])

import numpy as np

src = json.load(open(sys.argv[1])); D = src["data"]; fps = src["fps"]; LEG = src["leg"]
up = np.array([0, 0, 1.0]); fwd = np.array(src["forward"], float); fwd /= np.linalg.norm(fwd); lat = np.cross(up, fwd)
f = np.array([d["f"] for d in D], float)
def comp(key): v = np.array([d[key] for d in D], float); return np.stack([v @ lat, v @ fwd, v @ up], -1)
def sc(key, i=None): return np.array([d[key] if i is None else d[key][i] for d in D], float)
hips = comp("hips"); travel = hips[-1, 1] - hips[0, 1]
if travel < 0: fwd = -fwd; lat = np.cross(up, fwd); hips = comp("hips")        # clip walks backwards w.r.t. the toes axis
foot = {s: dict(ank=comp(f"ank_{s}"), ball=comp(f"ball_{s}"), tip=comp(f"tip_{s}"), pitch=sc(f"fpitch_{s}")) for s in "lr"}
ground = min(min(foot[s]["tip"][:, 2].min(), foot[s]["ball"][:, 2].min(), foot[s]["ank"][:, 2].min() - 0.05 * LEG) for s in "lr")
for s in "lr":
    low = np.minimum(np.minimum(foot[s]["ball"][:, 2], foot[s]["tip"][:, 2]), foot[s]["ank"][:, 2] - (foot[s]["ank"][:, 2].min() - ground)) - ground
    spd = np.linalg.norm(np.gradient(foot[s]["ball"][:, :2], axis=0), axis=1) * fps
    c = (low < 0.05 * LEG) & (spd < 0.6 * LEG)
    c = np.convolve(c.astype(float), np.ones(3) / 3, "same") > 0.5                  # 1-frame glitches out
    foot[s]["contact"] = c
    foot[s]["strike"] = [int(f[i]) for i in range(1, len(c)) if c[i] and not c[i - 1]]
    foot[s]["off"] = [int(f[i]) for i in range(1, len(c)) if not c[i] and c[i - 1]]
both_air = ~foot["l"]["contact"] & ~foot["r"]["contact"]
air_runs, run_ = [], 0
for x in both_air:
    run_ = run_ + 1 if x else 0; air_runs.append(run_)
max_air = max(air_runs)
simult = [(a_, b_) for a_ in foot["l"]["off"] for b_ in foot["r"]["off"] if abs(a_ - b_) <= 2]
kind = "jump" if (max_air >= 2 and simult) else "run" if max_air >= 1 else "walk"
res = {"kind": kind, "fps": fps, "leg": LEG, "frames": [int(f[0]), int(f[-1])],
       "strikes": {s: foot[s]["strike"] for s in "lr"}, "offs": {s: foot[s]["off"] for s in "lr"}}
PL = {}
if kind in ("walk", "run"):
    s0 = "l" if len(foot["l"]["strike"]) >= len(foot["r"]["strike"]) else "r"; o = "r" if s0 == "l" else "l"
    st = foot[s0]["strike"]
    assert len(st) >= 2, "need two strikes of the same foot for a cycle (clip too short)"
    c0, c1 = st[-2], st[-1]; T = (c1 - c0) / fps
    i0, i1 = int(np.searchsorted(f, c0)), int(np.searchsorted(f, c1))
    ph = np.arange(64) / 64; fs = c0 + ph * (c1 - c0)
    def loop(x):
        y = np.interp(fs, f, x); ye = np.interp(c1, f, x); return y - (ye - y[0]) * ph
    duty = foot[s0]["contact"][i0:i1].mean(); flight = both_air[i0:i1].mean()
    other_strike = [x for x in foot[o]["strike"] if c0 < x < c1]
    step_len = (hips[i1, 1] - hips[i0, 1]) / 2
    bob = loop(hips[:, 2]); sway = loop(hips[:, 0])
    hr = sc("hips_rot"); yaw = loop(hr[:, 2]); roll = loop(hr[:, 1]); pit = loop(hr[:, 0])
    fh = np.interp(fs, f, foot[s0]["ank"][:, 2] - foot[s0]["ank"][:, 2].min()); fp = np.interp(fs, f, foot[s0]["pitch"])
    arm = loop(sc(f"arm_{o}")); elb = loop(sc(f"elbow_{o}"))                       # arm opposite to the cycle foot
    def amp(x): return float((x.max() - x.min()) / 2)
    def at(x, fn): return float(ph[fn(x)])
    strike_i = 0; off_i = int(round(duty * 64)) % 64
    res.update(cycle_s=T, step_s=T / 2, step_legs=float(step_len / LEG), speed_legs_s=float(step_len * 2 / T / LEG),
               duty=float(duty), flight=float(flight), other_strike_phase=[(x - c0) / (c1 - c0) for x in other_strike],
               bob_legs=amp(bob) / LEG, bob_low_phase=at(bob, np.argmin), bob_high_phase=at(bob, np.argmax),
               sway_legs=amp(sway) / LEG, sway_peak_phase=at(np.abs(sway - sway.mean()), np.argmax),
               yaw_deg=amp(yaw), roll_deg=amp(roll), lean_deg=float(np.interp(fs, f, hr[:, 0]).mean()), pitch_osc_deg=amp(pit),
               arm_swing_deg=amp(arm), arm_mean_deg=float(arm.mean()), elbow_range=[float(elb.min()), float(elb.max())],
               foot_lift_legs=float(fh.max() / LEG), foot_pitch_strike=float(fp[:4].min()), foot_pitch_toe_off=float(fp.max()),
               curves=dict(bob=(bob - bob.mean()).tolist(), sway=(sway - sway.mean()).tolist(), yaw=(yaw - yaw.mean()).tolist(),
                           roll=(roll - roll.mean()).tolist(), foot_h=fh.tolist(), foot_pitch=fp.tolist(), arm=arm.tolist(), elbow=elb.tolist()))
    PL = dict(step=round(res["step_legs"], 3), step_s=round(T / 2 / math.sqrt(LEG / 0.9), 3), duty=round(float(duty), 3),
              lift=round(res["foot_lift_legs"] * 0.75, 3), strike=round(min(-2.0, res["foot_pitch_strike"]), 1),
              toe_off=round(res["foot_pitch_toe_off"], 1), bob=round(res["bob_legs"], 4),
              bob_low=round((res["bob_low_phase"] * 2) % 1.0, 2), sway=round(res["sway_legs"], 4), yaw=round(res["yaw_deg"], 1),
              lean=round(max(0.0, res["lean_deg"]), 1), arm=round(res["arm_swing_deg"], 1),
              elbow=[round(res["elbow_range"][0], 1), round(res["elbow_range"][1] - res["elbow_range"][0], 1)])
else:
    takeoff = max(max(a_, b_) for a_, b_ in simult)                                  # last foot leaving = takeoff
    land = min([x for s in "lr" for x in foot[s]["strike"] if x > takeoff], default=int(f[-1]))
    it, il = int(np.searchsorted(f, takeoff)), int(np.searchsorted(f, land))
    stand = float(np.median(hips[: max(3, int(0.2 * fps)), 2]))
    pre = hips[max(0, it - int(1.0 * fps)): it + 1, 2]; crouch = stand - pre.min()
    i_low = max(0, it - int(1.0 * fps)) + int(pre.argmin())
    i_start = i_low
    while i_start > 0 and hips[i_start - 1, 2] < stand - 0.01 * LEG: i_start -= 1
    T = (land - takeoff) / fps; apex = hips[it:il + 1, 2].max() - hips[it, 2]
    post = hips[il: il + int(1.0 * fps), 2]; absorb = hips[il, 2] - post.min() if len(post) else 0.0
    i_ab = il + int(post.argmin()) if len(post) else il
    res.update(takeoff=takeoff, land=land, flight_s=T, apex_legs=float(apex / LEG), crouch_legs=float(crouch / LEG),
               antic_s=float((it - i_start) / fps), push_s=float((it - i_low) / fps), dist_legs=float((hips[il, 1] - hips[i_start, 1]) / LEG),
               land_depth_legs=float(absorb / LEG), land_s=float((i_ab - il) / fps),
               g_effective=float(8 * apex / T ** 2) if T > 0 else None, lean_max_deg=float(sc("hips_rot")[:, 0].max()),
               arm_range_deg=[float(min(sc("arm_l").min(), sc("arm_r").min())), float(max(sc("arm_l").max(), sc("arm_r").max()))])
    PL = dict(dist=round(res["dist_legs"], 3), apex=round(res["apex_legs"], 3), crouch=round(res["crouch_legs"], 3),
              antic_s=round(max(0.1, res["antic_s"] - res["push_s"]), 3), push_s=round(max(0.05, res["push_s"]), 3),
              land_depth=round(res["land_depth_legs"], 3), land_s=round(max(0.05, res["land_s"]), 3),
              g_scale=round((res["g_effective"] or 9.81) / 9.81, 2), lean=round(res["lean_max_deg"], 1),
              arm_back=round(res["arm_range_deg"][0], 1), arm_up=round(res["arm_range_deg"][1], 1))
res["planner_overrides"] = PL
for k, v in res.items():
    if k not in ("curves",): print(f"{k:22s} {v}")
print("PLANNER", json.dumps({"kind": kind, **PL}))
if len(sys.argv) > 2: json.dump(res, open(sys.argv[2], "w"), indent=1)
