# Imported characters (third-party or client FBX/GLB/.blend)

Load this when the subject is not built by script: an already rigged mesh, an asset pack, an AI-generated model. The skill's method does not change; only the intake audit and the way the rig is posed do.

## 1. Answer "is it usable?" first
Decide from the file's actual state, not from its origin:
| State | Consequence |
|---|---|
| Armature + weights (skinning) | Animate directly after auditing bones, axes and scale. |
| Separate unrigged parts | Parent each part to a bone (rigid): reliable for robots, toys, objects. |
| Single unrigged block (often generated) | Split into rigid parts or skin it; quality depends on topology (fused parts, messy triangles = dirty deformations). |
Limits to announce: changing proportions costs more than with a parametric model; an animated screen or face needs prepared UVs and material; without jaw/eyelid bones or expression shape keys, the face cannot act.

## 2. Intake audit (background Blender script)
- Read the pack's licence first (video/commercial use, ban on redistributing the asset itself) and summarise it to the client in one line.
- List the archive's files (`zipfile`); extract into the project folder, not a downloads folder.
- For each imported file: meshes (vertices, polygons, vertex groups, shape keys, materials), armatures (bone count and names), actions present, height, armature world matrix, bone rotation modes.
- Compare bone lists between characters: a shared skeleton lets them share an animation; a standard naming scheme lets you reuse animation libraries through retargeting.
- Look for stray objects and export inconsistencies (a helper sphere at the origin, a part belonging to another character): hide them at render and report them, without modifying the source asset.
- Measure the landmarks motion needs from the rest pose (heads/tails of hip, knee, ankle, ball and shoulder bones; lowest sole point; heel/toe positions): walking direction, segment lengths, floor height.
- Render a line-up of the characters (fast engine, low resolution) and a pose test (arm down, arm raised, head turned, knee bent) from front, 3/4 and a shoulder/elbow close-up before promising an action.
- Save one .blend per imported character as the starting point.

## 3. Posing a rig whose local axes are unknown
- Do not guess an imported bone's local bend axis: write the pose in world/armature space. Rotate a bone about a world axis through its head (`P.matrix = T(pivot) @ R @ T(-pivot) @ P.matrix`), or aim it by the rotation difference between its rest direction and the wanted direction, then update the view layer before handling the child.
- Start each frame from the neutral pose (reset location/quaternion/scale), then pose parent → child; otherwise rotations accumulate from frame to frame.
- Bake one key per frame on the posed bones and keep each quaternion on the same sign as the previous frame (otherwise flips appear under motion blur).
- An imported T-pose needs the arms lowered in the chest's space; the minimal rotation from horizontal to down naturally turns the palm toward the thigh, to be checked on a render.
- Unknown finger bend axis: check it on a close-up before applying it to the whole sequence.

## 4. Moving on to animation
- Build a control rig without touching the skin: `three-d-rigging/scripts/humanoid_control_rig.py` (automatic or JSON bone map), then `three-d-rigging/scripts/qualify_control_rig.py`. Recipes and non-humanoid cases: `three-d-rigging/references/control-rig-recipes.md`.
- Motion: transferred capture or procedural plan (`three-d-body-animation/references/mocap-locomotion.md`).

## Pitfalls
- A path containing `[` `]` (common in pack names) is read by `glob` as a character class: the search returns zero files without an error. Use `os.listdir` or `glob.escape`.
- A height computed over all meshes includes stray objects: exclude helpers before framing.
