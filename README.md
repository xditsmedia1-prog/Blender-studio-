# Blender Cinema 3D Studio

Standalone `16:9` (`1920x1080`) & `9:16` (`1080x1920`) `30fps` 3D storytelling, explainer, and mechanical animation studio powered by headless **Blender Python (`bpy`)**, **Cycles OptiX / EEVEE**, and **FFmpeg** caption burn-in + loudness mastering (`-14.0 LUFS / <= -1.0 dBTP`).

## Folder Layout
- `src/blender_cinema/`
  - `config.py` — Aspect presets (`16:9`, `9:16`), mood presets (`moody_hangar`, `vibrant_daylight`, `bright_studio`, `pastel_explainer`), style presets (`cycles_pbr`, `vibrant_lowpoly`, `ps1_retro`), and asset placement specs.
  - `bpy_materials.py` — PBR material builders, volumetric mist, and bright/pastel world & 3-point lighting rigs.
  - `bpy_retro.py` — PS1/PS2 quantized pixel materials, CRT screen/rainy window shaders, and Blender 4.x/5.x compositor pipeline.
  - `bpy_assets.py` — Reusable `.glb`/`.gltf`/`.fbx` loader with auto-scaling, world grounding, Blender 5.x `NLA` action looping, and style material adaptation.
  - `timeline.py` — Multi-beat VO-synced storyboard loader, camera cut + prop pop-in timeline scheduler, and `.srt`/`.ass` exporters.
  - `render_story.py` — Multi-beat storyboard CLI runner.
  - `render_ps1_bedroom.py` — PS1/PS2 cozy late-90s bedroom loop pilot.
  - `render_turbine_bay.py` — Hard-surface turbine cutaway pilot.
  - `finish_video.py` — H.264 MP4 encoder with `.srt`/`.ass` subtitle burn-in and 2-pass `loudnorm` mastering.
- `assets/` — Drop external `.glb`/`.fbx`/`.blend` hero characters & props and `.hdr`/`.exr` HDRIs here (gitignored).
- `projects/` — Individual episodes (`story.json`, `renders/`, `output/`).
- `tests/` — Unit tests for configs, mood presets, timeline/caption exports, Blender CLI args, and FFmpeg pipelines.
- `.agents/skills/` — Project skills for Blender cinematography, hard-surface, lookdev, low-poly, and PS1/PS2 retro workflows.

## Prerequisites
1. **Blender 4.x / 5.x** (tested on **Blender 5.3.1** with NVIDIA OptiX GPU support for RTX 3050).
2. **FFmpeg** in `PATH` (with `libass` / `subtitles` filter support).
3. **Python 3.10+**.

## Quickstart

### 1. Multi-Beat Storytelling / Explainer Demo
Generate the sample `.glb` mascot fixture (once), preview across moods, or render with captions:
```powershell
blender --background --factory-startup --enable-autoexec --python projects/explainer_demo/make_demo_glb.py
blender --background --factory-startup --enable-autoexec --python src/blender_cinema/render_story.py -- --storyboard projects/explainer_demo/story.json --stage preview --mood bright_studio --still 60 --out-dir projects/explainer_demo/renders
python -m src.blender_cinema.finish_video --frames-dir projects/explainer_demo/renders/frames --subtitles projects/explainer_demo/renders/captions.srt --aspect 9:16 --out projects/explainer_demo/output/explainer_9x16.mp4
```

### 2. PS1/PS2 Retro Bedroom Loop (`9:16` Reels or `16:9`)
```powershell
blender --background --factory-startup --enable-autoexec --python src/blender_cinema/render_ps1_bedroom.py -- --stage preview --aspect 9:16 --still 45 --out-dir projects/ps1_bedroom_pilot/renders_9x16
blender --background --factory-startup --enable-autoexec --python src/blender_cinema/render_ps1_bedroom.py -- --stage final --aspect 9:16 --start 1 --end 90 --out-dir projects/ps1_bedroom_pilot/renders_9x16
python -m src.blender_cinema.finish_video --frames-dir projects/ps1_bedroom_pilot/renders_9x16/frames --out projects/ps1_bedroom_pilot/output/ps1_bedroom_9x16.mp4
```

### 3. Turbine Cutaway Pilot (`16:9` Cycles OptiX)
```powershell
blender --background --factory-startup --enable-autoexec --python src/blender_cinema/render_turbine_bay.py -- --stage preview --still 60 --out-dir renders/turbine_pilot
blender --background --factory-startup --enable-autoexec --python src/blender_cinema/render_turbine_bay.py -- --stage final --start 1 --end 150 --out-dir renders/turbine_pilot
python -m src.blender_cinema.finish_video --frames-dir renders/turbine_pilot/frames --out output/turbine_pilot_master.mp4
```
