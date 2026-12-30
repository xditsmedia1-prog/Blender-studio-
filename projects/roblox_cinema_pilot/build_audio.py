"""Build 10.0s 48kHz stereo cinematic audio mix for THE LAST KEY (Roblox Cinema 3D).

Reuses anti-slop-studio's audio_master.py STFT vocal-pocket EQ, bgm_director.py multi-mood
synth score with silence_drop, CC0 Freesound/Kenney SFX library, and edge-tts narrator VO.

Run with Python 3.14:
  py -3.14 projects/roblox_cinema_pilot/build_audio.py
"""
from __future__ import annotations

import asyncio
import os
import pathlib
import subprocess
import sys
import wave
from typing import Any

import numpy as np
from scipy.signal import butter, sosfilt

PROJECT_DIR = pathlib.Path(__file__).resolve().parent
AUDIO_DIR = PROJECT_DIR / "audio"
AUDIO_DIR.mkdir(parents=True, exist_ok=True)

_env_root = os.environ.get("ANTI_SLOP_ROOT", "").strip()
ANTI_SLOP_ROOT = pathlib.Path(_env_root) if _env_root else None
if ANTI_SLOP_ROOT is not None and ANTI_SLOP_ROOT.exists():
    if str(ANTI_SLOP_ROOT) not in sys.path:
        sys.path.insert(0, str(ANTI_SLOP_ROOT))
    from pipeline import audio_master, bgm_director  # noqa: E402
    SFX_DIR: pathlib.Path | None = ANTI_SLOP_ROOT / "pipeline" / "sfx"
else:
    audio_master = None  # type: ignore[assignment]
    bgm_director = None  # type: ignore[assignment]
    SFX_DIR = None

SR = 48000
TOTAL_SEC = 10.0
TOTAL_SAMPLES = int(SR * TOTAL_SEC)


def _decode_stereo(path: pathlib.Path, sr: int = SR) -> np.ndarray:
    if audio_master is not None:
        return audio_master.decode_audio_stereo(path, sr=sr)
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(path), "-ac", "2", "-ar", str(sr), "-f", "f32le", "-"],
        capture_output=True,
        check=True,
    ).stdout
    return np.frombuffer(raw, dtype=np.float32).reshape(-1, 2)

VO_LINES: list[tuple[str, float, str, float]] = [
    ("01_hook", 0.12, "In this city, only one key opens the vault.", 1.90),
    ("02_fought", 2.16, "Everyone fought just to touch it.", 1.75),
    ("03_grab", 4.08, "So when I grabbed it,", 1.35),
    ("04_realize", 5.95, "I realized it wasn't keeping us out.", 1.85),
    ("05_twist", 8.02, "It was keeping him in.", 1.75),
]


async def _synth_edge_line(text: str, out_mp3: pathlib.Path, voice: str = "en-US-AndrewNeural", rate: str = "+8%") -> None:
    import edge_tts

    comm = edge_tts.Communicate(text=text, voice=voice, rate=rate, pitch="-4Hz")
    await comm.save(str(out_mp3))


def _trim_silence(arr: np.ndarray, thresh: float = 0.012) -> np.ndarray:
    mag = np.max(np.abs(arr), axis=1)
    idx = np.where(mag > thresh)[0]
    if len(idx) == 0:
        return arr
    pad = int(0.02 * SR)
    return arr[max(0, idx[0] - pad) : min(len(arr), idx[-1] + pad)]


def _fit_line_to_slot(src: pathlib.Path, max_dur_s: float) -> np.ndarray:
    arr = _trim_silence(_decode_stereo(src, sr=SR))
    dur = len(arr) / float(SR)
    if dur <= max_dur_s:
        return arr
    # Gentle tempo speed-up via FFmpeg atempo so speech stays crisp & inside beat boundary
    ratio = min(1.38, max(1.02, dur / max_dur_s))
    tmp_wav = src.with_suffix(".fit.wav")
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error", "-i", str(src),
            "-af", f"atempo={ratio:.3f}", "-ar", str(SR), "-ac", "2", str(tmp_wav),
        ],
        check=True,
    )
    fitted = _trim_silence(_decode_stereo(tmp_wav, sr=SR))
    tmp_wav.unlink(missing_ok=True)
    return fitted[: int(max_dur_s * SR)]


