#!/usr/bin/env python3
"""Validate an edit decision list (EDL) against narrative events; export the render map and shared timeline.

    python edl_check.py --events events.yaml --edl edl.yaml [--report edl_report.md]
                        [--export-map map.json] [--export-timeline timeline.json]

Requirements: Python 3.8+; PyYAML (`pip install pyyaml`) only for .yaml/.yml inputs. JSON inputs need
nothing beyond the standard library.

Checks (errors block; warnings must be justified in the director report):
  E  screen timeline contiguous from 0, no gaps/overlaps; total within the duration budget
  E  play rate within rate_bounds (freeze shots must declare freeze: true)
  E  required events shown >= min_read_s of screen time (non-black shots whose source range covers the window)
  E  reveal_not_before_event / requires: an event is not first shown before its prerequisite
  E  source going backwards between consecutive shots (beyond max_overlap_s) unless allow_backwards / shot.flashback
  W  shot edge off the frame grid; shot shorter than min_shot_s (unless flash: true)
  W  shot without intent or falsifiable prediction; retimed shot (rate != 1) without justification_retiming
  W  optional events never shown; consecutive shots with same take and contiguous source (cut with no visual effect)
Map rows: frame (1-based), t (screen s), shot, take, tau (source s), rate, first_of_shot.
Timeline: fps, frame range, cut frames, per-shot frame ranges and the final shot's start/end (for titles).
Curves map u in [0,1] (screen progress) to v in [0,1] (source progress).
Exit code: 0 = no blocking error, 1 = blocking errors, 2 = unreadable input.
"""
import argparse
import json
import math
import statistics
import sys


def load(path):
    with open(path, encoding='utf-8') as stream:
        if path.lower().endswith('.json'):
            return json.load(stream)
        try:
            import yaml
        except ImportError:
            sys.exit('PyYAML is required for YAML inputs (pip install pyyaml), or pass JSON files')
        return yaml.safe_load(stream)


def curve_fn(c):
    if c in (None, 'linear'):
        return lambda u: u
    if c == 'ease_in':
        return lambda u: u * u
    if c == 'ease_out':
        return lambda u: 1 - (1 - u) ** 2
    if c == 'ease_in_out':
        return lambda u: u * u * (3 - 2 * u)
    if isinstance(c, list):
        pts = sorted((float(a), float(b)) for a, b in c)
        if pts[0][0] > 0:
            pts = [(0.0, 0.0)] + pts
        if pts[-1][0] < 1:
            pts = pts + [(1.0, 1.0)]

        def f(u):
            for (a0, b0), (a1, b1) in zip(pts, pts[1:]):
                if a0 <= u <= a1:
                    return b0 + (b1 - b0) * (u - a0) / max(1e-9, a1 - a0)
            return pts[-1][1]
        return f
    raise ValueError(f'unknown curve {c!r}')


def tau(shot, t):
    s0, s1 = shot['screen']
    a, b = shot['source']
    u = min(1.0, max(0.0, (t - s0) / max(1e-9, s1 - s0)))
    return a + (b - a) * curve_fn(shot.get('curve'))(u)


