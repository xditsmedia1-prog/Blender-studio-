"""Encode Blender PNG sequences into 1080p MP4 with 2-pass -14.0 LUFS FFmpeg mastering."""

from __future__ import annotations

import argparse
import json
import pathlib
import re
import subprocess
from dataclasses import dataclass


from dataclasses import dataclass

from .config import AspectPreset, resolve_aspect_dimensions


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
    escaped = str(sub_path).replace("\\", "/").replace(":", "\\:").replace("'", "\\'")
    if sub_path.suffix.lower() == ".ass":
        return f"ass='{escaped}'"

    font_size = 18 if aspect == "9:16" else 22
    resolved_margin = margin_v if margin_v is not None else (54 if aspect == "9:16" else 28)
    style = (
        f"FontName=Segoe UI,FontSize={font_size},PrimaryColour=&H00FFFFFF,"
        f"OutlineColour=&H00141414,BorderStyle=1,Outline=2,Shadow=1,Bold=1,MarginV={resolved_margin}"
    )
    return f"subtitles='{escaped}':force_style='{style}'"


def build_video_encode_command(
    frames_pattern: str,
    out_mp4: str,
    fps: int = 30,
    crf: int = 16,
    audio_path: str | None = None,
    subtitles_path: str | None = None,
    aspect: AspectPreset = "16:9",
    subtitle_margin: int | None = None,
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
    cmd.extend(
        [
            "-c:v",
            "libx264",
            "-preset",
            "slow",
            "-crf",
            str(crf),
            "-pix_fmt",
            "yuv420p",
        ]
    )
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


def main() -> None:
    parser = argparse.ArgumentParser(description="Assemble Blender frames into mastered MP4.")
    parser.add_argument("--frames-dir", required=True, help="Directory holding frame_0001.png ...")
    parser.add_argument("--out", required=True, help="Final output MP4 path")
    parser.add_argument("--fps", type=int, default=30)
    parser.add_argument("--audio", default=None, help="Optional WAV/MP3 audio mix to normalize")
    parser.add_argument("--subtitles", default=None, help="Optional .srt or .ass captions to burn in")
    parser.add_argument("--aspect", choices=("16:9", "9:16"), default="16:9")
    parser.add_argument("--subtitle-margin", type=int, default=None)
    args = parser.parse_args()

    frames_dir = pathlib.Path(args.frames_dir).resolve()
    out_mp4 = pathlib.Path(args.out).resolve()
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    pattern = str(frames_dir / "frame_%04d.png")
    subs = str(pathlib.Path(args.subtitles).resolve()) if args.subtitles else None

    if args.audio:
        raw_tmp = out_mp4.with_name(f"{out_mp4.stem}_raw.mp4")
        subprocess.run(
            build_video_encode_command(
                pattern,
                str(raw_tmp),
                fps=args.fps,
                audio_path=args.audio,
                subtitles_path=subs,
                aspect=args.aspect,
                subtitle_margin=args.subtitle_margin,
            ),
            check=True,
        )
        master_audio_2pass(str(raw_tmp), str(out_mp4))
        raw_tmp.unlink(missing_ok=True)
    else:
        subprocess.run(
            build_video_encode_command(
                pattern,
                str(out_mp4),
                fps=args.fps,
                subtitles_path=subs,
                aspect=args.aspect,
                subtitle_margin=args.subtitle_margin,
            ),
            check=True,
        )


if __name__ == "__main__":
    main()
