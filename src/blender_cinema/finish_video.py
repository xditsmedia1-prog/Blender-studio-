"""Encode Blender PNG sequences into 1080p MP4 with 2-pass -14.0 LUFS FFmpeg mastering."""

from __future__ import annotations

import argparse
import json
import math
import pathlib
import re
import subprocess
from dataclasses import dataclass

from .config import AspectPreset, resolve_aspect_dimensions
from .timeline import StoryboardSpec, export_ass, load_storyboard


@dataclass(frozen=True)
class LoudnormStats:
    input_i: str
    input_lra: str
    input_tp: str
    input_thresh: str
    target_offset: str


def format_ffmpeg_subtitle_filter(
    subtitle_path: str | pathlib.Path,
    aspect: AspectPreset = "16:9",
    margin_v: int | None = None,
) -> str:
    """Build an FFmpeg libass filter string with Windows-safe path escaping."""
    resolve_aspect_dimensions(aspect)
    sub_path = pathlib.Path(subtitle_path)
    escaped = (
        str(sub_path)
        .replace("\\", "/")
        .replace(":", "\\:")
        .replace("'", "\\'")
        .replace("[", "\\[")
        .replace("]", "\\]")
        .replace(";", "\\;")
    )
    if sub_path.suffix.lower() == ".ass":
        return f"ass='{escaped}'"

    font_size = 18 if aspect == "9:16" else 22
    resolved_margin = margin_v if margin_v is not None else (54 if aspect == "9:16" else 28)
    style = (
        f"FontName=Segoe UI,FontSize={font_size},PrimaryColour=&H00FFFFFF,"
        f"OutlineColour=&H00141414,BorderStyle=1,Outline=2,Shadow=1,Bold=1,MarginV={resolved_margin}"
    )
    return f"subtitles='{escaped}':force_style='{style}'"


_ENCODER_ARGS: dict[str, list[str]] = {
    "h264_nvenc": ["-c:v", "h264_nvenc", "-preset", "p6", "-tune", "hq", "-rc", "vbr", "-cq", "17", "-b:v", "0"],
    "h264_qsv": ["-c:v", "h264_qsv", "-global_quality", "18"],
    "h264_amf": ["-c:v", "h264_amf", "-quality", "quality", "-rc", "cqp", "-qp_i", "17", "-qp_p", "19"],
    "h264_videotoolbox": ["-c:v", "h264_videotoolbox", "-q:v", "68"],
    "libx264": ["-c:v", "libx264", "-preset", "slow", "-crf", "16"],
}
_ENCODER_PROBE_ORDER: tuple[str, ...] = (
    "h264_nvenc",
    "h264_qsv",
    "h264_amf",
    "h264_videotoolbox",
    "libx264",
)
_ENCODER_CACHE: dict[str, str] = {}


def _test_encoder_works(codec: str, timeout_sec: int = 15) -> bool:
    args = _ENCODER_ARGS[codec]
    cmd = [
        "ffmpeg",
        "-v",
        "error",
        "-f",
        "lavfi",
        "-i",
        "testsrc=duration=0.15:size=256x256:rate=30",
        "-frames:v",
        "4",
        "-pix_fmt",
        "yuv420p",
        *args,
        "-f",
        "null",
        "-",
    ]
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout_sec)
        return res.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def probe_video_encoder(preferred: str = "auto") -> str:
    """Return the fastest working H.264 encoder via a cached 4-frame lavfi probe."""
    key = preferred.lower().strip()
    if key in _ENCODER_CACHE:
        return _ENCODER_CACHE[key]

    if key in ("x264", "libx264"):
        _ENCODER_CACHE[key] = "libx264"
        return "libx264"

    if key in ("nvenc", "h264_nvenc"):
        chosen = "h264_nvenc" if _test_encoder_works("h264_nvenc") else "libx264"
        _ENCODER_CACHE[key] = chosen
        return chosen

    for codec in _ENCODER_PROBE_ORDER[:-1]:
        if _test_encoder_works(codec):
            _ENCODER_CACHE[key] = codec
            return codec

    _ENCODER_CACHE[key] = "libx264"
    return "libx264"


