# Method: from events to one measured staging

The directing role designs **one** staging for the whole film. Exploring a few candidate takes per event is a cheap, internal design step (low resolution, only the useful frames); it is not a set of variants for the client. Variants and blind comparison are optional (`blind-evaluation.md`).

## 1. Describe the film before computing the cut
Break the brief into **narrative events**: what the audience must understand, suspect or feel, and in which order. A structure "establish → announce a change → consequence → release" is an example, not a pattern: comedy or a contemplative film can follow another curve. When `three-d-staging` delivered beats and a storyboard, derive the events from them instead of re-inventing the story.

For each event set (see `templates/events.yaml`):
- `id`, `intent` (dominant effect, see `effects-repertoire.md`), `targets` (entities that must be readable);
- `source_window_s` (source time τ), `priority` (high/medium/low), `required` (mandatory information vs style);
- `requires` (comprehension prerequisites), `reveal_not_before_event` (reveal forbidden before);
- `viewer_before` / `viewer_after`, `success_question` (a question a viewer must be able to answer);
- `min_read_s` (target reading time, a hypothesis to calibrate).
If the brief is incomplete, infer a reasonable intent and record it as a hypothesis **before** designing shots. Do not invent events.

### Automatic candidates
- From Blender (preferred): sample object/camera transforms, speeds, direction changes, contacts, distances, light changes, occlusions. Look for starts, peaks and ends; smooth before differentiating; reason in windows.
- From pixels only: cut detection, region tracking, optical flow (`scripts/measure_video.py`); report the uncertainty.
- Cross physical change with narrative importance: a flash is not necessarily the action to show.

## 2. Measure a framing and its dynamics
| Measure | Usable definition | Limit |
|---|---|---|
| Visibility | visible mask pixels / pixels of the projected silhouette without occlusion (same framing); out-of-frame reported apart | low visibility may be intended |
| Size / separation | mask area / image area; gap between edges in normalized diagonals | 2D distance is not physical distance |
| Placement / tracking | normalized mask centre; displacement in diagonals/s; stability of the region of interest | a stable camera is not automatically better |
| Local contrast | target luminance/colour delta vs its surroundings, at comparable exposure | does not predict gaze on its own |
| Motion | median and high-quantile flow, global and inside the target; separate camera and subject | pan, set and zoom bias it |
| Continuity | projected position and direction gap before/after a cut; axis flip, scale jump | a break may be intended |
| Rhythm | shot durations (median, dispersion), cut density per window, cut/peak positions vs events | the mean does not explain the rhythm |
| Temporal readability | continuous time during which position, size, visibility and contrast pass the thresholds; first appearance / first likely reading | thresholds to calibrate |

In Blender, masks come from a Cryptomatte or Object Index pass, or from projecting bounding boxes (`blender-recipes.md`). Use the same resolution, normalization and frame rate for every compared version. Inspect the final render: smoke, blur and occlusions can invalidate a ranking made on masks.

## 3. Camera and time: three distinct optimizations
- **Path** C(s): parametrize by distance when speed must be linear in world units; aim at a target or a composition; try several axes, lenses and distances; eliminate collisions, forbidden framings and unintended occlusions.
- **Timing along the path** s(t): bound speed, acceleration and, when useful, jerk; also optimize rotation speeds. Avoid the same inertia in every shot. An abrupt move can stay if it carries a precise effect.
- **Scene retiming**: source time τ differs from screen time t; play rate r(t) = dτ/dt. Constant rate: r = source duration / screen duration (0.6 s stretched over 1.5 s gives 0.4×). Always compare with a version without retiming. Slow motion must make something readable, prolong an affect or create a contrast. Sample simulations at sub-frames; check particles, contacts, blur and sound sync. Distinguish "speeding up the animation" from "speeding up its playback".
- **Cyclic motion**: speed = stride length × strides per second; do not speed up a loop without displacement and contacts following. For a stylized object or character: preparation → action → settle, with distinct easing curves.

## 4. Choosing shots, cuts and speeds
1. **Generate** a few low-resolution takes per event: fixed and moving; geography / action / detail or reaction; vary the motion timing independently of the framing; include a **plain solution** as a reference for your own decision.
2. **Graph**: node = (source time, take, screen time consumed, events covered); edge = segment up to the next decision point (duration, play curve, optional cut). First version: event order kept, no time reversal and no repetition outside the brief.
3. **Invalid edges**: over budget, camera crossing an object, reveal before its prerequisite, unreadable mandatory event. When nothing passes, log the blocking constraint instead of hiding the failure.
4. **Maximize a global score** by dynamic programming when the state is small enough, else by beam search; sample around events and refine around the best.
5. **Replay** the best cut on a real render, check the rules and commit to **one** staging; record trade-offs and the rejected alternatives in the director report.

```text
Score = Σ_events [priority × useful_readability + intent_fit]
      + fit of the local rhythm to the tempo profile
      − Σ_cuts [continuity confusion + information loss]
      − penalties [redundancy, overload, gratuitous motion, wasted time]
```
- Normalize each component on comparable references before weighting.
- Reward per event or per normalized second of screen time: adding shots must not earn points.
- Typical reveal preference: low visibility before the event, high readability inside its window, no bonus after saturation.
- An expressive cut may have a reduced continuity cost **only for the intended effect**.
- The score selects; it does not prove quality and never serves as the success metric of a comparison.

### Pragmatic implementation (few takes)
With 3-6 takes and about ten events, a hand-run dynamic programming table is enough: score each candidate take per event (readability measured on a low-resolution render, intent fit scored with a justification), then chain them while penalizing cuts (axis jump, scale jump below about ×1.3, unintended reversed motion) and durations outside their range. Write the score table in the director report; it must allow replaying the choice.

## 5. Starting grammar (adapt, do not impose)
- A cut during the start of a movement often goes unnoticed (edit blindness); a cut on a still image shows. Choose depending on whether the cut should hide or mark.
- Action boundaries structure the perception of events more than camera changes alone: cut on a change of action.
- Continuity: keep screen direction and axis unless the break is intended; a too-small scale jump reads as an error (jump cut), a clear jump reads as a choice.
- Active off-screen space: a sound, a shadow or a gaze directed out of frame sustains a threat without showing it.
- Reserve the tightest and longest shot of the sequence for the most important information; do not exhaust shot sizes too early.
- Vertical format: the up/down axis carries depth and falls; lateral entries are short, so plan the action in the height.
- For product or object films, use the commercial grammar in `three-d-staging/references/workbench.md` (section "Product commercial grammar") rather than a copy here.
