"""Pre-render 9:16/16:9 composition & directing framing audit (zero pixel rendering)."""

from __future__ import annotations

import json
import math
import pathlib
from typing import Any

from .config import AspectPreset, resolve_aspect_dimensions
from .timeline import BeatSpec, StoryboardSpec

# TikTok / Shorts common safe box in 1080x1920 pixel coordinates
SAFE_BOX_9X16 = (120, 900, 240, 1260)  # (x_min, x_max, y_min, y_max)


def classify_head_shot_size(head_height_frac: float) -> str:
    """Classify shot scale by projected head height fraction of frame height."""
    if head_height_frac >= 0.30:
        return "CU"
    if head_height_frac >= 0.18:
        return "MCU"
    if head_height_frac >= 0.10:
        return "MS"
    if head_height_frac >= 0.05:
        return "FS"
    return "WS"


def check_safe_box(px_x: float, px_y: float, aspect: AspectPreset = "9:16") -> bool:
    """Check whether a projected head center (top-down pixel coords) lies inside the safe area."""
    if aspect == "9:16":
        x_min, x_max, y_min, y_max = SAFE_BOX_9X16
        return x_min <= px_x <= x_max and y_min <= px_y <= y_max
    w, h = resolve_aspect_dimensions(aspect)
    return 0.08 * w <= px_x <= 0.92 * w and 0.08 * h <= px_y <= 0.85 * h


def _angle_deg_between_vectors(a: tuple[float, float, float], b: tuple[float, float, float]) -> float:
    dot = a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
    na = math.sqrt(max(1e-12, a[0] * a[0] + a[1] * a[1] + a[2] * a[2]))
    nb = math.sqrt(max(1e-12, b[0] * b[0] + b[1] * b[1] + b[2] * b[2]))
    return math.degrees(math.acos(max(-1.0, min(1.0, dot / (na * nb)))))


def audit_beat_transitions(beats: tuple[BeatSpec, ...] | list[BeatSpec], fps: int) -> dict[str, Any]:
    """Pure-Python checks for <30 deg jump cuts, 180-deg axis flips, and short punchline holds."""
    jump_cuts: list[dict[str, Any]] = []
    axis_flips: list[dict[str, Any]] = []
    warnings: list[str] = []

    if len(beats) >= 2:
        # Establish rough scene axis from first beat vector if possible
        ref_a = beats[0].camera.target
        ref_b = (ref_a[0] + 1.0, ref_a[1], ref_a[2])
        line_dx, line_dy = ref_b[0] - ref_a[0], ref_b[1] - ref_a[1]
        prev_side: float | None = None

        for i in range(len(beats)):
            cur = beats[i]
            cur_cam = cur.camera
            # 180-deg sign check across XY action plane
            cx, cy = cur_cam.location[0] - ref_a[0], cur_cam.location[1] - ref_a[1]
            cross_z = line_dx * cy - line_dy * cx
            side = 1.0 if cross_z > 0.05 else (-1.0 if cross_z < -0.05 else 0.0)
            if prev_side is not None and side != 0.0 and prev_side != 0.0 and side != prev_side:
                axis_flips.append({"from_beat": beats[i - 1].beat_id, "to_beat": cur.beat_id})
            if side != 0.0:
                prev_side = side

            if i == 0:
                continue
            prev = beats[i - 1]
            vp = (
                prev.camera.location[0] - prev.camera.target[0],
                prev.camera.location[1] - prev.camera.target[1],
                prev.camera.location[2] - prev.camera.target[2],
            )
            vc = (
                cur_cam.location[0] - cur_cam.target[0],
                cur_cam.location[1] - cur_cam.target[1],
                cur_cam.location[2] - cur_cam.target[2],
            )
            ang = _angle_deg_between_vectors(vp, vc)
            dist_p = max(1e-3, math.sqrt(vp[0] ** 2 + vp[1] ** 2 + vp[2] ** 2))
            dist_c = max(1e-3, math.sqrt(vc[0] ** 2 + vc[1] ** 2 + vc[2] ** 2))
            lens_ratio = max(cur_cam.lens_mm / prev.camera.lens_mm, prev.camera.lens_mm / cur_cam.lens_mm)
            size_ratio = max(dist_p / dist_c, dist_c / dist_p) * lens_ratio
            if ang < 30.0 and size_ratio < 1.5:
                jump_cuts.append(
                    {
                        "from_beat": prev.beat_id,
                        "to_beat": cur.beat_id,
                        "angle_deg": round(ang, 1),
                        "size_ratio": round(size_ratio, 2),
                    }
                )

    final_hold_frames = beats[-1].end_frame(fps) - beats[-1].start_frame(fps) + 1 if beats else 0
    final_hold_ok = final_hold_frames >= 30
    if not final_hold_ok:
        warnings.append(f"final_hold_too_short ({final_hold_frames}f < 30f)")
    if jump_cuts:
        warnings.append(f"{len(jump_cuts)} potential <30deg jump cut(s)")
    if axis_flips:
        warnings.append(f"{len(axis_flips)} potential 180deg axis flip(s)")

    return {
        "jump_cuts": jump_cuts,
        "axis_flips": axis_flips,
        "final_hold_frames": final_hold_frames,
        "final_hold_ok": final_hold_ok,
        "warnings": warnings,
    }


