"""Build 10.0s cinematic 48kHz audio mix + Whisper word timings for TWO SUNS v3.

Features:
- Decoupled external audio dependency: reads `os.environ.get("ANTI_SLOP_ROOT")` with graceful
  standalone procedural/FFmpeg fallback if unset.
- Drop-in BGM support: uses first audio file in `assets/bgm/` if present.
- Snappier viral storytelling cadence (`edge-tts rate="+13%"` -> ~185-195 WPM).
- Foreshadowing low diesel hum + 0.45s `silence_drop` before the midnight twist + dual-chord
  brassy semi-truck air horn + sad minor-key piano ending tail.
- Per-word alignment (`word_timings.json`) via `faster-whisper` with homophone cleanup and
  strict monotonic non-overlapping timestamps.

Run with Python 3.14:
  py -3.14 projects/roblox_town_twosuns_10s/build_audio.py
"""

from __future__ import annotations

import asyncio
import json
import os
import pathlib
import subprocess
import sys
import wave

import numpy as np
from scipy.signal import butter, sosfilt

PROJECT_DIR = pathlib.Path(__file__).resolve().parent
REPO_ROOT = PROJECT_DIR.parents[1]
AUDIO_DIR = PROJECT_DIR / "audio"
AUDIO_DIR.mkdir(parents=True, exist_ok=True)
BGM_DROP_DIR = REPO_ROOT / "assets" / "bgm"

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

VO_LINES: list[tuple[str, float, str, float]] = [
    ("01_town", 0.08, "In this town, there are two suns.", 2.25),
    ("02_frozen", 2.60, "So nobody has moved in years.", 1.85),
    ("03_baseball", 4.70, "Then they suddenly grew huge.", 1.45),
    ("04_never", 6.62, "They were never suns.", 1.35),
    ("05_headlights", 8.16, "They were headlights.", 1.30),
]

DANGER_WORDS = {"headlights", "never", "huge"}
REVEAL_WORDS = {"suns", "nobody", "two"}
HOMOPHONE_FIXES = {"sons": "suns", "is": "has"}


def _decode_stereo(path: pathlib.Path, sr: int = SR) -> np.ndarray:
    if audio_master is not None:
        return audio_master.decode_audio_stereo(path, sr=sr)
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(path), "-ac", "2", "-ar", str(sr), "-f", "f32le", "-"],
        capture_output=True,
        check=True,
    ).stdout
    return np.frombuffer(raw, dtype=np.float32).reshape(-1, 2)


async def _synth_edge_line(text: str, out_mp3: pathlib.Path, voice: str = "en-US-AndrewNeural", rate: str = "+13%") -> None:
    import edge_tts

    last_err: Exception | None = None
    for attempt in range(4):
        try:
            comm = edge_tts.Communicate(text=text, voice=voice, rate=rate, pitch="-2Hz")
            await comm.save(str(out_mp3))
            if out_mp3.exists() and out_mp3.stat().st_size > 1024:
                return
        except Exception as exc:
            last_err = exc
            await asyncio.sleep(0.8 * (attempt + 1))
    raise RuntimeError(f"edge_tts failed for {text!r}: {last_err}")


def _trim_silence(arr: np.ndarray, thresh: float = 0.012) -> np.ndarray:
    mag = np.max(np.abs(arr), axis=1)
    idx = np.where(mag > thresh)[0]
    if len(idx) == 0:
        return arr
    pad = int(0.02 * SR)
    return arr[max(0, idx[0] - pad) : min(len(arr), idx[-1] + pad)]


def _fit_line(src: pathlib.Path, max_dur_s: float) -> np.ndarray:
    arr = _trim_silence(_decode_stereo(src, sr=SR))
    dur = len(arr) / float(SR)
    if dur <= max_dur_s:
        return arr
    ratio = min(1.36, max(1.02, dur / max_dur_s))
    tmp = src.with_suffix(".fit.wav")
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(src), "-af", f"atempo={ratio:.3f}", "-ar", str(SR), "-ac", "2", str(tmp)],
        check=True,
    )
    fitted = _trim_silence(_decode_stereo(tmp, sr=SR))
    tmp.unlink(missing_ok=True)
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


