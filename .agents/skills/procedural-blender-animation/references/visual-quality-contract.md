# Visual quality contract: from references to gates

Load this before building a set, a look, an asset, an effect or a shot whose visual level the client will judge. It turns "make it look like this" into observable criteria, an asset strategy, budgets and gates with evidence. It does not promise cinematic quality: it makes the target checkable and stops work at the right places. Fill `templates/quality-contract.md` and lint the JSON with `scripts/quality_contract.py`.

## 1. Admission: inspect the references before writing scene code
- Open every reference at full size and in crops with `vision_analyze` (or the agent's image viewer). For a video, read its metadata and extract frames at the useful timecodes; do not claim a playback you did not do.
- Write, per reference: what it is a reference FOR (set density, material, light, framing, motion, effect), what is observed, what is a hypothesis, what you propose. A render reveals neither the software nor the construction method.
- If an earlier render of the project exists, compare it side by side with the reference in the same framing and list the gaps by gain/cost before touching anything.
- **Completion:** every reference has `inspected: true`, a purpose and written observations. No scene code before this table exists.

## 2. Translate references into observable criteria
Each criterion says WHAT is visible, WHERE, at WHAT size, and WHICH evidence proves it. Cover the axes the brief needs:

| Axis | Observe | Typical evidence |
|---|---|---|
| Mass and scale | silhouettes, proportions, human-scale anchors (doors, steps, railings, seats), lens and camera height | full still, side by side with the reference, scale stand-in |
| Macro detail | massing, setbacks, roof lines, large openings, prop silhouettes | clay render in the shot camera |
| Meso detail | recessed openings, frames, sills, trims, mullions, panel gaps, bevels that catch light, contact shadows | 1:1 crop, clay |
| Micro detail | texture grain at physical scale, wear where use happens, roughness breakup | 1:1 crop |
| Materials | separation of surfaces by albedo, roughness, specular, transmission; glass with depth behind it | crops under the key light |
| Lighting | dominant source, ratios, shadow direction consistent with sources, practicals that visibly light something | full still, luminance stats (mean, clipped %) |
| Composition | foreground / midground / background planes, focal hierarchy, eye path, negative space | still in the delivery camera |
| Atmosphere | aerial perspective, haze or volumes that separate depth planes | still with and without the effect |
| Motion, FX, delivery | see `references/fx-and-simulation.md`, `references/mechanical-motion.md`, `three-d-finishing` | real-time clip, dense frames, probes, metadata |

"Cinematic", "premium", "AAA", "photoreal" or "studio quality" are not criteria. Keep them only as a mood word next to conditions such as the ones above; the linter rejects criteria made of such adjectives.

## 3. Fidelity tier: decide it, label it, never lower it silently
- **high**: final assets carry at least two detail scales (macro/meso/micro) and the materials, lighting, composition and scale criteria. A proxy is allowed only when labelled, with the gate before which it is replaced.
- **stylized**: low-poly, flat-shaded or graphic by explicit art direction. It still needs criteria (silhouette, palette, consistency, edge treatment).
- **proxy_preview**: blocking, animatic or capability test. Never delivered as the final of a high-fidelity order.
Scripted construction does not mean primitives, and quality does not require building everything from scratch: see §4.

## 4. Asset strategy: build, source or generate, per asset
For each asset record role (hero / support / background), camera distance, deformation needs and how many times it is seen. Then choose:
- **Parametric build** when the design is specific, must vary, or must deform: model the detail scales the camera sees (openings cut with real depth, trims, insets), not a single bevelled box with a busy texture.
- **Library or scan asset** when a credible generic object exists (street furniture, vegetation, rocks, furniture, PBR surfaces, HDRI skies). Read the licence on the official site at download time, then record URL, licence, file hash and any modification. Example: Poly Haven and ambientCG both state on their licence pages that their assets are CC0; re-check the page when you use them.
- **Generated or client asset**: record source, rights and the exact file used.
- Bound the library search time. If nothing suitable exists, build it with the same detail-scale criteria. Never ship a poor proxy as the final hero prop.
- Integration cost counts: units and scale, material conversion, polygon and texture budget, licence notice.
- **Completion:** the asset table has a source, fidelity label and provenance for every asset; external files have hashes.

## 5. Budgets: memory, level of detail and visibility
- Measure, do not guess: render one representative frame at final settings and record time and peak GPU/CPU memory with the tools the machine has.
- Spend detail where the camera looks: density and texture resolution follow screen coverage; repeated objects are instanced (linked mesh data or instances), not duplicated meshes.
- Blender's Simplify panel offers Max Subdivision, Texture Size Limit, Camera Cull and Distance Cull (Blender 5.3 manual). The Python names `render.use_simplify`, `render.simplify_subdivision_render`, `cycles.texture_limit_render`, `cycles.use_camera_cull` and `cycles.use_distance_cull` were verified on 5.3 by `scripts/blender_recipe_check.py`; re-run it on another version. Culled objects can still matter through shadows and reflections: check the render after enabling culling.
- Volumes, refraction and many transmissive bounces dominate cost: measure them separately before the final render.

## 6. Gates and the evidence each one needs
| Stage | What is judged | Required evidence | Decides |
|---|---|---|---|
| baseline_still | set or environment alone, in the planned framing | full still, 1:1 crops, clay, side by side with references | client or art director |
| integration_still | subject and main props placed in the approved set | the same, plus contact crops and a difference map against the approved baseline outside the new zones | client or art director |
| motion_clip | a short clip at delivery frame rate | real-time playback by a named reviewer, dense frames around events, probes | named reviewer |
| fx_test | an effect: still proof, then a micro clip of about 3 s at the target quality | still at final look, clip watched in real time, cache and cost record | named reviewer |
| final | the delivered media | decoded metadata, frame manifest, playback, artistic review | client |

- A PASS lists its evidence paths. NOT_OBSERVED names who will observe it and when; do not carry it from stage to stage without an owner.
- Temporal criteria never PASS on stills. Green technical checks never stand for the artistic review (`three-d-quality-review/templates/artistic-review.md`).
- Respect the client's stop points: when the client stops after the storyboard or a still, no video is produced until they approve.

## 7. Approvals stay approved
- Freeze each approved milestone: the scene, its dependencies and the approved image in an immutable version, with a hash manifest (`scripts/approval_manifest.py create`). Verify it before and after each later stage (`verify`).
- The next stage opens the approved file read-only and saves a copy under a new name; the build script refuses to write over its source.
- First frame of a new stage = the approved still: compare at the same framing and settings, state the framing tolerance (camera position and rotation delta) and confine differences to the zones the stage was allowed to change.
- When objects are re-parented to a moving parent, preserve their world matrices (`child.parent = p` then `child.matrix_parent_inverse = p.matrix_world.inverted()`, verified on 5.3); snapshot world matrices before and after.
- Before animating an approved still, bake what was evaluated live (booleans, scripted generators, drivers) if it is costly or non-deterministic, and compare geometry counts and bounds before and after.
- Store the delivery render settings in the delivered file, or document the command that overrides them: a packed file that opens at a reduced resolution percentage re-renders at the wrong size.

## 8. Plan the human review early
If the agent cannot play video in real time or listen to sound, name the human reviewer in the brief and prepare a complete preview with timecoded questions before the final milestone. The perceptual check is then scheduled, not repeated as NOT_OBSERVED at every step.

## 9. Diagnose the cheap look
| Symptom | Likely cause | Check | Fix direction |
|---|---|---|---|
| Set reads as greybox or toy | facades and props are single boxes; one flat material per object | clay render: no meso relief, no contact shadows | cut openings with depth, add trims and insets, or declare the stylized tier |
| "Detail" is noise | the same procedural noise on every surface | crops: one frequency everywhere, unrelated to use | tie wear to geometry and use: edges, bases, traffic paths, drips under sills |
| Glow, haze or bloom does the work | effects hide missing geometry | render with post and atmosphere off | add the missing detail first, then dose the effect |
| Floor is a mirror | uniform wetness or low roughness | crop: no grain, joints or wear | keep the dry material, vary wetness, localise water where it would collect |
| Obvious repetition | identical instances at camera height | count repeats in frame | variants, rotation, scale, material variation |
| Glass reads as flat | single transparent plane | crop: nothing behind or in it | thickness, frame, reflections, an interior or backing with depth |
| Imported look | palette, time of day or set type copied from a past project | compare the brief | derive every look choice from the current references |
