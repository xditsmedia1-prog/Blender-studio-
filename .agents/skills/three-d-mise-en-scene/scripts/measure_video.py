#!/usr/bin/env python3
"""Reproducible pixel/audio measurements of a rendered film (no Blender needed).

    python measure_video.py film.mp4 --out audit/metrics [--sheet-fps 1] [--dense 13.2-14.8,15.0-16.0]
                            [--gain 1.0] [--cut-thr 0.45] [--black-p99 0.06]

Writes: metrics.json (shots, cuts, stats, audio onsets), frames.csv (per frame), summary.md,
strip.png (luma / motion / audio vs time with cut marks), sheet_uniform.png, sheet_shots.png,
sheet_dense_<a>-<b>.png. All times are screen time in seconds from the first frame (t=(i)/fps).

Measures are pixel proxies: 'salient' = brightest local region (not gaze), motion = Farneback optical
flow on a downscaled frame (camera + subject mixed), in image diagonals per second.

Requirements: Python 3.9+, numpy, scipy, pillow, opencv-python-headless
(`pip install numpy scipy pillow opencv-python-headless`); ffmpeg on PATH for the audio measures
(audio is skipped when ffmpeg is missing). Optional --font: a TrueType file for sheet labels.
"""
import argparse, json, math, os, subprocess, sys, tempfile
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont
from scipy.io import wavfile
from scipy.ndimage import gaussian_filter1d


def tc(t):
    m = int(t // 60)
    return f"{m:02d}:{t - 60 * m:06.3f}"


FONT_FILE = None   # set from --font


def font(sz):
    """A monospace label font: --font if given, else common names resolved by Pillow, else the default."""
    for name in ([FONT_FILE] if FONT_FILE else []) + ['DejaVuSansMono.ttf', 'consola.ttf', 'Menlo.ttc', 'cour.ttf']:
        try:
            return ImageFont.truetype(name, sz)
        except OSError:
            continue
    try:
        return ImageFont.load_default(size=sz)
    except TypeError:   # Pillow < 10.1
        return ImageFont.load_default()


def parse_ranges(s):
    out = []
    for part in filter(None, (s or '').split(',')):
        a, b = part.split('-')
        out.append((float(a), float(b)))
    return out


def analyse(path, a):
    cap = cv2.VideoCapture(path)
    if not cap.isOpened():
        sys.exit(f"cannot open {path}")
    fps = cap.get(cv2.CAP_PROP_FPS) or 24.0
    W = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)); H = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    sw = a.work_w; sh = int(round(sw * H / W))
    diag = math.hypot(sw, sh)
    rows, thumbs = [], []
    prev_gray, prev_hist = None, None
    i = 0
    while True:
        ok, bgr = cap.read()
        if not ok:
            break
        small = cv2.resize(bgr, (sw, sh), interpolation=cv2.INTER_AREA)
        rgb = small[..., ::-1].astype(np.float32) / 255.0
        lin = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
        Y = 0.2126 * lin[..., 0] + 0.7152 * lin[..., 1] + 0.0722 * lin[..., 2]   # linear luminance
        Yd = Y ** (1 / 2.2)                                                        # display-ish
        gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
        hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)
        hist = cv2.calcHist([hsv], [0, 1, 2], None, [16, 4, 8], [0, 180, 0, 256, 0, 256])
        hist = cv2.normalize(hist, hist).flatten()
        mean_l, p99 = float(Yd.mean()), float(np.percentile(Yd, 99))
        black = p99 < a.black_p99 and mean_l < a.black_p99 * 0.7   # tolerant to grain / video levels
        hd = float(cv2.compareHist(prev_hist, hist, cv2.HISTCMP_BHATTACHARYYA)) if prev_hist is not None else 0.0
        med = p95 = 0.0
        if prev_gray is not None and not black:
            fl = cv2.calcOpticalFlowFarneback(prev_gray, gray, None, 0.5, 3, 15, 3, 5, 1.2, 0)
            mag = np.hypot(fl[..., 0], fl[..., 1]) / diag * fps
            med, p95 = float(np.median(mag)), float(np.percentile(mag, 95))
        # salient proxy: brightest 1% blob centroid and its local contrast
        sx = sy = scon = float('nan')
        if not black:
            thr = np.percentile(Yd, 99)
            m = Yd >= thr
            if m.any():
                ys, xs = np.nonzero(m)
                sx, sy = float(xs.mean() / sw), float(ys.mean() / sh)
                k = np.ones((9, 9), np.uint8)
                ring = cv2.dilate(m.astype(np.uint8), k, iterations=2).astype(bool) & ~m
                scon = float(Yd[m].mean() - (Yd[ring].mean() if ring.any() else Yd.mean()))
        sharp = float(cv2.Laplacian(gray, cv2.CV_32F).var()) if not black else 0.0
        rows.append(dict(frame=i + 1, t=round(i / fps, 4), luma=round(mean_l, 5), p99=round(p99, 5), black=bool(black),
                         hist_d=round(hd, 4), flow_med=round(med, 5), flow_p95=round(p95, 5),
                         sal_x=None if math.isnan(sx) else round(sx, 3), sal_y=None if math.isnan(sy) else round(sy, 3),
                         sal_contrast=None if math.isnan(scon) else round(scon, 4), sharp=round(sharp, 2)))
        thumbs.append(cv2.resize(bgr, (a.thumb_w, int(round(a.thumb_w * H / W))), interpolation=cv2.INTER_AREA)[..., ::-1].copy())
        prev_gray, prev_hist = gray, hist
        i += 1
    cap.release()
    return fps, (W, H), rows, thumbs


