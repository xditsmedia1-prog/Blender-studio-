#!/usr/bin/env python3
"""OPTIONAL tool: prepare comparable, anonymised clips for blind judging.

Use it only when the client asks to compare versions or to arbitrate an existing cut against a new one;
the default directing workflow delivers one staging and does not need it.

    python blind_pack.py --out judges/media --key private/key.json --judges 4 \
        [--width 540 --height 960 --fps 24 --crf 18 --lufs -16] [--kit-fps 6] a.mp4 b.mp4 [c.mp4]

- Re-encodes every clip with identical scale, fps, codec, CRF, audio loudness (EBU R128) and strips
  metadata (container + stream tags, bitexact flags) so files differ only by content.
- Names clips with random neutral codes (e.g. 'K4', 'R9'); the mapping goes to --key, which must NOT be
  inside --out. Never pass the key or original names to judges.
- Writes a presentation order per judge (counterbalanced: half see X first, half Y first) in the key.
- --kit-fps N also writes, per clip, the same judge kit: every frame at N fps as labelled sheets plus a
  neutral metrics summary (measure_video.py) for judges without a video player.

Requirements: Python 3.8+ and ffmpeg (libx264, aac) on PATH; --kit-fps also needs the measure_video.py
requirements (numpy, scipy, pillow, opencv-python-headless).
"""
import argparse, hashlib, json, os, random, shutil, string, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('videos', nargs='+'); ap.add_argument('--out', required=True); ap.add_argument('--key', required=True)
    ap.add_argument('--judges', type=int, default=4); ap.add_argument('--seed', type=int)
    ap.add_argument('--width', type=int, default=540); ap.add_argument('--height', type=int, default=960)
    ap.add_argument('--fps', type=float, default=24); ap.add_argument('--crf', type=int, default=18)
    ap.add_argument('--lufs', type=float, default=-16.0); ap.add_argument('--kit-fps', type=float, default=0)
    ap.add_argument('--python', default=sys.executable)
    a = ap.parse_args()
    out, key = os.path.abspath(a.out), os.path.abspath(a.key)
    if os.path.commonpath([out, key]) == out:
        sys.exit('refusing: --key must live outside --out (judges must not see it)')
    os.makedirs(out, exist_ok=True); os.makedirs(os.path.dirname(key), exist_ok=True)
    rnd = random.Random(a.seed)
    codes = set()
    while len(codes) < len(a.videos):
        codes.add(rnd.choice('BCDFGHJKLMNPRSTVWXZ') + rnd.choice('23456789'))
    codes = list(codes); rnd.shuffle(codes)
    mapping = {}
    for code, v in zip(codes, a.videos):
        dst = os.path.join(out, f'{code}.mp4')
        vf = f"scale={a.width}:{a.height}:flags=lanczos,fps={a.fps:g},format=yuv420p"
        cmd = ['ffmpeg', '-v', 'error', '-y', '-i', v, '-map', '0:v:0', '-map', '0:a:0?', '-vf', vf,
               '-c:v', 'libx264', '-preset', 'slow', '-crf', str(a.crf), '-af', f'loudnorm=I={a.lufs}:TP=-1.5:LRA=11',
               '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-ac', '2', '-map_metadata', '-1', '-map_chapters', '-1',
               '-fflags', '+bitexact', '-flags:v', '+bitexact', '-flags:a', '+bitexact', '-movflags', '+faststart', dst]
        subprocess.run(cmd, check=True)
        mapping[code] = dict(source=os.path.abspath(v), source_sha256=sha(v), packed_sha256=sha(dst))
        if a.kit_fps:
            kit = os.path.join(out, f'{code}_kit')
            subprocess.run([a.python, os.path.join(HERE, 'measure_video.py'), dst, '--out', kit,
                            '--sheet-fps', str(a.kit_fps), '--gain', '1.0'], check=True, capture_output=True)
            # sheet titles are identical for every clip, so they do not hint at provenance
        print(code, '<-', os.path.basename(v))
    orders = []
    for j in range(a.judges):
        o = codes[:] if j % 2 == 0 else codes[::-1]
        orders.append(dict(judge=f'J{j + 1}', order=o))
    with open(key, 'w', encoding='utf-8') as stream:
        json.dump(dict(mapping=mapping, orders=orders, params=vars(a)), stream, indent=1)
    print('key ->', key, '(keep private)')
    print('orders:', json.dumps(orders))


if __name__ == '__main__':
    main()