def build_video_encode_command(
    frames_pattern: str,
    out_mp4: str,
    fps: int = 30,
    crf: int = 16,
    audio_path: str | None = None,
    subtitles_path: str | None = None,
    aspect: AspectPreset = "16:9",
    subtitle_margin: int | None = None,
    encoder: str = "x264",
) -> list[str]:
    """Construct an H.264 yuv420p FFmpeg command with optional audio and burned-in captions."""
    cmd = [
        "ffmpeg",
        "-y",
        "-framerate",
        str(fps),
        "-i",
        frames_pattern,
    ]
    if audio_path:
        cmd.extend(["-i", audio_path, "-shortest"])
    if subtitles_path:
        cmd.extend(["-vf", format_ffmpeg_subtitle_filter(subtitles_path, aspect=aspect, margin_v=subtitle_margin)])

    enc_key = encoder.lower().strip()
    if enc_key == "auto":
        codec = probe_video_encoder("auto")
    elif enc_key in ("nvenc", "h264_nvenc"):
        codec = "h264_nvenc"
    elif enc_key in ("x264", "libx264"):
        codec = "libx264"
    elif enc_key in _ENCODER_ARGS:
        codec = enc_key
    else:
        raise ValueError(f"Unsupported encoder {encoder!r}; expected auto, nvenc, or x264")

    if codec == "libx264":
        v_args = ["-c:v", "libx264", "-preset", "slow", "-crf", str(crf)]
    else:
        v_args = list(_ENCODER_ARGS[codec])
    cmd.extend([*v_args, "-pix_fmt", "yuv420p"])
    if audio_path:
        cmd.extend(["-c:a", "aac", "-b:a", "192k", "-ar", "48000"])
    else:
        cmd.append("-an")
    cmd.extend(["-movflags", "+faststart", out_mp4])
    return cmd


def parse_loudnorm_json(stderr_text: str) -> LoudnormStats:
    """Extract FFmpeg pass-1 loudnorm measurements cleanly from stderr."""
    match = re.search(r'\{\s*"input_i"[\s\S]*?\}', stderr_text)
    if not match:
        raise ValueError("Unable to locate loudnorm JSON block in FFmpeg output")
    payload = json.loads(match.group(0))
    return LoudnormStats(
        input_i=payload["input_i"],
        input_lra=payload["input_lra"],
        input_tp=payload["input_tp"],
        input_thresh=payload["input_thresh"],
        target_offset=payload["target_offset"],
    )


def master_audio_2pass(raw_mp4: str, final_mp4: str, target_lufs: float = -14.0, true_peak: float = -1.5) -> None:
    """Lossless `-c:v copy` 2-pass loudness normalization enforcing -14.0 LUFS / <= -1.0 dBTP."""
    p1 = subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            raw_mp4,
            "-vn",
            "-af",
            f"loudnorm=I={target_lufs}:TP={true_peak}:LRA=7:print_format=json",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    stats = parse_loudnorm_json(p1.stderr)
    filt = (
        f"loudnorm=I={target_lufs}:TP={true_peak}:LRA=7"
        f":measured_I={stats.input_i}:measured_LRA={stats.input_lra}"
        f":measured_TP={stats.input_tp}:measured_thresh={stats.input_thresh}"
        f":offset={stats.target_offset}:linear=true:print_format=summary"
    )
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            raw_mp4,
            "-c:v",
            "copy",
            "-af",
            filt,
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-ar",
            "48000",
            "-movflags",
            "+faststart",
            final_mp4,
        ],
        capture_output=True,
        text=True,
        check=True,
    )


def build_audio_stem_mix_command(
    stems: list[tuple[str, float]],
    out_wav: str,
    bgm_path: str | None = None,
    bgm_gain: float = 0.22,
) -> list[str]:
    """Build an FFmpeg command aligning per-beat dialogue/SFX audio cues into a single 48kHz stereo WAV."""
    if not stems and not bgm_path:
        raise ValueError("Provide at least one beat stem or bgm_path")

    cmd = ["ffmpeg", "-y"]
    filter_parts: list[str] = []
    mix_labels: list[str] = []
    input_idx = 0

    for stem_path, delay_sec in stems:
        cmd.extend(["-i", stem_path])
        delay_ms = max(0, int(round(delay_sec * 1000.0)))
        label = f"s{input_idx}"
        filter_parts.append(
            f"[{input_idx}:a]aformat=sample_rates=48000:channel_layouts=stereo,adelay={delay_ms}|{delay_ms}[{label}]"
        )
        mix_labels.append(f"[{label}]")
        input_idx += 1

    if bgm_path:
        cmd.extend(["-i", bgm_path])
        label = f"s{input_idx}"
        filter_parts.append(
            f"[{input_idx}:a]aformat=sample_rates=48000:channel_layouts=stereo,volume={bgm_gain}[{label}]"
        )
        mix_labels.append(f"[{label}]")
        input_idx += 1

    filter_parts.append(f"{''.join(mix_labels)}amix=inputs={input_idx}:duration=longest:normalize=0[aout]")
    cmd.extend(["-filter_complex", ";".join(filter_parts), "-map", "[aout]", "-ar", "48000", "-ac", "2", out_wav])
    return cmd


