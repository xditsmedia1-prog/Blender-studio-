---
name: 3d-explainer-cinematography
description: Dual-format 16:9 & 9:16 framing, rapid multi-scale cuts, continuous camera drift, and overshoot prop pop-ins for 3D storytelling and What-If explainers in headless bpy.
---

# 3D Explainer Cinematography

Dual-format shot composition, rhythmic multi-beat editing, dynamic camera motion, and snappy prop reveals for `16:9` explainers and `9:16` Shorts/Reels.

## 1. Dual-Format Framing (`16:9` & `9:16`)
- **`9:16` (`1080x1920`):** Frame characters tightly from desk-surface or mid-torso up using `34–55mm` lenses (`sensor_fit="HORIZONTAL"`) so empty ceiling and empty floor together occupy **less than 15%** of the vertical frame. Keep heroes and key props clear of the right-hand Reels/Shorts UI rail.
- **`16:9` (`1920x1080`):** For explainers and *"What If"* episodes, place the presenter/hero on rule-of-thirds (`x = -0.65` or `+0.65`) with open stage space beside them for 3D explainer props, floating diagrams, and world-building vignettes.

## 2. Shot Variety, Camera Motion & Overshoot Reveals
- Cut every `1.5–3.0s` across varied camera scales (`presenter` → `medium_two_shot` → `ots` → `closeup_face` → `macro_insert` → `wide_foreground` → `overhead_drop`).
- Every beat must include subtle continuous camera drift/push (`>= 2%` via `end_location` / `end_lens_mm` or `handheld_noise`)—never dead static holds.
- Animate explainer prop entrances with a snappy squash-and-overshoot `pop_in` curve (`0.01 -> 1.14 -> 0.96 -> 1.0`).
- Keep burned-in `.ass` captions inside safe margins (`MarginV=320` for `9:16`, `MarginV=68` for `16:9`).
