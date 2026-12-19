---
name: three-d-finishing
description: "Use when finishing 3D films. Edit, mix, deliver."
version: 0.2.0
author: Carbo, Hermes Agent
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [3d, finishing, editing, compositing, audio, delivery]
    related_skills: []
---
# 3D finishing: editing, compositing, sound and delivery

A proposed method, independent of software, character and style.
Turn approved shots into a controlled deliverable, without secretly changing their animation or look.
This skill is a craft to delegate on demand; it configures no bot or persistent agent.

## When to Use
- Assemble shots, prepare a composite, sync sound or produce a delivery.
- Fix a finishing defect within the explicitly assigned scope.
- Do not use to repair a rig, body animation, hands or art direction without a separate mandate.

## Prerequisites
- Read the current brief, approved versions and delivery criteria.
- Request the pilot contract `procedural-blender-animation/references/agent-contract.md` if it exists; do not assume it is present.
- If that contract is missing, write an explicit local contract before any writing; do not create or modify the pilot's.
- Discover the software, versions, audio/video playback capabilities and encoders actually available.
- Identify owner and version of each source, frame rate, frame ranges, time units and usage rights.
- Confirm writer, authorized files, exclusions, budget, destination and approver.
- Do not launch a long render or replace an approved delivery without matching authorization.

## Working documents
- Load `references/workbench.md` for diagnostics, the exercise and detailed criteria.
- Fill in `templates/handoff.md` for each delivery or correction request.
- Keep project-specific settings, evidence and assumptions in the project folder, not in this skill.

## Procedure
### 1. Lock the technical contract
- Write down dimensions, display/pixel aspect ratio, rational frame rate and any conversion policy.
- Write down first/last frame, inclusive/exclusive bounds, timecode, handles and expected duration.
- State frame count = frame rate × duration explicitly (for example a 5 s shot at 24 fps is 120 frames); a shorter render is not stretched or interpolated to fill it.
- Define canvas, channels, alpha, bit depth, working space and display/output transform.
- Define container, codec, profile, pixel format, bitrate or quality justified by the destination.
- Define sound present/absent, sample rate, channels, sync and level criteria.
- Do not reuse any frame rate, resolution, aspect ratio or bitrate value from a previous film.
**Output:** explicit specification with blocking ambiguities identified.

### 2. Check the inputs
- Note missing files, duplicates, sequence gaps, mixed versions and unreadable frames.
- Check actual ranges, dimensions, frame rate and duration; do not rely on names alone.
- Compare start/end and representative samples against the approved previews.
- Identify the available passes and their semantics; a missing channel must not be invented.
- Verify approved sources against their hash manifest before using them (`procedural-blender-animation/scripts/approval_manifest.py verify`); a changed approved file is a blocker, not an input.
- Check rendered sequences for missing, empty, stale out-of-range or byte-identical runs of frames (`approval_manifest.py sequence`).
- After an interruption, build the expected inventory per frame and output type, decode the existing files and establish their provenance (scene, scripts, settings) before reusing them; complete only missing or invalidated files, following the resume recipe in `references/workbench.md`. A folder name or a skip-existing option does not certify version consistency.
**Output:** versioned inventory and accepted inputs, or a blocker sent to the owner.

### 3. Edit with continuity
- Compare action matches, screen direction, eyelines, axes, position and scale.
- Examine temporal continuity, ellipses, overlaps, pauses and readability of intent.
- Watch before and after each cut at delivery speed; distinguish intended break from defect.
- Check handles, duplicate frames, flash frames, unintended black and start/end.
- Any retime or interpolation likely to alter weight, contacts or acting goes back to the animation owner.
- Tighten rhythm with in and out points on frames already rendered, not by retiming. Place each voice at (timeline frame of the voice start − film origin frame) / fps, declaring the origin instead of assuming the timeline starts at 1 (a wrong origin shifts the whole track by a frame). Script the assembly (frame copy, per-voice delay, explicit duration) so it rebuilds in one command after each re-render.
**Output:** annotated edit with validated cuts and out-of-scope requests kept separate.

