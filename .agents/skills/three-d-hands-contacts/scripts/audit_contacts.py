"""Audit sampled contact points. No geometry is computed here; stdlib only."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import sys


class InputError(ValueError):
    """The track cannot be interpreted safely."""


def number(value, name, minimum=None, maximum=None):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise InputError(f"{name}: expected a finite number")
    try:
        result = float(value)
    except (ValueError, OverflowError) as exc:
        raise InputError(f"{name}: number outside supported range") from exc
    if not math.isfinite(result):
        raise InputError(f"{name}: expected a finite number")
    if minimum is not None and result < minimum:
        raise InputError(f"{name}: must be >= {minimum}")
    if maximum is not None and result > maximum:
        raise InputError(f"{name}: must be <= {maximum}")
    return result


def vector(value, name):
    if not isinstance(value, list) or len(value) != 3:
        raise InputError(f"{name}: expected a list of three numbers")
    return tuple(number(x, f"{name}[{i}]") for i, x in enumerate(value))


def unit(value, name):
    v = vector(value, name)
    length = math.hypot(*v)
    if not math.isfinite(length) or length <= 1e-12:
        raise InputError(f"{name}: degenerate direction")
    return tuple(x / length for x in v)


def audit(track):
    if not isinstance(track, dict):
        raise InputError("root: expected object")
    if type(track.get('schema_version')) is not int or track['schema_version'] != 1:
        raise InputError("schema_version: expected integer 1")
    if track.get('units') != 'm':
        raise InputError("units: export world coordinates in meters ('m')")
    fps = number(track.get('fps'), 'fps', minimum=1e-12)
    pos_tol = number(track.get('position_tolerance'), 'position_tolerance', minimum=0)
    angle_tol = number(track.get('angle_tolerance_degrees'), 'angle_tolerance_degrees', minimum=0, maximum=180)
    pen_tol = number(track.get('penetration_tolerance'), 'penetration_tolerance', minimum=0)
    required = track.get('require_clearance')
    if type(required) is not bool:
        raise InputError("require_clearance: expected an explicit boolean")
    samples = track.get('samples')
    if not isinstance(samples, list) or not samples:
        raise InputError("samples: expected a nonempty list")

    findings, evaluated = [], []
    previous_frame = None
    last_active_frame = None
    current_contact = None
    previous_was_active = False
    contact_segments = []
    active_count = clearance_count = 0
    max_distance = max_angle = 0.0
    minimum_clearance = None
    largest_active_step = None
    contact_ids = set()
    all_frames = []
    for i, sample in enumerate(samples):
        label = f"samples[{i}]"
        if not isinstance(sample, dict):
            raise InputError(f"{label}: expected object")
        frame = number(sample.get('frame'), label + '.frame')
        if previous_frame is not None and frame <= previous_frame:
            raise InputError(f"{label}.frame: frames must be strictly increasing for one track")
        previous_frame = frame
        all_frames.append(frame)
        active = sample.get('active')
        if type(active) is not bool:
            raise InputError(f"{label}.active: expected boolean")
        if not active:
            previous_was_active = False
            current_contact = None
            last_active_frame = None
            continue
        active_count += 1
        contact_id = sample.get('contact_id')
        if not isinstance(contact_id, str) or not contact_id.strip():
            raise InputError(f"{label}.contact_id: expected nonempty string")
        contact_ids.add(contact_id)
        if not previous_was_active or current_contact != contact_id:
            contact_segments.append({'contact_id': contact_id, 'start_frame': frame, 'end_frame': frame, 'samples': 0})
            last_active_frame = None
        segment = contact_segments[-1]
        segment['end_frame'] = frame
        segment['samples'] += 1
        if last_active_frame is not None:
            step = frame - last_active_frame
            largest_active_step = step if largest_active_step is None else max(largest_active_step, step)
        last_active_frame = frame
        current_contact = contact_id
        previous_was_active = True
        point = vector(sample.get('point'), label + '.point')
        anchor = vector(sample.get('anchor'), label + '.anchor')
        normal = unit(sample.get('normal'), label + '.normal')
        expected = unit(sample.get('expected_normal'), label + '.expected_normal')
        delta = tuple(a - b for a, b in zip(point, anchor))
        distance = math.hypot(*delta)
        if not math.isfinite(distance):
            raise InputError(f"{label}: coordinate difference outside supported range")
        dot = max(-1.0, min(1.0, sum(a * b for a, b in zip(normal, expected))))
        angle = math.degrees(math.acos(dot))
        max_distance = max(max_distance, distance)
        max_angle = max(max_angle, angle)
        row = {'frame': frame, 'contact_id': contact_id, 'distance_m': distance, 'angle_degrees': angle}
        if distance > pos_tol:
            findings.append({'kind': 'anchor_distance', 'frame': frame, 'contact_id': contact_id, 'measured': distance, 'limit': pos_tol})
        if angle > angle_tol:
            findings.append({'kind': 'normal_angle', 'frame': frame, 'contact_id': contact_id, 'measured': angle, 'limit': angle_tol})
        if 'min_clearance' not in sample and required:
            raise InputError(f"{label}.min_clearance: required by contract")
        if 'min_clearance' in sample:
            clearance = number(sample['min_clearance'], label + '.min_clearance')
            clearance_count += 1
            minimum_clearance = clearance if minimum_clearance is None else min(minimum_clearance, clearance)
            row['min_clearance_m'] = clearance
            if clearance < -pen_tol:
                findings.append({'kind': 'penetration', 'frame': frame, 'contact_id': contact_id, 'measured': clearance, 'limit': -pen_tol})
        evaluated.append(row)

    status = 'NOT_OBSERVED' if active_count == 0 else ('REVISE' if findings else 'PASS')
    return {
        'schema_version': 1,
        'status': status,
        'scope': 'supplied active samples for one evaluated contact point track',
        'coverage': {
            'samples_total': len(samples), 'samples_active': active_count,
            'clearance_samples': clearance_count, 'contact_ids': sorted(contact_ids),
            'first_frame': all_frames[0], 'last_frame': all_frames[-1],
            'sample_span_seconds': (all_frames[-1] - all_frames[0]) / fps,
            'largest_active_frame_step': largest_active_step,
            'segments': contact_segments,
        },
        'thresholds': {'position_tolerance_m': pos_tol, 'angle_tolerance_degrees': angle_tol,
                       'penetration_tolerance_m': pen_tol, 'require_clearance': required},
        'metrics': {'max_anchor_distance_m': max_distance if active_count else None,
                    'max_normal_angle_degrees': max_angle if active_count else None,
                    'minimum_clearance_m': minimum_clearance},
        'findings': findings, 'evaluated_samples': evaluated,
        'limitations': [
            'No scene, mesh, surface area, finger orientation or geometry intersection is computed.',
            'Only supplied active samples are assessed; gaps and subframes are not inferred.',
            'Anchors and expected normals must be independently exported from the target, not copied from the tested point.',
            'A drifting point is detected only relative to the supplied anchor; a wrong moving anchor can hide drift.',
            'PASS applies to these thresholds and supplied data, not to animation quality or the whole contact patch.',
            'Missing optional clearance data means penetration was not observed for those samples.',
        ],
    }


def reject_duplicate_keys(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise InputError(f"duplicate JSON key: {key}")
        obj[key] = value
    return obj


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('track', type=Path)
    parser.add_argument('--report', type=Path, help='New report path; existing files are not overwritten')
    args = parser.parse_args(argv)
    try:
        if args.report and args.report.exists():
            raise InputError(f"report already exists: {args.report}")
        track = json.loads(args.track.read_text(encoding='utf-8-sig'), object_pairs_hook=reject_duplicate_keys)
        result = audit(track)
        result['input_file'] = str(args.track.resolve())
        payload = json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False)
        if args.report:
            args.report.parent.mkdir(parents=True, exist_ok=True)
            with args.report.open('x', encoding='utf-8') as stream:
                stream.write(payload + '\n')
        print(payload)
        return {'PASS': 0, 'REVISE': 1, 'NOT_OBSERVED': 3}[result['status']]
    except (InputError, ValueError, OSError) as exc:
        print(json.dumps({'status': 'INVALID_INPUT', 'error': str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