def _synth_low_sky_hum(length_samples: int) -> np.ndarray:
    t = np.arange(length_samples, dtype=np.float32) / float(SR)
    sig = 0.55 * np.sin(2 * np.pi * 62.0 * t) + 0.30 * np.sin(2 * np.pi * 93.0 * t) + 0.15 * np.sin(2 * np.pi * 124.0 * t)
    sos = butter(3, 210.0, btype="lowpass", fs=SR, output="sos")
    sig = sosfilt(sos, sig)
    env = np.zeros(length_samples, dtype=np.float32)
    twist_end = int(6.15 * SR)
    env[:twist_end] = np.linspace(0.18, 0.92, twist_end, dtype=np.float32)
    return np.stack([sig * env, sig * env * 0.98], axis=1)


def _synth_standalone_bgm(length_samples: int) -> np.ndarray:
    """Self-contained procedural suspense pulse when ANTI_SLOP_ROOT is unset."""
    t = np.arange(length_samples, dtype=np.float32) / float(SR)
    pulse_env = 0.55 + 0.45 * np.sin(2 * np.pi * 2.0 * t)
    low = 0.34 * np.sin(2 * np.pi * 73.42 * t) * pulse_env
    fifth = 0.16 * np.sin(2 * np.pi * 110.0 * t)
    dread = 0.24 * np.sin(2 * np.pi * 55.0 * t)
    blend = np.clip((t - 4.4) / 0.8, 0.0, 1.0)
    mono = (1.0 - blend) * (low + fifth) + blend * (dread + 0.12 * np.sin(2 * np.pi * 82.41 * t))
    lp = butter(3, 680.0, btype="lowpass", fs=SR, output="sos")
    mono = sosfilt(lp, mono).astype(np.float32)
    return np.stack([mono, mono * 0.96], axis=1)


def _synth_truck_air_horn(dur_s: float = 1.85) -> np.ndarray:
    n = int(dur_s * SR)
    t = np.arange(n, dtype=np.float32) / float(SR)
    f1, f2 = 155.56, 196.0
    wave_l = sum((1.0 / k) * np.sin(2 * np.pi * f1 * k * t) for k in (1, 2, 3, 4, 5))
    wave_r = sum((1.0 / k) * np.sin(2 * np.pi * f2 * k * t) for k in (1, 2, 3, 4, 5))
    mono_l = np.tanh((0.72 * wave_l + 0.28 * wave_r) * 1.45)
    mono_r = np.tanh((0.28 * wave_l + 0.72 * wave_r) * 1.45)
    sos = butter(3, [140.0, 1800.0], btype="bandpass", fs=SR, output="sos")
    horn = np.stack([sosfilt(sos, mono_l), sosfilt(sos, mono_r)], axis=1)
    env = np.ones(n, dtype=np.float32)
    atk, rel = int(0.03 * SR), int(0.55 * SR)
    env[:atk] = np.linspace(0.0, 1.0, atk)
    env[-rel:] = np.linspace(1.0, 0.0, rel) ** 1.4
    horn *= env[:, None]
    return horn / max(1e-5, float(np.max(np.abs(horn))))


def _synth_whoosh(dur_s: float = 0.42) -> np.ndarray:
    rng = np.random.default_rng(19)
    n = int(dur_s * SR)
    noise = rng.standard_normal(n).astype(np.float32)
    bp = butter(3, [280.0, 2400.0], btype="bandpass", fs=SR, output="sos")
    sig = sosfilt(bp, noise)
    env = np.sin(np.linspace(0.0, np.pi, n, dtype=np.float32)) ** 2
    sig *= env
    sig /= max(1e-5, float(np.max(np.abs(sig))))
    return np.stack([sig, sig * 0.94], axis=1)


def _synth_sad_piano_tail(dur_s: float = 1.9) -> np.ndarray:
    n = int(dur_s * SR)
    t = np.arange(n, dtype=np.float32) / float(SR)
    chord = (
        0.48 * np.sin(2 * np.pi * 220.0 * t)
        + 0.34 * np.sin(2 * np.pi * 261.63 * t)
        + 0.24 * np.sin(2 * np.pi * 329.63 * t)
        + 0.14 * np.sin(2 * np.pi * 440.0 * t)
    )
    mono = chord * np.exp(-t * 1.55) * np.minimum(1.0, t / 0.02)
    return np.stack([mono, mono * 0.96], axis=1)


