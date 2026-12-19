---
name: three-d-mise-en-scene
description: "Use when directing camera, cuts, timing. Measure, audit."
version: 0.2.0
author: Carbo, Hermes Agent
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [3d, blender, directing, editing, camera, retiming, animatic, audit]
    related_skills: [procedural-blender-animation, three-d-staging, three-d-quality-review, three-d-finishing]
---
# Directing: framing, cuts and playback speed, measured

Turn a brief and an animated scene into **one** staging for the whole film where every framing, cut and play speed serves a named effect with a falsifiable prediction, render it as an animatic, and submit it to the client.
The pilot remains `procedural-blender-animation`. This role is **mandatory on any animated shot**: cameras, framing and rhythm are designed here, not set by eye by the pilot.

**Complementarity.** `three-d-staging` owns intent, beats and storyboard (what the viewer must learn, and when). This skill owns framing, cuts, speed and retiming, measured and audited (how the screen delivers it). When both are active, staging hands over its beats and storyboard; directing turns them into cameras, an EDL and an animatic, and reports back any beat that does not read.

**What this skill does not promise.** A technical score measures neither fear, nor human attention, nor talent. Thresholds and weights are starting settings to calibrate, not scientific results.

## When to Use
- Design the shot breakdown of a 3D film or shot: takes, axes, lenses, cuts, slow motions, rhythm.
- Direct a film from scratch in the production phase, in parallel with lookdev, physics and titles.
- Improve the directing of an existing cut (optional audit first: `references/audit-protocol.md`).
- Compare versions or arbitrate an existing cut blindly, **only when the client asks** (`references/blind-evaluation.md`).
- Do not use it to fix rig, body, hands, geometry or materials: pass the request to their owners.

## Prerequisites
- Read the pilot's [agent contract](../procedural-blender-animation/references/agent-contract.md), section "Agent workflow": this role is "Directing" in phase 2 (production).
- Frozen shapes and a frozen scene interface (names, rest positions, camera rig, lights, colour management) exist; otherwise report it to the pilot and stop.
- Brief, duration, format, frame rate and approved references; beats and storyboard from `three-d-staging` when they exist.
- Measured asset dimensions and facing, and a feasibility envelope from the pilot (`references/workbench.md` §0).
- Discover the tools actually available; script requirements are listed in each script header.
- Load `references/workbench.md` and prepare `templates/handoff.md`.

## Inputs and outputs
- Inputs: frozen shapes and scene interface, brief, beats/storyboard, feasibility envelope.
- Outputs, all in the role's own folder:
  - **re-applicable staging script** (from `templates/staging_script.py`): creates cameras, shot markers, light cues, FX helpers and render settings on any version of the model; never touches geometry or materials;
  - **shared timeline** (`edl_check.py --export-timeline`, shape in `templates/timeline.example.json`): fps, frames, cuts, start/end of the final shot, read by titles and finishing;
  - `events.yaml`, `edl.yaml`, render map, the **animatic**, its measures, `templates/director-report.md` and the handoff.

## Working documents
- `references/method.md`: narrative events, framing measures, path vs timing vs retiming, edit graph and score.
- `references/effects-repertoire.md`: from intended effect to levers, success signals and pitfalls; falsifiable predictions.
- `references/blender-recipes.md`: staging script contract, render map frame→(take, τ), masks and framing check, retiming, sound, preview levels.
- `references/workbench.md`: the one-pass run sheet and a diagnostic tree.
- `references/audit-protocol.md` (optional): audit an existing cut without rewriting it.
- `references/blind-evaluation.md` (optional): frozen contract, masking, order, judge sheets, reading results.
- `templates/events.yaml`, `templates/edl.yaml`: formats read by `scripts/edl_check.py` (a passing neutral example).
- `templates/staging_script.py`, `templates/timeline.example.json`, `templates/director-report.md`, `templates/handoff.md`.
- `templates/audit-report.md`, `templates/judge-sheet.md`: only for the optional audit and comparison.
- `scripts/edl_check.py`: validates an EDL against the events (budget, order, reveals, speeds, readability) and exports the render map and the shared timeline.
- `scripts/measure_video.py`: reproducible measures of an MP4 (cuts, shots, luminance, contrast, optical flow, salient region, audio RMS/onsets, time-stamped sheets).
- `scripts/blind_pack.py` (optional): identical encodes, stripped metadata, opaque codes, private key and orders.

## Procedure
### 1. Freeze the contract
Main effect, audience, format, duration budget, editable tracks (image only or image + sound), invariants and the comprehension key (questions + expected answers), written before any render. List explicitly what is **not** an invariant (inherited shot structure, cameras), otherwise the director keeps by caution what it was allowed to change. Conversely, write as invariants the point-of-view choices that define the film (subjective camera, claimed long take, look to camera, format). With synchronized dialogue, forbid retiming and ellipses inside spoken passages. A client mood board gives world and tone, not the breakdown.
**Output:** dated contract. **Gate:** every decision criterion is written before the first render.

### 2. Describe the film as events — `references/method.md` §1
`events.yaml`: intended effect, entities, prerequisites, source window, priority, reveal forbidden before, success question. Mandatory information is not a style preference. Record hypotheses when the brief is incomplete; do not invent events.
**Gate:** each beat from staging maps to at least one event, or its removal is justified.

