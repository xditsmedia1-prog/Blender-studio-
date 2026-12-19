# Audit of an existing cut: measure without rewriting (optional)

Use this protocol only when the client brings an existing film to improve or to arbitrate. A film designed from scratch has no audit; the directing role measures its own animatic with the same tools (`workbench.md`).

The auditor modifies nothing. It produces a baseline the directing role can challenge. When several agents are available, the auditor is a different session from the director.

## 1. Viewing
1. Watch the whole film without pausing **if the tool really allows temporal playback**. Otherwise declare: "observation through frames sampled at N fps + measures; fine rhythm, sound and comfort NOT_OBSERVED".
2. Note perceived intent, striking moments and confusions with timecodes (mm:ss.mmm).
3. An agent without a video player: extract dense sheets (at least 4 fps on key passages, every frame around cuts) and read the audio metrics as **measures**, not as listening.

## 2. Reproducible measures
```bash
python3 scripts/measure_video.py <film.mp4> --out audit/metrics [--sheet-fps 2] [--dense 13.2-14.8]
```
Produces `metrics.json` (shots, cuts, stats), `frames.csv`, `summary.md`, time-stamped `sheet_*.png` and `strip.png` (luminance / motion / audio curves). Record:
- cuts and durations (median, dispersion, density per 5 s), black segments;
- luminance, salient region (brightest local region) and its contrast, global motion (median flow, p95 in diagonals/s);
- audio: RMS envelope, major onsets; **position of the peaks relative to the visual events**;
- exposure of required elements: first instant each piece of information is readable, reading duration.

## 3. Observation → hypothesis → testable action
Mandatory format:
> `00:08.200`: observation: the target leaves the frame at the change of direction. → hypothesis: the cut hides the change. → testable action: compare a take that keeps the target on screen.

Give 2-3 precise **strengths to preserve** and 2-3 weaknesses, then **3 testable hypotheses** ranked by expected impact.

## 4. Grid (1 fails · 2 weak · 3 partial · 4 convincing · 5 very convincing · N/A)
Every score of 1, 2 or 5 cites a moment or an observable reason.

| Technical block | Question |
|---|---|
| Comprehension | Are action, cause and result understood in the right order? |
| Spatial and temporal continuity | Are positions and action followed across cuts? |
| Readability of key information | Are the necessary elements visible long enough, at the right time? |
| Motion and finish | Are moves, cuts and speed changes controlled? |

| Artistic block | Question |
|---|---|
| Main effect | Is the requested effect felt, and when? |
| Progression and contrast | Do build-up, tipping point and breath serve the intent? |
| Strength of the directing | Do framing, timing and sound have a reason, or could they move without loss? |
| Impact / wish to keep watching | Does the viewer want to stay until the outcome? Which moment stays in memory? |

## 5. Deliverable
`templates/audit-report.md` filled in: timeline, measures, grid, strengths, weaknesses, hypotheses, observation limits (frame rate, audio, tool). Mark "measured", "estimated", "not observable" (e.g. real lens and distance from pixels = estimated; viewer gaze = not observable without eye tracking).
