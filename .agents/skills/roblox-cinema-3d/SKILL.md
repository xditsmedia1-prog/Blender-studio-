---
name: roblox-cinema-3d
description: Cinematic Roblox 3D storytelling pipeline in headless Blender 5.3.1 (style="roblox_3d") combining beveled R6/R15 silhouettes, unified soft-matte PBR & toy-gloss presets, compositor AO pass (zero per-shader stipple), 512px 2D HD face decals, procedural character life layer, 116px single-word kinetic captions, EEVEE raytraced rendering, and 4-stem -14.0 LUFS audio.
---

# Roblox Cinema 3D (`style="roblox_3d"`)

Use this skill whenever building or rendering Roblox-style 3D narrative Shorts (`9:16` `1080x1920`), action cutscenes, or *"In This Town"* twist stories in `blender-cinema-studio`.

Pair with:
- `roblox-cutscene` (180-degree axis lock, shot-size contrast, hit-stop, face swaps)
- `blender-camera-framing` & `blender-lighting-lookdev` (safe areas, contrast ratio, rim separation)
- `sound-design-director` (4-stem mix, `silence_drop` twist beat, J-cut SFX, `-14.0 LUFS / <= -1.5 dBTP`)

## 1. Visual Standard (v3 Soft-Matte Cinema Default)

- **Unified Surface Presets (`RobloxRenderSpec.surface_preset`):**
  - `"soft_matte"` *(default — matches `@ODDFORDSTORIES` / `@GOOPIE.YT`)*: `Coat Weight = 0.0`, `Roughness = 0.62–0.92`, `Specular IOR Level = 0.12–0.22`, subtle SSS on skin/clouds/foliage (`0.08–0.35`), and tactile procedural/Pillow bump (clapboard siding, blinds windows, shingle roofs, woven fabric, asphalt grit, hair strands, bark).
  - `"toy_gloss"` *(optional neon/collectible showcase)*: `Coat Weight = 0.45`, `Coat Roughness = 0.14`, `Roughness = 0.24–0.32`, `Specular IOR Level = 0.55`.
- **Compositor AO (Zero Skin Stipple):** Never place `ShaderNodeAmbientOcclusion` inside every material shader — it adds noisy dark stipple on faces and slows EEVEE. Enable `view_layer.use_pass_ambient_occlusion = True` and multiply the gamma-lifted AO pass gently (`Factor = 0.20`) in the compositor before subtle `Fog Glow` bloom.
- **Silhouette & Bevels:** Use beveled cylinder heads, chamfered blocky torsos, tight neckline collar trim, articulated shoulder/arm/leg pivots, and tucked/sculpted hair bangs (no floating rectangular hair bricks).
- **Painted 2D HD Face Decals:** Swap `512x512` transparent RGBA face decal planes (`yawn`, `determined`, `shocked`, `crying`, `blink`) with a subtle `0.09` emission fill lift so eyes/tears stay legible during dark twist shots. Set `cap_bill.visible_shadow = False` to avoid harsh shadow bars across eyes.
- **Flush Painted Markings & Micro-Detail:** Keep crosswalk stripes flush (`z + 0.002`, `visible_shadow = False`), vary house heights/depths/setbacks, use Pillow window-blind textures, and add suburban micro-clutter (mailboxes, hydrants, chimneys, utility poles, sagging power lines, distant treeline).

## 2. Clean R6/R15 Pose-Timing & Acting Guide (Text-Only Reference)

*Replaces the quarantined third-party `roblox-animation` scripts with verified headless FK principles:*

- **Prefer FK Pivots Over IK:** Animate explicit empty pivots (`TorsoPivot`, `HeadPivot`, `Arm_L/R_Pivot`, `Leg_L/R_Pivot`) with `BEZIER` S-curve easing for acting and `CONSTANT` keyframes strictly for cuts/visibility/face-decal swaps.
- **5-Pose Beat Timing:**
  1. **Anticipation (`4–7` frames):** Slight crouch, lean back, or opposite twist before any major move (`yawn inhale`, `shock recoil`, `arm grab`).
  2. **Snap / Action (`3–5` frames):** Crisp acceleration into peak silhouette (arms thrown wide, head snapping toward threat).
  3. **Impact / Hold (`2–6` frames):** Brief hit-stop/readability hold at peak silhouette so mobile viewers register the pose.
  4. **Overshoot & Settle (`5–9` frames):** Slight recoil past resting angle (`±6–10%`) settling into tension.
  5. **Follow-Through:** Head/arms lag 2–4 frames behind torso direction changes.
