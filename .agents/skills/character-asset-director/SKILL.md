---
name: character-asset-director
description: Character loading, rigged .glb/.fbx auto-scaling/grounding, multi-clip NLA skeletal acting, facial shape-key expression presets, eye blinks, and per-beat gaze targets in headless bpy.
---

# Character Asset Director

Rigged hero characters, expressive facial acting, skeletal NLA layering, and gaze direction in headless Blender (`bpy`).

## 1. No Primitive Mannequins
- Never construct human or animal characters out of untextured cylinders, cubes, or raw math primitives.
- Always prefer loading rigged `.glb`/`.fbx` characters (Quaternius, KayKit, Mixamo, Sketchfab CC0/CC-BY) from `assets/characters/`, auto-scaling to `target_height` and grounding `min_z` to `ground_z` via `load_hero_or_prop()` in `src/blender_cinema/bpy_assets.py`.
- When using `build_faceted_ps2_character()` as an offline fallback (when no `.glb`/`.fbx` file is supplied), always generate pixel-painted `128x128` `Closest`-filtered textures for eyes (with white catchlights), eyebrows, lips, hair strands, and clothing folds.

## 2. Flexible Facial Acting & Gaze
- Drive expressive facial acting on every speaking or reacting character using expression presets (`"neutral"`, `"curious"`, `"stern"`, `"confident"`, `"shocked"`, `"smirk"`) mapped to ARKit / Blender shape keys (`browInnerUp`, `browDownLeft`, `browDownRight`, `eyeWideLeft`, `eyeWideRight`, `eyeSquintLeft`, `eyeSquintRight`, `jawOpen`, `mouthSmile`, `mouthFrown`) or procedural brow/jaw pivots.
- Always apply continuous staggered 3-frame eye blinks across the entire scene frame range (`1..end_frame`).
- Key per-beat `look_cues` (`TRACK_TO` / `DAMPED_TRACK` or head/neck rotation toward target XYZ coordinates) so characters visibly glance at props, explainer diagrams, or windows before reacting.

## 3. Multi-Clip Skeletal NLA Acting
- Stack multiple Blender NLA action strips per character across story beats (`idle`, `talk_gesture`, `point_prop`, `turn_head`, `slump`, `walk`) via `action_clips` with smooth cross-fade blending (`blend_frames`) and Blender 5.x `action_slot` assignment.
- Always normalize imported `QUATERNION` rotation modes to `XYZ` Euler before keying transforms.
