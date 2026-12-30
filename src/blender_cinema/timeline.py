"""VO-synced multi-beat shot timeline, camera cut scheduler, and .srt/.ass caption exporters."""

from __future__ import annotations

import json
import math
import pathlib
import re
from dataclasses import dataclass, field
from typing import Any, Literal

from .config import (
    ActionClipSpec,
    AspectPreset,
    AssetPlacementSpec,
    CaptionPreset,
    ExpressionCueSpec,
    LookCueSpec,
    MoodPreset,
    StylePreset,
    resolve_aspect_dimensions,
)

PropCueAction = Literal["show", "hide", "pop_in"]
CameraEasing = Literal["BEZIER", "LINEAR", "CONSTANT"]
WordEmphasis = Literal["normal", "danger", "reveal"]
BeatRenderEngine = Literal["eevee_raytraced", "cycles_optix"]
CameraMovePresetName = Literal[
    "town_establishing_glide",
    "player_town_follow",
    "crash_zoom_in",
    "whip_reveal_pullback",
    "hero_dolly_push",
    "low_angle_titan",
    "macro_insert_drift",
]

# Reusable viral "In This Town" camera grammar presets (relative zoom/drift/shake hints)
CAMERA_MOVE_PRESETS: dict[CameraMovePresetName, dict[str, Any]] = {
    "town_establishing_glide": {
        "lens_mm": 24.0,
        "end_lens_mm": 29.0,
        "easing": "BEZIER",
        "handheld_noise": 0.008,
        "shake_intensity": 0.0,
    },
    "player_town_follow": {
        "lens_mm": 28.0,
        "end_lens_mm": 30.0,
        "easing": "BEZIER",
        "handheld_noise": 0.006,
        "shake_intensity": 0.0,
    },
    "crash_zoom_in": {
        "lens_mm": 30.0,
        "end_lens_mm": 58.0,
        "easing": "LINEAR",
        "handheld_noise": 0.006,
        "shake_intensity": 0.014,
    },
    "whip_reveal_pullback": {
        "lens_mm": 54.0,
        "end_lens_mm": 24.0,
        "easing": "BEZIER",
        "handheld_noise": 0.010,
        "shake_intensity": 0.012,
    },
    "hero_dolly_push": {
        "lens_mm": 44.0,
        "end_lens_mm": 54.0,
        "easing": "BEZIER",
        "handheld_noise": 0.005,
        "shake_intensity": 0.0,
    },
    "low_angle_titan": {
        "lens_mm": 22.0,
        "end_lens_mm": 27.0,
        "easing": "BEZIER",
        "handheld_noise": 0.008,
        "shake_intensity": 0.022,
    },
    "macro_insert_drift": {
        "lens_mm": 50.0,
        "end_lens_mm": 56.0,
        "easing": "BEZIER",
        "handheld_noise": 0.004,
        "shake_intensity": 0.0,
    },
}


@dataclass(frozen=True)
class WordCaptionSpec:
    """Single-word kinetic caption cue matching viral Roblox/Reels yellow pop-in captions."""

    word: str
    start_sec: float
    end_sec: float
    emphasis: WordEmphasis = "normal"

    def __post_init__(self) -> None:
        if not self.word.strip():
            raise ValueError("WordCaptionSpec.word cannot be empty")
        if self.start_sec < 0.0:
            raise ValueError("start_sec must be >= 0")
        if self.end_sec <= self.start_sec:
            raise ValueError(f"Word {self.word!r}: end_sec must be > start_sec")
        if self.emphasis not in ("normal", "danger", "reveal"):
            raise ValueError(f"Unsupported word emphasis: {self.emphasis!r}")


@dataclass(frozen=True)
class CameraCutSpec:
    """Per-beat camera framing, target pan, easing, handheld drift, impact shake, and zoom."""

    location: tuple[float, float, float]
    target: tuple[float, float, float] = (0.0, 0.0, 1.0)
    lens_mm: float = 35.0
    end_location: tuple[float, float, float] | None = None
    end_target: tuple[float, float, float] | None = None
    end_lens_mm: float | None = None
    easing: CameraEasing = "BEZIER"
    handheld_noise: float = 0.0
    shake_intensity: float = 0.0
    preset: str | None = None

    def __post_init__(self) -> None:
        if self.lens_mm <= 0.0:
            raise ValueError("lens_mm must be positive")
        if self.end_lens_mm is not None and self.end_lens_mm <= 0.0:
            raise ValueError("end_lens_mm must be positive")
        if self.easing not in ("BEZIER", "LINEAR", "CONSTANT"):
            raise ValueError(f"easing must be 'BEZIER', 'LINEAR', or 'CONSTANT', got {self.easing!r}")
        if self.handheld_noise < 0.0:
            raise ValueError("handheld_noise must be >= 0")
        if self.shake_intensity < 0.0:
            raise ValueError("shake_intensity must be >= 0")
        if self.preset is not None and self.preset not in CAMERA_MOVE_PRESETS:
            raise ValueError(f"Unknown camera preset {self.preset!r}; expected one of {tuple(CAMERA_MOVE_PRESETS)}")


