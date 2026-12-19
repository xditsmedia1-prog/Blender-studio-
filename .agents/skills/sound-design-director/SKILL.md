---
name: sound-design-director
description: 4-stem cinema audio mastering architecture for anti-slop-studio using native SciPy STFT vocal "ears", dynamic vocal-pocket EQ, per-environment stereo ambience beds, CC0/cinematic/procedural foley cues, silence-before-impact cutouts, varied Act stingers, Climax major-key resolution, and EBU R128 loudness normalization.
---

# Sound Design Director (`pipeline/audio_master.py`)

This skill documents the reusable **4-stem cinema audio mastering engine** in [`pipeline/audio_master.py`](../../pipeline/audio_master.py). It upgrades talking-head and narrative documentary videos to clean theatrical mixing while staying **100% backward compatible** with existing single-track talking-head CLI calls.

## 1. The 4-Stem Bus Architecture

| Stem | Source | Signal Processing | Level / Target |
|---|---|---|---|
| **Stem 1 — Dialogue** | `--voice-source` WAV or video audio stream | `highpass_dialogue()` (75 Hz 4th-order Butterworth HPF) + SciPy STFT vocal presence analysis (`300–3400 Hz`) | Anchor stem (`-16.0 LUFS` master target) |
| **Stem 2 — Environment Ambience** | `--props <json>` `shots[].environment` -> `pipeline/sfx/ambience/<env>.ogg\|wav\|mp3` or procedural bed | Band-shaped stereo room tone with `0.4s` equal-power crossfades on environment switches (`imperial_corridor`, `chancellor_office`, etc.) | `-28 dB` base bed, `-4 dB` speech duck |
| **Stem 3 — Action & Foley SFX** | `--cues <json>` (`"file"`, `"gain_db"`, `"max_dur_s"`) | Resolves CC0 `pipeline/sfx/<relpath>`, drop-in `pipeline/sfx/cinematic/<name>.wav`, or cached `_synth_<name>.wav`; `30ms` linear fade-out | Cue-specific `-13 dB` to `-4 dB` |
| **Stem 4 — BGM / Evolving Score** | `--music <file\|dir>` or `--cinematic-score` (`--ambient-drone` alias) | 65 Hz HPF (zero mud) + felt-piano motifs + `apply_vocal_pocket_eq()` + STFT speech ducking + silence drops + Climax major-key swell | `-20.5 dB` base score + warm highs |

> **Mastering Gate:** Mixed stereo buffer is normalized via iterative FFmpeg `ebur128` two-pass measurement/adjustment to **`-16.0 LUFS`** with peaks clamped **`<= -4.0 dBFS`**.

---

## 2. Dynamic Score Pacing Rules (10-Minute Narrative Mixing)

1. **Zero Low-Mid Drone Fatigue:** Never run a flat, muddy sine drone for 10 minutes. Apply a `65 Hz` 3rd-order Butterworth high-pass filter, keep pad timbre light (`780 Hz` low-pass), and layer sparse moody felt-piano single-note/arpeggio motifs (`25ms` attack, `1.35` decay) synced to section harmony (`D minor -> Bb major7 -> C minor`).
2. **Silence-Before-Impact Cutouts (`silenceDrop: true` / `type: "silence_drop"`):** Emit explicit `"silence_drop"` markers in `cues.json` at emotional gut-punch lines (e.g., `"He won half a ticket."`, `"Sit with that for a second."`, `"He listened."`, `"He heard medicine."`). `synthesize_cinematic_score()` smoothly dips the musical bed by **`-22 dB`** (to `~ -42 dB`) across `1.0s` so the dry voice lands alone before the score blooms back.
3. **Varied Act Transition Stingers:** Never slam the exact same harsh bass boom on every Act card. Rotate nuanced transitions matching tone (`impact/fs-177242-cinematic-impact.ogg` on Cold Open, `cinematic/act_chime_warm.wav` on somber felt beats, `cinematic/act_swell_dark.wav` on dread beats, `cinematic/heartbeat_thump.wav` on panic Act turns).
4. **Climax Major-Key Emotional Resolution:** Over the final redemption stretch (last `~28s`, when Luke tosses his green saber and chains break), modulate smoothly out of dark minor tension into a **warm, hopeful major-key resolution (`Eb major7 -> Ab major9 -> Bb`)**.

---

## 3. SciPy STFT Vocal "Ears" & Dynamic Vocal-Pocket EQ

1. **`compute_vocal_presence()`**: Uses `scipy.signal.stft` at `48 kHz` (`nperseg=1024`, `noverlap=512`), or optional lazy `librosa`, focused strictly on `300–3400 Hz` (50 ms attack / 280 ms release).
2. **`apply_vocal_pocket_eq()`**: Splits music around `380–2800 Hz` via 4th-order Butterworth SOS filters and dynamically attenuates only the competing midrange pocket by `-5.0 dB` under active dialogue.

---

## 4. Drop-In SFX & Procedural Foley Overrides (`pipeline/sfx/cinematic/`)

`resolve_cinematic_foley()` checks real drop-in files under `pipeline/sfx/cinematic/` first (`EditAtlas/sfx` or `elevenlabs/skills`) before falling back to procedural synthesis cached as `_synth_<name>.wav`:
- `cinematic/blaster_ricochet.wav` — downward plasma sweep + metallic zing ping
- `cinematic/saber_ignite.wav` — plasma snap burst + detuned dual hum
- `cinematic/iron_clank.wav` — heavy clank noise + inharmonic metallic modes
- `cinematic/medical_pip.wav` — clean `1850 Hz` telemetry pip
- `cinematic/force_lightning.wav` — high-voltage `1.2s` crackling arc bursts
- `cinematic/mask_seal.wav` — pneumatic hiss + heavy metallic latch clunk (`0.9s`)
- `cinematic/heartbeat_thump.wav` — deep double lub-dub chest pulse (`0.8s`)
- `cinematic/bomb_tick.wav` — metallic proximity double-tick (`0.45s`)
- `cinematic/podracer_pass.wav` — twin-turbine Doppler whoosh sweeping L->R (`0.95s`)
- `cinematic/act_chime_warm.wav` & `cinematic/act_swell_dark.wav` — soft varied Act stingers

---

## 5. CLI Usage & Cross-Skill Pluggability

```powershell
py -3.14 pipeline/audio_master.py `
  --video output/vader_case_study/vader_3d_FULL_raw.mp4 `
  --voice-source output/vader_case_study/vader_vo_master.wav `
  --cues output/vader_case_study/cues.json `
  --props output/vader_case_study/vader_3d_props.json `
  --cinematic-score `
  --out output/vader_case_study/vader_3d_FULL_MASTER.mp4 `
  --target-lufs -16.0
```
