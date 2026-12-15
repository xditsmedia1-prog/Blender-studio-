---
name: ps1-ps2-retro
description: PS1/PS2 Hybrid Lo-Fi 3D workflow in headless Blender (bpy) for crisp low-poly geometry, 256px quantized procedural textures, CRT scanlines, and 9:16 Reels / 16:9 cinema loops.
---

# PS1/PS2 Hybrid Retro Pipeline

Use this workflow when building nostalgic late-90s / early-2000s lo-fi 3D loops in `blender-cinema-studio`.

## 1. Visual Quality Pillars
- **Faceted Low-Poly Silhouettes:** Keep geometry sparse and always call `shade_flat(obj)` from `src/blender_cinema/bpy_retro.py`—never bevel or smooth-shade primary retro props.
- **Crunchy 256px Procedural Textures:** Snap coordinates via quantized floor steps (`create_retro_pixel_material` with `pixel_res=128–256`) and `CONSTANT` ColorRamp steps so textures read crisply on mobile screens.
- **CRT & Rainy Night Contrast:** Anchor lighting with a cool indigo/violet animated CRT (`create_crt_screen_material`) plus rainy window spill balanced against a single warm amber lamp (`1.0, 0.64, 0.28`).
- **Compositor Retro Pass:** Wire `configure_retro_compositor` (`pixel_scale=0.30`, subtle `FOG_GLOW`, mild chromatic dispersion `0.004`, and CRT horizontal scanlines).

## 2. Aspect Ratio & Looping Discipline
- Support both `9:16` (`1080x1920`, `31mm` lens) for Instagram Reels/Shorts and `16:9` (`1920x1080`, `28mm` lens) via `--aspect`.
- Drive camera sway and CRT/lamp flicker with closed-period `sin(2*pi*t)` / `cos(2*pi*t)` expressions over `start_frame..end_frame` so loops restart seamlessly.

## 3. Two-Stage Rendering & Finishing
1. Render `--stage preview --aspect 9:16 --still 45` (and `--aspect 16:9 --still 45`) in `EEVEE` and visually inspect the PNGs before launching multi-frame `--stage final` renders.
2. Encode PNG sequences at `30fps` via `python -m src.blender_cinema.finish_video` (`crf=16`, `yuv420p`, plus 2-pass `loudnorm` at `-14.0 LUFS / <= -1.0 dBTP` when audio is supplied).