def check(ev, D):
    """Return (errors, warnings, stats, rows_tbl, first_shown, exposure, fps, total)."""
    E = {e['id']: e for e in ev['events']}
    fps = D.get('fps', ev.get('fps', 24))
    shots = D['shots']
    errs, warns = [], []
    rb = D.get('rate_bounds', [0.1, 4.0])
    min_shot = D.get('min_shot_s', 0.25)
    max_ov = D.get('max_overlap_s', 0.25)
    # contiguity / budget
    t = 0.0
    for s in shots:
        if abs(s['screen'][0] - t) > 1e-6:
            errs.append(f"{s['id']}: screen starts at {s['screen'][0]} but previous ends at {t}")
        if s['screen'][1] <= s['screen'][0]:
            errs.append(f"{s['id']}: empty/negative screen interval")
        for edge in s['screen']:
            if abs(edge * fps - round(edge * fps)) > 1e-3:
                warns.append(f"{s['id']}: screen edge {edge} not on the {fps} fps frame grid "
                             f"(cut lands at frame {math.ceil(edge * fps - 1e-6) + 1})")
        t = s['screen'][1]
    total = t
    bud = D.get('duration_s')
    if bud is not None:
        lo, hi = (bud, bud) if isinstance(bud, (int, float)) else bud
        if not (lo - 1e-6 <= total <= hi + 1e-6):
            errs.append(f"total duration {total:.3f}s outside budget {bud}")
    # per shot
    rows_tbl = []
    prev = None
    for s in shots:
        d = s['screen'][1] - s['screen'][0]
        black = s.get('take') == 'black'
        if not black:
            for k in ('source', 'take'):
                if k not in s:
                    errs.append(f"{s['id']}: missing {k}")
        if 'source' not in s:
            s['source'] = [0.0, 0.0]
        sd = s['source'][1] - s['source'][0]
        n = max(4, int(d * fps))
        taus = [tau(s, s['screen'][0] + d * k / n) for k in range(n + 1)]
        rates = [(taus[k + 1] - taus[k]) / (d / n) for k in range(n)] if d > 0 else [0.0]
        rmin, rmax = min(rates), max(rates)
        if not black:
            if not s.get('freeze') and (rmin < rb[0] - 1e-6 or rmax > rb[1] + 1e-6):
                errs.append(f"{s['id']}: play rate {rmin:.2f}-{rmax:.2f} outside {rb} (declare freeze: true for a hold)")
            if (abs(sd - d) > 1e-3 or s.get('curve') not in (None, 'linear')) and not s.get('justification_retiming'):
                warns.append(f"{s['id']}: retimed (rate {rmin:.2f}-{rmax:.2f}) without justification_retiming")
            if sd < -1e-9:
                errs.append(f"{s['id']}: source runs backwards inside the shot")
        if d < min_shot - 1e-6 and not s.get('flash'):
            warns.append(f"{s['id']}: {d:.3f}s shorter than min_shot_s {min_shot} (mark flash: true if intended)")
        if not black and (not s.get('intent') or not s.get('prediction')):
            warns.append(f"{s['id']}: missing intent or falsifiable prediction")
        if prev is not None and not black:
            back = prev['source'][1] - s['source'][0]
            if back > max_ov + 1e-6 and not (D.get('allow_backwards') or s.get('flashback') or s.get('repeat_ok')):
                errs.append(f"{s['id']}: source jumps back {back:.3f}s vs {prev['id']} (> max_overlap_s {max_ov})")
            elif back > 1e-6:
                warns.append(f"{s['id']}: overlapping action {back:.3f}s with {prev['id']} (check the match cut)")
            if prev.get('take') == s.get('take') and abs(prev['source'][1] - s['source'][0]) < 1e-6 \
                    and not s.get('cut_reason'):
                warns.append(f"{s['id']}: same take and contiguous source as {prev['id']}; "
                             "the cut has no visual effect (add cut_reason or merge)")
        rows_tbl.append((s, d, rmin, rmax))
        if not black:
            prev = s
    # event exposure
    first_shown, exposure = {}, {}
    step = 1.0 / fps
    for s in shots:
        if s.get('take') == 'black':
            continue
        k = 0
        while True:
            tt = s['screen'][0] + k * step
            if tt >= s['screen'][1] - 1e-9:
                break
            ta = tau(s, tt)
            for eid, e in E.items():
                w0, w1 = e['source_window_s']
                if w0 - 1e-9 <= ta <= w1 + 1e-9:
                    exposure[eid] = exposure.get(eid, 0.0) + step
                    first_shown.setdefault(eid, tt)
            k += 1
    for eid, e in E.items():
        ex = exposure.get(eid, 0.0)
        if e.get('required', e.get('priority') == 'high') and ex + 1e-6 < e.get('min_read_s', 0.0):
            errs.append(f"event {eid}: shown {ex:.2f}s < min_read_s {e.get('min_read_s')}")
        if eid not in first_shown:
            (errs if e.get('required') else warns).append(f"event {eid}: never shown")
        pres = ([e['reveal_not_before_event']] if e.get('reveal_not_before_event') else []) + list(e.get('requires', []))
        for pre in pres:
            if pre not in E:
                errs.append(f"event {eid}: unknown prerequisite {pre}")
            elif eid in first_shown and (pre not in first_shown or first_shown[eid] < first_shown[pre] - 1e-6):
                errs.append(f"event {eid}: shown at {first_shown[eid]:.2f}s before prerequisite {pre} "
                            f"({first_shown.get(pre)})")
    for s in shots:
        for eid in s.get('events', []):
            if eid not in E:
                errs.append(f"{s['id']}: unknown event {eid}")
    img = [d for s, d, _, _ in rows_tbl if s.get('take') != 'black' and not s.get('flash')]
    stats = dict(total_s=round(total, 3), shots=len(shots), image_shots=len(img),
                 median_s=round(statistics.median(img), 3) if img else 0,
                 cv=round(statistics.pstdev(img) / statistics.mean(img), 3) if len(img) > 1 else 0,
                 black_s=round(sum(d for s, d, _, _ in rows_tbl if s.get('take') == 'black'), 3),
                 retimed=[s['id'] for s, d, r0, r1 in rows_tbl
                          if s.get('take') != 'black' and (abs(r0 - 1) > 0.02 or abs(r1 - 1) > 0.02)])
    return errs, warns, stats, rows_tbl, first_shown, exposure, fps, total


