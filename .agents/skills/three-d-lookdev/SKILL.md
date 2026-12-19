---
name: three-d-lookdev
description: "Use when developing 3D materials, light and render look."
version: 0.2.0
author: Carbo, Hermes Agent
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [3d, lookdev, materials, lighting, rendering]
    related_skills: []
---
# 3D Lookdev: Material, Light and Image

Develop a reproducible look from the project's target.
The pilot remains `procedural-blender-animation`; lookdev owns materials, lighting and the rendered look.
Do not move the character or change the acting to solve a lighting problem.

## When to Use
- Build a look bible, a palette, a value hierarchy and materials.
- Compare PBR, NPR or hybrid solutions according to the brief.
- Diagnose rendering, aliasing, noise, temporal instability or compositing mismatches.
- Do not use to impose an inherited style or render pipeline.

## Prerequisites
- Read the brief, artistic targets, outputs, aspect ratio, frame rate and delivery conditions.
- Inventory authorized assets, units, approved cameras and representative animated ranges.
- Discover the software, version, engine and resources actually available.
- Read the pilot and its [shared contract](../procedural-blender-animation/references/agent-contract.md).
- Report a missing contract to the pilot before any shared write.
- Define a single writer per file; have the camera, mesh, rig and animation owners named.
- For a specific Blender feature or setting, consult the official documentation for that version.
- Load `references/workbench.md` and prepare `templates/handoff.md`.

## Inputs and Outputs
- Inputs: target, authorized references, versioned assets and production limits.
- Outputs: bible, documented presets, comparable tests, materials/lights and handoff.
- Define the visual and temporal criteria before choosing the winning variant.
- No engine, shader, palette or view transform is universally prescribed.

## Procedure
### 1. Write the target bible
Describe the palette, value ranges, material families and scale of detail.
Tie each choice to the intended read, the subjects and the delivery media.
Distinguish sequence-wide constants from intentional per-shot variations.
When the client supplies a more accomplished reference, inspect its images first and translate the gap into visible criteria: set geometry and richness, materials and texture scale, light and value hierarchy, compositing and depth. Examine motion and sound only when those media are in the mandate and actually accessible; the reference's source code is not a prerequisite for analysing its images. Rank the transpositions by gain and cost in the project's quality contract (`procedural-blender-animation/references/visual-quality-contract.md`). Keep the mood the client explicitly chose; never invent how the reference was made. For a detailed set, follow `references/workbench.md` §9-10.
**Output:** bible with authorized reference images, observations and visible criteria.
**Gate:** a comparison can be judged against these criteria, not just "looks nicer".

### 2. Build a stable test bench
Use representative assets and framings without modifying their approved poses.
Lock the engine, version, units, exposure, color management and view transform.
Isolate diagnostic lighting, test materials and output processing.
Save the control; a comparison changes one variable or one declared group.
**Output:** reproducible control scene or configuration with recorded conditions.
**Gate:** differences between variants can be attributed to the modified parameters.

### 3. Develop the materials
Choose PBR, NPR or a mix based on the target and its constraints.
Observe light response, values, reflections, transparency and the scale of relevant patterns.
Check UVs and scale with modeling without silently fixing their source mesh.
Do not use texture to hide a silhouette flaw or poor exposure.
**Output:** named material families, parameters and comparable views.
**Gate:** the intended properties remain readable under representative lighting.

### 4. Design the lighting
Compose the value hierarchy and separation according to the bible and the approved framing.
Test direction, size, intensity and environment through controlled variations.
If the geometry or camera causes the problem, ask its owner for a decision.
For light linking or any specific feature, confirm availability and behavior in the actual version.
**Output:** documented lighting setup and per-shot exceptions.
**Gate:** the subject and the dominant information read without moving the character.

### 5. Test the render over time, when motion is in scope
For a still deliverable, check the full frame and 1:1 crops at delivery resolution; do not make an animation to satisfy this step. When the project moves to motion, reopen the stability check: approval of the still does not replace it.
Choose a clip covering reflections, thin edges, shadows and risky motion.
Compare sampling, aliasing and denoising against non-denoised controls when available.
Evaluate DOF and motion blur only if requested or explicitly proposed.
Confirm options and limits against the official sources for the version in use.
Play clips back at real speed and examine consecutive suspicious frames.
**Output:** still/animated comparisons, measured cost and localized defects.
**Gate:** no distracting defect per the agreed criteria, not just a clean still frame.

### 6. Stabilize compositing and output
Define invariants: color management, exposure, passes, alpha and order of applicable operations.
Separate render fixes from approved creative treatments.
Compare input, composite and encode under the intended delivery conditions.
Do not assume the viewport and the final file share exactly the same display.
**Output:** reproducible output chain with parameters and control images.
**Gate:** no unintended shift in values, color, edges or transparency is observed.

### 7. Qualify and hand off
Validate any global look change first on ONE before/after still: same frame, same camera, scene rebuilt from current sources (not an old render), compared at full size, with what changed, what is invisible and the cost of re-rendering the whole film.
Measure a sample before a long render and have the pilot arbitrate quality vs. cost.
Check consistency across representative shots without flattening intended variations.
Deliver the look sources, authorized dependencies, settings and review evidence.
If no temporal playback or final output was examined, state it explicitly.
**Output:** updated bible and a handoff distinguishing what is settled, limits and external requests.
**Gate:** every criterion has evidence or a missing-check status.