def segment(rows, fps, a):
    n = len(rows)
    d = np.array([r['hist_d'] for r in rows])
    blk = np.array([r['black'] for r in rows])
    bounds = set([0])
    for i in range(1, n):
        if blk[i] != blk[i - 1]:
            bounds.add(i)
        elif not blk[i]:
            loc = np.median(d[max(1, i - 6):i]) if i > 1 else 0
            if d[i] > a.cut_thr and d[i] > 3 * loc + 0.05:
                bounds.add(i)
    b = sorted(bounds) + [n]
    shots = []
    for k in range(len(b) - 1):
        s, e = b[k], b[k + 1]
        seg = rows[s:e]
        kind = 'black' if all(r['black'] for r in seg) else 'image'
        shots.append(dict(idx=len(shots) + 1, kind=kind, f0=s + 1, f1=e, t0=round(s / fps, 3), t1=round(e / fps, 3),
                          dur=round((e - s) / fps, 3),
                          luma_mean=round(float(np.mean([r['luma'] for r in seg])), 4),
                          flow_med_mean=round(float(np.mean([r['flow_med'] for r in seg])), 4),
                          flow_p95_max=round(float(np.max([r['flow_p95'] for r in seg])), 4)))
    # merge micro image segments produced by flicker (<min_shot) into previous image shot: flag only
    for s in shots:
        s['flag'] = 'micro' if (s['kind'] == 'image' and s['dur'] < a.min_shot) else ''
    return shots


def audio(path, fps, n):
    tmp = os.path.join(tempfile.gettempdir(), 'mv_audio_%d.wav' % os.getpid())
    try:
        r = subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', path, '-vn', '-ac', '1', '-ar', '16000', tmp],
                           capture_output=True)
    except FileNotFoundError:   # no ffmpeg: image measures only
        return None
    if r.returncode != 0 or not os.path.exists(tmp):
        return None
    sr, x = wavfile.read(tmp)
    os.remove(tmp)
    x = x.astype(np.float32) / (32768.0 if x.dtype == np.int16 else 1.0)
    hop = sr / fps
    rms = []
    for i in range(n):
        seg = x[int(i * hop):int((i + 1) * hop)]
        rms.append(20 * math.log10(max(1e-6, float(np.sqrt((seg ** 2).mean())) if len(seg) else 1e-6)))
    # spectral flux onsets (10 ms hop)
    h, w = 160, 512
    frames = [x[j:j + w] * np.hanning(w) for j in range(0, len(x) - w, h)]
    if not frames:
        return dict(rms_db=rms, onsets=[])
    S = np.abs(np.fft.rfft(np.array(frames), axis=1))
    flux = np.maximum(0, np.diff(np.log1p(S), axis=0)).sum(1)
    flux = gaussian_filter1d(flux, 1.5)
    thr = np.median(flux) + 2.5 * np.std(flux)
    pk = [k for k in range(1, len(flux) - 1) if flux[k] > thr and flux[k] >= flux[k - 1] and flux[k] >= flux[k + 1]]
    pk = sorted(pk, key=lambda k: -flux[k])
    chosen = []
    for k in pk:
        if all(abs(k - c) > 15 for c in chosen):
            chosen.append(k)
        if len(chosen) >= 25:
            break
    on = sorted((round((k + 1) * h / sr, 3), round(float(flux[k] / (flux.max() + 1e-9)), 3)) for k in chosen)
    return dict(rms_db=[round(v, 2) for v in rms], onsets=on, peak_db=round(float(20 * math.log10(np.abs(x).max() + 1e-9)), 2),
                silence_s=round(sum(1 for v in rms if v < -50) / fps, 2))


