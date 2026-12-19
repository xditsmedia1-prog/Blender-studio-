# Environments and props: construction that reads at camera distance

Load this when modeling sets, architecture, street or interior dressing, vegetation, vehicles or other hard-surface props for a shot whose fidelity tier is high (see `procedural-blender-animation/references/visual-quality-contract.md`). Nothing here prescribes a style, period, climate or set type: apply the construction logic to whatever the brief asks for.

## 1. Plan by camera, depth planes and detail scales
- Start from the shot camera and its three depth planes. Foreground elements carry micro detail, midground elements meso detail, background elements a readable silhouette and value.
- List for each visible element the macro (massing), meso (construction relief) and micro (surface) features the camera resolves at delivery size. Model what the camera resolves; leave the rest to material or omit it.
- Build the frame first, then extend: a single rich frame beats a large simplified world.

## 2. Buildings and architecture
- A facade is a construction, not a box: openings cut with real depth (reveals, sills, lintels, frames, glazing set back), floor lines, trims, cornices, pilasters, balconies, gutters and downpipes, services where they would be. A single bevelled box with a busy texture reads as a greybox under any light.
- Keep architectural logic consistent: storey heights constant within a building, openings aligned to floors and structure, entrances at street level, materials chosen by function (base, walls, trim, roofing), signage placed where a business would put it.
- Openings show something behind them: an interior with depth, a backing with parallax, curtains, or darkness that still has reflections on the glass.
- Vary buildings by plan, height, rhythm and material, not only by colour.
- Booleans with exact solvers give clean openings; evaluate their cost per frame if the scene will animate, and bake them when they are re-evaluated on every frame.

## 3. Props and dressing
- Every prop tells use: who passes here, what happens, what time of day or season it is. Place props by function (near doors, along kerbs, on tables) and in believable quantities, not scattered to raise a count.
- Hero props get the same detail scales as the set around them; a low-poly proxy next to a detailed facade breaks the frame.
- Ground contact: props sit, lean or are fixed; add contact shadows, small gaps and wear where they touch.

## 4. Vegetation
- Build the hierarchy trunk → branches → leaf groups → leaves or leaflets; give leaves thickness or alpha cards with real shapes, plus dry and damaged elements.
- Use several variants and vary rotation, scale and age; count identical silhouettes in frame and break obvious repeats.
- Instance repeated plants (shared mesh data) to stay within memory; check the memory budget on a representative frame.
- If wind moves vegetation, simulate or drive it from one consistent wind field (`procedural-blender-animation/references/fx-and-simulation.md`).

## 5. Hard-surface vehicles and machines
- Define the body from controlled sections (plan, elevation, cross-sections) so silhouette and character lines are deliberate; then cut wheel arches, cabin, panel gaps and recesses with exact booleans and smooth by angle.
- Separate parts that move or read as different materials: wheels, glazing, trims, lights, interior.
- Model what the shot shows: underbody and hinges only if the camera sees them. Record what was omitted in the asset sheet.
- For motion, keep wheels as separate objects with their pivot on the axle and a radius stated in the asset sheet (`procedural-blender-animation/references/mechanical-motion.md`).

## 6. Library assets inside a built set
- Check licence and provenance on the official page at download; record URL, licence and file hash.
- Convert units and scale, re-check materials under the project's lighting, and match their detail level to their neighbours.
- A good library asset in the wrong scale or style is worse than none: judge it in the shot camera.

## 7. Evidence for the gate
- Clay render in the shot camera: meso relief and contact shadows must read without textures.
- Full still and 1:1 crops of foreground and midground.
- Repetition count for instanced elements in frame.
- Budget: triangles after evaluation, memory on a representative frame, cost per frame.
- `procedural-blender-animation/scripts/blender_scene_audit.py` lists unmodified boxes and planes that cover a large part of the camera frame, so each can be confirmed as an intended simple shape, backdrop or labelled proxy.
