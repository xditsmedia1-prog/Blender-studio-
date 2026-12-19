# Mocap and locomotion: walk, run, jump

Load this to produce a walk, a run, a jump (or a start/stop) on any character: skinned humanoid, toy, robot,
creature. Two routes, often combined: **retarget** a capture when the morphology is close, **reinterpret** the
measurements of a capture (or the typical values below) when it is not.

## 0. Tools (`scripts/`)
| Script | Role |
|---|---|
| `view_mocap_clip.py` (Blender) | Stick-figure render of a capture, side + front (ortho camera following the pelvis, ground ticks): look at the motion before measuring it |
| `mocap_features.py` (Blender) | FBX/BVH/GLB clip → JSON: pelvis, feet, arms, rotations in character axes |
| `cycle_fit.py` (Python + numpy) | Classifies the motion (walk/run/jump), finds contacts and the cycle, measures amplitudes and phases, prints `PLANNER {...}` |
| `gait_planner.py` (numpy) | Procedural walk / run / jump plan from the morphology and parameters (ratios of the leg length) |
| `apply_gait_rig.py` (Blender) | Applies a plan to a rig built by `three-d-rigging/scripts/humanoid_control_rig.py`, optional EEVEE preview |
| `apply_gait_controls.py` (Blender) | Applies a plan to ANY rig described by a JSON control map (body, feet + roll property, heel/ball pivots, hips, ankles, FK arms, overlap bones): toys, robots, kneeless legs |
| `retarget_world_delta.py` (Blender) | Transfers a capture onto that humanoid control rig (world rotation deltas, IK feet, foot locking, ground clamp) |
| `retarget_features_controls.py` (Blender) | Transfers a capture onto ANY rig described by the same JSON map, through its measurements (positions ×k, rotations, arm directions, contacts): the preferred route for a non-human character when a capture exists |
| `locomotion_probes.py` (Blender) | Sole penetration, planted slide, floor scraping, leg extension, knee direction |

Typical chain: `view_mocap_clip` → `mocap_features` → `cycle_fit` → (`retarget_world_delta` | `retarget_features_controls` | `gait_planner` + `apply_gait_rig` / `apply_gait_controls`) →
`locomotion_probes` (`--controls map.json` for a generic rig, with `"foot_meshes"`) → animated preview → critique → fixes → render.

**Default choice**: humanoid → transferred capture (`retarget_world_delta`), clearly more alive than a plan; the
procedural plan is a neutral base when no capture fits (different morphology, robot, toy, creature) or a timing
draft. A procedural humanoid plan looks stiff without an acting pass.

All Blender scripts run as `blender -b --python <script> -- <args>`; each script's docstring lists its arguments.

## 1. Get and read a reference
- Capture: a mocap library (FBX/BVH file). Check the license and whether the travel is included or "in place".
  To chain clips (start + cycle + stop), take them with travel.
- Look at the capture before measuring it (`view_mocap_clip.py`): side and front show lean, heels, arms,
  crossings. The rest pose of a mocap export (T-pose) is not the standing pose: rest pelvis height > standing;
  `retarget_features_controls` therefore uses as neutral height the mean (loop) or the first frame (one-shot).
- Before concluding that a rig lacks joints, measure what is visible in the frame: a leg hidden under the
  body will not read an added knee; the feet/shoes, the lean and the arms then carry the action.
- Run `cycle_fit.py` and read: type, cycle duration, stance/flight ratio (*duty*), flight, step length / leg,
  amplitude and phase of the bob, lateral sway, yaw, roll; arms; foot height and angles.
- A start clip (idle → walk) is not a steady cycle: take the last complete cycle, and keep the "start" part
  as an acting reference (the weight first shifts onto the stance foot).

