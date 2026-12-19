# Body workbench: produce, observe, diagnose

## How to use
- Read the pilot contract, brief and current handoff before touching the shared scene.
- Start from the requested beat, not from a movement recipe or an older sequence.
- Keep a reference version and the criteria before starting to iterate.
- Discover rig, frame rate, camera, duration and spaces; do not infer these parameters from an image.
- A media file must be produced AND reviewed before it is cited as evidence of readability.
- Without a suitable playback tool, report NOT_OBSERVED for animated playback.

## Beat-to-action sheet
| Beat | Visible intent | Action | Pose/break | Support | Reading criterion |
|---|---|---|---|---|---|
| To fill in | perceptible change | physical verb | start, transition, resolution | support and transfer | what the viewer must understand |
- Define one dominant priority, then the secondary actions that reinforce it.
- Distinguish a decision, its execution and its consequence.
- An extreme pose is not mandatory if the action calls for restraint or stillness.
- A hold can be an acting event; do not fill it with noise to "make it feel alive".

## Verifiable blocking
- Set the initial state and the result; insert the essential changes.
- Examine root, pelvis and chest together before detailing the extremities.
- Place the supports and specify which contact receives or transmits the load.
- When approaching an object, check the swept volume of the extremity and its simultaneous orientation: a wrist target above a surface can leave the fingers below it. Raising the point alone does not prove the hand clears.
- Do not solve a clearance with an L-shaped path (up, across, down at right angles): it reads as mechanical. Look for a continuous arc that clears the volume, then verify that clearance with a geometric probe.
- A transferred load must be visible at camera scale (pelvis, torso, shoulder absorbing it); a few measured centimeters can remain invisible on screen.
- An angle stated in a handoff (torso lean, swing amplitude) is not proof that it reads: the model's mass, head compensation and camera axis can erase it. Check it on a rendered profile view.
- For an arm swing on a very wide character, define the arcs in the shoulder's sagittal plane and probe hand/head and forearm/torso distances over the whole cycle: valid IK targets can slam the hand into the face or push it through the torso.
- On a leaning torso, express the arm swing in the frame of the evaluated torso, not the world: in world space, the front hand shoots far forward and reads as "arm reaching out to grab" instead of pumping. The room left for the front hand also depends on head height: if the head is low and forward, fix the body pose rather than forcing the arms.
- For a toe pivot, place the toe first (fixed relative to the ground), then derive the ankle from the angle; independent ankle keys make the toe slide or sink.
- Use breakdowns to enforce the path, not just an averaged interpolation.
- Mark impacts, changes of direction and changes of support.
- Watch the full shot at target speed; note the moments where the intent gets lost.
- Check the silhouette in the planned framing and in a diagnostic view without changing the approved shot.
- Get the blocking approved per the pilot contract before expensive finishing.

## Loopable cycles (run, walk)
- Keys on 1..N+1 with key N+1 = key 1 and an F-Curve `CYCLES` modifier on every curve; set tangents so velocity is continuous across the seam (compare acceleration at the seam with that of internal keys, evaluated with the modifier over several loops). Keep the quaternion sign continuous, seam included.
- Before delegating, freeze a phase table (contact, stance, push-off, flight per foot; arm extremes and reversals) shared by body and hands.
- Running in place: expose a constant ground speed (m/frame) in the module; during stance the foot slides at exactly that speed and the pilot scrolls the ground with the same value. Probe sliding relative to the ground on the evaluated mesh, not on the empty.
- **Running arms**: swing from the shoulder, front to back in the sagittal plane, opposite to the legs; elbow always bent (on the order of 70-110°, more closed in front); front fist in front of the chest converging slightly toward the centerline without crossing it, never in front of the face; on the back side, the elbow leads backward and upward, hand behind the hip; relaxed half-closed hand, wrist aligned. An arm extended horizontally, arms swinging out to the sides or crossing immediately read as wrong.
- Judge a cycle on three rendered contact sheets of the N frames: front, profile, delivery camera, plus trajectory traces (hands, feet, pelvis, head); the profile sheet is the one that reveals a wrong swing.

## Timing, spacing and tangents
- Timing: set the order and duration of events relative to the beat.
- Spacing: inspect displacement between successive evaluations, not just the number of keys.
- Compare perceived acceleration with its physical cause or stylization intent.
- Look at the curves of the responsible channels, then at the evaluated trajectory of the body part.
- Identify interpolation, handle types and any modifiers before correcting.
- Preserve intentional sharp corners or stops; not every transition must be eased.
- Look for overshoot, drift during holds and unintended rotation oscillation.
- After a tangent change, re-watch before, during and after the event.
- Do not replace a timing problem with a camera move without a mandate.