def _write_wav_16(path: pathlib.Path, arr: np.ndarray) -> None:
    pcm = (np.clip(arr, -0.99, 0.99) * 32767.0).astype("<i2")
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())


def _find_dropin_bgm() -> pathlib.Path | None:
    if not BGM_DROP_DIR.exists():
        return None
    for ext in ("*.mp3", "*.wav", "*.ogg", "*.m4a"):
        hits = sorted(BGM_DROP_DIR.glob(ext))
        if hits:
            return hits[0]
    return None


def _extract_word_timings(vo_wav_path: pathlib.Path) -> list[dict]:
    from faster_whisper import WhisperModel

    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(vo_wav_path), "-ac", "1", "-ar", "16000", "-f", "f32le", "-"],
        capture_output=True,
        check=True,
    ).stdout
    audio = np.frombuffer(raw, dtype=np.float32)
    model = WhisperModel("base", device="cpu", compute_type="int8")
    segments, _ = model.transcribe(audio, language="en", word_timestamps=True, vad_filter=False)
    words: list[dict] = []
    for seg in segments:
        for w in seg.words or ():
            clean = w.word.strip().rstrip(".,;")
            if not clean:
                continue
            low = clean.lower().strip("!?")
            if low in HOMOPHONE_FIXES:
                clean = HOMOPHONE_FIXES[low]
                low = clean
            emph = "danger" if low in DANGER_WORDS else ("reveal" if low in REVEAL_WORDS else "normal")
            t0 = round(float(w.start), 3)
            t1 = round(max(t0 + 0.08, float(w.end)), 3)
            words.append({"word": clean, "start_sec": t0, "end_sec": t1, "emphasis": emph})

    # Enforce strict monotonic non-overlapping timestamps across consecutive words
    for i in range(len(words) - 1):
        if words[i]["end_sec"] >= words[i + 1]["start_sec"] - 0.01:
            words[i]["end_sec"] = round(max(words[i]["start_sec"] + 0.04, words[i + 1]["start_sec"] - 0.01), 3)
    return words


