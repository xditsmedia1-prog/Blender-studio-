# Finishing workbench

Proposed methods, not universal recipes nor tests already run. Derive all thresholds and settings from the current brief. No value below prescribes a style, an asset or a set.

## Prepare a verifiable technical sheet
For each input: identifier/version, owner, project-relative path, dimensions, pixel aspect, rational frame rate, first/last frame, bounds convention, duration and handles. Keep source, timeline and output frame rates separate. Make rounding and conversion explicit if they differ; ask the pilot about interpolation/retime trade-offs.
For the composite: canvas, origin/framing, any resizing, pass type, color space, alpha and range. For the output: codec/container, profile, bit depth/pixel format, justified quality setting, color tags, duration, streams and end policy. Do not treat declared metadata as proof of the actual content.

## Editing: diagnose the cut
1. Play a window before/after the cut at real speed with enough context to understand the action.
2. Examine in slow motion and frame by frame if a jump seems unintended.
3. Compare position, motion, direction, eyeline, support and action phase on either side.
4. Check whether the ellipsis is understood and whether the sound prepares, accompanies or contradicts the cut.
5. Record timecodes and source + timeline frames; any proposed fix names its owner.

Symptom → hypothesis to verify → diagnosis:
- Action jump → possible mismatched phase → compare handles and phases, without moving body keys.
- Motion seeming to speed up → possible frame rate conversion/retime → compare settings and source/output spacing.
- Brief flash → possible gap, black, duplicate or out-of-range frame → decode every frame around the cut.
Criterion: intent readable at real speed and no unintended break in the examined coverage. A deliberate break must be approved, not automatically fixed.

## Compositing: check the interfaces
- Align passes by frame identifier, not by simple file order; detect gaps and offsets.
- Check full canvas, crop, overscan, origin, channels and any rescaling.
- Expose the path input → working space → processing → output → display. Identify baked-in transforms and tags that are merely declarative.
- Respect the semantics of data passes; do not arbitrarily apply an aesthetic transform to them.
- Identify straight/premultiplied alpha at the source. For an operation requiring unassociated color, handle unpremultiply/premultiply explicitly, with care at zero alpha, according to the actual software.
- Test edges on light and dark backgrounds, then check their stability in motion. Halo: check alpha convention, filtering, edge contamination and order of operations; none of these causes is certain without diagnosis.
- Check start/end, exposure changes and transparency passages; the absence of a problem on a still is not temporal validation.
Criterion: full range compliant, clean edges on the examined cases, approved look preserved and absence of double transform demonstrated by the graph/settings and a visual comparison.

### Titles over a 3D packshot
- Compose titles in 2D over the rendered frames, not in the 3D scene. Fix the reserved empty zone in the brief (for example the subject on one side, the other side dark) and measure its luminance (mean and 99th percentile) on the render.
- Have the 3D stage write a shared timeline file (fps, frame count, packshot start and end, cuts); a motion-design agent can then build logo, title sequence and compositing script in parallel, tested on a mock plate before the real frames exist.
- To darken the title zone without touching set materials: duplicate the key, link the copy to the subject collection, and during the packshot transfer energy from the original (set) to the copy (subject only).
- A fictional brand (name, tagline, palette) is a reversible default chosen by the pilot, stated to the client, and imitates no real brand.

## Sound: timing and listening
Create a cue sheet: identifier, source/rights, timeline start/end, role, target sync, gain/automation and owner. Compare voice alone, then the mix; preserve the intent of pauses rather than filling every silence. Listen for attacks, transitions, sibilance, breaths, masking and encoding artifacts. Check sample clipping, peaks and the level metrics actually available separately; declare units, method and authorized target.

For each listening pass: file/version, range actually played, speed, channel/device if known and observations. Without accessible audio playback, mark listening NOT_OBSERVED and request an external check; waveforms and measurements do not replace it. No measured clipping does not guarantee a pleasant or intelligible mix.

## Export and playback check
Use `terminal` to discover the versions/options of the available tools, then run an export compliant with the contract. Assume no encoder is installed and no command option exists until verified. Use `read_file` for logs and `vision_analyze` for images that are actually accessible; these tools do not constitute listening, nor automatically continuous video playback.

After encoding, inspect the exact delivered file, not a proxy: metadata, decodability, start/end, every cut, dense passages and sync at start/middle/end. Compute the expected duration with a tool from the bounds and frame rate, then explain any difference via the rounding conventions. Check the full file when required; otherwise record the ranges not played.