def label(im, text, gain):
    im = Image.fromarray(np.clip(im.astype(np.float32) * gain, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(im)
    f = font(max(10, im.width // 11))
    d.rectangle([0, 0, im.width, f.size + 4], fill=(0, 0, 0))
    d.text((3, 1), text, fill=(255, 230, 0), font=f)
    return im


def sheet(items, out, cols=8, title=''):
    if not items:
        return
    w, h = items[0].size
    rows = (len(items) + cols - 1) // cols
    th = 26 if title else 0
    S = Image.new('RGB', (cols * w, rows * h + th), (35, 35, 35))
    if title:
        ImageDraw.Draw(S).text((6, 4), title, fill=(220, 220, 220), font=font(16))
    for k, im in enumerate(items):
        S.paste(im, ((k % cols) * w, th + (k // cols) * h))
    S.save(out)


def strip(rows, shots, aud, fps, out):
    n = len(rows); Wp, Hp = 1600, 420
    S = Image.new('RGB', (Wp, Hp), (18, 18, 18)); d = ImageDraw.Draw(S); f = font(12)
    X = lambda i: int(40 + (Wp - 60) * i / max(1, n - 1))
    lanes = [('luma', [r['luma'] for r in rows], (240, 200, 90)),
             ('flow p95 (diag/s)', [r['flow_p95'] for r in rows], (90, 200, 240)),
             ('audio RMS dB', (aud['rms_db'] if aud else [0] * n), (200, 120, 240))]
    lh = (Hp - 40) // 3
    for k, (name, v, col) in enumerate(lanes):
        y0 = 20 + k * lh; v = np.array(v, float)
        lo, hi = (np.nanmin(v), np.nanmax(v)) if name != 'audio RMS dB' else (-70.0, 0.0)
        if hi - lo < 1e-9:
            hi = lo + 1
        d.text((4, y0), name, fill=col, font=f)
        pts = [(X(i), y0 + lh - 6 - (lh - 22) * (min(max(v[i], lo), hi) - lo) / (hi - lo)) for i in range(n)]
        d.line(pts, fill=col, width=1)
    for s in shots:
        x = X(s['f0'] - 1)
        d.line([(x, 14), (x, Hp - 20)], fill=(255, 60, 60) if s['kind'] == 'image' else (90, 90, 90), width=1)
    for sec in range(0, int(n / fps) + 1):
        x = X(sec * fps); d.text((x - 4, Hp - 16), str(sec), fill=(160, 160, 160), font=f)
    S.save(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('video'); ap.add_argument('--out', required=True)
    ap.add_argument('--work-w', type=int, default=180); ap.add_argument('--thumb-w', type=int, default=160)
    ap.add_argument('--sheet-fps', type=float, default=1.0); ap.add_argument('--dense', default='')
    ap.add_argument('--gain', type=float, default=1.0, help='display gain for sheets only (dark films)')
    ap.add_argument('--cut-thr', type=float, default=0.45); ap.add_argument('--black-p99', type=float, default=0.06, help='99th pct display luma below which a frame is black (grain-tolerant)')
    ap.add_argument('--min-shot', type=float, default=0.25)
    ap.add_argument('--font', help='optional TrueType font file for sheet labels')
    a = ap.parse_args()
    global FONT_FILE
    FONT_FILE = a.font
    os.makedirs(a.out, exist_ok=True)
    fps, (W, H), rows, thumbs = analyse(a.video, a)
    shots = segment(rows, fps, a)
    aud = audio(a.video, fps, len(rows))
    img = [s for s in shots if s['kind'] == 'image' and not s['flag']]   # micro segments = flashes/flicker, reported apart
    durs = np.array([s['dur'] for s in img]) if img else np.array([0.0])
    dur = len(rows) / fps
    cuts = [s['t0'] for s in shots[1:]]
    dens = [sum(1 for c in cuts if w <= c < w + 5) for w in np.arange(0, dur, 5)]
    stats = dict(file=os.path.basename(a.video), fps=fps, width=W, height=H, frames=len(rows), duration_s=round(dur, 3),
                 n_segments=len(shots), n_image_shots=len(img), n_micro_segments=sum(1 for s in shots if s['flag']),
                 black_s=round(sum(s['dur'] for s in shots if s['kind'] == 'black'), 3),
                 shot_dur_median=round(float(np.median(durs)), 3), shot_dur_mean=round(float(durs.mean()), 3),
                 shot_dur_cv=round(float(durs.std() / (durs.mean() + 1e-9)), 3), cuts_per_5s=dens,
                 flow_med_mean=round(float(np.mean([r['flow_med'] for r in rows if not r['black']] or [0])), 4))
    json.dump(dict(stats=stats, shots=shots, audio=dict(onsets=aud['onsets'], peak_db=aud['peak_db'], silence_s=aud['silence_s']) if aud else None,
                   params=vars(a) | {'video': os.path.basename(a.video), 'out': None}),
              open(os.path.join(a.out, 'metrics.json'), 'w'), indent=1)
    with open(os.path.join(a.out, 'frames.csv'), 'w') as fcsv:
        keys = list(rows[0].keys()) + ['rms_db']
        fcsv.write(','.join(keys) + '\n')
        for k, r in enumerate(rows):
            fcsv.write(','.join(str(r[x]) for x in keys[:-1]) + ',' + (str(aud['rms_db'][k]) if aud else '') + '\n')
    # sheets
    g = a.gain
    step = max(1, int(round(fps / a.sheet_fps)))
    sheet([label(thumbs[i], tc(i / fps), g) for i in range(0, len(thumbs), step)],
          os.path.join(a.out, 'sheet_uniform.png'), 8, f"uniform {a.sheet_fps} fps  gain x{g}")
    sh_items = []
    for s in shots:
        for i in sorted({s['f0'] - 1, (s['f0'] + s['f1']) // 2 - 1, s['f1'] - 1}):
            sh_items.append(label(thumbs[i], f"#{s['idx']} {tc(i / fps)}", g))
    sheet(sh_items, os.path.join(a.out, 'sheet_shots.png'), 9, f"segments first/mid/last  gain x{g}")
    for (t0, t1) in parse_ranges(a.dense):
        idx = range(max(0, int(t0 * fps)), min(len(thumbs), int(t1 * fps) + 1))
        sheet([label(thumbs[i], tc(i / fps), g) for i in idx], os.path.join(a.out, f'sheet_dense_{t0:g}-{t1:g}.png'), 8,
              f"every frame {tc(t0)}-{tc(t1)}  gain x{g}")
    strip(rows, shots, aud, fps, os.path.join(a.out, 'strip.png'))
    # summary
    L = [f"# Measures - {stats['file']}", '',
         f"{W}x{H} | {fps:g} fps | {len(rows)} frames | {dur:.2f} s | segments {len(shots)} (image {len(img)}, micro {stats['n_micro_segments']}) | black {stats['black_s']} s",
         f"Image segments >= {a.min_shot} s (micro excluded: flashes/flicker): median {stats['shot_dur_median']} s, mean {stats['shot_dur_mean']} s, CV {stats['shot_dur_cv']} | cuts per 5 s {dens}",
         '', '| # | kind | start | end | duration | luma | flow med | flow p95 max | flag |', '|---|---|---|---|---|---|---|---|---|']
    for s in shots:
        L.append(f"| {s['idx']} | {s['kind']} | {tc(s['t0'])} | {tc(s['t1'])} | {s['dur']} | {s['luma_mean']} | {s['flow_med_mean']} | {s['flow_p95_max']} | {s['flag']} |")
    if aud:
        L += ['', f"Audio: peak {aud['peak_db']} dBFS, silence (<-50 dB) {aud['silence_s']} s",
              'Major onsets (t, relative strength): ' + ', '.join(f"{tc(t)} ({v})" for t, v in aud['onsets'])]
    L += ['', "Limits: a 'cut' = histogram break or black/image switch; an abrupt content change inside a continuous shot (appearance, flash) counts as a cut, and a slow dissolve or a cut between shots of the same set and light can be missed; check on the sheets. Pixel/audio measures only; 'salient' = brightest region (not gaze); flow = camera and subject mixed; nothing was listened to."]
    open(os.path.join(a.out, 'summary.md'), 'w', encoding='utf-8').write('\n'.join(L) + '\n')
    print('\n'.join(L[:4]))
    print('written', a.out)


if __name__ == '__main__':
    main()
