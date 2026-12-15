# Blender Cinema 3D Studio — Workspace Rules

When opening or working inside `blender-cinema-studio`:

1. Read `.agents/skills/blender-cinema-3d/SKILL.md` before designing or rendering any 3D shot.
2. **Two-Stage Render Discipline:** Always render a single `--stage preview` (`EEVEE`) still and inspect it visually before launching multi-frame `--stage final` (`Cycles OPTIX`) renders.
3. **Hardware Guardrails (RTX 3050 8 GB):** Keep `1920x1080` Cycles final renders at `96–128` adaptive samples (`threshold=0.02`), enable `OPENIMAGEDENOISE`, enable `AgX` (`Medium High Contrast`), and avoid unbounded volumetric domain meshes (`Density <= 0.025`).
4. **Audio Delivery:** Every narrated/SFX video cut assembled by FFmpeg must pass 2-pass `loudnorm` targeting `-14.0 ± 0.6 LUFS` and `<= -1.0 dBTP`.