## Resume an interrupted render without mixing versions
1. Check the processes and their command lines before resuming: an old "running" status does not prove a render is still computing. List the expected outputs: every frame number of the contracted range and every output type (beauty, passes, previews); compare sets of frame numbers, not file counts or the last frame.
2. For each existing file: decode it (a file that exists can be truncated), and read its manifest line: file hash, render settings fingerprint, hash of the scene that produced it, software version.
3. Reuse a frame only if all of these match the current job; otherwise move it aside (never delete evidence) and re-render it.
4. Include temporal dependencies when re-rendering part of a range: simulations, motion blur across the boundary, temporal denoising, compositing and sound effects tied to those frames.
5. Run `procedural-blender-animation/scripts/approval_manifest.py sequence` on the result: missing or empty frames and padding collisions FAIL; out-of-range (possibly stale) files, wrongly padded files and byte-identical runs are only reported, so explain or remove each one yourself.
6. Count interruption time separately from work and compute time in the report; announce a new media only after the encode of the complete sequence is decoded and checked.
7. Define the ranges each fix invalidates. On ranges assumed unchanged, render a few witness frames from the new scene and compare them with the old ones, recording the difference and the justified tolerance; matching witnesses do not authorize reusing a range whose dependencies changed.
8. Check the exact encoded file, for example `ffprobe -v error -count_frames -select_streams v:0 -show_entries stream=codec_name,width,height,r_frame_rate,nb_read_frames:format=duration,size -of json "<output.mp4>"`, then decode it fully with `ffmpeg -v error -i "<output.mp4>" -map 0:v:0 -map "0:a?" -f null -`; discover the installed tools first and compute the expected count and duration from the contract.
9. Review the boundaries between reused and re-rendered ranges on the final encode. Report "complete sequence", "encoded media", "verified URL" and "perceptual review done" separately: a technically successful resume validates neither motion nor sound.

## Self-contained Blender project and external caches
1. Inventory the dependencies actually consumed: images and tiles, volumes, sounds, fonts, clips, linked libraries, geometry caches, particle/cloth/fluid caches and Geometry Nodes bakes. Separate built-in resources, embedded data and external files; do not assume `pack_all()` covers every family.
2. Ship the external dependencies needed with relative paths, frame range, hash and scene/settings provenance. For a simulation, check both the bake state and the files consumed. If a sequence or cache type cannot be audited exhaustively, name the missing coverage instead of declaring the project self-contained.
3. Reopen the copy in a separate process with auto-run disabled. Check the identity of the loaded file before auditing: an empty `bpy.data.filepath` means no saved file is being examined. Use `--python-exit-code 2` so an audit script's exceptions are not hidden by a successful Blender exit.
4. Check both the exit code and a fresh report for this version; a missing, stale or partial report proves nothing. Keep the dependency audit separate from actual replay. An audit that detects a Python driver must not run it to prove it exists.
5. Report separately: textures packed, dependencies shipped, caches replayed, render reproduced and perceptual quality observed. None of these checks alone is a global validation.

## Verifying without the usual tools
- Without a probing tool, the container structure can still be read (tracks, durations, frame count, resolution) by parsing the file directly.
- Decode a few frames back from the delivered file (start, every cut, end) and compare them with the source frames: this catches offsets, missing frames and colour shifts.
- An audio stream slightly longer than the video can be normal codec padding; check that it is padding and not drift.

## Neutral exercise — to be performed, not executed
Inputs to be provided by the operator: two authorized shots showing a continuous action or an intentional ellipsis, their approved ranges, an alpha pass if available and an optional short soundtrack. No asset is imposed.

1. Write the contract and writer, inventory the inputs; leave the unknowns visible.
2. In an authorized working copy, assemble a cut, composite if needed and place the available cues.
3. Prepare a diagnostic variant isolating one chosen defect: offset range, double transform, wrong alpha convention or out-of-sync cue. Never introduce these defects into the approved sources.
4. Export a compliant version and a clearly labeled variant, if the budget allows.
5. Compare metadata, real playback, slow motion and dense frames around the risk; listen if sound is accessible.
6. Hand over the evidence and request an independent review without revealing an expected verdict.

Acceptance: explicit contract; defect localized with reproducible frames; hypothesis distinguished from fact; fix made in the writer; export re-checked; no sound or temporal quality claimed without observation. If an input, software or listening is missing, return BLOCKED/NOT_OBSERVED on the affected check, not a fictitious result.
