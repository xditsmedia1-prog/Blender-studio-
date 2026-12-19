# Workbench — Use-Driven Modeling

## 1. Asset matrix
Build the columns: use, requirement, test method, evidence, owner, local threshold.
Distinguish still render, deforming animation, rigid object, simulation and real-time delivery.
A use that was not requested does not justify a preventive overhaul of the whole asset.
Inventory provenance, license, attribution obligations and whether the sources may be redistributed.
If rights are unknown, isolate the asset and ask for a decision; do not assume permission.
Define dimensions, working unit, origin and transform conventions according to the project's interfaces.
Output: asset sheet with unknowns kept separate from facts.

## 2. Blockout and proportions
Build only the masses that determine readability, footprint and function.
Compare dimension ratios; avoid an absolute number with no unit or justification.
Prepare the relevant orthographic views and perspective views representative of the delivery.
Observe the silhouette as flat fills, but also the plane changes that matter to the form.
Add a size gauge or reference dimension; do not trust the viewport zoom.
Keep comparable views across versions to tell a correction from a mere reframing.
Output: reversible blockout and a proportion review before detailing.
If a specific reference defines the target, explicitly compare silhouette, mass ratios and the structure of the face or distinctive zone before detailed rigging. Having the right colors and a few distinctive features is not enough to qualify fidelity.

## 3. Blockout test at the extremes of use
Ask the rig/animation owner for a list of the ranges of motion and contacts actually required.
For a rigid object: test travel, clearances, assemblies and the closest views.
For a soft object: test the relevant bending, twisting, compression or extension, without imposing everything.
Plan for critical combinations; two axes that are acceptable separately can fail together.
Test at least one in-between pose if the use is animated and the tools are available.
Document the position or pose, blockout version and symptom; do not confuse a mesh defect with a rig defect.
A test copy or temporary deformer is allowed only within the agreed scope.
Output: risk table attributed to mesh/rig/animation/undetermined.

## 4. Topology strategy
Rigid surfaces: keep the intended breaks and flatness, check visible bevels and reflections.
Soft surfaces: organize the geometric flow around the required deformations.
Mixed zones: define transitions and interfaces instead of spreading a uniform density.
Choose triangles, quads or n-gons based on downstream operations, not on moral preference.
A model from sculpting or procedural construction needs retopology only if its use requires it.
Compare the cost of a local repair, rebuilding a zone or rebuilding the whole.
Declare the modifier stack and evaluated geometry actually delivered; the control mesh can hide a high cost.
Output: topology decisions and zones not to be modified without agreement.

## 5. Integrity and diagnostic shading
List unintended duplicates, degenerate faces, orientation, holes and intersections according to use.
Do not close a functional opening just to satisfy a generic test.
Under a uniform diagnostic material, vary the light direction without changing the mesh.
If the silhouette is good but the reflection breaks, isolate normals, hard/soft edges, then local geometry.
If the problem persists in silhouette, do not hide it with normals or texture.
Do not systematically add subdivisions or bevels: compare against the budget and viewing size.
Output: before/after captures and annotated intentional exceptions.

## 6. UVs, groups and interfaces
UVs: examine seams in the relevant views, stretching on landmarks and relative density according to visibility.
Overlaps are allowed if intentional and compatible with the required texture pipeline.
Check UVs under deformation if textures must follow a soft surface.
Material groups: provide stable IDs and named zones; lookdev defines the shader.
Do not create a dependency on an arbitrary number of materials or a single technique.
Pass on the intended texture scale, contact zones, landmarks and surfaces that must not be modified.
Any topology change that invalidates downstream data requires agreement, a version and a transfer strategy.
Output: interface inventory with no ambiguity about what changed.

## 7. Budget and variants
Ask for the relevant metric: faces, evaluated vertices, memory, texture size or measured time.
Record the configuration and context of a measurement; do not turn a local result into a general guarantee.
Create a simplified variant only for an identified use.
Compare at the defined framing, distance or screen-size threshold; look for silhouette and reflection changes.
For a planned variant transition, examine the transition itself if a consumer is available.
Output: version/use/cost/visible-difference table, not just a reduction percentage.

## 8. Delivery and handover
Keep the source mesh and distinguish editable source, evaluated geometry and export.
If export is required, do a round trip in the accessible destination: dimensions, normals, UVs, groups.
If the existing rig depends on the topology, test the agreed interface before replacing the source.
Never declare a target software validated if it was not used.
Output: versioned files, proof of opening or an explicit limitation, risk handoff.

## Diagnostic tree
- Is the form wrong in silhouette?
  - Yes: fix masses/proportions or ask for brief clarification before detailing.
  - No: does the defect appear only under lighting?
    - Yes: isolate normals and hard/soft edges, then curvature and local density.
    - No: does the defect depend on a pose?
      - Yes: compare rest, extreme and in-between; distinguish mesh, weights and rig controls with its owner.
      - No: does the defect depend on a texture?
        - Yes: compare UVs, scale and shader with lookdev, one variable at a time.
        - No: examine export, units and the evaluated stack.
- Is the budget exceeded?
  - Measure source and evaluated; remove non-visible cost before simplifying the useful silhouette.
- Does a fix break downstream?
  - Suspend the replacement; get a new interface approved or propose a compatible repair.

## Neutral evaluable exercise — NOT EXECUTED
Design an abstract assembly with one rigid part and one part meant to deform.
Choose dimensions, style and method yourself; no character or legacy asset to reproduce.
Declare three uses, the relevant ranges of motion, a local budget and silhouette criteria before building.
Deliver blockout, extreme tests, source mesh and required interfaces; UVs/LODs only if justified.
Examine the form at rest, in two relevant extreme cases and in an in-between if the use is animated.
Evaluate target proportions, preservation of functional zones, absence of unintended shading defects,
measured cost and observed compatibility with the available downstream data.
Expected evidence: dimensions, comparable views, identified tests, counts and versioned source.
A single capture at rest does not satisfy the deformation test.
`PASS` only on criteria actually observed; observed defect `REVISE`.
Unavailable dependency `BLOCKED`; check not performed `NOT_OBSERVED`.
Initial status: exercise proposed, not executed; no asset, rig or export is declared tested.