def _place(mix: np.ndarray, clip: np.ndarray, at_sec: float, gain: float = 1.0, max_dur_s: float | None = None) -> None:
    if max_dur_s is not None:
        clip = clip[: int(max_dur_s * SR)]
        fade_n = min(len(clip), int(0.04 * SR))
        if fade_n > 0:
            clip = clip.copy()
            clip[-fade_n:] *= np.linspace(1.0, 0.0, fade_n, dtype=np.float32)[:, None]
    start = max(0, int(round(at_sec * SR)))
    end = min(len(mix), start + len(clip))
    if end > start:
        mix[start:end] += clip[: end - start] * gain


def _synth_rain_bed(length_samples: int) -> np.ndarray:
    rng = np.random.default_rng(1337)
    noise_l = rng.standard_normal(length_samples).astype(np.float32)
    noise_r = rng.standard_normal(length_samples).astype(np.float32)
    sos = butter(3, [420.0, 5200.0], btype="bandpass", fs=SR, output="sos")
    bed = np.stack([sosfilt(sos, noise_l), sosfilt(sos, noise_r)], axis=1)
    peak = max(1e-5, float(np.max(np.abs(bed))))
    return bed / peak


def _write_wav_16(path: pathlib.Path, arr: np.ndarray) -> None:
    clipped = np.clip(arr, -0.99, 0.99)
    pcm = (clipped * 32767.0).astype("<i2")
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())


