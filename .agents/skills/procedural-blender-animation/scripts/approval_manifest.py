"""Freeze approved files, verify they stayed intact, and check rendered frame sequences.

Subcommands (all stdlib, no Blender needed):

  create   Hash approved files into a new manifest (refuses to overwrite one).
  verify   Re-hash the files of a manifest; report unchanged / modified / missing.
  sequence Check a numbered frame sequence: every expected frame present, non-empty,
           count equal to fps x duration when given. Runs of byte-identical
           consecutive frames (possible stuck render) and frames outside the
           range (possibly stale) are REPORTED, not failed: holds can be intended.

Manifest paths must be relative and stay inside --root after resolving `..`
and symbolic links; anything else is a usage error, never hashed.
Frame numbers follow Blender's `#` padding: exactly as many digits as `#`, or
more digits without a leading zero once the number overflows the padding.
Files that differ only by padding (`frame_1.png` next to `frame_0001.png`) are
listed: a stray copy of an expected frame is a collision and FAILs.

What a PASS proves: the bytes listed are the bytes approved, or the sequence is
complete. It does not prove the images look right.
Exit codes: 0 = PASS, 1 = FAIL, 2 = usage or I/O error (including invalid numbers,
empty ranges and contradictory --count / --fps x --duration).
"""
from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import math
import re
import sys
from pathlib import Path


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def create(root: Path, files, out: Path, label: str):
    if out.exists():
        raise FileExistsError(f'{out} exists; approved manifests are immutable, choose a new name')
    entries = []
    for name in files:
        p = (root / name).resolve()
        if not p.is_file():
            raise FileNotFoundError(f'not a file: {p}')
        rel = p.relative_to(root.resolve()).as_posix()
        entries.append({'path': rel, 'bytes': p.stat().st_size, 'sha256': sha256(p)})
    payload = {'label': label, 'created_utc': _dt.datetime.now(_dt.timezone.utc).isoformat(timespec='seconds'),
               'root_hint': 'paths are relative to the directory given with --root', 'files': entries}
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open('x', encoding='utf-8') as stream:
        json.dump(payload, stream, indent=2)
        stream.write('\n')
    return {'status': 'PASS', 'manifest': str(out), 'files': len(entries)}


SHA256_HEX = re.compile(r'^[0-9a-f]{64}$')


def _inside(root: Path, rel) -> Path:
    """Resolve a manifest path; refuse absolute paths, `..` and symlinks that leave root."""
    if not isinstance(rel, str) or not rel:
        raise ValueError(f'manifest path must be a non-empty string, got {rel!r}')
    pure = Path(rel)
    if pure.is_absolute() or pure.drive or pure.anchor or '..' in pure.parts:
        raise ValueError(f'manifest path {rel!r} must be relative to --root without ..')
    base = root.resolve()
    target = (base / pure).resolve()
    try:
        target.relative_to(base)
    except ValueError:
        raise ValueError(f'manifest path {rel!r} resolves outside --root ({target})') from None
    return target


def verify(manifest: Path, root: Path):
    if not root.is_dir():
        raise ValueError(f'--root is not a directory: {root}')
    data = json.loads(manifest.read_text(encoding='utf-8'))
    if not isinstance(data, dict) or not isinstance(data.get('files'), list):
        raise ValueError('manifest must be a JSON object with a "files" list')
    entries = []
    for e in data['files']:
        if not isinstance(e, dict) or not isinstance(e.get('sha256'), str) or not SHA256_HEX.match(e['sha256']):
            raise ValueError(f'manifest entry needs "path" and a 64-hex "sha256": {e!r}')
        rel = e.get('path')
        target = _inside(root, rel)
        entries.append((rel, target, e['sha256']))
    report = {'unchanged': [], 'modified': [], 'missing': []}
    for rel, p, digest in entries:
        if not p.is_file():
            report['missing'].append(rel)
        elif sha256(p) != digest:
            report['modified'].append(rel)
        else:
            report['unchanged'].append(rel)
    ok = not report['modified'] and not report['missing'] and report['unchanged']
    return {'status': 'PASS' if ok else 'FAIL', 'label': data.get('label'),
            'counts': {k: len(v) for k, v in report.items()},
            'modified': report['modified'], 'missing': report['missing']}


def _int(name, value, minimum=None):
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f'{name} must be an integer, got {value!r}')
    if minimum is not None and value < minimum:
        raise ValueError(f'{name} must be >= {minimum}, got {value}')
    return value


