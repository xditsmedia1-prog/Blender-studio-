# Rig workbench: qualify before promising

## How to use
- Read the common contract at the pilot and the project handoff before any shared write.
- This workbench describes operations and decisions, not a mandatory rig architecture.
- Adapt the cases to the requested capabilities; explain an exclusion rather than simulate a PASS.
- Discover the tools actually installed; no contact QA command is assumed.
- Keep the initial scene, test scene and result separate according to project conventions.
- A piece of evidence links file/version, test, range, samples, view and observed result.

## Executable matrix
| Brief need | Capability/interface | Test | Criterion | Owner | Status/evidence |
|---|---|---|---|---|---|
| Reach a target | IK chain, target, pole | target moved across the requested range | agreed continuity and orientation | rig | to fill in |
| Pose freely | FK controls | combined twist/bend | access to poses and acceptable deformation | rig | to fill in |
| Switch mode | IK/FK matching | switch in both directions | position/orientation gap under agreed tolerance | rig | to fill in |
| Hold a support | space/anchor | move parent then body | invariance in the agreed space | rig/body per contract | to fill in |
| Bend without artifacts | topology/weights/corrective | combined poses | silhouette and surface accepted | rig | to fill in |
- Replace these examples with the real needs before execution.
- Give tolerances units, a rationale and a measurement method.
- Do not set an absolute distance independent of scale or camera.

## Audit of spaces and transforms
- Record matrices and spaces at the control, mechanism, deformation and target boundaries.
- Mark the bend axis and useful local directions; do not assume another asset's axis.
- Locate the effective pivot; distinguish object origin, bone head and tool pivot.
- Examine parents, parent inverse and constraints before concluding a bad weight.
- Compare evaluated transforms and local properties, not just the interface fields.
- Test parent rotation during a bend to reveal conversion errors.
- Test the scale supported by the contract; explicitly identify forbidden scales.
- Under non-uniform scale, look for shear, lost volume and distorted target axes.
- With negative scale, examine orientation and handedness; do not promise untested behavior.
- Forbid destructive applying of transforms without a plan for bind, actions and constraints.

## IK/FK matching and pole
- Capture the evaluated pose of the chain before the switch.
- Solve the destination mode's controls in their real spaces.
- Re-evaluate before comparing the chain, not just the end target.
- Compare translations and rotations of the significant joints and the effector.
- Repeat in both directions with bent, twisted and near-extension poses.
- Inspect switch keys, interpolation and dependencies on neighboring frames.
- Sample between frames where influences change; the render may evaluate subframes.
- Move the pole to either side of the plane; observe stability and promised limits.
- Near alignment, note the loss of definition of the bend plane.
- Choose a stable convention compatible with the need; do not sell a degeneracy as solved everywhere.
- If the action requires the unstable zone, revise interface, trajectory or specification with the pilot.

## Deformation: isolate the cause
- For procedural skinning, avoid abrupt changes in influence selection and discontinuous anatomical thresholds: they can create breaks between neighboring vertices even if the IK endpoints are exact. Check weight gradients and transitions on the mesh, then look at the rendered poses.
- Smooth and normalize weights only in regions compatible with the intended deformation; a softer blend can also soften a volume. Measuring a reduced gradient is not a visual validation.
- If geometric smoothing is applied, test its stability and its effect on volumes before skinning; do not treat the number of passes or the factor as a universal remedy.
- Defect: pinched fold; check influence, topology and axis before adding a corrective.
- Defect: collapsing volume; compare weights and deformation method in the required case.
- Defect: broken twist; check twist distribution and usable density.
- Defect: excessive corrective; test the trigger alone, then pose combinations.
- Inspect return to neutral and activation continuity, not just the maximum pose.
- Check that topology changes remain compatible with shape keys and other dependencies.
- Do not change vertex count or order without auditing linked data.
- Present the evidence in an informative view and in the target framing if it changes the visible severity.

## Anchors and the hands boundary
- Describe the anchor's carrier object, space, orientation, offset and activation interval.
- Describe which wrist channels are written by body, rig or hands, without overlap.
- A proposed anchor is not an authorization to animate another role's wrist.
- Check the envelope of volumes neighboring the effector, not just its endpoint: a forearm that is too thick next to a thin palm can penetrate the support despite a perfect palm anchor. Test volume profile, junction and deformation in the real contact.
- Test contact entry, hold and exit, including parent switches.
- Look for cycles where a target follows the limb trying to reach it.
- Contact QA tools come from the real hands skill, if available and mandated.
- Without these tools, record the limited observations; do not claim to have certified fingers or surface.

## Neutral exercise: qualification protocol
**Initial status: protocol not executed.**
- Inputs: an authorized editable source with a deforming articulated chain and a neutral target object.
- If the source is missing, the exercise is BLOCKED; do not fabricate a test result.
- Define frame rate, range, units, expected capabilities and tolerances before the test.
- Prepare a bend, a twist, an approach to full extension and a space switch.
- Add an IK/FK switch in both directions only if the capability is announced.
- Evaluate whole frames and subframes around each risky transition.
- Produce a temporal preview and diagnostic captures with the control visible.
- Accept if poses are reachable, transitions continuous and deformations meet the written criteria.
- Reopen the saved source and repeat the observations with no hidden state.
- Fill the handoff: evidence examined, result per criterion, limits, next role.

## Controlled defect scenarios
- Pole near alignment: expected, diagnosis of the unstable plane and evidence of a limit or fix.
- Parent under non-uniform scale: expected, identification of shear or evidence of the supported case.
- Switch without matching on a test copy: expected, detect the pop and locate it in time.
- Deliberately badly distributed weights on a copy: expected, isolate the defect without changing the acting.
- Anchor dependent on the solved limb: expected, detect the circular dependency or unreliable behavior.
- Do not inject these defects into an approved source; delete or isolate test copies.
- An unplayed scenario stays NOT_OBSERVED, even if its cause seems obvious.

## Output report
- PASS: criterion executed and compliant within the stated domain only.
- REVISE: defect observed, evidence attached and fix proposed to its owner.
- BLOCKED: prerequisite, authorization or dependency missing.
- NOT_OBSERVED: no sufficient observation; distinct from a confirmed defect.
- A partial qualification does not authorize an overall rig PASS.
- Keep the "protocol not executed" mention until the exercise is actually played.

## Primary sources and usage
- Blender Manual, IK Solver: chain and pole, to verify in the version used.
  https://docs.blender.org/manual/en/latest/animation/constraints/tracking/ik_solver.html
- Blender Manual, Shape Keys, Introduction: principles and dependencies of shapes.
  https://docs.blender.org/manual/en/latest/animation/shape_keys/introduction.html
- Links provided as technical references; they prove no local test.
- Exact interfaces and APIs depend on the discovered version, not on the word "latest".
