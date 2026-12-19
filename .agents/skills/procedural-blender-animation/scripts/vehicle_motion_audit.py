"""Audit sampled wheeled-vehicle motion: rolling, slip, steering and wheel strobing.

Input: JSON with evaluated per-frame samples exported from the scene (see
`references/mechanical-motion.md` for the data contract). Conventions:
  * ground plane = world XY, metres; yaw = body heading in radians, CCW from +X;
  * wheel `offset` = [forward, left] in the body frame;
  * `spin` = CUMULATIVE (unwrapped) wheel angle in radians, positive when the
    top of the tyre moves forward; `steer` = road-wheel angle, positive = left,
    either one number or {wheel_id: angle} for per-wheel (Ackermann) angles.

Checks per interval between consecutive samples:
  roll      spin advance vs distance travelled by that wheel / rolling radius;
  slip      angle between the wheel's travel and its heading (lateral sliding);
  steering  body yaw rate vs kinematic bicycle model (if wheelbase given);
  accel     speed change between intervals (teleport / junction spikes);
  strobe    per-frame spin vs spoke spacing (wheel looks frozen or backward).
Intervals inside `declared_slides` (intended drift, skid, wheelspin) are
reported but never fail roll, slip or steering.

A PASS proves the sampled numbers are consistent at the sampled instants. It
does not prove suspension, tyre deformation, contact with the ground mesh or
how the shot reads.  Every number must be finite (no NaN / Infinity, no
booleans); malformed or non-finite input is rejected, never audited.
Exit codes: 0 PASS, 1 FAIL, 2 bad input.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

DEFAULTS = {'roll_slip_ratio': 0.05, 'slip_angle_deg': 3.0, 'yaw_rate_rel': 0.25,
            'max_accel_mps2': 12.0, 'min_speed_mps': 0.05, 'strobe_band': 0.1}


def _in(ranges, f0, f1):
    return any(a <= f0 and f1 <= b for a, b in ranges)


def _steer(fr, wid=None):
    """Steer may be one number (bicycle angle) or a dict per steered wheel (Ackermann)."""
    st = fr.get('steer', 0.0)
    if isinstance(st, dict):
        if wid is not None and wid in st:
            return float(st[wid])
        return sum(st.values()) / len(st) if st else 0.0
    return float(st)


def _wheel_pos(fr, off):
    c, s = math.cos(fr['yaw']), math.sin(fr['yaw'])
    return fr['x'] + c * off[0] - s * off[1], fr['y'] + s * off[0] + c * off[1]


def _num(where, v, positive=False, minimum=None):
    """A finite real number, never a bool, NaN or infinity (NaN would make every comparison pass)."""
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        raise ValueError(f'{where} must be a finite number, got {v!r}')
    if positive and v <= 0:
        raise ValueError(f'{where} must be > 0, got {v!r}')
    if minimum is not None and v < minimum:
        raise ValueError(f'{where} must be >= {minimum}, got {v!r}')
    return float(v)


def _validate(data):
    """Reject malformed input before any arithmetic: bad numbers are input errors, not passes."""
    if not isinstance(data, dict):
        raise ValueError('track must be a JSON object')
    _num('fps', data.get('fps'), positive=True)
    tol = data.get('tolerances') or {}
    if not isinstance(tol, dict):
        raise ValueError('tolerances must be an object')
    for k, v in tol.items():
        if k not in DEFAULTS:
            raise ValueError(f'unknown tolerance {k!r}; known: {sorted(DEFAULTS)}')
        if k == 'min_speed_mps':
            _num(f'tolerances.{k}', v, minimum=0.0)
        else:
            _num(f'tolerances.{k}', v, positive=True)
    if data.get('wheelbase_m') is not None:
        _num('wheelbase_m', data['wheelbase_m'], positive=True)
    slides = data.get('declared_slides', [])
    if not isinstance(slides, list):
        raise ValueError('declared_slides must be a list of [first, last] frame pairs')
    for r in slides:
        if not isinstance(r, list) or len(r) != 2:
            raise ValueError(f'declared slide must be [first, last], got {r!r}')
        if _num('declared slide start', r[0]) > _num('declared slide end', r[1]):
            raise ValueError(f'declared slide {r!r} ends before it starts')
    wheels = data.get('wheels')
    if not isinstance(wheels, list) or not wheels:
        raise ValueError('wheels must be a non-empty list')
    ids = []
    for w in wheels:
        if not isinstance(w, dict) or not isinstance(w.get('id'), str) or not w['id']:
            raise ValueError(f'each wheel needs a string id, got {w!r}')
        wid = w['id']
        ids.append(wid)
        _num(f'wheel {wid} radius_m', w.get('radius_m'), positive=True)
        off = w.get('offset')
        if not isinstance(off, list) or len(off) != 2:
            raise ValueError(f'wheel {wid} offset must be [forward, left]')
        for v in off:
            _num(f'wheel {wid} offset', v)
        if 'steers' in w and not isinstance(w['steers'], bool):
            raise ValueError(f'wheel {wid} steers must be true or false')
        spokes = w.get('spokes')
        if spokes is not None and (isinstance(spokes, bool) or not isinstance(spokes, int) or spokes < 1):
            raise ValueError(f'wheel {wid} spokes must be a positive integer')
    if len(set(ids)) != len(ids):
        raise ValueError('wheel ids must be unique')
    frames = data.get('frames')
    if not isinstance(frames, list):
        raise ValueError('frames must be a list')
    for fr in frames:
        if not isinstance(fr, dict):
            raise ValueError(f'frame sample must be an object, got {fr!r}')
        f = fr.get('f')
        _num('frame f', f)
        for key in ('x', 'y', 'yaw'):
            _num(f'frame {f} {key}', fr.get(key))
        st = fr.get('steer', 0.0)
        if isinstance(st, dict):
            for k, v in st.items():
                _num(f'frame {f} steer[{k}]', v)
        else:
            _num(f'frame {f} steer', st)
        spin = fr.get('spin')
        if not isinstance(spin, dict):
            raise ValueError(f'frame {f} spin must be an object {{wheel_id: angle}}')
        for wid in ids:
            if wid not in spin:
                raise ValueError(f'frame {f} has no spin for wheel {wid}')
            _num(f'frame {f} spin[{wid}]', spin[wid])


def audit(data):
    _validate(data)
    fps = float(data['fps'])
    tol = dict(DEFAULTS, **(data.get('tolerances') or {}))
    slides = [tuple(r) for r in data.get('declared_slides', [])]
    wheels = data['wheels']
    frames = sorted(data['frames'], key=lambda fr: fr['f'])
    if len(frames) < 3:
        raise ValueError('need at least three samples')
    wb = data.get('wheelbase_m')
    fails = {'roll': [], 'slip': [], 'steering': [], 'accel': []}
    worst = {'roll': 0.0, 'slip_deg': 0.0, 'steering_rel': 0.0, 'accel': 0.0}
    strobe = {w['id']: {'frozen_or_backward': 0, 'evaluated': 0} for w in wheels if w.get('spokes')}
    slide_notes = []
    prev_speed = None
    for a, b in zip(frames, frames[1:]):
        dt = (b['f'] - a['f']) / fps
        if dt <= 0:
            raise ValueError(f'duplicate or unordered frame {b["f"]}')
        span = (a['f'], b['f'])
        sliding = _in(slides, *span)
        dyaw = math.remainder(b['yaw'] - a['yaw'], math.tau)
        yaw_mid = a['yaw'] + dyaw / 2
        vx, vy = (b['x'] - a['x']) / dt, (b['y'] - a['y']) / dt
        speed = math.hypot(vx, vy)
        if prev_speed is not None:
            acc = abs(speed - prev_speed) / dt
            worst['accel'] = max(worst['accel'], acc)
            if acc > tol['max_accel_mps2']:
                fails['accel'].append({'frames': list(span), 'accel_mps2': round(acc, 3)})
        prev_speed = speed
        for w in wheels:
            wid, r = w['id'], float(w['radius_m'])
            pa, pb = _wheel_pos(a, w['offset']), _wheel_pos(b, w['offset'])
            wvx, wvy = (pb[0] - pa[0]) / dt, (pb[1] - pa[1]) / dt
            steer = 0.0
            if w.get('steers'):
                steer = (_steer(a, wid) + _steer(b, wid)) / 2
            h = yaw_mid + steer
            vf = wvx * math.cos(h) + wvy * math.sin(h)
            vl = -wvx * math.sin(h) + wvy * math.cos(h)
            wspeed = math.hypot(wvx, wvy)
            dspin = b['spin'][wid] - a['spin'][wid]
            expected = vf * dt / r
            if abs(vf) >= tol['min_speed_mps']:
                ratio = (dspin - expected) / abs(expected)
                if not sliding:
                    worst['roll'] = max(worst['roll'], abs(ratio))
                    if abs(ratio) > tol['roll_slip_ratio']:
                        item = {'wheel': wid, 'frames': list(span), 'slip_ratio': round(ratio, 4)}
                        if dspin * expected < 0:
                            item['hint'] = 'spin sign opposite to travel'
                        fails['roll'].append(item)
            if wspeed >= tol['min_speed_mps']:
                slip = math.degrees(math.atan2(abs(vl), abs(vf)))
                if sliding:
                    slide_notes.append({'wheel': wid, 'frames': list(span), 'slip_deg': round(slip, 2)})
                else:
                    worst['slip_deg'] = max(worst['slip_deg'], slip)
                    if slip > tol['slip_angle_deg']:
                        fails['slip'].append({'wheel': wid, 'frames': list(span), 'slip_deg': round(slip, 2)})
            if wid in strobe and abs(dspin) > 0 and wspeed >= tol['min_speed_mps']:
                pitch = math.tau / int(w['spokes'])
                phase = (dspin / pitch) % 1.0
                strobe[wid]['evaluated'] += 1
                if phase < tol['strobe_band'] or phase > 0.5 - tol['strobe_band']:
                    strobe[wid]['frozen_or_backward'] += 1
        if wb and not sliding:
            v_fwd = vx * math.cos(yaw_mid) + vy * math.sin(yaw_mid)
            steer = (_steer(a) + _steer(b)) / 2
            expected_rate = v_fwd * math.tan(steer) / float(wb)
            rate = dyaw / dt
            if abs(v_fwd) >= tol['min_speed_mps'] and max(abs(expected_rate), abs(rate)) > 0.02:
                rel = abs(rate - expected_rate) / max(abs(expected_rate), abs(rate))
                worst['steering_rel'] = max(worst['steering_rel'], rel)
                if rel > tol['yaw_rate_rel']:
                    fails['steering'].append({'frames': list(span), 'yaw_rate': round(rate, 4),
                                              'expected': round(expected_rate, 4)})
    warnings = []
    for wid, s in strobe.items():
        if s['evaluated'] and s['frozen_or_backward'] / s['evaluated'] > 0.25:
            warnings.append(f'wheel {wid}: spoke pattern looks frozen or reversed on '
                            f'{s["frozen_or_backward"]}/{s["evaluated"]} intervals at this frame rate; '
                            'consider motion blur, a different speed or spoke count, and judge the clip')
    failed = {k: v for k, v in fails.items() if v}
    return {'status': 'FAIL' if failed else 'PASS',
            'tolerances': tol, 'worst_outside_slides': {k: round(v, 4) for k, v in worst.items()},
            'failures': {k: v[:20] for k, v in failed.items()},
            'failure_counts': {k: len(v) for k, v in failed.items()},
            'declared_slide_samples': slide_notes[:20], 'strobe': strobe, 'warnings': warnings,
            'scope': 'sampled kinematics only; not suspension, tyre contact geometry or shot readability'}


def _reject_constant(name):
    raise ValueError(f'non-finite JSON number {name} is not accepted')


def main(argv=None):
    ap = argparse.ArgumentParser(description=(__doc__ or '').splitlines()[0])
    ap.add_argument('track', type=Path)
    ap.add_argument('--report', type=Path, help='new JSON report path (refuses to overwrite)')
    args = ap.parse_args(argv)
    try:
        result = audit(json.loads(args.track.read_text(encoding='utf-8-sig'), parse_constant=_reject_constant))
        payload = json.dumps(result, indent=2)
        if args.report:
            with args.report.open('x', encoding='utf-8') as stream:
                stream.write(payload + '\n')
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(json.dumps({'status': 'ERROR', 'error': f'{type(exc).__name__}: {exc}'}), file=sys.stderr)
        return 2
    print(payload)
    return 0 if result['status'] == 'PASS' else 1


if __name__ == '__main__':
    raise SystemExit(main())