## 2. Typical human values (ratios of the leg length L; typical literature/mocap ranges, replace with measurements)
| Quantity | Walk | Run | Note |
|---|---|---|---|
| Step duration | ~0.5-0.7 s | ~0.3-0.35 s | × √(L/0.9) for another body size (Froude similarity) |
| Step length | ~0.75 L | ~1.2-1.5 L | |
| Stance per foot (*duty*) | ~0.6 (double support at every strike) | ~0.35 (flight at every step) | < 0.5 ⇒ flight phase |
| Pelvis bob | ±2.5 % L, low just after the strike, high at mid-stance (2× per cycle) | ±4-5 % L, low at mid-stance, high in flight | The phase inverts between walk and run |
| Lateral sway | ±4 % L toward the stance foot | ±1.5 % L | |
| Pelvis yaw | ±5-6°, the hip of the advancing leg leads | ±8° | Chest and head counter-rotate |
| Arms | ±12° around a slightly-back neutral, opposite to the legs; elbow 15-45°, more bent forward | ±30°, elbow ~80-90° | |
| Foot | heel strike −15/−30° (toe up), toe-off +35/+50° on the ball, max lift ~15 % L | near-flat strike, +30° | |
| Standing/forward jump | anticipation 0.3-0.5 s, crouch 25-30 % L, push ~0.1 s, flight = 2√(2h/g), landing absorbed 25-30 % L over ~0.2 s | | The measured `g_effective` tells whether a clip is realistic or stylised |

## 3. Retarget (close morphology)
1. Control rig on the target (`three-d-rigging`), comparable rest poses (T vs T, A vs A; otherwise pose the target
   in the source rest first).
2. `retarget_world_delta.py -- rig.blend clip.fbx out.blend`: body and arms by world rotation delta
   `R_src(f)·R_src_rest⁻¹·R_tgt_rest`; IK feet placed by scaled position (hip-height ratio);
   knee pole on the source knee's bend plane; source frame rate kept.
3. Built-in corrections, keep them on by default:
   - `--drop`: pelvis lowered (~2.5 % L by default) to take standing legs out of the full-extension zone (IK knee pop);
   - `--clamp`: foot raised when heel, ball or toe tip go under the ground (target feet longer than the source).
     A **moving** foot gets a clearance that grows with its speed, otherwise a toe brought exactly to 0 scrapes the floor;
   - `--lock_feet`: during source contact, the target **ball** keeps its strike position (the heel may still
     peel), released over 3 frames. Locking the ankle instead makes the toe slide during the roll.
4. Probe (`locomotion_probes.py`), watch side + delivery camera. A slight residual slide at heel strike often
   comes from the capture itself: fix it by hand or extend the lock to the heel.

## 4. Reinterpretation (different morphology: toy, robot, kneeless, partial quadruped)
Keep the **relations**, adapt the **amplitudes** and the **mechanism**:
- Relations to keep: stance/flight ratio, double support at strike, bob low just after the strike and high at
  mid-stance (walk), arms opposite to the legs, hip advancing with the leg, head stabilised with lag, weight on the
  stance foot before the first step.
- Kneeless: the foot lifts through a **body roll toward the stance foot** (waddle) + leg squash;
  multiply sway and roll (×2 to ×3 as a starting point), small quick steps; body squash/stretch on the bob.
- Huge feet: reduce heel/toe angles (otherwise the foot scrapes or sinks).
- Cadence: Froude similarity gives 4-5 frame steps for a small character (frantic); set
  `step_frames` (typically 8-12 at 24 fps for a walk, 6-8 for a run) and lengthen the step (~0.9 L walk, ~1.3 L run).
- Roll sign: human `roll` < 0 (the pelvis drops on the free-leg side); kneeless waddle `roll` > 0 (the upper
  body leans toward the stance foot, the free hip rises and clears the foot), with a larger `sway`.
- Stretchy kneeless leg: `max_extension` 1.0 (never longer than at rest), squash does the rest;
  readable jump: `apex` ~1-1.5 L, `crouch` / `land_depth` ~0.3 L.
- Tune every parameter on the preview of the actual character; record at the top of the acting script a
  "measured → kept/changed → why" table.

## 4a. Transfer by measurements (capture → non-humanoid rig)
`retarget_features_controls.py -- rig.blend features.json out.blend --controls map.json [--loop 1] [--speed] [--set {...}]`.
Clearly more alive than a procedural plan: timing, weight, counter-rotations and arm paths come from real motion.
- Positions × k = target leg / source leg, each point relative to its own rest; body rotations = mix of
  pelvis/chest; arms = 3D directions of the upper arm and forearm (raised arms included).
- **Small character, big head**: at leg scale, bob and flight become invisible. Amplify
  `vbody` (deviation from the neutral height, e.g. ×2-3.5) and `vair` (height in flight, e.g. ×2-3), add `squash`/`stretch`.
