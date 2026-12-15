# Blender Cinema 3D Studio

Standalone `16:9` (`1920x1080`, `30fps`) photorealistic 3D mechanical & atmospheric animation studio powered by headless **Blender Python (`bpy`)**, **Cycles OptiX GPU + OpenImageDenoise + AgX**, and **FFmpeg** loudness mastering (`-14.0 LUFS / <= -1.0 dBTP`).

## Folder Layout
- `src/blender_cinema/` — Configs, `bpy` PBR shader builders (wet puddles, anisotropic titanium, sapphire glass, volumetric spotlights), pilot Turbine Test Bay script, and FFmpeg finishing pipeline.
- `assets/` — Drop external `.glb`/`.blend` hero machines and `.hdr`/`.exr` HDRIs here (gitignored).
- `projects/` — Individual video episodes (`renders/`, `output/`, `props.json`).
- `tests/` — Unit tests for configs, Blender CLI args, and FFmpeg mastering pipelines.
- `.agents/skills/blender-cinema-3d/` — Project skill instructions when opened in an AI workspace.

## Prerequisites
1. **Blender 4.x** (with NVIDIA OptiX GPU support for RTX 3050):
   ```powershell
   winget install BlenderFoundation.Blender
   ```
2. **FFmpeg** in `PATH`.
3. **Python 3.10+** (`pytest` optional for test suite).

## Quickstart
1. **Fast Draft Still (`EEVEE` preview, ~5–15s):**
   ```powershell
   blender --background --python src/blender_cinema/render_turbine_bay.py -- --stage preview --still 60 --out-dir renders/turbine_pilot
   ```
2. **Final Photorealistic Sequence (`Cycles OPTIX` GPU, `1920x1080`):**
   ```powershell
   blender --background --python src/blender_cinema/render_turbine_bay.py -- --stage final --start 1 --end 150 --out-dir renders/turbine_pilot
   ```
   *(Pass `--glb-hero assets/your_turbine.glb` to swap in a detailed external CAD/Kitbash model.)*
3. **Encode & Master Final MP4 (`-14.0 LUFS / <= -1.0 dBTP`):**
   ```powershell
   python -m src.blender_cinema.finish_video --frames-dir renders/turbine_pilot/frames --out output/turbine_pilot_master.mp4
   ```