## Tools and Evidence
- Use `read_file` and `search_files` to discover the project's settings and assets.
- Use the available tools to render and open the actual results.
- Examine images with `vision_analyze` when available.
- Record the actual version before citing a feature; do not invent a universal setting.
- Keep parameters, clips, timing measurements and variable changes.
- A series of stills does not prove the absence of flicker on playback.

## Pitfalls
- More samples do not necessarily fix detail aliasing or a poor hierarchy.
- Denoising can change perceived detail; also judge its actual temporal stability.
- An exposure tweak can mask a material problem without solving it.
- DOF and motion blur can hide a defect but can also remove the main information.
- Do not move the subject, modify the camera or rewrite the animation without an interface agreement.
- Switching view transform (for example to a filmic one) without re-balancing exposure turns a scene lit under another transform milky or overexposed: compare mean luminance and clipped-pixel share with the previous version on the same frame. A filmic transform also desaturates strong colours; compensate with saturation in scene-linear before the transform rather than abandoning it.
- A look change judged on a reduced contact sheet hides global overexposure and lost texture: compare at full size, side by side.
- Small fill lights near glossy surfaces show up as coloured discs in reflections: make them invisible to camera and glossy rays where the engine allows, and check a crop.
- An oversized catch light or highlight burns into a flat patch and eats the detail it should reveal: check it on a 1:1 crop.
- An effect or prop placed behind the subject or outside the frame is invisible: project its position into the shot camera before spending render time on it.
- Emission, bloom and haze do not replace geometry or material detail: judge the frame with post and atmosphere off (`procedural-blender-animation/references/visual-quality-contract.md` §9).
- Separate world lights from presentation fills: a sun, a street lamp or a physically motivated reflection does not follow the camera. A camera-driven rim or catch light is acceptable only as an explicit, approved choice; recompute it at each shot change and check the transitions. Parent a fill to a moving subject only when its role justifies it.
- Set elements pushed by wind, impacts or gravity: choose simulation or approximation from the interactions the camera shows, and check a shared force direction, inertia and contacts before adding noise (`procedural-blender-animation/references/fx-and-simulation.md`).
- For an NPR look (toon, pencil) without changing engine, re-shade in compositing from one render's passes (albedo, normal, depth, object index). Derive shading as denoised beauty ÷ albedo, never from raw, non-denoised light passes, which carry the noise into the stylised result.
- Test a look or an animated effect on a short clip of a representative shot, not the whole film, and keep linear EXRs so exposure and grade can be corrected without re-rendering.
- Procedural surfaces plateau short of photorealism on organic materials; the last step usually comes from photographic textures (scanned, licensed or generated). Keep the geometric relief and layer the photo albedo on it.
- A generated or photographed texture must carry no lighting: ask for orthographic, flat diffuse light, no specular highlights, no shadows; reject or de-light any image with baked reflections, or its light fights the render's and the surface reads as CG again. Derive height, normal and roughness from the albedo; map whole cut faces with a planar projection and make tiling textures seamless for sides.
- Small transparent elements on an already glossy surface (droplets, beads) stay invisible without a dedicated glossy-only light linked to them alone; disable their shadows when caustics are off, and size them for their on-screen scale or plan a close-up.
- Compare view transforms (neutral, AgX, filmic) on the same frame before locking: on saturated subjects one transform can wash colours or shift them toward pink.
- Link rim lights to the subject collection so they do not burn the set.
- Do each lookdev step in a new versioned folder (copy of the previous sources, interface proved by a script) so staging plugs in unchanged.
- A light volume (steam, smoke) that boils is driven by noise evolving too fast; aim for slow evolution and measure on-screen speed (optical flow on the volume rendered alone) before and after.

- A material that reads as plastic or wax: diagnose in this order, one change at a time on a fixed crop next to the same crop of the reference: silhouette and scale, visible repetitions, contacts, roughness and specular response, and only then texture and subsurface. Most of the gain comes from the first steps.
- Subsurface radii that differ strongly per channel shift the hue of thin parts (edges, drips, rims) toward the channel that scatters least, which reads as wax. Keep the radii nearly equal, carry the tint in the base colour, and keep the subsurface scale below the real thickness of the thinnest parts.
- Do not set a colour by sampling pixels of a reference photo: a pixel includes the capture lighting and exposure, so the sampled value is shifted (often too red or too pale). Adjust by small offsets judged by eye side by side with the reference.
- A wet or greasy surface reads from one sharp, well-placed specular highlight, not from a clear coat over the whole object; a uniform coat reads as varnish.
- A material approved in a close-up must be re-checked in every shot that shows it: a wider lens, another light balance or a staging light can turn a saturated colour pale or shift its hue. If a lighting fix leaves the before/after crop unchanged, the cause is in the material; correct it there for those shots and record the change.
- Thin organic sheets (leaves, folded layers) read as plastic when built as one smooth continuous sheet: model several separate pieces with a thick pale rib, raised veins, uneven torn or ruffled edges that overhang and fall, then add moderate translucency visible against the light.

## Verification
- [ ] Bible ties palette, values, material and detail to criteria from the brief.
- [ ] Tests isolate variables and declare exposure, lighting and view transform.
- [ ] PBR/NPR chosen according to the target, not an imposed preference.
- [ ] Specific features confirmed for the actual version and engine before use.
- [ ] Sampling, aliasing, denoise, DOF and motion blur addressed according to applicability.
- [ ] Animated clips played back, or temporal status explicitly `NOT_OBSERVED`.
- [ ] Compositing and encoding invariants checked against controls.
- [ ] Handoff includes `PASS`, `REVISE`, `BLOCKED`, `NOT_OBSERVED` and evidence.
