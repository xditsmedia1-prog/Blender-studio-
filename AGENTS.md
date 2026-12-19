# Blender Cinema 3D Studio — Workspace Rules

When opening or working inside `blender-cinema-studio`:

1. **Skill Discovery:** Read `.agents/skills/blender-cinema-3d/SKILL.md` and the relevant task skills (`character-asset-director`, `psx-ps2-texture-craft`, `3d-explainer-cinematography`, `ps1-ps2-retro`) before designing or rendering any 3D shot.
2. **Autonomous Antigravity Production Loop:**
   - Read relevant skills → build or update `story.json` / scene script.
   - Render `--stage preview` (`EEVEE`) stills and generate a `320px`-tile QA contact sheet (`python -m src.blender_cinema.finish_video --contact-sheet`).
   - Visually inspect rendered PNGs for framing (`<15%` empty ceiling/floor in `9:16`), brightness/color contrast, facial expressions/gaze, and prop reveal timing.
   - Run 1 targeted polish pass on any visual flaw before multi-frame rendering.
   - Render `--stage final` (`Cycles OPTIX` + `OPENIMAGEDENOISE` + `AgX`), then assemble audio/captions via `finish_video.py`.
3. **Hardware Guardrails (RTX 3050 8 GB):** Keep `1920x1080` / `1080x1920` Cycles final renders at `96–128` adaptive samples (`threshold=0.02`), enable `OPENIMAGEDENOISE`, enable `AgX` (`Medium High Contrast` or `Medium Contrast`), and avoid unbounded volumetric domain meshes (`Density <= 0.025`).
4. **Audio Delivery:** Every narrated/SFX video cut assembled by FFmpeg must pass 2-pass `loudnorm` targeting `-14.0 ± 0.6 LUFS` and `<= -1.5 dBTP`.