def resolve_camera_preset(
    preset: CameraMovePresetName,
    location: tuple[float, float, float],
    target: tuple[float, float, float],
    end_location: tuple[float, float, float] | None = None,
    end_target: tuple[float, float, float] | None = None,
    overrides: dict[str, Any] | None = None,
) -> CameraCutSpec:
    """Build a CameraCutSpec from a saved viral storytelling camera movement preset."""
    if preset not in CAMERA_MOVE_PRESETS:
        raise ValueError(f"Unknown camera preset {preset!r}")
    cfg = dict(CAMERA_MOVE_PRESETS[preset])
    if overrides:
        cfg.update(overrides)
    return CameraCutSpec(
        location=location,
        target=target,
        end_location=end_location,
        end_target=end_target,
        lens_mm=float(cfg["lens_mm"]),
        end_lens_mm=float(cfg["end_lens_mm"]) if cfg.get("end_lens_mm") is not None else None,
        easing=cfg["easing"],
        handheld_noise=float(cfg["handheld_noise"]),
        shake_intensity=float(cfg["shake_intensity"]),
        preset=preset,
    )


@dataclass(frozen=True)
class PropCueSpec:
    """Prop reveal, hide, or squash-pop animation triggered relative to a beat start."""

    name: str
    action: PropCueAction = "pop_in"
    at_offset_sec: float = 0.0
    duration_sec: float = 0.25

    def __post_init__(self) -> None:
        if not self.name:
            raise ValueError("PropCueSpec.name cannot be empty")
        if self.action not in ("show", "hide", "pop_in"):
            raise ValueError(f"PropCueSpec.action must be 'show', 'hide', or 'pop_in', got {self.action!r}")
        if self.at_offset_sec < 0.0:
            raise ValueError("at_offset_sec must be >= 0")
        if self.duration_sec <= 0.0:
            raise ValueError("duration_sec must be positive")


@dataclass(frozen=True)
class BeatSpec:
    """Single narrative beat aligned to VO timestamps with camera cut, captions, and prop cues."""

    beat_id: str
    start_sec: float
    end_sec: float
    camera: CameraCutSpec
    caption: str = ""
    prop_cues: tuple[PropCueSpec, ...] = ()
    audio_cue: str | None = None
    audio_offset_sec: float = 0.0
    mood: MoodPreset | None = None
    location_set: str | None = None
    render_engine: BeatRenderEngine | None = None

    def __post_init__(self) -> None:
        if not self.beat_id:
            raise ValueError("beat_id cannot be empty")
        if self.start_sec < 0.0:
            raise ValueError("start_sec must be >= 0")
        if self.end_sec <= self.start_sec:
            raise ValueError(f"Beat {self.beat_id!r}: end_sec must be > start_sec")
        if self.render_engine is not None and self.render_engine not in ("eevee_raytraced", "cycles_optix"):
            raise ValueError(f"Unsupported beat render_engine: {self.render_engine!r}")

    def start_frame(self, fps: int) -> int:
        return int(round(self.start_sec * fps)) + 1

    def end_frame(self, fps: int) -> int:
        return max(self.start_frame(fps), int(round(self.end_sec * fps)))


@dataclass(frozen=True)
class StoryboardSpec:
    """Complete multi-beat storytelling manifest driving scenes, cuts, assets, and captions."""

    title: str
    beats: tuple[BeatSpec, ...]
    aspect: AspectPreset = "9:16"
    mood: MoodPreset = "bright_studio"
    style: StylePreset = "vibrant_lowpoly"
    caption_preset: CaptionPreset = "bold_reels"
    fps: int = 30
    assets: tuple[AssetPlacementSpec, ...] = ()
    audio_path: str | None = None
    word_captions: tuple[WordCaptionSpec, ...] = ()
    extra: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.beats:
            raise ValueError("StoryboardSpec requires at least one beat")
        if self.fps <= 0:
            raise ValueError("fps must be positive")
        prev_end = -1.0
        for beat in self.beats:
            if beat.start_sec < prev_end - 1e-6:
                raise ValueError(f"Beat {beat.beat_id!r} overlaps previous beat end ({prev_end}s)")
            prev_end = beat.end_sec

    @property
    def total_frames(self) -> int:
        return max(beat.end_frame(self.fps) for beat in self.beats)

    @property
    def duration_sec(self) -> float:
        return max(beat.end_sec for beat in self.beats)


def _vec3(raw: Any, default: tuple[float, float, float] | None = None) -> tuple[float, float, float]:
    if raw is None:
        if default is None:
            raise ValueError("Missing required 3D vector")
        return default
    if len(raw) != 3:
        raise ValueError(f"Expected 3-element vector, got {raw!r}")
    return (float(raw[0]), float(raw[1]), float(raw[2]))