### 4. Composite without degrading the shots
- Check frame range and temporal correspondence of all passes; align their canvas and coordinates.
- Distinguish non-color data, linear images and media already transformed.
- Document where each transform is applied; avoid a second display transform already baked in.
- Check straight/premultiplied alpha and edge handling before merging; test on several neutral backgrounds.
- Preserve required alpha and passes in intermediates; do not confuse an opaque beauty with an alpha master.
- Compare exposure, saturation, sharpness, grain and temporal stability across shots.
- Text held across a cut keeps font, size, anchor and band over its whole range unless a transition is intended; inspect the frames just before and after the cut in the encoded file.
- Do not modify approved materials, lights or look: send a request to the look owner.
- Photographic finishing layer, applied per frame in this order: lens (slight softness, lateral chromatic aberration growing toward the corners, wide faint bloom of highlights, warm halation around strong highlights, natural vignetting), then grain (stronger in shadows and in blue, slightly larger than a pixel, new seed every frame). It removes the too-clean CG feel but does not fix a material that reads as plastic; fix surfaces first.
- Grade options, compared on the same frame: print-film emulation (soft highlight shoulder, slightly cool shadows, compressed saturation) reads as the most photographic; local contrast adds surface relief but hardens edges when pushed; matching a reference photo works by transferring colour statistics (mean and spread per channel in a perceptual space, subject pixels only) at about half strength, since full strength shifts hues. Compute the statistics once on a fixed frame and apply the same transform to every frame, or the colour pumps.
**Output:** consistent composite, traceable color pipeline, edges and temporal behavior checked.

### 5. Edit and mix the sound
- Place authorized cues, voices, ambiences and music according to intent; note their source and timing.
- Check attacks, transitions, fades, silences, sync, voice intelligibility and masking.
- A short film with voice alone feels bare: propose short music and sound effects timed to the frame numbers of the actions (jumps, impacts, props, screens). It is often the cheapest quality gain, since it needs no re-render.
- Measure levels, sample peaks, true peaks and clipping according to the destination; do not impose a universal target. Re-measure on the decoded audio of the delivery file after lossy encoding, whose peaks can exceed the source mix. If a gain correction is needed, keep the cues in place, re-encode, then re-measure the exact delivered file.
- Actually listen to the mix if an audio playback tool is available, at a reasonable level.
- Record the passage listened to, version and conditions; without listening, write NOT_OBSERVED, never "sound validated".
- Level measurements prove neither intelligibility nor the absence of perceptible artifacts.
**Output:** documented mix with separate statuses for measurements and listening.

### 6. Encode explicitly
- Write to a new versioned output; do not overwrite sources or previous approvals.
- Render at delivery resolution. A lower-resolution render is a labelled preview; upscaling it into a "HD" deliverable is fake detail unless the client approved that upscale.
- Choose sampling from a measurement: render one representative frame at two or three sample counts, compare 1:1 crops, and keep the lowest setting with no visible difference; record time per frame.
- Render frame sequences resumably with a per-frame manifest (file hash, settings fingerprint, source scene hash) so a resumed render skips only frames that truly match.
- Record the effective settings: dimensions, frame rate, range, codec, pixel format, color and audio.
- Explicitly define audio/video duration, end policy, padding or trim; avoid implicit truncation.
- Discover the installed encoder's options through its help/documentation; do not invent a command.
- Run a sample before the full export if cost or compatibility is uncertain.
- When the file is shared (messaging, web), deliver a light web version next to the master, at the same resolution and duration, under any requested size limit and with its index at the start of the file for progressive playback (for MP4, `+faststart`); verify its size and duration with a probing tool and keep the master intact. Film grain is costly to compress: a grainy master can be ten times heavier than its web version; check a still of the web version for blocking and banding.
**Output:** a real encoded file and a log of the settings used.