- **Mandatory Character Life Layer (`apply_character_life_layer`):**
  - Continuous `2.4s` sinusoidal idle breathing (`torso.scale.z` `1.00 -> 1.022 -> 1.00`), subtle torso pitch (`±1.8°`), arm counter-sway (`±3°`), and micro head drift (`±2.5°`).
  - Staggered **3-frame eye blinks** every `2.6–3.4s` using `face_*_blink.png` (skipping twist impact windows).
  - Background NPCs wave/shift/look upward toward sky anomalies — never leave frozen statues.

## 3. Camera, Directing QA, Captions & Lighting

- **Player-Camera Default (`player_town_follow`):** Wide elevated lens (`24–32mm` ≈ `55–70°` FOV, `15–30°` downward pitch), keeping `2+` characters visible in **`40–60%`** of town frames. Reserve close-ups (`CU`/`MCU`) for punchlines/twists (`<= 15–20%` total; `> 30%` fails audit).
- **Horseshoe Crowd Staging & 2-Shock-Face Cap:** Open crowds toward the camera in a **horseshoe** (never a closed circle with backs to lens). Angle fights/exchanges `~45°` toward camera so 2D face decals stay legible. Cap extreme shock faces at **`~2` per video** so comedy never reads as grim/traumatic.
- **Mandatory Pre-Render Framing Audit (`--audit-framing`):** Before multi-frame renders, run `render_story.py --storyboard <story.json> --audit-framing --out-dir <dir>` to verify `0/1/2+` head counts, `CU/MCU` share, `9:16` safe-box (`x ∈ [120, 900]`, `y ∈ [240, 1260]`), `<30°` jump cuts, `180°` axis flips, and `>= 30`-frame punchline hold (`framing_audit.json`) in ~3 seconds with zero pixel rendering.
- **Saved Camera Presets (`timeline.py`):** `town_establishing_glide`, `player_town_follow`, `crash_zoom_in`, `whip_reveal_pullback`, `hero_dolly_push`, `low_angle_titan`, `macro_insert_drift` (with Eiserloh `trauma^2` decaying impact shake).
- **Word Anchors & Safe-Area Captions:** Resolve `@T(word#N)` via `resolve_word_anchors()` with printed sentence context so common words never trigger early cuts. Use `caption_preset = "roblox_word_pop"` (`Fontsize=116`, `Outline=10`, `Shadow=3`, `MarginV=540`, `#FFD82B` yellow, strict non-overlapping clamping, `{}` escaping, typographic punctuation stripping, and auto-shrink/2-line wrap for long tokens).
- **Per-Beat Mood Twists & Shadowless Camera Fill:** Flip `BeatSpec.mood` (e.g., `two_suns_pastel` → `midnight_headlights`) using pure-`Emission` sky gradient planes + bounded local volumetric headlight fog cube (`Density <= 0.015`). `CameraSoftFill` (`POINT`, `use_shadow=False`) activates automatically at `14–18W` in dark twist moods (`0W` in daylight) so hero faces stay readable.

## 4. GLB Asset Catalog, Collection Instancing & Hybrid Render Budget (RTX 3050 8 GB)

- **Scalable `.glb` Library (`assets/`):** Drop modular kits into `assets/{cities,rooms,characters,hair_wardrobe,props,vehicles,textures,bgm,sfx}/` and run `py -3.14 scripts/index_assets.py` to refresh `assets/catalog.json` (zero Blender launch). Reference assets in `story.json` via `"catalog_id": "cities/house_blue"`.
- **Zero-Duplicate Collection Instancing:** Repeated `.glb` buildings, trees, cars, and props load once into hidden `_PROTO_<stem>` collections via `instantiate_glb_asset()`. Sculpted hair/hats snap onto `HeadPivot` via `attach_head_accessory_glb()`.
- **30fps Default & Hybrid EEVEE/Cycles Budget:** Default framerate is **`30fps`** (`24fps` optional cinema override). Use `--stage hybrid` with per-beat `render_engine` (`"eevee_raytraced"` for wide/crowd beats, `"cycles_optix"` `56` samples / `0.03` threshold / `6` bounces / `caustics=False` / `use_persistent_data=True` for hero close-ups). Save/reuse long-form scenes via `--save-blend` / `--use-blend` for resumable 300-frame chunks.
- **Hardware Encoding & Audio Delivery:** `finish_video.py --encoder auto` probes `h264_nvenc` (`p6/hq/vbr/cq17`) → `qsv` → `amf` → `videotoolbox` → `libx264` (`-preset slow -crf 16` fallback). Drop-in BGM (`assets/bgm/`) or standalone procedural fallback (`ANTI_SLOP_ROOT` optional), `rate="+13%"` (~185–195 WPM), `0.45s` twist silence drop, dual-chord horn/impact SFX, 2-pass FFmpeg `loudnorm` targeting **`-14.0 ± 0.6 LUFS`** and **`<= -1.5 dBTP`**.
