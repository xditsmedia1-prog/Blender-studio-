# Workbench: hands and contacts independent of any character

## Designing a hand that performs
1. Describe the meaning of the gesture before its shape: what the viewer must understand and what the subject is doing.
2. Note the design's limits: proportions, available fingers or appendages, rigidity, surface and prop.
3. Choose the reading plane: silhouette, top/underside, palm or back, direction of attention. If the camera changes, recheck what becomes visible.
4. Organize the palm mass and finger groups, then refine the tips. Starting with each finger separately, without an overall intent, can produce a scattered shape.
5. Define the role of the thumb: opposition in a grip, support, graphic separation or another function. Check its root and continuity, not just its tip.
6. Create only the controls or shapes needed; request missing capabilities from the rig owner.

## Defining a gesture reference frame
- Read the axes of the actual hand; do not infer them from the object's name.
- Express two independent directions: palm surface orientation and main finger direction. Their orthogonalization must respect the design and keep a non-degenerate basis.
- If these directions become nearly collinear, keep a stable reference or redefine the pose; do not let the solver choose an arbitrary roll.
- Convert the world target into a local rotation using the parent's evaluated transform; non-uniform scale and shear may need specific handling.
- Check handedness with palm/finger/thumb markers. A mesh mirror is not necessarily a valid mirror of the control convention.

## Building a grip
- Identify opposing points or regions: which surfaces keep the object from falling or sliding given the assumed force?
- Adjust the palm and finger group before the details.
- Test penetration, gaps and orientation at the evaluated surfaces, not just the bones.
- Use visible compression only if the materials allow it; a stylized deformation must stay consistent during the hold.
- Keep a reference to the object and its pose at the moment of the grip; describe the hand/object link according to what actually drives the motion.
- For a handoff or a double contact, define the order of owners: avoid two competing, unarbitrated constraints.

### Stylized grip with a rigid mitten
1. If the design has no articulated fingers, propose a concave grip shape fitted to the prop instead of a solid volume that passes through it. Have the mesh change assigned to the right owner.
2. Build the imprint in the grip's local frame from the prop's surface and a clearance suited to the scale; check normals, remaining thickness and the mitten's silhouette after the cut.
3. Keep the rest shape outside the grip and test any substitution through approach, establishment and release: an imprint that appears instantly can pop even when the hold is correct.
4. Carry mitten and prop in their shared moving frame, then probe hand surface → prop AND prop → hand, thumb included, over the full range and on subframes around the transitions.
5. Compare before/after crops in the delivery camera with enough contrast. Describe the result as a rigid mitten with an imprint: a positive distance shows clearance at the tested points, not an articulated hand or a full physical grip.

## Contact as a state machine
| Phase | What may change | What must stay clear |
|---|---|---|
| Approach | Trajectory, orientation, pre-shape | No stray collision; readable destination |
| Establishment | Arrival and closing, suggested pressure | Contact becomes effective at the chosen moment |
| Hold | Body and object may move | Relative support/grip area stays stable, unless sliding is intended |
| Release | Fingers open, constraint is removed | The hand is freed before the path that needs that freedom |
| Exit | New gesture and settle | No elastic snap back through the surface |

No phase has a universally prescribed duration. Space and constraint switches must preserve the evaluated pose when a jump is not intended.

## Choosing the evidence
- Before animating, check the environment against the rest poses and the limb envelopes: a reachable target may belong to a prop that already encloses the hand at the start. Also check the positions before and after the contact range.
- An audit limited to the active hold does not validate approach and exit. Complement it with a geometric check covering the whole action and subframes near the changes, then inspect the visibility of the contact in the planned camera.
- Final camera: readability of the performance and foreshortening.
- Diagnostic view: orientation and hidden intersections.
- Detail crop: true surface contact, stylized anatomy, folds and volumes.
- Consecutive frames: approach, space switch, closing and release.
- Evaluated tracks: point/anchor, normal, distances, clearances and intervals.
- Real-time preview: feel of the grip and weight. Correct values do not prove these qualities.

## Diagnostic tree
### The hand seems to float
1. Is the numeric target a relevant point on the real surface or a distant pivot?
2. Is only one tip touching? Check several points and the actual extent of the useful area.
3. Does the render create a false separation through shadow/reflection? Compare with a simple view without changing the geometry to hide the defect.
4. Does the body move after the wrist is computed? Re-evaluate the order of computations and constraints.

### The hand flips
1. Check axes, handedness, quaternions and parenting space.
2. Look for a possible control switch or a degenerate aim basis.
3. Check the rotation path; the mathematically shortest path is not necessarily the performance path.
4. Add a motivated passing pose if needed, without hiding the rotation in a cut.

### The contact slides
1. Compare the position in the object's reference frame and in world space.
2. Check anchor transport, space switches and evaluation order.
3. Check whether a correction or spring was applied after locking.
4. If the sliding is intended, document it and define the expected relative trajectory instead of disabling the check.

### The fingers deform badly
1. Identify the responsible topology, weights, pivots, constraints or combination of correctives.
2. Isolate one joint and the extreme combinations actually required.
3. Pass it to rigging/modeling with evidence and a reproducible pose; do not fix the reference mesh without a mandate.

## Neutral exercises to run in a test project
These protocols are not already-validated animations. Choose scale, frame rate and amplitudes before running.

### Exercise: support on a moving surface
Neutral subject: an articulated extremity resting on a plate that translates and then rotates.
- Build the approach, the hold during a plate motion, then the withdrawal.
- Measure the local anchor transformed to world space at each sample.
- Inspect support area, orientation and sliding over the full range.
- Injected failure: keep the anchor in world space while the plate rotates.
- Success: defect detected, fix preserving the relative anchor, animated evidence with no visible floating in the test framing.

### Exercise: visible closing
Neutral subject: a hand or gripper going from open to a simple grip and releasing.
- Define the function of each appendage group and the contacts.
- Produce a slow transition and a fast transition with no assumed invisible swap.
- Injected failures: simultaneous closing with no intent, thumb opposed in the wrong place, geometry passing through.
- Success: readable shape, continuous transitions consistent with the style, no unintended collision in the checked regions.

## Provided software tests
The audit script and its unit tests are computation tests on fabricated data, not evidence of a 3D result. Run `scripts/test_audit_contacts.py`, then adapt the export of evaluated geometry to the project. Do not generalize a fixture PASS to a real rig.