def _positive(name, value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
        raise ValueError(f'{name} must be a finite number > 0, got {value!r}')
    return float(value)


def sequence(directory: Path, pattern: str, first: int, count, fps, duration, max_identical_run: int):
    m = re.fullmatch(r'(.*?)(#+)(.*)', pattern)
    if not m:
        raise ValueError('pattern needs a run of # for the frame number, e.g. frame_####.png')
    prefix, hashes, suffix = m.groups()
    pad = len(hashes)
    _int('first', first)
    _int('max_identical_run', max_identical_run, 1)
    if (fps is None) != (duration is None):
        raise ValueError('give --fps and --duration together')
    if count is not None:
        _int('count', count, 1)
    if fps is not None:
        implied = _positive('fps', fps) * _positive('duration', duration)
        if abs(implied - round(implied)) > 1e-6:
            raise ValueError(f'fps x duration = {implied:g} is not a whole number of frames')
        implied = int(round(implied))
        if implied < 1:
            raise ValueError('fps x duration gives an empty sequence')
        if count is None:
            count = implied
        elif count != implied:
            raise ValueError(f'count {count} != fps x duration {implied}')
    if count is None:
        raise ValueError('give --count, or --fps with --duration')
    if not directory.is_dir():
        raise ValueError(f'not a directory: {directory}')
    rx = re.compile(re.escape(prefix) + r'(\d+)' + re.escape(suffix))
    problems = []
    found, candidates, bad_padding = {}, {}, []
    # Sorted: the result must not depend on the directory listing order of the OS.
    for p in sorted(directory.iterdir(), key=lambda q: q.name):
        mm = rx.fullmatch(p.name)
        if not mm or not p.is_file():
            continue
        digits = mm.group(1)
        frame = int(digits)
        candidates.setdefault(frame, []).append(p.name)
        if len(digits) == pad or (len(digits) > pad and not digits.startswith('0')):
            found[frame] = p
        else:
            bad_padding.append(p.name)
    expected = list(range(first, first + count))
    expected_set = set(expected)
    collisions = {str(f): names for f, names in sorted(candidates.items()) if len(names) > 1 and f in expected_set}
    missing = [f for f in expected if f not in found]
    empty = [f for f in expected if f in found and found[f].stat().st_size == 0]
    extra = sorted(f for f in found if f not in expected_set)
    runs, run_start, prev_hash = [], None, None
    for f in expected:
        if f not in found or f in empty:
            if run_start is not None and f - run_start > max_identical_run:
                runs.append([run_start, f - 1])
            prev_hash, run_start = None, None
            continue
        h = sha256(found[f])
        if h == prev_hash:
            run_start = f - 1 if run_start is None else run_start
        else:
            if run_start is not None and f - run_start > max_identical_run:
                runs.append([run_start, f - 1])
            run_start = None
        prev_hash = h
    if run_start is not None and expected[-1] + 1 - run_start > max_identical_run:
        runs.append([run_start, expected[-1]])
    if missing:
        problems.append(f'{len(missing)} missing frames')
    if empty:
        problems.append(f'{len(empty)} empty frames')
    if collisions:
        problems.append(f'{len(collisions)} expected frames have several files with different padding')
    result = {'status': 'FAIL' if problems else 'PASS', 'expected_first': first, 'expected_count': count,
              'padding': pad, 'present': len(expected) - len(missing), 'missing': missing[:50], 'empty': empty,
              'outside_range': extra[:50], 'bad_padding': bad_padding[:50], 'collisions': collisions,
              'identical_runs': runs, 'problems': problems,
              'scope': 'presence, size and byte identity only; look at the frames for quality'}
    if runs:
        result['note'] = ('byte-identical consecutive frames: intended holds are fine, '
                          'otherwise suspect a stuck camera, a frozen simulation or copied files')
    if extra:
        result['note_outside'] = 'frames outside the expected range exist; make sure they are not stale'
    if bad_padding:
        result['note_padding'] = 'files match the pattern with a different zero padding; they are not counted as frames'
    return result


def main(argv=None):
    ap = argparse.ArgumentParser(description=(__doc__ or '').splitlines()[0])
    sub = ap.add_subparsers(dest='cmd', required=True)
    c = sub.add_parser('create')
    c.add_argument('--root', type=Path, required=True)
    c.add_argument('--out', type=Path, required=True)
    c.add_argument('--label', default='approved')
    c.add_argument('files', nargs='+')
    v = sub.add_parser('verify')
    v.add_argument('--manifest', type=Path, required=True)
    v.add_argument('--root', type=Path, required=True)
    s = sub.add_parser('sequence')
    s.add_argument('--dir', type=Path, required=True)
    s.add_argument('--pattern', required=True)
    s.add_argument('--first', type=int, default=1)
    s.add_argument('--count', type=int)
    s.add_argument('--fps', type=float)
    s.add_argument('--duration', type=float)
    s.add_argument('--max-identical-run', type=int, default=1,
                   help='longest allowed run of byte-identical consecutive frames (default 1 = none)')
    args = ap.parse_args(argv)
    try:
        if args.cmd == 'create':
            result = create(args.root, args.files, args.out, args.label)
        elif args.cmd == 'verify':
            result = verify(args.manifest, args.root)
        else:
            result = sequence(args.dir, args.pattern, args.first, args.count, args.fps, args.duration,
                              args.max_identical_run)
    except (OSError, ValueError) as exc:
        print(json.dumps({'status': 'ERROR', 'error': str(exc)}), file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2))
    return 0 if result['status'] == 'PASS' else 1


if __name__ == '__main__':
    raise SystemExit(main())