def mix_beat_audio_stems(
    stems: list[tuple[str, float]],
    out_wav: str,
    bgm_path: str | None = None,
    bgm_gain: float = 0.22,
) -> pathlib.Path:
    """Mix beat-timed dialogue/SFX WAV/MP3 cues and optional BGM into a stereo WAV for 2-pass loudnorm."""
    cmd = build_audio_stem_mix_command(stems, out_wav, bgm_path=bgm_path, bgm_gain=bgm_gain)
    subprocess.run(cmd, capture_output=True, text=True, check=True)
    return pathlib.Path(out_wav)


def collect_storyboard_stems(
    storyboard: StoryboardSpec,
    base_dir: str | pathlib.Path,
) -> tuple[list[tuple[str, float]], str | None]:
    """Resolve beat audio cue stems and optional storyboard BGM bed relative to base_dir."""
    root = pathlib.Path(base_dir).resolve()

    def _resolve_audio(raw_path: str) -> str:
        p = pathlib.Path(raw_path)
        if p.is_absolute():
            return str(p)
        cand = root / p
        return str(cand if cand.exists() else p)

    stems: list[tuple[str, float]] = []
    for beat in storyboard.beats:
        if beat.audio_cue:
            stems.append((_resolve_audio(beat.audio_cue), beat.start_sec + beat.audio_offset_sec))

    bgm = _resolve_audio(storyboard.audio_path) if storyboard.audio_path else None
    return stems, bgm


def build_contact_sheet_command(
    frame_paths: list[str],
    out_png: str,
    tile_width: int = 320,
    columns: int = 4,
    max_frames: int = 24,
) -> list[str]:
    """Construct an FFmpeg command assembling rendered PNG stills into a 320px-tile QA contact sheet."""
    if not frame_paths:
        raise ValueError("frame_paths cannot be empty")
    if tile_width < 64:
        raise ValueError("tile_width must be >= 64")

    if len(frame_paths) > max_frames:
        step = (len(frame_paths) - 1) / float(max_frames - 1)
        selected = [frame_paths[int(round(i * step))] for i in range(max_frames)]
    else:
        selected = list(frame_paths)

    cols = max(1, min(columns, len(selected)))
    rows = max(1, math.ceil(len(selected) / cols))
    cmd = ["ffmpeg", "-y"]
    for fp in selected:
        cmd.extend(["-i", fp])

    if len(selected) == 1:
        flt = f"[0:v]scale={tile_width}:-1[sheet]"
    else:
        inputs = "".join(f"[{i}:v]" for i in range(len(selected)))
        flt = f"{inputs}concat=n={len(selected)}:v=1:a=0,scale={tile_width}:-1,tile={cols}x{rows}[sheet]"

    cmd.extend(["-filter_complex", flt, "-map", "[sheet]", "-frames:v", "1", out_png])
    return cmd


def generate_contact_sheet(
    frames_dir: str | pathlib.Path,
    out_png: str | pathlib.Path | None = None,
    tile_width: int = 320,
    columns: int = 4,
) -> pathlib.Path:
    """Render a 320px-tile QA contact sheet from PNG frames in frames_dir."""
    fdir = pathlib.Path(frames_dir).resolve()
    dest = pathlib.Path(out_png).resolve() if out_png else (fdir / "qa_contact_sheet.png")
    dest.parent.mkdir(parents=True, exist_ok=True)
    candidates = sorted(
        p for p in fdir.glob("*.png") if p.resolve() != dest and not p.name.startswith("qa_contact_sheet")
    )
    if not candidates:
        raise FileNotFoundError(f"No PNG frames found in {fdir}")
    cmd = build_contact_sheet_command([str(p) for p in candidates], str(dest), tile_width=tile_width, columns=columns)
    subprocess.run(cmd, capture_output=True, text=True, check=True)
    return dest