async def main() -> None:
    # 1. Generate VO stem via edge-tts
    vo_bus = np.zeros((TOTAL_SAMPLES, 2), dtype=np.float32)
    for stem_id, start_s, text, max_d in VO_LINES:
        mp3_path = AUDIO_DIR / f"vo_{stem_id}.mp3"
        await _synth_edge_line(text, mp3_path)
        clip = _fit_line_to_slot(mp3_path, max_d)
        _place(vo_bus, clip, start_s, gain=1.0)
        print(f"VO_LINE {stem_id} start={start_s:.2f}s dur={len(clip)/SR:.2f}s")

    # Apply 75 Hz Butterworth HPF dialogue cleanup (uses anti-slop-studio if configured, else standalone SciPy)
    if audio_master is not None and hasattr(audio_master, "highpass_dialogue"):
        vo_clean = audio_master.highpass_dialogue(vo_bus, sr=SR)
    else:
        hp = butter(4, 75.0, btype="highpass", fs=SR, output="sos")
        vo_clean = np.stack([sosfilt(hp, vo_bus[:, 0]), sosfilt(hp, vo_bus[:, 1])], axis=1).astype(np.float32)
    vo_peak = max(1e-5, float(np.max(np.abs(vo_clean))))
    vo_clean = vo_clean * (0.86 / vo_peak)

    # 2. Multi-mood dynamic score (anti-slop-studio bgm_director if available, else standalone pulse pad)
    if bgm_director is not None:
        bgm_a = bgm_director.synthesize_mood_stem("mystery_pulse", duration_sec=TOTAL_SEC, sr=SR)
        bgm_b = bgm_director.synthesize_mood_stem("dread_doom", duration_sec=TOTAL_SEC, sr=SR)
    else:
        t_s = np.arange(TOTAL_SAMPLES, dtype=np.float32) / float(SR)
        pad_a = 0.25 * np.sin(2 * np.pi * 73.42 * t_s) * (0.7 + 0.3 * np.sin(2 * np.pi * 1.5 * t_s))
        pad_b = 0.28 * np.sin(2 * np.pi * 55.0 * t_s) + 0.14 * np.sin(2 * np.pi * 82.41 * t_s)
        bgm_a = np.stack([pad_a, pad_a * 0.96], axis=1)
        bgm_b = np.stack([pad_b, pad_b * 0.96], axis=1)
    bgm_bus = np.zeros((TOTAL_SAMPLES, 2), dtype=np.float32)
    # Crossfade mystery_pulse -> dread_doom cleanly around t=3.8..4.8s
    split_s = int(4.0 * SR)
    xfade = int(0.8 * SR)
    t_arr = np.linspace(0.0, 1.0, xfade, dtype=np.float32)[:, None]
    bgm_bus[: split_s - xfade // 2] = bgm_a[: split_s - xfade // 2]
    bgm_bus[split_s - xfade // 2 : split_s + xfade // 2] = (
        bgm_a[split_s - xfade // 2 : split_s + xfade // 2] * np.cos(t_arr * np.pi * 0.5)
        + bgm_b[split_s - xfade // 2 : split_s + xfade // 2] * np.sin(t_arr * np.pi * 0.5)
    )
    bgm_bus[split_s + xfade // 2 :] = bgm_b[split_s + xfade // 2 :]

    # Mandatory silence_drop (-26 dB) before twist punchline (5.45s -> 6.08s), then swell back!
    env = np.ones((TOTAL_SAMPLES, 1), dtype=np.float32)
    d0, d1, d2, d3 = int(5.40 * SR), int(5.52 * SR), int(6.02 * SR), int(6.22 * SR)
    env[d0:d1, 0] = np.linspace(1.0, 0.05, d1 - d0)
    env[d1:d2, 0] = 0.05
    env[d2:d3, 0] = np.linspace(0.05, 1.15, d3 - d2)
    env[d3:, 0] = 1.15
    bgm_bus *= env

    # Apply STFT vocal-pocket EQ + speech ducking from anti-slop-studio if available
    if audio_master is not None and hasattr(audio_master, "compute_vocal_presence") and hasattr(audio_master, "apply_vocal_pocket_eq"):
        pres = audio_master.compute_vocal_presence(vo_clean, target_len=TOTAL_SAMPLES, sr=SR)
        bgm_bus = audio_master.apply_vocal_pocket_eq(bgm_bus, pres, extra_duck_db=-5.0, sr=SR)
        duck = (1.0 - 0.52 * np.clip(pres.reshape(-1), 0.0, 1.0))[:, None]
        bgm_bus *= duck

    # 3. Rain ambience bed
    amb_bus = _synth_rain_bed(TOTAL_SAMPLES) * 0.06

    # 4. Beat-locked CC0 Freesound/Kenney SFX from ANTI_SLOP_ROOT/pipeline/sfx/ (optional)
    sfx_bus = np.zeros((TOTAL_SAMPLES, 2), dtype=np.float32)
    sfx_plan = [
        ("whoosh/fs-127197-fast-simple-chop-5-aif.ogg", 1.94, 0.24, 0.55),  # J-cut into Shot 2
        ("riser/fs-685256-riser-sound-effect-short-wav.ogg", 2.20, 0.22, 1.45),  # build to key grab
        ("ding/kenney-interface-glass-001.ogg", 3.50, 0.28, 0.65),  # key touch sparkle
        ("whoosh/fs-683101-quick-woosh.ogg", 3.84, 0.26, 0.65),  # J-cut into Shot 3 unlock
        ("impact/fs-177242-cinematic-impact.ogg", 4.06, 0.42, 1.60),  # Vault unlock boom
        ("cinematic/_synth_heartbeat_thump.wav", 5.55, 0.34, 0.60),  # silence_drop heartbeat
        ("whoosh/fs-127197-fast-simple-chop-5-aif.ogg", 5.74, 0.24, 0.50),  # snap into shocked CU
        ("impact/fs-222517-dramatic-hit.ogg", 5.90, 0.38, 1.30),  # shocked face reveal hit
        ("whoosh/fs-169867-swoosh.ogg", 7.72, 0.26, 0.65),  # J-cut sweep into Shot 5
        ("impact/fs-347561-micheal-bay-hit.ogg", 7.98, 0.45, 2.00),  # final cliffhanger hit
    ]
    if SFX_DIR is not None and SFX_DIR.exists():
        for rel, at_s, vol, max_d in sfx_plan:
            fp = SFX_DIR / rel
            if fp.exists():
                clip = _decode_stereo(fp, sr=SR)
                _place(sfx_bus, clip, at_s, gain=vol, max_dur_s=max_d)
                print(f"SFX_CUE {rel} at={at_s:.2f}s vol={vol:.2f}")
    else:
        print("INFO: ANTI_SLOP_ROOT unset; using standalone procedural synth score/ambience.")

    # 5. Sum 4 stems + gentle tail fade + save 48kHz stereo WAV
    master = vo_clean + bgm_bus * 0.26 + amb_bus + sfx_bus
    fade_out = int(0.18 * SR)
    master[-fade_out:] *= np.linspace(1.0, 0.0, fade_out, dtype=np.float32)[:, None]

    out_wav = AUDIO_DIR / "roblox_master_mix.wav"
    _write_wav_16(out_wav, master)
    print(f"ROBLOX_AUDIO_DONE path={out_wav} dur={len(master)/SR:.2f}s peak={float(np.max(np.abs(master))):.3f}")


if __name__ == "__main__":
    asyncio.run(main())
