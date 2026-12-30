# Blender Cinema 3D Studio

Standalone `16:9` (`1920x1080`) & `9:16` (`1080x1920`) `30fps` 3D storytelling, explainer, and mechanical animation studio powered by headless **Blender Python (`bpy`)**, **Cycles OptiX / EEVEE**, and **FFmpeg** caption burn-in + loudness mastering (`-14.0 LUFS / <= -1.0 dBTP`).

## Folder Layout
- `src/blender_cinema/`
  - `config.py` — Aspect presets (`16:9`, `9:16`), mood presets (`moody_hangar`, `vibrant_daylight`, `bright_studio`, `pastel_explainer`, `golden_sunset`, `neon_rooftop`, `two_suns_pastel`, `midnight_headlights`), style presets (`cycles_pbr`, `vibrant_lowpoly`, `ps1_retro`, `ps2_faceted`, `roblox_3d`), `RobloxRenderSpec(surface_preset=...)`, and `RenderStage` (`preview`, `eevee_raytraced`, `final`).
  - `bpy_materials.py` — Shared soft-matte & textured PBR materials, sky gradient/sun shaders, volumetric mist, mood twist switches, and unified Blender 4.x/5.x `set_action_interpolation()`.
  - `bpy_retro.py` — PS1/PS2 quantized pixel materials, CRT shaders, retro scanline compositor, and `configure_roblox_cinema_compositor()` (clean AO pass + Fog Glow bloom).
  - `bpy_assets.py` — Reusable `.glb`/`.gltf`/`.fbx` loader, NLA acting, shape keys, and `apply_character_life_layer()`.
  - `roblox_set.py` & `roblox_town.py` — Reusable neon rooftop vault and soft-matte suburban town stage builders.
  - `timeline.py` — Multi-beat storyboard loader (`location_set`, per-beat `mood`), saved `CAMERA_MOVE_PRESETS`, and `.srt`/`.ass` exporters (`roblox_word_pop` anti-overlap captions).
  - `render_story.py` — Multi-beat storyboard CLI runner with `COL_<set>` collection visibility switching.
  - `render_ps1_bedroom.py` — PS1/PS2 cozy late-90s bedroom loop pilot.
  - `render_turbine_bay.py` — Hard-surface turbine cutaway pilot.
  - `finish_video.py` — H.264 MP4 encoder with hardened Windows `.srt`/`.ass` escaping, `--bgm`, contact sheet QA, and 2-pass `-14.0 LUFS` mastering.
- `assets/` — Drop external `.glb`/`.fbx`/`.blend` hero characters & props and `.hdr`/`.exr` HDRIs here (gitignored).
- `projects/` — Individual episodes (`story.json`, `renders/`, `output/`).
- `tests/` — Unit tests for configs, mood presets, timeline/caption exports, Blender CLI args, and FFmpeg pipelines.
- `.agents/skills/` — Project skills for Blender cinematography, hard-surface, lookdev, low-poly, and PS1/PS2 retro workflows.

## Prerequisites
1. **Blender 4.x / 5.x** (tested on **Blender 5.3.1** with NVIDIA OptiX & EEVEE raytracing on RTX 3050 8 GB). Set `BLENDER_BIN` if Blender is not in `PATH` (default Windows fallback: `C:\Program Files\Blender Foundation\Blender 5.3\blender.exe`).
2. **FFmpeg** in `PATH` (with `libass` / `subtitles` filter support).
3. **Python 3.14 (`py -3.14` or a Python 3.14 `.venv`)** for multimedia pipelines (Pillow, NumPy, SciPy, OpenCV, `edge-tts`, `faster-whisper`); stdlib CLI helpers run on Python 3.10+.
4. **Optional `ANTI_SLOP_ROOT` env var** pointing to an external `anti-slop-studio` checkout for extra CC0 SFX & `bgm_director.py`; all project audio builders fall back cleanly to standalone procedural/FFmpeg synthesis when unset.

## v3 Cinema Standard (`roblox_3d` / `--stage eevee_raytraced`)
- **Unified Lookdev:** `RobloxRenderSpec(surface_preset="soft_matte")` (zero clearcoat glare, tactile 512px textures, SSS skin/clouds, optional `"toy_gloss"` mode).
- **Clean Compositor AO:** Uses Blender's native `AO` render pass gently multiplied in the compositor (`Factor=0.20`) before `Fog Glow` bloom — no gritty per-shader `ShaderNodeAmbientOcclusion` face stipple and faster EEVEE frame times.
- **Character Life Layer:** `apply_character_life_layer()` drives continuous idle breathing, torso weight shift, arm counter-sway, micro head drift, and staggered 3-frame eye blinks.
- **Viral Kinetic Captions:** `caption_preset="roblox_word_pop"` renders `116px` (`9:16`) bold yellow `#FFD82B` single-word pop captions (`Outline=10`, `MarginV=540`) with strict monotonic anti-overlap clamping.
- **Drop-In BGM:** Drop `.mp3`/`.wav`/`.ogg` tracks into `assets/bgm/` or pass `--bgm` to `finish_video.py`.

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
