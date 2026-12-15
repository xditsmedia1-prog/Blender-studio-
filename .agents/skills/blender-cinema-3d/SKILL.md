---
name: blender-cinema-3d
description: Photorealistic 16:9 Blender Python (bpy) + Cycles OptiX + FFmpeg workflow for detailed hero machines inside moody wet-concrete atmospheric environments.
---

# Blender Cinema 3D Pipeline

Use this workflow for building cinematic 3D mechanical cutaway shots and photorealistic environments in `blender-cinema-studio`.

## 1. Visual Quality Pillars
- **Wet Surface Reflections:** Drive concrete/asphalt floor roughness with multi-scale `Noise Texture` -> `ColorRamp` (`0.04` wet puddle mirror pools vs `0.68–0.75` damp stone) plus fine bump normal ripples.
- **Hard-Surface Rim Catching:** Always apply a `Bevel` modifier (`width=0.003–0.006m`, `segments=2`) on sharp mechanical plates/rotors so specular rim highlights trace edges naturally.
- **Glass & Glowing Internals:** Set inspection covers to `Transmission Weight = 1.0`, `IOR = 1.76` (sapphire/quartz look), `Roughness = 0.03`; avoid opaque glass shaders in Cycles.
- **Volumetric God Rays:** Wrap the hangar/bay in a single bounded mesh with `Principled Volume` (`Density = 0.015–0.025`, `Anisotropy = 0.55`) lit by directional `SPOT` beams (`spot_size = 28°–42°`, `spot_blend = 0.45`).
- **Color Management:** Use `view_transform = "AgX"` and `look = "AgX - Medium High Contrast"` (fallback cleanly to `Filmic` if an older Blender binary lacks AgX).

## 2. Two-Stage Rendering Protocol
1. **Preview (`--stage preview`):** Renders quickly in `BLENDER_EEVEE_NEXT` (or `BLENDER_EEVEE` fallback) to validate camera focal length, silhouette, shadow placement, and cutaway clearance.
2. **Visual QA:** Inspect rendered PNGs (and multi-frame contact sheets) directly before burning GPU time.
3. **Final (`--stage final`):** Enables `CYCLES` + `OPTIX` GPU device on RTX 3050, `OPENIMAGEDENOISE`, `use_adaptive_sampling = True` (`samples = 128`, `adaptive_threshold = 0.02`).

## 3. Finishing & Delivery
Run `python -m src.blender_cinema.finish_video` to stitch PNG sequences at `30fps` (`yuv420p`, `crf=16`), mix optional VO + ambient BGM/SFX, and apply 2-pass `loudnorm` (`-14.0 LUFS / <= -1.0 dBTP`).