def frame_of(t, fps):
    """1-based frame number of the first frame at or after screen time t."""
    return int(math.ceil(t * fps - 1e-6)) + 1


def render_map(shots, fps, total):
    rows, last = [], None
    for f in range(int(round(total * fps))):
        tt = f / fps
        s = next((x for x in shots if x['screen'][0] - 1e-9 <= tt < x['screen'][1] - 1e-9), shots[-1])
        h = 0.25 / fps   # local derivative inside the shot
        lo, hi = max(s['screen'][0], tt - h), min(s['screen'][1], tt + h)
        rate = (tau(s, hi) - tau(s, lo)) / max(1e-9, hi - lo)
        rows.append(dict(frame=f + 1, t=round(tt, 5), shot=s['id'], take=s.get('take'), tau=round(tau(s, tt), 5),
                         rate=round(rate, 4), first_of_shot=s['id'] != last))
        last = s['id']
    return rows


def timeline(shots, fps, total):
    """Shared timeline for titles/finishing: frames are 1-based and inclusive."""
    last_frame = int(round(total * fps))
    per_shot = []
    for s in shots:
        f0 = frame_of(s['screen'][0], fps)
        f1 = frame_of(s['screen'][1], fps) - 1
        per_shot.append(dict(id=s['id'], take=s.get('take'), frame_start=f0, frame_end=min(f1, last_frame),
                             screen_s=list(s['screen'])))
    final = per_shot[-1] if per_shot else None
    return dict(fps=fps, frame_start=1, frame_end=last_frame, duration_s=round(total, 6),
                cuts=[p['frame_start'] for p in per_shot[1:]], shots=per_shot,
                final_shot=dict(id=final['id'], frame_start=final['frame_start'], frame_end=final['frame_end'])
                if final else None)


def report_md(errs, warns, stats, rows_tbl, events, first_shown, exposure):
    L = ['# EDL check', '', f"stats: {json.dumps(stats, ensure_ascii=False)}", '',
         '| shot | screen | source | duration | rate | take | events | effect |', '|---|---|---|---|---|---|---|---|']
    for s, d, r0, r1 in rows_tbl:
        rr = '-' if s.get('take') == 'black' else (f"{r0:.2f}" if abs(r1 - r0) < 0.01 else f"{r0:.2f}-{r1:.2f}")
        L.append(f"| {s['id']} | {s['screen'][0]:.3f}-{s['screen'][1]:.3f} | {s['source'][0]:.3f}-{s['source'][1]:.3f}"
                 f" | {d:.3f} | {rr} | {s.get('take')} | {','.join(s.get('events', []))} | {s.get('intent', '')} |")
    L += ['', '| event | first on screen (s) | exposure (s) | min_read_s |', '|---|---|---|---|']
    for e in events:
        eid = e['id']
        first = round(first_shown[eid], 3) if eid in first_shown else '-'
        L.append(f"| {eid} | {first} | {exposure.get(eid, 0):.2f} | {e.get('min_read_s', '')} |")
    L += ['', f'## Errors ({len(errs)})'] + [f'- {x}' for x in errs]
    L += ['', f'## Warnings ({len(warns)})'] + [f'- {x}' for x in warns]
    return '\n'.join(L) + '\n'


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--events', required=True)
    ap.add_argument('--edl', required=True)
    ap.add_argument('--report')
    ap.add_argument('--export-map')
    ap.add_argument('--export-timeline')
    a = ap.parse_args(argv)
    try:
        ev, D = load(a.events), load(a.edl)
    except (OSError, ValueError) as exc:
        print(f'cannot read input: {exc}', file=sys.stderr)
        return 2
    errs, warns, stats, rows_tbl, first_shown, exposure, fps, total = check(ev, D)
    out = report_md(errs, warns, stats, rows_tbl, ev['events'], first_shown, exposure)
    if a.report:
        with open(a.report, 'w', encoding='utf-8') as stream:
            stream.write(out)
    print(out)
    if a.export_map:
        rows = render_map(D['shots'], fps, total)
        with open(a.export_map, 'w', encoding='utf-8') as stream:
            json.dump(rows, stream, indent=0)
        print(f'map: {len(rows)} frames -> {a.export_map}')
    if a.export_timeline:
        with open(a.export_timeline, 'w', encoding='utf-8') as stream:
            json.dump(timeline(D['shots'], fps, total), stream, indent=1)
        print(f'timeline -> {a.export_timeline}')
    return 1 if errs else 0


if __name__ == '__main__':
    sys.exit(main())