def load_storyboard(path: str | pathlib.Path) -> StoryboardSpec:
    """Parse and validate a JSON storyboard manifest."""
    payload = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    assets = tuple(
        AssetPlacementSpec(
            path=item.get("path", ""),
            catalog_id=item.get("catalog_id"),
            name=item.get("name", f"Asset_{idx}"),
            target_height=float(item.get("target_height", 1.75)),
            location=_vec3(item.get("location"), (0.0, 0.0, 0.0)),
            rotation_deg=_vec3(item.get("rotation_deg"), (0.0, 0.0, 0.0)),
            ground_z=float(item.get("ground_z", 0.0)),
            anim_start_frame=int(item.get("anim_start_frame", 1)),
            loop_animation=bool(item.get("loop_animation", True)),
            material_mode=item.get("material_mode", "adapt"),
            override_rgba=tuple(float(v) for v in item["override_rgba"]) if item.get("override_rgba") else None,
            add_accent_lights=bool(item.get("add_accent_lights", True)),
            posture=item.get("posture", "standing"),
            dialogue_beats=tuple((float(pair[0]), float(pair[1])) for pair in item.get("dialogue_beats", ())),
            decimate_ratio=float(item["decimate_ratio"]) if item.get("decimate_ratio") is not None else None,
            shirt_graphic_path=item.get("shirt_graphic_path"),
            action_clips=tuple(
                ActionClipSpec(
                    action_name=clip["action_name"],
                    start_sec=float(clip.get("start_sec", 0.0)),
                    end_sec=float(clip["end_sec"]) if clip.get("end_sec") is not None else None,
                    loop=bool(clip.get("loop", True)),
                    blend_frames=int(clip.get("blend_frames", 6)),
                )
                for clip in item.get("action_clips", ())
            ),
            expression_cues=tuple(
                ExpressionCueSpec(
                    at_sec=float(cue.get("at_sec", 0.0)),
                    expression=cue.get("expression", "neutral"),
                    intensity=float(cue.get("intensity", 1.0)),
                )
                for cue in item.get("expression_cues", ())
            ),
            look_cues=tuple(
                LookCueSpec(
                    at_sec=float(cue.get("at_sec", 0.0)),
                    target_xyz=_vec3(cue["target_xyz"]),
                    duration_sec=float(cue.get("duration_sec", 0.35)),
                )
                for cue in item.get("look_cues", ())
            ),
        )
        for idx, item in enumerate(payload.get("assets", ()))
    )

    beats: list[BeatSpec] = []
    for idx, raw_beat in enumerate(payload.get("beats", ())):
        cam_raw = dict(raw_beat["camera"])
        preset_name = cam_raw.get("preset")
        preset_defaults = CAMERA_MOVE_PRESETS[preset_name] if preset_name else {}
        if preset_name and preset_name not in CAMERA_MOVE_PRESETS:
            raise ValueError(f"Unknown camera preset {preset_name!r}")
        cam = CameraCutSpec(
            location=_vec3(cam_raw["location"]),
            target=_vec3(cam_raw.get("target"), (0.0, 0.0, 1.0)),
            lens_mm=float(cam_raw.get("lens_mm", preset_defaults.get("lens_mm", 35.0))),
            end_location=_vec3(cam_raw["end_location"]) if cam_raw.get("end_location") is not None else None,
            end_target=_vec3(cam_raw["end_target"]) if cam_raw.get("end_target") is not None else None,
            end_lens_mm=(
                float(cam_raw["end_lens_mm"])
                if cam_raw.get("end_lens_mm") is not None
                else (float(preset_defaults["end_lens_mm"]) if preset_defaults.get("end_lens_mm") is not None else None)
            ),
            easing=cam_raw.get("easing", preset_defaults.get("easing", "BEZIER")),
            handheld_noise=float(cam_raw.get("handheld_noise", preset_defaults.get("handheld_noise", 0.0))),
            shake_intensity=float(cam_raw.get("shake_intensity", preset_defaults.get("shake_intensity", 0.0))),
            preset=preset_name,
        )
        cues = tuple(
            PropCueSpec(
                name=cue["name"],
                action=cue.get("action", "pop_in"),
                at_offset_sec=float(cue.get("at_offset_sec", 0.0)),
                duration_sec=float(cue.get("duration_sec", 0.25)),
            )
            for cue in raw_beat.get("prop_cues", ())
        )
        beats.append(
            BeatSpec(
                beat_id=raw_beat.get("beat_id", f"beat_{idx + 1}"),
                start_sec=float(raw_beat["start_sec"]),
                end_sec=float(raw_beat["end_sec"]),
                camera=cam,
                caption=str(raw_beat.get("caption", "")),
                prop_cues=cues,
                audio_cue=raw_beat.get("audio_cue"),
                audio_offset_sec=float(raw_beat.get("audio_offset_sec", 0.0)),
                mood=raw_beat.get("mood"),
                location_set=raw_beat.get("location_set"),
                render_engine=raw_beat.get("render_engine"),
            )
        )

    raw_words = list(payload.get("word_captions", ()))
    word_file = payload.get("word_timings_path")
    if not raw_words and word_file:
        wf = pathlib.Path(word_file)
        if not wf.is_absolute():
            cand = pathlib.Path(path).resolve().parent / wf
            wf = cand if cand.exists() else wf
        if wf.exists():
            loaded_words = json.loads(wf.read_text(encoding="utf-8"))
            if isinstance(loaded_words, list):
                raw_words = loaded_words

    word_captions = tuple(
        WordCaptionSpec(
            word=str(w.get("word", w.get("w", ""))).strip(),
            start_sec=float(w.get("start_sec", w.get("s", 0.0))),
            end_sec=float(w.get("end_sec", w.get("e", 0.2))),
            emphasis=w.get("emphasis", "normal"),
        )
        for w in raw_words
        if str(w.get("word", w.get("w", ""))).strip()
        and float(w.get("end_sec", w.get("e", 0.0))) > float(w.get("start_sec", w.get("s", 0.0)))
    )

    return StoryboardSpec(
        title=str(payload.get("title", "Untitled Story")),
        beats=tuple(beats),
        aspect=payload.get("aspect", "9:16"),
        mood=payload.get("mood", "bright_studio"),
        style=payload.get("style", "vibrant_lowpoly"),
        caption_preset=payload.get("caption_preset", "bold_reels"),
        fps=int(payload.get("fps", 30)),
        assets=assets,
        audio_path=payload.get("audio_path"),
        word_captions=word_captions,
        extra=dict(payload.get("extra", {})),
    )


