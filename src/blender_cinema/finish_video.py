"""Encode Blender PNG sequences into 1080p MP4 with 2-pass -14.0 LUFS FFmpeg mastering."""

from __future__ import annotations

import argparse
import json
import pathlib
import re
import subprocess
from dataclasses import dataclass


@dataclass(frozen=True)
class LoudnormStats:
    input_i: str
    input_lra: str
    input_tp: str
    input_thresh: str
    target_offset: str


def build_video_encode_command(
    frames_pattern: str,
    out_mp4: str,
    fps: int = 30,
    crf: int = 16,
    audio_path: str | None = None,
) -> list[str]:
    """Construct an H.264 yuv420p FFmpeg command from rendered PNG sequences."""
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


def main() -> None:
    parser = argparse.ArgumentParser(description="Assemble Blender frames into mastered 1080p MP4.")
    parser.add_argument("--frames-dir", required=True, help="Directory holding frame_0001.png ...")
    parser.add_argument("--out", required=True, help="Final output MP4 path")
    parser.add_argument("--fps", type=int, default=30)
    parser.add_argument("--audio", default=None, help="Optional WAV/MP3 audio mix to normalize")
    args = parser.parse_args()

    frames_dir = pathlib.Path(args.frames_dir).resolve()
    out_mp4 = pathlib.Path(args.out).resolve()
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    pattern = str(frames_dir / "frame_%04d.png")

    if args.audio:
        raw_tmp = out_mp4.with_name(f"{out_mp4.stem}_raw.mp4")
        subprocess.run(build_video_encode_command(pattern, str(raw_tmp), fps=args.fps, audio_path=args.audio), check=True)
        master_audio_2pass(str(raw_tmp), str(out_mp4))
        raw_tmp.unlink(missing_ok=True)
    else:
        subprocess.run(build_video_encode_command(pattern, str(out_mp4), fps=args.fps), check=True)


if __name__ == "__main__":
    main()
