# Workbench: measured directing in one pass

Short run sheet for the directing role. Script paths are relative to the skill folder.

## 0. Prepare
- Python 3 with PyYAML for `edl_check.py` (JSON inputs need nothing more); numpy, scipy, pillow and opencv-python-headless for `measure_video.py`; ffmpeg on the PATH for audio and for `blind_pack.py`. Use a project virtual environment.
- Work in your own folder on a copy of the frozen inputs: shapes, scene interface (object names, rest positions, camera rig, lights, colour management), brief, and the staging intent/beats/storyboard when `three-d-staging` produced them. Never write in the shared scene.
- Measure the assets before placing cameras: height, footprint, origin, which way the front faces (compare the screen or face centre with the head or body centre). Every world coordinate and framing check depends on it; verify an orientation hypothesis before building on it.
- Get the feasibility envelope from the pilot: possible and costly actions, number of expressions, available set pieces, shot-count range.
- Measure render cost on 3 representative frames before any estimate.

## 1. Contract and events
- Write the contract: main effect, duration budget, format and frame rate, invariants, non-invariants, and the comprehension key (questions + expected answers) **before any render**.
- `events.yaml` from the brief and the beats (and from the project's timeline functions when they exist: they give exact source windows).

## 2. Design the staging
1. List 2-4 candidate takes per event (geography / action / detail or reaction; fixed / moving) plus a plain solution; render each on its event window at low resolution (about 1/3, few samples).
2. Measure readability (masks or salient region), contrast and motion; fill the score table.
3. Commit to **one** EDL. Give every shot, cut and retime a named effect and a falsifiable prediction. Run `scripts/edl_check.py` until zero errors; justify each remaining warning.
4. Export the render map and the shared timeline (`--export-map`, `--export-timeline`).
5. Write the staging script from `templates/staging_script.py`; run the framing check script (pinhole projection of the key positions) and run the staging script twice to prove it is idempotent.

## 3. Animatic and review
- Render the animatic through the map at the cheapest level that shows what is judged.
- `scripts/measure_video.py` on the animatic; inspect every cut (last/first frame) and every retime frame by frame; check each prediction.
- Fill `templates/director-report.md` and `templates/handoff.md`; the pilot reviews and submits the animatic to the client. No final render before approval.

## 4. After approval
- Revisions are local: edit the EDL or a take, re-run `edl_check.py`, the framing check and the staging script; keep every version reconstructible from its EDL.
- At integration the pilot applies the staging script on the latest approved look; check the camera matrices and marker frames match the approved animatic.

## Diagnostic tree
- The viewer does not know what to fear or expect? → Is the precursor event readable long enough (exposure ≥ `min_read_s`, local contrast)? Otherwise: tighter frame, more time, or a sound pointing at the source.
- The reveal falls flat? → Is there contrast before it (calm, wide frame, silence)? Was the tightest shot size wasted earlier? Is the reveal shot shorter than about 1 s?
- The action becomes confusing after a cut? → Screen direction, axis, scale jump, action phase at the cut.
- The slow motion feels long? → Does it reveal new information? Otherwise shorten or remove it.
- Everything feels restless? → Camera moves without a named effect; freeze shots to reserve motion for the accents.
- The film feels flat despite cuts? → Do the cuts land on action changes and sound accents, or at random?
- An insert must open onto the whole subject? → Try a continuous pull-back of the same camera before a cut (see `three-d-staging/references/workbench.md`, "Product commercial grammar").