### 7. Play back the delivered file, then hand off
- Re-read the final file's metadata: dimensions, frame rate, duration, streams, channels and available color tags.
- Decode/play start, end, every cut and risky passages; compare against the approved sources.
- Check sync and drift over the duration, color rendering and alpha if required.
- Decode the whole file once (all frames, no errors) and compare the decoded frame count with the contract.
- Compare the first frame with the approved still it continues, and sample frames against approved previews: differences must stay inside the zones the stage was allowed to change.
- To validate motion, provide real-speed playback; stills are not enough.
- Playing samples does not prove the absence of defects in unobserved passages.
- Have an independent critic review it; their check is read-only and does not replace the pilot's approval.
- For review in a chat, attach the verified media itself (the PNG or MP4 actually produced) rather than only a download link, using the chat surface's own attachment mechanism. Where attachments are not supported, give an authorized link and state that limit instead of claiming the media was shown.
**Output:** handoff with evidence, coverage, limits and the decision requested.

### 8. Deliver the source scenes, if requested
- One file per shot or sequence, from the version actually rendered: pack external data with `bpy.ops.file.pack_all()`, then `bpy.ops.wm.save_as_mainfile(filepath=..., copy=True, compress=True)` into a new output (both verified on Blender 5.3 by `procedural-blender-animation/scripts/blender_recipe_check.py`; `copy=True` leaves the open file's path unchanged).
- Reopen the packed file in a separate Blender process before calling it self-contained: `"<blender_executable>" --background --factory-startup --disable-autoexec "<packed.blend>" --python-exit-code 2 --python "procedural-blender-animation/scripts/blender_scene_audit.py" -- --report "<new_report.json>" --expect-packed --expect-no-scripts --expect-fps <fps> --expect-frames <n> --expect-resolution <WxH>` reports external or missing files of every class Blender tracks (images, volumes, sounds, fonts, clips, Alembic/USD caches, libraries, disk caches), text blocks, Python drivers on any datablock, unbaked caches and the stored render settings, without running the file's scripts. `UNVERIFIED` (exit 1) means a fact could not be observed (frame sequences, Geometry Nodes bakes): check it by hand, it is not a pass. Packing textures does not make linked node groups or libraries local; check them.
- Caches that cannot be embedded (fluid, particle, geometry or Alembic/VDB sequences) ship with their directory tree, relative paths and a manifest; archive the whole set if requested. Call a cache "baked" only after checking its state and the data actually read back: a Replay mode, an existing folder or a bake state the API does not expose is UNVERIFIED, not PASS. See `references/workbench.md`, "Self-contained Blender project and external caches".
- In the reopened copy, without the build scripts, evaluate a few non-consecutive frames to confirm that keys, constraints and caches replay on their own; if self-containment is still uncertain, render a small check frame from that copy and compare it with the approved one.
- Animation generated by scripts is baked so the file replays without them; state the software version, the animated range of each file against the range kept in the edit, camera switches, and that changes go through the scripts and a rebuild.
- Store the delivery render settings in the delivered file, or document the command that overrides them; a file that opens at a reduced resolution percentage re-renders at the wrong size.

## Ownership and statuses
- Finishing writer: edit, compositing graphs, sound session and explicitly assigned exports only.
- Rig, body, hands/contacts and look keep their owners; do not modify their sources to hide a defect.
- PASS = criteria of the observed scope satisfied; REVISE = confirmed defect to fix.
- BLOCKED = essential dependency, access or authorization missing; NOT_OBSERVED = check not performed.
- An unobserved critical limit forbids claiming a fully validated delivery.

## Pitfalls
- A video that opens is not necessarily complete, in sync or color-compliant.
- A passing numeric test is worth neither viewing nor listening; name the type of evidence.
- A clean still frame demonstrates neither temporal stability nor a correct match cut.
- A finishing fix must not conceal a wrong contact or an acting defect.
- A sequence that "rendered" can still hide missing, empty or stale frames, or a stuck camera repeating the same image; check the inventory, not the folder size.

## Verification
- [ ] Sources, writers, versions and output contract are explicit.
- [ ] Cuts, canvas, ranges, alpha and color transforms have traceable evidence.
- [ ] Audio measurements and actual listening are distinguished; no listening is invented.
- [ ] The final file's metadata and samples were re-read after encoding.
- [ ] Frame count, frame rate and duration agree with the contract; no undeclared upscale.
- [ ] Approved sources verified intact; delivered scenes reopened and audited when they are part of the delivery.
- [ ] Out-of-scope defects are sent back to their owners without modifying their files.
- [ ] Independent handoff, coverage and limits prevent a false GO.
