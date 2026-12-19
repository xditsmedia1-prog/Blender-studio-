---
name: three-d-modeling
description: "Use when building 3D meshes for a defined use."
version: 0.2.0
author: Carbo, Hermes Agent
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [3d, modeling, mesh, topology, assets]
    related_skills: []
---
# 3D Modeling: Form and Source Mesh

Build forms suited to the brief and to their actual use.
The pilot remains `procedural-blender-animation`; modeling owns the source mesh.
Do not take ownership of the rig, the acting or camera choices.

## When to Use
- Design or rework an asset's proportions and silhouette.
- Choose a topology based on deformation, camera proximity and delivery mode.
- Prepare normals, UVs, material groups and useful complexity variants.
- Do not use to animate the body or rebuild a rig without a separate mandate.

## Prerequisites
- Read the brief, scale, uses, expected views, budget and export constraints.
- Inventory assets, versions, units, provenance and reuse rights.
- Discover the software and capabilities actually present, with no invented dependency.
- Read the pilot and its [shared contract](../procedural-blender-animation/references/agent-contract.md).
- Report a missing contract to the pilot before any shared write.
- Define a single writer per file, especially for the source mesh.
- Have the project define the owners of the rig, pose tests and animation.
- Load `references/workbench.md` and prepare `templates/handoff.md`.
- If there is no turnaround or clear character sheets, produce them first: `references/reference-sheets.md` (GPT Image pack anchored on a hero image, recurring defects to check) and `templates/gen_reference_pack.sh`.
- If the client requires an exact likeness to a reference: load `references/likeness-matching.md` (projected 2D landmarks for interior relief, per-zone construction method, inherited constraints to release, image-to-3D route).
- For sets, architecture, dressing, vegetation and hard-surface vehicles: load `references/environments-and-props.md` and the project's quality contract (`procedural-blender-animation/references/visual-quality-contract.md`).

## Inputs and Outputs
- Inputs: form intent, authorized references, envelope and expected ranges of motion.
- Outputs: versioned source mesh, inventory, tests and usage limits.
- Separate mandatory requirements from options: UVs or LODs are not universally required.
- Record local criteria for proportions, deformation and budget before finishing.

## Procedure
### 1. Define the asset's use
Identify deformation or rigidity, visible silhouette, viewing distance and interactions.
Note fabrication or engine constraints only when they apply.
Define units, dimensions, transforms and origin conventions according to the project.
**Output:** asset sheet and use/requirement/test matrix.
**Gate:** every essential constraint has a test and an owner.

### 2. Build a proportion blockout
Work the main masses and measurable ratios before small details.
Compare the silhouette from the relevant views, including risky angles.
Preserve the space needed for expected contacts, joints and interactions.
Evaluate at delivery scale and size, not only in a close-up view.
**Output:** simple blockout with comparable captures and relevant dimensions.
**Gate:** proportions and silhouette meet the brief's explicit criteria.

### 3. Test extreme uses early
List critical ranges of motion and contacts with the rig/animation owner.
Provide the blockout; obtain agreed test poses or setups.
Observe pinching, stretching, interpenetration and silhouette loss at the extremes and in between.
An authorized test deformation is not taking ownership of the rig.
**Output:** a series of identified tests and assigned correction requests.
**Gate:** required capabilities demonstrated, or blocking limits escalated.

### 4. Choose the surface strategy
Distinguish rigid, soft and mixed surfaces according to use.
Allocate density to curvature, deformation and details that are actually visible.
Choose direct modeling, sculpting, procedural operations or retopology as needed.
Scripted construction is not an obligation to build from primitives: compare an authorized detailed asset with a new build by silhouette, camera distance, provenance and integration cost. Bound the library search; if nothing fits, build to the same detail scales. Never accept a poor proxy as the final model of a main prop.
Do not impose a full retopology or quads everywhere.
**Output:** intermediate mesh and justification of the structural zones.
**Gate:** the topology supports the intended use and downstream operations.