def _format_srt_timestamp(seconds: float) -> str:
    ms_total = max(0, int(round(seconds * 1000.0)))
    hours, rem = divmod(ms_total, 3_600_000)
    minutes, rem = divmod(rem, 60_000)
    secs, millis = divmod(rem, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


def _format_ass_timestamp(seconds: float) -> str:
    cs_total = max(0, int(round(seconds * 100.0)))
    hours, rem = divmod(cs_total, 360_000)
    minutes, rem = divmod(rem, 6_000)
    secs, centis = divmod(rem, 100)
    return f"{hours:d}:{minutes:02d}:{secs:02d}.{centis:02d}"


def export_srt(storyboard: StoryboardSpec, out_path: str | pathlib.Path) -> pathlib.Path:
    """Export beat captions as a standard UTF-8 .srt subtitle file."""
    dest = pathlib.Path(out_path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    blocks: list[str] = []
    idx = 1
    for beat in storyboard.beats:
        text = beat.caption.strip()
        if not text:
            continue
        blocks.append(
            f"{idx}\n"
            f"{_format_srt_timestamp(beat.start_sec)} --> {_format_srt_timestamp(beat.end_sec)}\n"
            f"{text}\n"
        )
        idx += 1
    dest.write_text("\n".join(blocks), encoding="utf-8")
    return dest


_TYPOGRAPHIC_PUNCT_RE = re.compile(r'[\u201c\u201d\u2018\u2019"\u2014\u2026]')


def _escape_ass_text(raw: str) -> str:
    """Strip typographic quotes/em-dashes/ellipsis and escape libass braces safely."""
    cleaned = _TYPOGRAPHIC_PUNCT_RE.sub("", raw)
    cleaned = cleaned.replace("{", r"\{").replace("}", r"\}")
    return cleaned


def _clean_ass_caption(raw: str) -> str:
    """Strip trailing commas/periods/typographic marks, escape braces, and join lines with \\N."""
    parts = [_escape_ass_text(part.strip().rstrip(".,")) for part in raw.strip().splitlines() if part.strip()]
    return "\\N".join(parts)


def _fit_caption_text(text: str, font_size: int, max_chars_single: int = 12) -> tuple[str, float]:
    """Safe-area width fitting: balanced 2-line wrap or uniform scale-down for long tokens."""
    stripped = text.strip()
    if len(stripped) <= max_chars_single:
        return stripped, 1.0
    words = stripped.split()
    if len(words) >= 2:
        # Pick the most balanced two-line split
        best_idx = 1
        best_max = len(stripped)
        for k in range(1, len(words)):
            left = " ".join(words[:k])
            right = " ".join(words[k:])
            m = max(len(left), len(right))
            if m < best_max:
                best_max = m
                best_idx = k
        left = " ".join(words[:best_idx])
        right = " ".join(words[best_idx:])
        scale = 1.0 if best_max <= max_chars_single else max(0.62, max_chars_single / float(best_max))
        return f"{left}\\N{right}", round(scale, 3)
    # Single very long word (>12 chars): shrink cleanly inside horizontal safe margin
    del font_size
    scale = max(0.58, max_chars_single / float(len(stripped)))
    return stripped, round(scale, 3)


def plan_hybrid_render_segments(
    storyboard: StoryboardSpec,
    start_frame: int,
    end_frame: int,
) -> list[tuple[BeatRenderEngine, int, int]]:
    """Group contiguous frames sharing the same render engine into minimal render batches."""
    if end_frame < start_frame:
        return []
    fps = storyboard.fps
    frame_engines: dict[int, BeatRenderEngine] = {}
    for beat in storyboard.beats:
        eng: BeatRenderEngine = beat.render_engine or "eevee_raytraced"
        b0 = max(start_frame, beat.start_frame(fps))
        b1 = min(end_frame, beat.end_frame(fps))
        for f in range(b0, b1 + 1):
            frame_engines[f] = eng

    segments: list[tuple[BeatRenderEngine, int, int]] = []
    cur_eng: BeatRenderEngine = frame_engines.get(start_frame, "eevee_raytraced")
    seg_start = start_frame
    for f in range(start_frame + 1, end_frame + 1):
        eng = frame_engines.get(f, "eevee_raytraced")
        if eng != cur_eng:
            segments.append((cur_eng, seg_start, f - 1))
            cur_eng = eng
            seg_start = f
    segments.append((cur_eng, seg_start, end_frame))
    return segments


def resolve_word_anchors(
    words: list[dict[str, Any]] | tuple[WordCaptionSpec, ...],
    anchor_expr: str,
    warn_fn: Any | None = None,
) -> float:
    """Resolve '@T(word#N)' or '@T(word#N+0.2)' to seconds with duplicate-word warnings."""
    m = re.match(r"^\s*(?:@T\()?([^)#+\-\s]+)(?:#(\d+))?([+-]\d+(?:\.\d+)?)?\)?\s*$", anchor_expr)
    if not m:
        raise ValueError(f"Invalid word anchor expression: {anchor_expr!r}")
    target = re.sub(r"[^a-z0-9']+", "", m.group(1).lower())
    occ_idx = int(m.group(2)) if m.group(2) is not None else None
    offset = float(m.group(3)) if m.group(3) is not None else 0.0

    matches: list[tuple[int, float, str]] = []
    for i, item in enumerate(words):
        if isinstance(item, WordCaptionSpec):
            w_txt, s_sec = item.word, item.start_sec
        else:
            w_txt = str(item.get("word", item.get("w", "")))
            s_sec = float(item.get("start_sec", item.get("s", 0.0)))
        norm = re.sub(r"[^a-z0-9']+", "", w_txt.lower())
        if norm == target:
            matches.append((i, s_sec, w_txt))

    if not matches:
        raise ValueError(f"Word anchor {anchor_expr!r} matched 0 words")

    if occ_idx is None:
        if len(matches) > 1:
            msg = (
                f"WARN: anchor {anchor_expr!r} matches {len(matches)} occurrences "
                f"({[round(t, 2) for _, t, _ in matches]}); defaulting to #1"
            )
            if warn_fn is not None:
                warn_fn(msg)
            else:
                print(msg)
        chosen_idx = 0
    else:
        if occ_idx < 1 or occ_idx > len(matches):
            raise ValueError(
                f"Word anchor {anchor_expr!r} requested #{occ_idx}, only {len(matches)} occurrence(s) found"
            )
        chosen_idx = occ_idx - 1

    match_pos, match_t, _ = matches[chosen_idx]
    lo = max(0, match_pos - 2)
    hi = min(len(words), match_pos + 3)
    ctx_tokens = [
        (w.word if isinstance(w, WordCaptionSpec) else str(w.get("word", w.get("w", ""))))
        for w in words[lo:hi]
    ]
    ctx = " ".join(ctx_tokens)
    if warn_fn is None:
        print(f"ANCHOR {anchor_expr} -> {match_t + offset:.3f}s (context: '...{ctx}...')")
    return max(0.0, match_t + offset)


def _build_fallback_word_captions(storyboard: StoryboardSpec) -> list[WordCaptionSpec]:
    """Split beat captions evenly across each beat window when explicit word timings aren't provided."""
    out: list[WordCaptionSpec] = []
    for beat in storyboard.beats:
        tokens = [tok.strip().rstrip(".,;") for tok in beat.caption.split() if tok.strip()]
        if not tokens:
            continue
        span = max(0.05, beat.end_sec - beat.start_sec)
        step = span / len(tokens)
        for i, tok in enumerate(tokens):
            t0 = beat.start_sec + i * step
            t1 = beat.start_sec + (i + 1) * step
            out.append(WordCaptionSpec(word=tok, start_sec=t0, end_sec=max(t0 + 0.04, t1)))
    return out


def export_ass(
    storyboard: StoryboardSpec,
    out_path: str | pathlib.Path,
    aspect: AspectPreset | None = None,
    caption_preset: CaptionPreset | None = None,
    word_captions: tuple[WordCaptionSpec, ...] | list[WordCaptionSpec] | None = None,
) -> pathlib.Path:
    """Export beat captions (or single-word kinetic yellow pops) as a styled .ass file."""
    active_aspect = aspect or storyboard.aspect
    active_preset = caption_preset or storyboard.caption_preset
    res_x, res_y = resolve_aspect_dimensions(active_aspect)
    margin_v = 320 if active_aspect == "9:16" else 68
    is_word_pop = active_preset == "roblox_word_pop"

    if active_preset == "ps2_pixel":
        font_name = "Consolas"
        font_size = 38 if active_aspect == "9:16" else 32
        outline = 3
        shadow = 1
        primary_col = "&H00FFFFFF"
        margin_v = 320 if active_aspect == "9:16" else 68
    elif active_preset == "roblox_cinematic":
        font_name = "Arial Black"
        font_size = 62 if active_aspect == "9:16" else 48
        outline = 6
        shadow = 2
        primary_col = "&H00FFFFFF"
        margin_v = 300 if active_aspect == "9:16" else 70
    elif is_word_pop:
        font_name = "Arial Black"
        font_size = 116 if active_aspect == "9:16" else 76
        outline = 10 if active_aspect == "9:16" else 7
        shadow = 3 if active_aspect == "9:16" else 2
        # Vibrant viral yellow (#FFD82B in BGR ASS hex)
        primary_col = "&H002BD8FF"
        margin_v = 540 if active_aspect == "9:16" else 120
    else:
        font_name = "Segoe UI"
        font_size = 56 if active_aspect == "9:16" else 44
        outline = 4
        shadow = 2
        primary_col = "&H00FFFFFF"

    header = (
        "[Script Info]\n"
        f"Title: {storyboard.title}\n"
        "ScriptType: v4.00+\n"
        f"PlayResX: {res_x}\n"
        f"PlayResY: {res_y}\n"
        "WrapStyle: 2\n"
        "ScaledBorderAndShadow: yes\n\n"
        "[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
        "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
        "Alignment, MarginL, MarginR, MarginV, Encoding\n"
        f"Style: Default,{font_name},{font_size},{primary_col},&H0038D4FF,&H00101014,&H80000000,"
        f"-1,0,0,0,100,100,0,0,1,{outline},{shadow},2,48,48,{margin_v},1\n\n"
        "[Events]\n"
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    )
    lines = [header]
    if is_word_pop:
        items = list(word_captions if word_captions is not None else storyboard.word_captions)
        if not items:
            items = _build_fallback_word_captions(storyboard)
        for idx_w, wc in enumerate(items):
            clean_word = _escape_ass_text(wc.word.strip().rstrip(".,;"))
            if not clean_word:
                continue
            start_s = wc.start_sec
            end_s = wc.end_sec
            if idx_w + 1 < len(items):
                next_start = items[idx_w + 1].start_sec
                if end_s >= next_start - 0.01:
                    end_s = max(start_s + 0.04, next_start - 0.01)
            wrapped_word, fit_scale = _fit_caption_text(clean_word, font_size, max_chars_single=12)
            base_pct = int(round(86 * fit_scale))
            peak_pct = int(round(116 * fit_scale))
            settle_pct = int(round(100 * fit_scale))
            color_tag = ""
            if wc.emphasis == "danger":
                color_tag = r"\1c&H003B3BFF&"
            elif wc.emphasis == "reveal":
                color_tag = r"\1c&H00FFFFE8&"
            pop_tag = (
                r"{\an2" + color_tag + f"\\fscx{base_pct}\\fscy{base_pct}"
                f"\\t(0,55,\\fscx{peak_pct}\\fscy{peak_pct})\\t(55,115,\\fscx{settle_pct}\\fscy{settle_pct})"
                + "}"
            )
            lines.append(
                f"Dialogue: 0,{_format_ass_timestamp(start_s)},{_format_ass_timestamp(end_s)},"
                f"Default,,0,0,0,,{pop_tag}{wrapped_word}"
            )
    else:
        for beat in storyboard.beats:
            text = _clean_ass_caption(beat.caption)
            if not text:
                continue
            lines.append(
                f"Dialogue: 0,{_format_ass_timestamp(beat.start_sec)},{_format_ass_timestamp(beat.end_sec)},"
                f"Default,,0,0,0,,{text}"
            )

    dest = pathlib.Path(out_path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return dest


def build_ots_cut(
    foreground_pos: tuple[float, float, float],
    subject_pos: tuple[float, float, float],
    shoulder_side: float = 1.0,
    shoulder_back: float = 0.68,
    shoulder_offset: float = 0.36,
    eye_height: float = 1.24,
    lens_mm: float = 42.0,
) -> CameraCutSpec:
    """Compute an Over-The-Shoulder (OTS) camera cut looking past a foreground speaker toward the listener."""
    dx = subject_pos[0] - foreground_pos[0]
    dy = subject_pos[1] - foreground_pos[1]
    norm = max(1e-4, (dx * dx + dy * dy) ** 0.5)
    fx, fy = dx / norm, dy / norm
    rx, ry = fy * shoulder_side, -fx * shoulder_side
    cam_loc = (
        round(foreground_pos[0] - fx * shoulder_back + rx * shoulder_offset, 3),
        round(foreground_pos[1] - fy * shoulder_back + ry * shoulder_offset, 3),
        round(foreground_pos[2] + eye_height + 0.08, 3),
    )
    target = (
        round(subject_pos[0], 3),
        round(subject_pos[1], 3),
        round(subject_pos[2] + eye_height, 3),
    )
    return CameraCutSpec(location=cam_loc, target=target, lens_mm=lens_mm)


def build_closeup_cut(
    subject_pos: tuple[float, float, float],
    look_from_dir: tuple[float, float] = (0.0, -1.0),
    dist: float = 0.92,
    head_height: float = 1.28,
    lens_mm: float = 52.0,
) -> CameraCutSpec:
    """Compute a tight reaction close-up on a character's face/upper shoulders."""
    lx, ly = look_from_dir
    norm = max(1e-4, (lx * lx + ly * ly) ** 0.5)
    nx, ny = lx / norm, ly / norm
    cam_loc = (
        round(subject_pos[0] + nx * dist, 3),
        round(subject_pos[1] + ny * dist, 3),
        round(subject_pos[2] + head_height + 0.02, 3),
    )
    target = (round(subject_pos[0], 3), round(subject_pos[1], 3), round(subject_pos[2] + head_height, 3))
    return CameraCutSpec(location=cam_loc, target=target, lens_mm=lens_mm)


def build_overhead_cut(
    center_pos: tuple[float, float, float],
    height: float = 2.65,
    offset_xy: tuple[float, float] = (0.55, -0.85),
    lens_mm: float = 30.0,
) -> CameraCutSpec:
    """Compute a high-angle / top-down dramatic drop shot looking down at the scene center."""
    cam_loc = (
        round(center_pos[0] + offset_xy[0], 3),
        round(center_pos[1] + offset_xy[1], 3),
        round(center_pos[2] + height, 3),
    )
    return CameraCutSpec(location=cam_loc, target=center_pos, lens_mm=lens_mm)


def _set_keyframe_interpolation(obj: Any, data_path: str, frame: int, interp: str) -> None:
    """Delegate keyframe interpolation to the unified bpy_materials helper."""
    from .bpy_materials import set_action_interpolation

    set_action_interpolation(obj, data_path, interp, frame=frame)


def apply_collection_location_switches(storyboard: StoryboardSpec, bpy_module: Any | None = None) -> None:
    """Toggle `COL_<location_set>` collections via CONSTANT keyframes for multi-location stories."""
    sets = sorted({b.location_set for b in storyboard.beats if b.location_set})
    if not sets:
        return
    if bpy_module is None:
        import bpy as bpy_module  # type: ignore[no-redef]
    from .bpy_materials import set_action_interpolation

    fps = storyboard.fps
    for set_name in sets:
        col = bpy_module.data.collections.get(f"COL_{set_name}")
        if col is None:
            continue
        last_hidden: bool | None = None
        for beat in storyboard.beats:
            hidden = beat.location_set != set_name
            f = beat.start_frame(fps)
            if hidden != last_hidden:
                col.hide_render = hidden
                col.hide_viewport = hidden
                col.keyframe_insert(data_path="hide_render", frame=f)
                col.keyframe_insert(data_path="hide_viewport", frame=f)
                last_hidden = hidden
        set_action_interpolation(col, ("hide_render", "hide_viewport"), "CONSTANT")


def apply_storyboard_timeline(
    camera_obj: Any,
    target_obj: Any,
    storyboard: StoryboardSpec,
    objects_by_name: dict[str, Any] | None = None,
) -> None:
    """Key camera cuts, easing, handheld drift, and overshoot prop cues onto Blender objects."""
    fps = storyboard.fps
    lookup = objects_by_name or {}
    prop_hidden_state: dict[str, bool] = {}

    for beat_idx, beat in enumerate(storyboard.beats):
        f_start = beat.start_frame(fps)
        f_end = beat.end_frame(fps)
        has_next = beat_idx + 1 < len(storyboard.beats)
        hold_end = max(f_start, f_end - 1) if has_next else f_end

        cam = beat.camera
        end_loc = cam.end_location or cam.location
        end_tgt = cam.end_target or cam.target
        end_lens = cam.end_lens_mm if cam.end_lens_mm is not None else cam.lens_mm
        is_moving = (end_loc != cam.location) or (abs(end_lens - cam.lens_mm) > 1e-4)
        is_panning = end_tgt != cam.target
        has_handheld = cam.handheld_noise > 0.0 and hold_end > f_start
        has_shake = cam.shake_intensity > 0.0 and hold_end > f_start

        camera_obj.location = cam.location
        camera_obj.keyframe_insert(data_path="location", frame=f_start)
        camera_obj.data.lens = cam.lens_mm
        camera_obj.data.keyframe_insert(data_path="lens", frame=f_start)
        target_obj.location = cam.target
        target_obj.keyframe_insert(data_path="location", frame=f_start)

        if is_panning and hold_end > f_start:
            _set_keyframe_interpolation(target_obj, "location", f_start, cam.easing)
            target_obj.location = end_tgt
            target_obj.keyframe_insert(data_path="location", frame=hold_end)
            _set_keyframe_interpolation(target_obj, "location", hold_end, cam.easing)
        else:
            _set_keyframe_interpolation(target_obj, "location", f_start, "CONSTANT")
            if hold_end > f_start:
                target_obj.keyframe_insert(data_path="location", frame=hold_end)
                _set_keyframe_interpolation(target_obj, "location", hold_end, "CONSTANT")

        if (is_moving or has_handheld or has_shake) and hold_end > f_start:
            loc_interp = cam.easing if is_moving else "BEZIER"
            lens_interp = cam.easing if is_moving else "CONSTANT"
            _set_keyframe_interpolation(camera_obj, "location", f_start, loc_interp)
            _set_keyframe_interpolation(camera_obj.data, "lens", f_start, lens_interp)
            if has_handheld or has_shake:
                step = 2 if has_shake else max(3, fps // 6)
                for mid_f in range(f_start + step, hold_end, step):
                    frac = (mid_f - f_start) / float(hold_end - f_start) if is_moving else 0.0
                    bx = cam.location[0] + (end_loc[0] - cam.location[0]) * frac
                    by = cam.location[1] + (end_loc[1] - cam.location[1]) * frac
                    bz = cam.location[2] + (end_loc[2] - cam.location[2]) * frac
                    nx = math.sin(mid_f * 0.43 + beat_idx) * cam.handheld_noise
                    ny = math.cos(mid_f * 0.37 + beat_idx) * cam.handheld_noise * 0.7
                    nz = math.sin(mid_f * 0.59 + 1.3 * beat_idx) * cam.handheld_noise * 0.6
                    if has_shake:
                        # Eiserloh trauma^2 quadratic decay for crisp filmic impacts
                        decay = max(0.0, 1.0 - frac) ** 2
                        nx += math.sin(mid_f * 2.17 + beat_idx) * cam.shake_intensity * decay
                        ny += math.cos(mid_f * 1.93 + beat_idx) * cam.shake_intensity * 0.45 * decay
                        nz += math.sin(mid_f * 2.71 + 0.7 * beat_idx) * cam.shake_intensity * 0.85 * decay
                    camera_obj.location = (bx + nx, by + ny, bz + nz)
                    camera_obj.keyframe_insert(data_path="location", frame=mid_f)
                    _set_keyframe_interpolation(camera_obj, "location", mid_f, "LINEAR" if has_shake else "BEZIER")
            camera_obj.location = end_loc
            camera_obj.keyframe_insert(data_path="location", frame=hold_end)
            camera_obj.data.lens = end_lens
            camera_obj.data.keyframe_insert(data_path="lens", frame=hold_end)
            _set_keyframe_interpolation(camera_obj, "location", hold_end, loc_interp)
            _set_keyframe_interpolation(camera_obj.data, "lens", hold_end, lens_interp)
        else:
            _set_keyframe_interpolation(camera_obj, "location", f_start, "CONSTANT")
            _set_keyframe_interpolation(camera_obj.data, "lens", f_start, "CONSTANT")
            if hold_end > f_start:
                camera_obj.keyframe_insert(data_path="location", frame=hold_end)
                camera_obj.data.keyframe_insert(data_path="lens", frame=hold_end)
                _set_keyframe_interpolation(camera_obj, "location", hold_end, "CONSTANT")
                _set_keyframe_interpolation(camera_obj.data, "lens", hold_end, "CONSTANT")

        for cue in beat.prop_cues:
            obj = lookup.get(cue.name)
            if obj is None:
                continue
            cue_frame = max(1, int(round((beat.start_sec + cue.at_offset_sec) * fps)) + 1)
            dur_frames = max(4, int(round(cue.duration_sec * fps)))
            base_scale = tuple(obj.scale)

            if cue.action == "hide":
                obj.hide_render = True
                obj.hide_viewport = True
                obj.keyframe_insert(data_path="hide_render", frame=cue_frame)
                obj.keyframe_insert(data_path="hide_viewport", frame=cue_frame)
                prop_hidden_state[cue.name] = True
            elif cue.action == "show":
                if cue_frame > 1 and cue.name not in prop_hidden_state:
                    obj.hide_render = True
                    obj.hide_viewport = True
                    obj.keyframe_insert(data_path="hide_render", frame=1)
                    obj.keyframe_insert(data_path="hide_viewport", frame=1)
                obj.hide_render = False
                obj.hide_viewport = False
                obj.keyframe_insert(data_path="hide_render", frame=cue_frame)
                obj.keyframe_insert(data_path="hide_viewport", frame=cue_frame)
                prop_hidden_state[cue.name] = False
            elif cue.action == "pop_in":
                if cue_frame > 1 and cue.name not in prop_hidden_state:
                    obj.hide_render = True
                    obj.hide_viewport = True
                    obj.keyframe_insert(data_path="hide_render", frame=1)
                    obj.keyframe_insert(data_path="hide_viewport", frame=1)
                obj.hide_render = False
                obj.hide_viewport = False
                obj.keyframe_insert(data_path="hide_render", frame=cue_frame)
                obj.keyframe_insert(data_path="hide_viewport", frame=cue_frame)
                prop_hidden_state[cue.name] = False

                f_over = cue_frame + max(1, (dur_frames * 45) // 100)
                f_under = max(f_over + 1, cue_frame + max(2, (dur_frames * 75) // 100))
                f_settle = max(f_under + 1, cue_frame + dur_frames)

                obj.scale = (0.01, 0.01, 0.01)
                obj.keyframe_insert(data_path="scale", frame=cue_frame)
                obj.scale = (base_scale[0] * 1.14, base_scale[1] * 1.14, base_scale[2] * 1.14)
                obj.keyframe_insert(data_path="scale", frame=f_over)
                obj.scale = (base_scale[0] * 0.96, base_scale[1] * 0.96, base_scale[2] * 0.96)
                obj.keyframe_insert(data_path="scale", frame=f_under)
                obj.scale = base_scale
                obj.keyframe_insert(data_path="scale", frame=f_settle)