async def main() -> None:
    vo_bus = np.zeros((TOTAL_SAMPLES, 2), dtype=np.float32)
    for stem_id, start_s, text, max_d in VO_LINES:
        mp3_path = AUDIO_DIR / f"vo_v3_{stem_id}.mp3"
        await _synth_edge_line(text, mp3_path, rate="+13%")
        clip = _fit_line(mp3_path, max_d)
        _place(vo_bus, clip, start_s, gain=1.0)
        print(f"VO {stem_id}: start={start_s:.2f}s dur={len(clip)/SR:.2f}s")

    if audio_master is not None and hasattr(audio_master, "highpass_dialogue"):
        vo_clean = audio_master.highpass_dialogue(vo_bus, sr=SR)
    else:
        hp = butter(4, 75.0, btype="highpass", fs=SR, output="sos")
        vo_clean = np.stack([sosfilt(hp, vo_bus[:, 0]), sosfilt(hp, vo_bus[:, 1])], axis=1).astype(np.float32)
    vo_clean = vo_clean * (0.88 / max(1e-5, float(np.max(np.abs(vo_clean)))))

    vo_only_wav = AUDIO_DIR / "vo_clean_v3.wav"
    _write_wav_16(vo_only_wav, vo_clean)

    words = _extract_word_timings(vo_only_wav)
    wt_path = PROJECT_DIR / "word_timings.json"
    wt_path.write_text(json.dumps(words, indent=2), encoding="utf-8")
    print(f"WORD_TIMINGS count={len(words)} path={wt_path}")

    drop_bgm = _find_dropin_bgm()
    if drop_bgm is not None:
        print(f"USING_DROPIN_BGM {drop_bgm}")
        bgm_raw = _decode_stereo(drop_bgm, sr=SR)
        if len(bgm_raw) < TOTAL_SAMPLES:
            bgm_raw = np.tile(bgm_raw, ((TOTAL_SAMPLES // len(bgm_raw)) + 1, 1))
        bgm_bus = bgm_raw[:TOTAL_SAMPLES].astype(np.float32)
        bgm_bus *= 0.26 / max(1e-5, float(np.max(np.abs(bgm_bus))))
    elif bgm_director is not None:
        print("USING_ANTI_SLOP_BGM bgm_director mystery_pulse -> dread_doom")
        bgm_a = bgm_director.synthesize_mood_stem("mystery_pulse", duration_sec=TOTAL_SEC, sr=SR)
        bgm_b = bgm_director.synthesize_mood_stem("dread_doom", duration_sec=TOTAL_SEC, sr=SR)
        bgm_bus = np.zeros((TOTAL_SAMPLES, 2), dtype=np.float32)
        cut, xf = int(4.6 * SR), int(0.7 * SR)
        tx = np.linspace(0.0, 1.0, xf, dtype=np.float32)[:, None]
        bgm_bus[: cut - xf // 2] = bgm_a[: cut - xf // 2]
        bgm_bus[cut - xf // 2 : cut + xf // 2] = (
            bgm_a[cut - xf // 2 : cut + xf // 2] * np.cos(tx * np.pi * 0.5)
            + bgm_b[cut - xf // 2 : cut + xf // 2] * np.sin(tx * np.pi * 0.5)
        )
        bgm_bus[cut + xf // 2 :] = bgm_b[cut + xf // 2 :]
        bgm_bus *= 0.28
    else:
        print("USING_STANDALONE_BGM procedural suspense pulse")
        bgm_bus = _synth_standalone_bgm(TOTAL_SAMPLES) * 0.28

    # Mandatory 0.45s silence drop before midnight headlights twist (6.15s -> 6.60s)
    env = np.ones((TOTAL_SAMPLES, 1), dtype=np.float32)
    d0, d1, d2, d3 = int(6.04 * SR), int(6.15 * SR), int(6.58 * SR), int(6.72 * SR)
    env[d0:d1, 0] = np.linspace(1.0, 0.04, d1 - d0)
    env[d1:d2, 0] = 0.04
    env[d2:d3, 0] = np.linspace(0.04, 1.05, d3 - d2)
    env[d3:, 0] = 0.90
    bgm_bus *= env

    if audio_master is not None and hasattr(audio_master, "compute_vocal_presence") and hasattr(audio_master, "apply_vocal_pocket_eq"):
        pres = audio_master.compute_vocal_presence(vo_clean, target_len=TOTAL_SAMPLES, sr=SR)
        bgm_bus = audio_master.apply_vocal_pocket_eq(bgm_bus, pres, extra_duck_db=-5.0, sr=SR)
        bgm_bus *= (1.0 - 0.50 * np.clip(pres.reshape(-1), 0.0, 1.0))[:, None]

    sfx_bus = np.zeros((TOTAL_SAMPLES, 2), dtype=np.float32)
    _place(sfx_bus, _synth_low_sky_hum(TOTAL_SAMPLES), 0.0, gain=0.14)

    cc0_cues = [
        ("whoosh/fs-683101-quick-woosh.ogg", 2.48, 0.28, 0.52),
        ("whoosh/fs-264777-swoosh.ogg", 4.58, 0.26, 0.52),
        ("riser/fs-396160-scary-hits-risers-002.ogg", 4.82, 0.22, 1.72),
        ("impact/fs-177242-cinematic-impact.ogg", 6.60, 0.54, 1.60),
        ("whoosh/fs-169867-swoosh.ogg", 8.06, 0.26, 0.50),
    ]
    if SFX_DIR is not None and SFX_DIR.exists():
        for rel, at_s, gain, max_d in cc0_cues:
            p = SFX_DIR / rel
            if p.exists():
                clip = _decode_stereo(p, sr=SR)
                _place(sfx_bus, clip / max(1e-5, float(np.max(np.abs(clip)))), at_s, gain=gain, max_dur_s=max_d)
    else:
        for at_s in (2.48, 4.58, 8.06):
            _place(sfx_bus, _synth_whoosh(0.42), at_s, gain=0.22)

    _place(sfx_bus, _synth_truck_air_horn(1.85), 6.60, gain=0.42)
    _place(sfx_bus, _synth_sad_piano_tail(1.90), 8.18, gain=0.22)

    master = np.tanh((vo_clean + bgm_bus + sfx_bus) * 1.05) * 0.90
    out_wav = AUDIO_DIR / "twosuns_master_mix.wav"
    _write_wav_16(out_wav, master)
    print(f"MASTER_AUDIO_DONE path={out_wav} peak={np.max(np.abs(master)):.3f}")


if __name__ == "__main__":
    asyncio.run(main())