## Force, COM and support
- Sketch or estimate a mass distribution suited to the character, without claiming precise simulation.
- Identify the effective support and direction of force during contact phases.
- In static balance, check the mass/support relationship; in dynamics, examine velocity and impulse.
- A projection outside the support can be consistent during a fall, run or acceleration.
- Read the load transfer in pelvis, chest and limbs, not only in the foot.
- At impact, distinguish contact, absorption, transmission and recovery.
- Adapt compression, duration and amplitude to style and intent; there is no universal ratio.
- Spot a contact with no body response, a recovery with no cause and a late impulse.

## Trajectories and camera
- Examine the arcs of root, chest and extremities in world space.
- Examine their projection in the delivery camera: overlap, foreshortening and leaving the frame.
- Compare with a fixed diagnostic camera if camera motion muddles the analysis.
- A continuous spatial curve can become an unreadable screen trajectory.
- A stable screen trajectory can hide poorly controlled motion in depth.
- Any camera change outside the mandate goes back to the pilot, with evidence and a proposal.

## Chosen overlap and holds
- Define which segment leads, which follows and why in this phase of the gesture.
- Distinguish inertial lag, deliberate follow-through and narrative secondary action.
- Give segments distinct responses according to mass, flexibility and intent.
- Avoid identical springs applied everywhere as an automatic finishing pass.
- Keep a clean stop when it serves a decision, a shock or restraint.
- During a hold, check support stability and the absence of unintended drift.
- Breathing or a pose variation must have a reason and an amplitude specific to the shot.

## Differential diagnosis
| Symptom | Hypothesis | Isolating test | Owner of the fix |
|---|---|---|---|
| Floaty body | missing load or uniform spacing | compare supports and pelvis at real speed | body |
| Sliding foot | incorrect trajectory or support space | inspect world space, then constraints | body, or rig if interface defect |
| Flipping elbow | pole/solver or degenerate trajectory | review pose and pole space | rig with evidence, body for authorized path |
| Unreadable gesture | beat, silhouette or camera | compare blocking and camera projection | body, pilot for camera |
| Soft impact | timing/tangents without accent | inspect neighboring frames and responsible curves | body |
| Wrong hand | fingers/contact or missing wrist contract | re-read contract and specialist evidence | hands after agreement, otherwise BLOCKED |
- Change one cause at a time on a reversible copy and re-watch the affected range.
- Do not diagnose a rig from a single silhouette without a source or an evaluated check.

## Neutral exercise: transfer, reach, return
**Initial status: protocol not executed.**
- Inputs: authorized qualified rig, neutral support, neutral target, framing and duration defined in the brief.
- Action: transfer the weight, reach the target with one limb, hold deliberately, then return.
- If no hand contact is mandated, stop the reach before contact and say so.
- If contact is required, establish the wrist/IK contract before handing off to hands; do not animate fingers here.
- Write beats, reading criteria and stability tolerances before animating.
- Produce blocking, preview, spline and a new preview with a versioned source.
- Inspect real speed, slow motion and frames/sub-frames around transfers and any impacts.
- Accept if intent, supports, arcs and hold meet the agreed criteria without unintended drift.
- Compare blocking and result to check that polish has not erased the beat.
- Fill in the handoff with the evidence actually reviewed and the limits of the contact checks.

## Defect scenarios on a copy
- Add uniform easing: expected, identify the lost accent and the causal phase affected.
- Introduce hold drift: expected, distinguish deliberate variation from unintended sliding.
- Delay the pelvis at the wrong moment: expected, explain the load inconsistency, not just "lacks weight".
- Change a tangent near an impact: expected, spot the overshoot or softness in the reading.
- Move only the diagnostic camera: expected, distinguish world trajectory from projection.
- Remove the wrist contract: expected, block delegation to hands instead of taking the channels by default.
- Never inject defects into an approved version; isolate or delete the copies.

## Qualification conclusion
- PASS requires an observation and a satisfied criterion, not just the absence of complaints.
- REVISE requires a localized defect with evidence; BLOCKED requires an identified missing prerequisite.
- NOT_OBSERVED describes what was not checked; this status means neither good nor bad.
- If the exercise was not run, keep "protocol not executed" in its report.
- Pass source, interface/version, range and authorized channels to the next role.

## Primary source
- Blender Manual, F-Curve Properties: interpolation and curve settings, to be confirmed per version.
  https://docs.blender.org/manual/en/latest/editors/graph_editor/fcurves/properties.html
- A technical reference, not proof of having watched a preview nor certification of the movements produced.