def evaluate_framing_verdict(
    samples: list[dict[str, Any]],
    transition_report: dict[str, Any],
    multi_char_scene: bool = True,
) -> tuple[str, list[str], list[str]]:
    """Compute PASS / WARN / FAIL verdict from sampled composition metrics."""
    warnings: list[str] = list(transition_report.get("warnings", ()))
    failures: list[str] = []
    if not samples:
        return "WARN", warnings + ["no_samples_collected"], failures

    total = len(samples)
    multi_share = sum(1 for s in samples if s["people_in_frame"] >= 2) / total
    cu_mcu_share = sum(1 for s in samples if s["shot_size"] in ("CU", "MCU")) / total
    safe_violations = sum(1 for s in samples if s["safe_box_violation"])

    if multi_char_scene and multi_share < 0.40:
        warnings.append(f"multi_char_share {multi_share:.0%} < 40%")
    if cu_mcu_share > 0.30:
        failures.append(f"cu_mcu_share {cu_mcu_share:.0%} > 30%")
    elif cu_mcu_share > 0.20:
        warnings.append(f"cu_mcu_share {cu_mcu_share:.0%} > 20%")
    if safe_violations > max(2, int(total * 0.25)):
        warnings.append(f"safe_box_violations {safe_violations}/{total}")

    if failures:
        verdict = "FAIL"
    elif warnings:
        verdict = "WARN"
    else:
        verdict = "PASS"
    return verdict, warnings, failures


def _is_volume_only_object(obj: Any) -> bool:
    """Detect fog/haze domain meshes that should be ignored by occlusion raycasts."""
    name = getattr(obj, "name", "")
    if any(tok in name for tok in ("VolFog", "HazeDomain", "VolumetricDomain")):
        return True
    if getattr(obj, "type", None) != "MESH":
        return False
    mats = getattr(getattr(obj, "data", None), "materials", None) or ()
    for mat in mats:
        if mat is None or not getattr(mat, "use_nodes", False) or getattr(mat, "node_tree", None) is None:
            continue
        for node in mat.node_tree.nodes:
            if node.type == "OUTPUT_MATERIAL":
                surf = node.inputs.get("Surface")
                vol = node.inputs.get("Volume")
                if vol is not None and vol.is_linked and (surf is None or not surf.is_linked):
                    return True
    return False


def _root_object(obj: Any) -> Any:
    """Walk parent chain to the top-level character/assembly root object."""
    cur = obj
    seen: set[int] = set()
    while cur is not None and id(cur) not in seen:
        seen.add(id(cur))
        parent = getattr(cur, "parent", None)
        if parent is None:
            return cur
        cur = parent
    return cur