def main() -> None:
    parser = argparse.ArgumentParser(description="Assemble Blender frames into mastered MP4 or QA contact sheet.")
    parser.add_argument("--frames-dir", required=True, help="Directory holding frame_0001.png ...")
    parser.add_argument("--out", default=None, help="Final output MP4 path")
    parser.add_argument("--storyboard", default=None, help="Optional story.json to auto-mix stems, captions, fps, aspect")
    parser.add_argument("--fps", type=int, default=None)
    parser.add_argument("--audio", default=None, help="Optional WAV/MP3 audio mix to normalize")
    parser.add_argument("--bgm", default=None, help="Optional drop-in BGM track (.mp3/.wav/.ogg) mixed under stems")
    parser.add_argument("--subtitles", default=None, help="Optional .srt or .ass captions to burn in")
    parser.add_argument("--aspect", choices=("16:9", "9:16"), default=None)
    parser.add_argument("--subtitle-margin", type=int, default=None)
    parser.add_argument(
        "--encoder",
        choices=("auto", "nvenc", "x264"),
        default="auto",
        help="Video encoder: auto probes NVENC/QSV/AMF/VideoToolbox then falls back to libx264",
    )
    parser.add_argument(
        "--contact-sheet",
        nargs="?",
        const="AUTO",
        default=None,
        help="Generate a 320px-tile QA contact sheet PNG (defaults to <frames-dir>/qa_contact_sheet.png)",
    )
    args = parser.parse_args()

    frames_dir = pathlib.Path(args.frames_dir).resolve()
    if args.contact_sheet is not None:
        sheet_dest = None if args.contact_sheet == "AUTO" else pathlib.Path(args.contact_sheet).resolve()
        sheet = generate_contact_sheet(frames_dir, out_png=sheet_dest, tile_width=320, columns=4)
        print(f"CONTACT_SHEET_DONE path={sheet}")
        if not args.out:
            return

    if not args.out:
        parser.error("--out is required unless only --contact-sheet is requested")

    out_mp4 = pathlib.Path(args.out).resolve()
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    pattern = str(frames_dir / "frame_%04d.png")

    sb: StoryboardSpec | None = None
    if args.storyboard:
        sb_path = pathlib.Path(args.storyboard).resolve()
        sb = load_storyboard(sb_path)

    fps = args.fps if args.fps is not None else (sb.fps if sb is not None else 30)
    aspect: AspectPreset = args.aspect if args.aspect is not None else (sb.aspect if sb is not None else "16:9")

    subs: str | None = str(pathlib.Path(args.subtitles).resolve()) if args.subtitles else None
    if subs is None and sb is not None and any(beat.caption.strip() for beat in sb.beats):
        ass_path = export_ass(sb, out_mp4.with_suffix(".ass"), aspect=aspect)
        subs = str(ass_path)

    audio_file: str | None = str(pathlib.Path(args.audio).resolve()) if args.audio else None
    temp_mix_wav: pathlib.Path | None = None
    if audio_file is None and sb is not None:
        stems, bgm = collect_storyboard_stems(sb, pathlib.Path(args.storyboard).resolve().parent)
        if args.bgm:
            bgm = str(pathlib.Path(args.bgm).resolve())
        if stems or bgm:
            temp_mix_wav = out_mp4.with_name(f"{out_mp4.stem}_mix.wav")
            mix_beat_audio_stems(stems, str(temp_mix_wav), bgm_path=bgm)
            audio_file = str(temp_mix_wav)
    elif audio_file is not None and args.bgm:
        temp_mix_wav = out_mp4.with_name(f"{out_mp4.stem}_mix.wav")
        mix_beat_audio_stems([(audio_file, 0.0)], str(temp_mix_wav), bgm_path=str(pathlib.Path(args.bgm).resolve()))
        audio_file = str(temp_mix_wav)

    def _run_encode(target_mp4: pathlib.Path, aud: str | None) -> None:
        resolved_enc = probe_video_encoder(args.encoder)
        cmd = build_video_encode_command(
            pattern,
            str(target_mp4),
            fps=fps,
            audio_path=aud,
            subtitles_path=subs,
            aspect=aspect,
            subtitle_margin=args.subtitle_margin,
            encoder=resolved_enc,
        )
        res = subprocess.run(cmd)
        if res.returncode != 0 and resolved_enc != "libx264":
            print(f"WARN: encoder {resolved_enc} failed; falling back to libx264")
            fallback_cmd = build_video_encode_command(
                pattern,
                str(target_mp4),
                fps=fps,
                audio_path=aud,
                subtitles_path=subs,
                aspect=aspect,
                subtitle_margin=args.subtitle_margin,
                encoder="x264",
            )
            subprocess.run(fallback_cmd, check=True)
        elif res.returncode != 0:
            raise subprocess.CalledProcessError(res.returncode, cmd)

    if audio_file:
        raw_tmp = out_mp4.with_name(f"{out_mp4.stem}_raw.mp4")
        _run_encode(raw_tmp, audio_file)
        master_audio_2pass(str(raw_tmp), str(out_mp4), target_lufs=-14.0, true_peak=-1.5)
        raw_tmp.unlink(missing_ok=True)
        if temp_mix_wav is not None:
            temp_mix_wav.unlink(missing_ok=True)
    else:
        _run_encode(out_mp4, None)


if __name__ == "__main__":
    main()
