"""VO-synced multi-beat shot timeline, camera cut scheduler, and .srt/.ass caption exporters."""

from __future__ import annotations

import json
import math
import pathlib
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


@dataclass(frozen=True)
class CameraCutSpec:
    """Per-beat camera framing, easing, handheld drift, and optional intra-beat dolly/zoom."""

    location: tuple[float, float, float]
    target: tuple[float, float, float] = (0.0, 0.0, 1.0)
    lens_mm: float = 35.0
    end_location: tuple[float, float, float] | None = None
    end_lens_mm: float | None = None
    easing: CameraEasing = "BEZIER"
    handheld_noise: float = 0.0

    def __post_init__(self) -> None:
        if self.lens_mm <= 0.0:
            raise ValueError("lens_mm must be positive")
        if self.end_lens_mm is not None and self.end_lens_mm <= 0.0:
            raise ValueError("end_lens_mm must be positive")
        if self.easing not in ("BEZIER", "LINEAR", "CONSTANT"):
            raise ValueError(f"easing must be 'BEZIER', 'LINEAR', or 'CONSTANT', got {self.easing!r}")
        if self.handheld_noise < 0.0:
            raise ValueError("handheld_noise must be >= 0")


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

    def __post_init__(self) -> None:
        if not self.beat_id:
            raise ValueError("beat_id cannot be empty")
        if self.start_sec < 0.0:
            raise ValueError("start_sec must be >= 0")
        if self.end_sec <= self.start_sec:
            raise ValueError(f"Beat {self.beat_id!r}: end_sec must be > start_sec")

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
            path=item["path"],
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
        cam_raw = raw_beat["camera"]
        cam = CameraCutSpec(
            location=_vec3(cam_raw["location"]),
            target=_vec3(cam_raw.get("target"), (0.0, 0.0, 1.0)),
            lens_mm=float(cam_raw.get("lens_mm", 35.0)),
            end_location=_vec3(cam_raw["end_location"]) if cam_raw.get("end_location") is not None else None,
            end_lens_mm=float(cam_raw["end_lens_mm"]) if cam_raw.get("end_lens_mm") is not None else None,
            easing=cam_raw.get("easing", "BEZIER"),
            handheld_noise=float(cam_raw.get("handheld_noise", 0.0)),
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
            )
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


def _clean_ass_caption(raw: str) -> str:
    """Strip trailing commas/periods while keeping question/exclamation marks, and join lines with \\N."""
    parts = [part.strip().rstrip(".,") for part in raw.strip().splitlines() if part.strip()]
    return "\\N".join(parts)


def export_ass(
    storyboard: StoryboardSpec,
    out_path: str | pathlib.Path,
    aspect: AspectPreset | None = None,
    caption_preset: CaptionPreset | None = None,
) -> pathlib.Path:
    """Export beat captions as a crisp styled .ass file with 9:16 and 16:9 safe-zone margins."""
    active_aspect = aspect or storyboard.aspect
    active_preset = caption_preset or storyboard.caption_preset
    res_x, res_y = resolve_aspect_dimensions(active_aspect)
    margin_v = 320 if active_aspect == "9:16" else 68

    if active_preset == "ps2_pixel":
        font_name = "Consolas"
        font_size = 38 if active_aspect == "9:16" else 32
        outline = 3
        shadow = 1
    else:
        font_name = "Segoe UI"
        font_size = 56 if active_aspect == "9:16" else 44
        outline = 4
        shadow = 2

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
        f"Style: Default,{font_name},{font_size},&H00FFFFFF,&H0000FFFF,&H00141414,&H80000000,"
        f"-1,0,0,0,100,100,0,0,1,{outline},{shadow},2,48,48,{margin_v},1\n\n"
        "[Events]\n"
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    )
    lines = [header]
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
    """Set keyframe interpolation safely across Blender 4.x legacy actions and 5.x slotted actions."""
    ad = getattr(obj, "animation_data", None)
    if ad is None or ad.action is None:
        return
    action = ad.action
    fcurves = getattr(action, "fcurves", None)
    if fcurves is None and hasattr(action, "layers"):
        # Blender 5.x layered/slotted action
        for layer in action.layers:
            for strip in getattr(layer, "strips", ()):
                for bag in getattr(strip, "channelbags", ()):
                    for fc in getattr(bag, "fcurves", ()):
                        if fc.data_path == data_path:
                            for kp in fc.keyframe_points:
                                if abs(kp.co.x - frame) < 0.05:
                                    kp.interpolation = interp
        return
    if fcurves is not None:
        for fc in fcurves:
            if fc.data_path == data_path:
                for kp in fc.keyframe_points:
                    if abs(kp.co.x - frame) < 0.05:
                        kp.interpolation = interp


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
        end_lens = cam.end_lens_mm if cam.end_lens_mm is not None else cam.lens_mm
        is_moving = (end_loc != cam.location) or (abs(end_lens - cam.lens_mm) > 1e-4)
        has_handheld = cam.handheld_noise > 0.0 and hold_end > f_start

        camera_obj.location = cam.location
        camera_obj.keyframe_insert(data_path="location", frame=f_start)
        camera_obj.data.lens = cam.lens_mm
        camera_obj.data.keyframe_insert(data_path="lens", frame=f_start)
        target_obj.location = cam.target
        target_obj.keyframe_insert(data_path="location", frame=f_start)

        _set_keyframe_interpolation(target_obj, "location", f_start, "CONSTANT")

        if (is_moving or has_handheld) and hold_end > f_start:
            loc_interp = cam.easing if is_moving else "BEZIER"
            lens_interp = cam.easing if is_moving else "CONSTANT"
            _set_keyframe_interpolation(camera_obj, "location", f_start, loc_interp)
            _set_keyframe_interpolation(camera_obj.data, "lens", f_start, lens_interp)
            if has_handheld:
                step = max(3, fps // 6)
                for mid_f in range(f_start + step, hold_end, step):
                    frac = (mid_f - f_start) / float(hold_end - f_start) if is_moving else 0.0
                    bx = cam.location[0] + (end_loc[0] - cam.location[0]) * frac
                    by = cam.location[1] + (end_loc[1] - cam.location[1]) * frac
                    bz = cam.location[2] + (end_loc[2] - cam.location[2]) * frac
                    nx = math.sin(mid_f * 0.43 + beat_idx) * cam.handheld_noise
                    ny = math.cos(mid_f * 0.37 + beat_idx) * cam.handheld_noise * 0.7
                    nz = math.sin(mid_f * 0.59 + 1.3 * beat_idx) * cam.handheld_noise * 0.6
                    camera_obj.location = (bx + nx, by + ny, bz + nz)
                    camera_obj.keyframe_insert(data_path="location", frame=mid_f)
                    _set_keyframe_interpolation(camera_obj, "location", mid_f, "BEZIER")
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