### 3. Design one staging — §2-4 and `references/blender-recipes.md`
Explore a few cheap candidate takes per event (geography, action, detail or reaction; fixed and moving; a plain solution), varying timing and framing independently, at low resolution on the useful frames only. Eliminate collisions, unwanted occlusions and forbidden framings. Rank with the frozen score, then commit to **one** EDL for the whole film. Every shot, cut and retime gets a named effect and a falsifiable prediction ("after this shot the viewer can say X"). Run `scripts/edl_check.py` to zero errors; log the blocking constraint instead of hiding a failure.
**Output:** `events.yaml`, `edl.yaml`, score table. **Gate:** no blocking error; every warning justified.

### 4. Write the re-applicable staging script and the shared timeline
Export the map and timeline (`--export-map`, `--export-timeline`). Write the staging script from `templates/staging_script.py`: it creates its own objects in its own collection, references subjects by frozen interface names, and fails loudly on a missing name. Run the framing check (pinhole projection of key positions in each camera, first/middle/last frame) and run the script twice to prove idempotence.
**Output:** staging script, timeline, map. **Gate:** script re-applied on the current model gives the same cameras and markers; framing check passes.

### 5. Render the animatic and review it
Choose the cheapest preview level that shows what is judged (`references/blender-recipes.md` §7). Render through the map at real speed; measure with `measure_video.py`; inspect each cut (last/first frames) and each retime frame by frame; check each prediction, with a fresh observer when available, otherwise as declared self-review.
**Output:** animatic, measures, `director-report.md`, handoff. **Gate:** each prediction marked held, failed or not observable.

### 6. Submit and revise
The pilot reviews the animatic and submits it to the client. No final render without approval. Client feedback becomes local edits of the EDL or a take, followed by steps 3-5 on the affected shots only. At integration the pilot applies the staging script on the latest approved look.

### Optional: audit an existing cut or compare versions
Only on client request. Audit the existing cut first (`references/audit-protocol.md`), express it as an EDL rendered at the same preview level as the new staging, then follow `references/blind-evaluation.md` with `scripts/blind_pack.py`. Never choose the winner with the score that selected the cut.

## Pitfalls
- A camera move, a fast cut or a slow motion without a named effect is a penalty, not a gain.
- Cutting fast everywhere flattens the accents; a long take can create suspense or calm depending on context.
- A flash or a luminance or audio peak is not necessarily the event to show.
- Earning points by adding shots: normalize rewards per event or per second of screen time.
- Slow motion must make something readable, prolong an affect or create a contrast; otherwise remove it. Always compare with a version without retiming.
- 2D metrics give neither physical distance nor lens; mark "measured / estimated / not observable".
- Sampled frames are not playback: fine rhythm, sound and motion comfort stay `NOT_OBSERVED` without real playback and listening.
- Do not shorten the main reveal shot to gain rhythm: a reveal under about 1 s reads as too brief even when well prepared.
- To go from a tight insert to the whole subject, try a continuous pull-back of the same camera before a cut; keep cuts for changes of axis or details that bring new information. Product grammar: `three-d-staging/references/workbench.md`.
- A look change (material, colour, FX) made "for readability" belongs to its owner and must be checked full frame on the render, not only by a colour measure: coloured trails can read as abstract rays and erase the action they should clarify.
- A staging saved into a shared .blend is lost when lookdev or physics deliver a new version: deliver a script, never an edited scene.
- A staging script that duplicates or adds lights must carry over the lookdev light linking: a copied key light that lights every object can re-light a material that lookdev had excluded and lit on its own, flattening it. Check approved materials on one final-quality frame per shot after staging.
- `measure_video.py` detects black through the 99th percentile; on dark or grainy films pass `--gain 2` for the sheets, otherwise readable images are judged unreadable.
- Measured "cuts" include lamp flicker, flashes and sudden appearances (`micro` segments); and cuts between shots of the same set and light can be missed: look for isolated one-frame `flow_p95` peaks in `frames.csv` and check frame by frame.
- Put EDL shot edges on the frame grid (multiples of 1/fps); `ease_*` curves reach 0× at the edges and trigger `rate_bounds`: use a point curve for a slow motion that does not freeze.
- A delegated agent (director, auditor, judge) needs: Python environment, the `measure_video.py` command with `--dense` ranges on key moments, an exclusive write folder, the contract, and the duty to declare "sound listened: no" when it only has measures.

## Verification
- [ ] Contract frozen and dated before any render; frozen inputs untouched; no geometry or material edited.
- [ ] `events.yaml` and `edl.yaml` valid (`edl_check.py` without blocking error); warnings justified.
- [ ] One staging for the whole film; every shot, cut and retime has a named effect and a falsifiable prediction.
- [ ] Staging script re-applied on the current model version, idempotent; framing check passed.
- [ ] Shared timeline exported and consistent with the animatic (fps, frames, cuts, final shot).
- [ ] Animatic judged at real speed; cuts and retimes inspected frame by frame; predictions marked.
- [ ] Animatic approved by the client before any final render; handoff with PASS / REVISE / BLOCKED / NOT_OBSERVED.
- [ ] Optional comparison only on request: identical exports, private key apart, sheets locked before unmasking.
