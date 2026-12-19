# Loopable locomotion cycles (run, walk)

Load this for a cycle meant to loop, or for a walk derived from a capture. A project's numeric values stay in its brief; this file provides the method and the checks.

## 0. Default method: pose to pose (stylised character, a result that must appeal)
Locomotion computed frame by frame (formulas, a transferred then corrected capture) passes the probes but stays "average": no clear pose, and the corrections dilute the motion. Probes measure correctness, not appeal.
1. Start from a reference sheet of the target style (drawn / generated / extracted poses) and describe each pose: contact, down, passing, push-off, flight, opposite contact (legs, feet, opposite arms, lean, arc of the head and of any soft appendage).
2. Write the poses of ONE step in an editable table at the top of the script (body: height, lean, roll, yaw, squash, lateral offset; free foot: advance, ground clearance, pitch; stance foot: roll only; arms: swing + elbow; head; lagging overlap). The second step is the mirror (sides swapped, roll/yaw/lateral offset negated).
3. **Propose the rendered key-pose sheet (3/4 side + 3/4 front) BEFORE animating**, for approval.
4. Keys ONLY on the pose frames (fractional frames allowed, e.g. flight at 6.5), auto-clamped Bezier, `CYCLES` modifier, last key = first. Character in place, root advancing at constant speed (linear curve, linear extrapolation): the stance foot is computed (contact advance − speed × time) and its stance-to-stance segments use LINEAR interpolation, so nothing slides by construction.
5. Check every frame of the cycle: leg length, and mesh interference (BVH overlap of shoe × body, shoe × opposite leg, shoe × shoe); fix it in the pose table, not with extra keys.
6. Preview a few loops with the final render engine and lighting (e.g. a neutral studio, soft key/fill/rim, motion blur, a camera following the smoothed body with headroom) and compare side by side with the previous version.
- Capture and procedural plan then serve only as a reference for rhythm and amplitudes.
- If the reference has different proportions (longer legs, knees), some poses (knee raised at passing, heel kicked up) are impossible on the character: adapt them and say so explicitly to the user; the fix is a design change, not a rig change.

## 1. Read the reference before choosing the duration
- Extract consecutive, numbered frames of the reference run and identify: contacts of each foot, frames per step, flight phase, bounce, torso lean, arm phase and amplitude, head stability, overlap of soft parts, motion blur.
- Choose a number of frames per step that serves the preview; a cycle slower than the reference reads better in review but must be flagged as a deviation.

## 1a. Drawing on mocap for a non-humanoid character
- Extract from the capture quantities normalised by the source leg length: stance/swing ratio, double support, pelvis bob (low/high phase relative to the contact), lateral shift toward the stance foot, pelvis yaw/roll, head/chest counter-rotation, arm swing and elbow bend, foot angle at strike and at push-off. A world-space extraction script plus a min/max/phase table is enough (`references/mocap-locomotion.md`, `scripts/mocap_features.py` and `scripts/cycle_fit.py`).
- A "start walking" clip is not a steady cycle: detect contacts from foot speed, check that phases are consistent, and use mainly amplitudes and phase relations, not the raw curves.
- Transpose, then stylise explicitly: record in the acting file what is kept, amplified (toy bounce, waddle) or reduced (foot angles for big shoes). A kneeless character compensates with a body roll that lifts the free hip and with leg squash.
- Plan the plants first (swing windows, strike distances per foot), then derive the body position from the average of the feet smoothed over one step: the feet stay kinematically fixed and the body advances at a steady speed with no "stop-go".
- Stance → swing transition: build the swing start matrix as the end-of-stance pose pivoted on the toe, and the swing end matrix as the contact pose pivoted on the heel; interpolate between those two matrices. Otherwise the foot pops at lift-off because the pivot changes.
- Any start-up curve (initial weight shift) must return to zero within one step; a ramp that decays over the whole sequence makes the gait asymmetric (one hip stays low, one leg squashes twice as much). Probe each leg's squash frame by frame to see it.