- **Big head**: if it keeps the human stabilisation (head nearly vertical), the body lean disappears in the
  frame. Raise `head_follow` (~0.9, the head follows the body) and lower `head` (~0.3, only part of the stabilisation).
- **Short arms / big head**: `arm_out_min` (never toward the body) and `arm_up_out` (the higher the arm, the more
  it moves outward) keep the arms out of the belly or head.
- **Kneeless leg**: the capture bends the knee (heel kicked up to the seat, knee drive, folded legs in
  a jump). Transferred as is, the ankle rises straight toward the hip, the leg squashes to ~20 % and the
  shoe goes into the leg or body; this is neither an IK/FK defect nor a missing bone. Set
  `min_extension` (e.g. ~0.65, in the JSON map): an airborne foot too close to the hip goes down; if it cannot go
  down any further (ground), the body rises to let it pass under the hip; a stance leg that is too short raises the
  body. `swing_lift` (e.g. ~0.6) keeps only part of the source foot lift. Airborne foot paths are
  then smoothed between plants (fixed anchors) and the body is only smoothed upward, then the constraints are
  reapplied: no per-frame correction may create a foot pop. A moving foot keeps a ground clearance proportional
  to its speed.
- Check: the `leg compression` probe (`min_extension` in the map) and the 2nd difference of the ankle position
  (spikes = foot pops; aim for < ~0.5 × leg length per frame²).
- **Contacts**: from the source (low + slow); anticipated plant (`contact_lead`) placed exactly under the
  landing shoe (otherwise it slides for one frame); a bigger target shoe touches the ground before the
  source foot: plant it as soon as it touches. Heel/ball pivot during stance, ankle in the air, smoothed transitions.
- A looping run clip (last frame = first): `--loop 1`, travel accumulates. A jump:
  `--start N` (hold before); the last pose is held after.
- The values above are starting points for a stylised small character; tune them on the preview of each
  character, never copy them as rules.
- Evaluate in side view (lean and flight read poorly from 3/4), then in the delivery camera.

## 5. Build a procedural plan (`gait_planner.py`)
Order that guarantees clean contacts:
1. **Body path first**, at constant speed after a start ramp.
2. **Foot plants**: each foot lands `lead × step` ahead of the body at its strike time (walk ≈ 0.5:
   symmetric; run ≈ 0.2-0.25: the foot lands nearly under the hip, flight covers the rest). The planted foot stays
   still until it lifts: no sliding by construction.
3. **Foot swing** from the "toe-off" matrix (rotation about the ball, like the stance roll) to the "strike" matrix
   (rotation about the heel). Both ends use **the same pivots** as the roll, otherwise the shoe pops on
   the first swing frame. Toes counter-flexed at the start of the swing.
4. **Extension**: wherever a planted leg would exceed ~95 % of its length, lower the body (smoothed, only
   downward). An airborne leg that is too long pulls the foot toward the hip instead of lowering the body (`fix_extension`).
5. Body: bob (2nd harmonic), lateral toward the stance foot, yaw from the foot separation, roll, lean;
   arms from the foot separation; head counter-rotating with a spring.
6. Jump: anticipation (crouch, arms back) → push (heels peel on the ball, arms forward and
   up) → ballistic flight (real gravity or an explicit `g_scale`) with tucked feet → heel landing → absorb →
   back to standing. The feet leave and meet the ground with the pivot geometry.

A procedural plan stays a mechanical base (generic rhythm and weight): as soon as a capture of the motion exists,
prefer the transfer by measurements (§ 4a), even for a very different morphology.
The defaults produce a readable neutral base, not a style: tune the acting (attitude, weight, emotion) on
the preview, and pass the `cycle_fit` measurements through `overrides` when a reference exists.

## 6. Checks before showing
- `locomotion_probes.py` (script default thresholds, adjust to the project's tolerances): penetration > −0.3 % of
  the height, planted slide < 0.3 %/frame, no scraping, extension < ~0.97-0.985, knee forward. A probe failure is
  fixed at the source (plan, lock, ground), not in the render.
- Pose sheets (strike, passing, toe-off, flight) in side view and in the delivery camera, then a complete animated
  preview at real speed. For a looped cycle, see `locomotion-cycles.md`.
- Things that fool the probes: arms going through the chest, "hitchhiker" hands, wobbling head, body too
  crouched (overly cautious extension or step too long), a run with no readable lean.
