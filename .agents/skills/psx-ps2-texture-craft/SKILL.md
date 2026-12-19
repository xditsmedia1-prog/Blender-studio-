---
name: psx-ps2-texture-craft
description: Bright/vibrant lighting defaults, quantized 128-256px Closest-filtered textures, fabric/grain detail, and PS1 vertex jitter rules for headless bpy storytelling and retro skits.
---

# PSX / PS2 Texture Craft & Color Worlds

High-contrast luminous color worlds, crisp quantized surface textures, and authentic retro hardware cues in headless Blender (`bpy`).

## 1. Vibrant & Light Worlds by Default
- Explainer videos, *"What If"* scenarios, and PS2 character skits must default to bright, high-contrast color worlds (`vibrant_daylight`, `bright_studio`, `pastel_explainer`, `golden_sunset`) with crisp key/fill/rim separation and zero dark-on-dark mud.
- Reserve dark or foggy palettes (`moody_hangar`, `ps1_retro` mist) strictly when a script beat explicitly calls for horror, mystery, or eerie PSX nostalgia.

## 2. Textured Surfaces Over Flat RGB
- Never leave walls, floors, furniture, garments, or props as flat single-color Principled BSDF shaders.
- Use UV/Object-mapped `128x128` or `256x256` quantized textures (`Closest` Nearest-Neighbor interpolation) via `create_retro_pixel_material()` / procedural pixel-art image datablocks with subtle surface grain, fabric folds, or corner AO shading.
- Apply `apply_ps1_vertex_jitter(obj, grid_size=0.008)` when `style == "ps1_retro"` requires authentic PS1 vertex snapping.