## 2. Freeze the phase table before delegating
In the brief: contact, stance, push-off and flight frame for each foot; pelvis low/high points; frames where each hand is furthest forward / back; ground speed exposed as a module constant. Body and hands can then work in parallel without waiting on each other.

## 3. Build the loop
- Keys on 1..N+1 with key N+1 = key 1, and an F-Curve `CYCLES` modifier on every animated curve.
- Periodic tangents: velocity must be continuous across the seam. A forced zero slope at the seam creates a visible hitch on every loop.
- Quaternions: keep the sign continuous, including between the last key and the first.
- Successive breaking per channel (pelvis → torso → head → soft parts; shoulder → wrist → fingers) with poses specific to each channel; not a generic sine wave offset everywhere.

## 3a. Running arms: mechanics before style
Illogical arms ruin a run even when the legs are right; the eye judges them instantly.
- Define the swing **in the frame of the evaluated torso**, not the world: with a strongly leaning torso, a "forward" angle measured against world vertical sends the hand far ahead of the pelvis and reads as "arm reaching out to grab".
- Forward = piston stroke: elbow close to the flank, elbow more bent, hand rising forward AND upward, in front of the chest or under the chin, converging slightly toward the centerline without crossing it. Back = the elbow leads backward and upward, hand clearly behind the hip.
- Swing in a plane close to the shoulder's sagittal plane; never an arm extended horizontally, never crossing the centerline, hand kept clear of the face and torso.
- Relaxed, half-closed hand, wrist aligned with the forearm, thumb tucked against the index finger: an open hand with the thumb sticking out reads as "hitchhiker".
- On a character with very long arms or a very wide torso, check in profile that the back arm stays readable; if it is hidden by the body mass, the elbow's return does not read.
- With a pole-based IK, place or animate the pole behind the shoulder to keep the elbow pointing back; a pole above and outside produces a T-arm whatever the hand targets.
- A large swing rotates the hand by 30-40° per frame; that is the real amplitude, not a pop, and motion blur exists for exactly this. Do not reduce the amplitude to satisfy a generic threshold.
- Judge on front, profile AND delivery-camera renders before delivering.

## 4. Running in place and scrolling ground
- The character stays in place; the ground and set markers scroll at the exposed speed (linear curve, linear extrapolation).
- During stance, the foot moves backward at exactly that speed; otherwise it skates relative to the ground.
- Toe pivot at push-off: place the toe first (fixed relative to the ground, on the measured front-bottom edge of the sole), then derive the ankle from the foot angle; independent ankle keys make the toe sink and slide.
- Add markers on the ground and at the sides: without them speed does not read.
- Keep IK reach margin on foot and hand targets (no silent stretching at full extension).
- A character that really travels must be followed by a camera tracking a smoothed pelvis path (moving average or spring), never the raw pelvis, which passes the lateral sway on to the image. Lights attached to the character (e.g. a glow on the face) must be parented to the head, otherwise they stay at the starting point.

## 5. Pilot checks (integrated scene)
- Loop: evaluated bone positions at f and f+N identical over several loops, WITH the modifier; acceleration at the seam comparable to that of neighboring frames.
- Feet: penetration of the evaluated mesh's soles; sliding of planted vertices relative to the scrolling ground, at half-frame resolution; no foot dragging during flight.
- Hands: maximum angular step per frame, thumb side over the whole loop.
- Plausible collisions to check: hand/thigh, elbow/torso, front arm/face.
- Traces: project in camera the trajectories of the pelvis, head, hands and feet over one frame of the cycle, with one dot per whole frame; they reveal broken arcs and spacing.

## 6. Review
- Render the cycle without blur (contact sheet of the N frames) to judge poses, and a multi-loop preview with motion blur to judge smoothness; blur contributes strongly to the sense of speed but must not hide a pose defect.
- Watch several loops in a row: a seam hitch shows up on every loop, not just one.