### 5. Stabilize geometry and normals
Look for unintended faces, duplicates, holes, self-intersections and inconsistent normals.
Distinguish real defects from intentional openings; being watertight is not an absolute.
Check hard/soft edges, faceting, smoothing and behavior under neutral lighting.
Test non-destructive operations in the order actually delivered.
**Output:** source mesh clean for its use, with documented exceptions.
**Gate:** no observed defect compromises the required render, deformation or export.

### 6. Prepare downstream interfaces
Create UVs if texturing or delivery depends on them; declare intentional overlaps.
Check stretching, relative density and seams in the relevant views and deformations.
Name stable material groups without deciding shading on lookdev's behalf.
Produce LODs or variants only if the budget or delivery requires them.
Preserve scale, landmarks and the rig interface; negotiate any breaking change.
**Output:** required UVs/groups/variants and updated interface contract.
**Gate:** every consumer has the data and limits that concern it.

### 7. Qualify and hand off
Measure cost with the project's metric, distinguishing source and evaluated geometry.
Re-run the tests affected by changes and examine the actual result.
If an export is requested, re-import it into the available target consumer.
Without a consumer, declare compatibility as not observed, not guaranteed.
**Output:** source, optional export, inventory and handoff with evidence.
**Gate:** criteria satisfied, or defects/missing checks given an explicit status.

## Tools and Evidence
- Discover with `search_files`, read documents with `read_file`.
- Use the tools actually available to inspect and create assets.
- Examine images with `vision_analyze` when needed; do not invent a review.
- Keep views, test lighting conditions, versions and measurements in the project.
- A face count proves neither a correct silhouette nor an acceptable deformation.
- No machine path, legacy asset or particular construction is required by this method.

## Pitfalls
- Adding detail before proportions raises the cost of a simple correction.
- A mesh that is clean at rest can fail at the extremes or between two poses.
- Fixed normals do not repair an inadequate silhouette.
- A full retopology can be unnecessary for a rigid asset or a still output.
- A simplified variant must be judged in its use, not just by its reduction ratio.
- A successful outline overlay does not prove a face's likeness: interior relief (eye sockets, brow ridge, muzzle) only shows up with projected landmarks or compared crops.
- Facial features built as rigid pieces placed on the head stick out of the face; carve or sculpt them into the head volume.
- A facade or prop made of one bevelled box with a busy texture reads as a greybox: openings, reveals, trims and contact shadows must exist in geometry where the camera resolves them (check with a clay render).
- Low-poly is a style or a labelled proxy, never the silent default of a high-fidelity order.
- A boolean or generator re-evaluated on every frame makes animation slow and can change between frames: bake it before motion and compare geometry counts and bounds before and after.
- A perfectly regular shape reads as CG at once (round slice, identical rings, flat puck). Break perfection where the camera resolves it: irregular contours, varying thickness, slanted cuts, asymmetry, distinct variants of a repeated piece.
- A melting, sagging or draped material (molten layer, sheet, cloth at rest) is one continuous mesh: drips and edges are grown from the same grid, then thickened. Pieces stuck on top of a base sheet read as patched.
- Drape a surface on its support by ray casting with a small minimum clearance, otherwise the support's relief pierces it.
- Never put Subdivision Surface on a surface of revolution that converges to a high-valence pole: evaluation can take minutes per object and the render looks frozen. Raise the revolution resolution instead; find the culprit by timing evaluation object by object on the depsgraph.

## Verification
- [ ] Use, dimensions, rights and reuse constraints are recorded.
- [ ] Proportions and silhouette have comparable views and local criteria.
- [ ] Blockout and extreme uses tested, otherwise explicit observation status.
- [ ] Topology, hard/soft edges and normals suit the expected zones and deformations.
- [ ] UVs, groups and LODs justified or exclusions reasoned, with no universal obligation.
- [ ] Budgets measured with declared metrics and conditions.
- [ ] Source mesh delivered without overwriting the rig or acting; interface breaks reported.
- [ ] Handoff separates `PASS`, `REVISE`, `BLOCKED` and `NOT_OBSERVED` with evidence.
