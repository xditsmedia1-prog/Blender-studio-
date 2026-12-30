# Blender Cinema 3D Studio — Workspace Rules

When opening or working inside `blender-cinema-studio`:

1. **Skill Discovery:** Read `.agents/skills/blender-cinema-3d/SKILL.md` and the relevant task skills (`character-asset-director`, `psx-ps2-texture-craft`, `3d-explainer-cinematography`, `ps1-ps2-retro`, `roblox-cinema-3d`, `procedural-blender-animation`) before designing or rendering any 3D shot.
2. **Runtime & Environment Conventions:**
   - **Blender Binary:** Resolve via `$env:BLENDER_BIN`, falling back to `C:\Program Files\Blender Foundation\Blender 5.3\blender.exe` or `blender` in `PATH`.
   - **Multimedia Python:** Use `py -3.14` (or a dedicated `.venv` built on Python 3.14) for all PIL, NumPy, SciPy, OpenCV, `edge-tts`, and `faster-whisper` scripts.
   - **Optional Cross-Repo Audio:** Read `ANTI_SLOP_ROOT` from the environment with graceful standalone procedural/FFmpeg fallback — never hardcode local repo paths.
   - **Quarantined Untrusted Skills:** Do not execute third-party flagged scripts; `roblox-animation` was removed and its safe FK pose-timing principles live text-only inside `.agents/skills/roblox-cinema-3d/SKILL.md`.
3. **v3 Cinema Production Standard (`roblox_3d`):**
   - Default to `RobloxRenderSpec(surface_preset="soft_matte")` (`Coat=0.0`, matte roughness, SSS skin/clouds, tactile 512px textures) and **compositor AO pass** (no per-shader `ShaderNodeAmbientOcclusion` stipple noise on faces).
   - Attach `apply_character_life_layer()` (idle breathing, weight shift, micro head drift, staggered 3-frame eye blinks, NPC waves) to every character.
   - Use `caption_preset = "roblox_word_pop"` (`Fontsize=116`, `Outline=10`, `MarginV=540` in `9:16`, `#FFD82B` yellow, strict non-overlapping word clamping).
4. **Autonomous Antigravity Production Loop:**
   - Read relevant skills → build or update `story.json` / scene script.
   - Render `--stage preview` stills and generate a `320px`-tile QA contact sheet (`py -3.14 -m src.blender_cinema.finish_video --contact-sheet`).
   - Visually inspect PNGs for `<25%` empty upper sky in `9:16` (`<15%` empty ceiling/floor in interiors), zero face shadow bars or AO stipple, readable decals/sashes, active character poses, and clean twist lighting.
   - Run 1 targeted polish pass on any visual flaw before multi-frame rendering.
   - Render `--stage eevee_raytraced` (default fast production for 10–120s stories) or `--stage final` (`Cycles OPTIX` + `OPENIMAGEDENOISE` + `AgX`), then assemble audio/captions via `finish_video.py`.
5. **Hardware Guardrails (RTX 3050 8 GB):** Keep Cycles final renders at `96–128` adaptive samples (`threshold=0.02`), enable `OPENIMAGEDENOISE`, enable `AgX` (`Medium High Contrast` or `Medium Contrast`), and restrict volumetric domains to tight bounded local cubes (`Density <= 0.025`).
6. **Audio Delivery:** Every narrated/SFX video cut assembled by FFmpeg must pass 2-pass `loudnorm` targeting `-14.0 ± 0.6 LUFS` and `<= -1.5 dBTP`.