def select_focal_head(visible_heads: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Prefer the largest visible non-NPC hero head, falling back to largest visible head."""
    if not visible_heads:
        return None
    heroes = [h for h in visible_heads if not str(h.get("name", "")).startswith("TownNPC_")]
    pool = heroes if heroes else visible_heads
    return max(pool, key=lambda item: item["head_frac"])


def run_framing_audit(
    scene: Any,
    camera_obj: Any,
    storyboard: StoryboardSpec,
    out_json: str | pathlib.Path,
    sample_step_sec: float = 0.5,
    head_height_m: float = 0.34,
) -> dict[str, Any]:
    """Sample built Blender scene every 0.5s (no pixel rendering) and write framing_audit.json."""
    import bpy
    from bpy_extras.object_utils import world_to_camera_view
    from mathutils import Vector

    res_x, res_y = resolve_aspect_dimensions(storyboard.aspect)
    fps = storyboard.fps
    step_frames = max(1, int(round(sample_step_sec * fps)))
    frame_start = storyboard.beats[0].start_frame(fps)
    frame_end = storyboard.total_frames
    clip_start = float(getattr(getattr(camera_obj, "data", None), "clip_start", 0.1))

    # Discover character head pivots automatically (supports R6/R15 & procedural rigs)
    head_pivots = [
        obj
        for obj in scene.objects
        if getattr(obj, "type", None) == "EMPTY" and obj.name.endswith("_HeadPivot")
    ]
    vol_objects = [obj for obj in scene.objects if _is_volume_only_object(obj)]
    multi_char_scene = len([hp for hp in head_pivots if not hp.name.startswith("TownNPC_")]) >= 2 or len(head_pivots) >= 2
    orig_frame = scene.frame_current

    samples: list[dict[str, Any]] = []
    saved_vol_hide: list[tuple[Any, bool]] = [(obj, bool(obj.hide_viewport)) for obj in vol_objects]
    try:
        for obj in vol_objects:
            obj.hide_viewport = True

        for f in range(frame_start, frame_end + 1, step_frames):
            scene.frame_set(f)
            bpy.context.view_layer.update()
            depsgraph = bpy.context.evaluated_depsgraph_get()
            cam_origin = camera_obj.matrix_world.translation

            visible_heads: list[dict[str, Any]] = []
            occluded_heads: list[str] = []
            for hp in head_pivots:
                if getattr(hp, "hide_render", False):
                    continue
                head_root = _root_object(hp)
                head_base = hp.matrix_world.translation
                head_top = head_base + Vector((0.0, 0.0, head_height_m))
                head_mid = head_base + Vector((0.0, 0.0, head_height_m * 0.5))

                ndc_bot = world_to_camera_view(scene, camera_obj, head_base)
                ndc_top = world_to_camera_view(scene, camera_obj, head_top)
                ndc = world_to_camera_view(scene, camera_obj, head_mid)
                if ndc.z <= clip_start:
                    continue
                if not (0.0 <= ndc.x <= 1.0 and 0.0 <= ndc.y <= 1.0):
                    continue

                # Raycast occlusion check (ignoring volume fog domains & same-character self-hits)
                to_head = head_mid - cam_origin
                dist = to_head.length
                if dist > clip_start + 1e-3:
                    hit, _loc, _norm, _idx, hit_obj, _mat = scene.ray_cast(
                        depsgraph, cam_origin, to_head / dist, distance=dist * 0.96
                    )
                    if hit and hit_obj is not None and _root_object(hit_obj) != head_root:
                        occluded_heads.append(hp.name)
                        continue

                px_x = ndc.x * res_x
                px_y = (1.0 - ndc.y) * res_y  # top-down pixel coordinates
                head_frac = abs(ndc_top.y - ndc_bot.y)
                visible_heads.append(
                    {
                        "name": hp.name,
                        "px_x": round(px_x, 1),
                        "px_y": round(px_y, 1),
                        "head_frac": round(head_frac, 4),
                        "in_safe_box": check_safe_box(px_x, px_y, aspect=storyboard.aspect),
                    }
                )

            count = len(visible_heads)
            focal = select_focal_head(visible_heads)
            if focal is not None:
                shot_size = classify_head_shot_size(focal["head_frac"])
                safe_violation = not focal["in_safe_box"]
                big_frac = focal["head_frac"]
                big_xy = [focal["px_x"], focal["px_y"]]
                focal_name = focal["name"]
            else:
                shot_size = "NONE"
                safe_violation = False
                big_frac = 0.0
                big_xy = None
                focal_name = None

            samples.append(
                {
                    "frame": f,
                    "time_sec": round((f - 1) / float(fps), 2),
                    "people_in_frame": count,
                    "focal_head": focal_name,
                    "biggest_head_frac": big_frac,
                    "biggest_head_px": big_xy,
                    "shot_size": shot_size,
                    "safe_box_violation": safe_violation,
                    "occluded_heads": occluded_heads,
                }
            )
    finally:
        for obj, prev_hide in saved_vol_hide:
            obj.hide_viewport = prev_hide
        scene.frame_set(orig_frame)
        bpy.context.view_layer.update()
    total = max(1, len(samples))
    count_0 = sum(1 for s in samples if s["people_in_frame"] == 0)
    count_1 = sum(1 for s in samples if s["people_in_frame"] == 1)
    count_2p = sum(1 for s in samples if s["people_in_frame"] >= 2)
    shot_counts: dict[str, int] = {}
    for s in samples:
        sz = s["shot_size"]
        shot_counts[sz] = shot_counts.get(sz, 0) + 1

    transitions = audit_beat_transitions(storyboard.beats, fps=fps)
    verdict, warnings, failures = evaluate_framing_verdict(
        samples, transitions, multi_char_scene=multi_char_scene
    )

    report: dict[str, Any] = {
        "title": storyboard.title,
        "aspect": storyboard.aspect,
        "fps": fps,
        "head_pivots_found": len(head_pivots),
        "sample_count": len(samples),
        "people_counts": {"0": count_0, "1": count_1, "2+": count_2p},
        "multi_char_share": round(count_2p / total, 3),
        "cu_mcu_share": round(
            sum(1 for s in samples if s["shot_size"] in ("CU", "MCU")) / total, 3
        ),
        "shot_size_breakdown": shot_counts,
        "safe_box_violations": sum(1 for s in samples if s["safe_box_violation"]),
        "transitions": transitions,
        "verdict": verdict,
        "warnings": warnings,
        "failures": failures,
        "samples": samples,
    }

    dest = pathlib.Path(out_json)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def print_framing_summary(report: dict[str, Any]) -> None:
    """Print a concise PASS/WARN/FAIL table summarizing framing_audit.json."""
    pc = report["people_counts"]
    print(
        f"FRAMING_AUDIT verdict={report['verdict']} aspect={report['aspect']} "
        f"samples={report['sample_count']} heads={report['head_pivots_found']}"
    )
    print(
        f"  people: 0={pc['0']} 1={pc['1']} 2+={pc['2+']} ({report['multi_char_share']:.0%}) | "
        f"CU+MCU={report['cu_mcu_share']:.0%} | safe_violations={report['safe_box_violations']}"
    )
    print(f"  shot_sizes: {report['shot_size_breakdown']}")
    tr = report["transitions"]
    print(
        f"  transitions: jump_cuts={len(tr['jump_cuts'])} axis_flips={len(tr['axis_flips'])} "
        f"final_hold={tr['final_hold_frames']}f"
    )
    for w in report.get("warnings", ()):
        print(f"  WARN: {w}")
    for fl in report.get("failures", ()):
        print(f"  FAIL: {fl}")
