# FX and simulation: credible, scoped, proven before the budget

Load this when something must react to a force (wind, gravity, impact, heat) or when the brief asks for fire, explosions, smoke, dust, rain, spray, sparks, debris or speed effects. Effects serve the story: each one has a visible cause and a consequence the viewer reads. Fill `templates/fx-contract.md` per effect and keep it in the quality contract.

## 1. Simulate or approximate: decide on purpose
| Situation | Default | Approximation is fine when |
|---|---|---|
| Passive response to a force: cloth, ribbons, paper, foliage in wind, falling or colliding objects, debris | simulate (cloth, rigid body, particles) | the motion must be exactly art-directed, or the element is tiny on screen; test it in motion against a reference |
| Gas: smoke, steam, fire, explosion fireball | simulate a gas domain, sized to the shot | a distant or brief element; stylised art direction; a light steam wisp built as an animated volume |
| Liquid: pouring, splashing, waves | simulate if the liquid is a subject | spray and droplets as ballistic particles; surface ripples as displacement |
| Machines, vehicles, objects on known paths | deterministic integration (`references/mechanical-motion.md`) | — |
Hand-made waves, sine noise or uniform scaling on something that should react to a force read as rigid and fake. A stylised effect is valid when the brief asks for it and the still and micro clip are approved in that style.
- When a passive element is in the brief, propose simulation yourself (the client may not know the engine has it) rather than waiting to be asked.
- Blender tools by need: cloth + force fields (Wind, Turbulence) for ribbons, flags, curtains, paper; a rigid body world for falling, toppling, bouncing objects; particles + force fields for dust, sparks, confetti; fluid domains (gas, liquid) for smoke, fire and pouring, at a real cost to justify; hair curves with dynamics or Geometry Nodes for hair and fur.

## 2. What makes each class credible
| Class | Cause and source | Forces | Life cycle | Scale and timing cues | Interactions | Cheap tell |
|---|---|---|---|---|---|---|
| Fire | a fuel surface, ignited for a reason | buoyancy, draft, wind | flames emit, rise, break into smoke | bigger flames flicker slower; height tied to fuel | moving light and shadows on nearby surfaces, reflections | glowing spheres; uniform sine flicker; no light on surroundings |
| Explosion | a source with a reason (fuel, pressure) | pressure front, then buoyancy | flash, fast expansion, fireball turning to smoke, slow rising column, falling debris | large blasts read slower; debris arcs are ballistic | flash lights the whole set, dust kicked up, shadows from the fireball | coloured balls + bloom + scale-up |
| Smoke, dust | emitter at a surface or impact | buoyancy, wind, turbulence | thick at the source, thins and spreads, dissipates | billows grow with distance from the source | self-shadowing, shadows on the set, occludes the background | a sliding noise card, constant density |
| Rain | weather; consistent across the shot | gravity, wind angle | drops fall as streaks, splash, run off | streak length follows speed × shutter | splashes, ripples, wet materials, drips under edges | particles with no splashes; a wet floor with no rain source |
| Spray, splash | an impact or moving body in liquid | gravity, drag | sheet → ligaments → droplets → wetting | droplet size and arc match the impact speed | wets surfaces it lands on | droplets that never land |
| Sparks | friction, impact, electricity | gravity, drag, bounce | short bright life, cooling colour | streaks come from motion blur, not long meshes | brief light on nearby surfaces | slow floating dots |
| Debris | fracture or impact | gravity, collisions | burst, arc, bounce, settle | size distribution; heavy pieces fall first and settle | dust at impacts, contact shadows | identical cubes, no settling |
| Speed | the subject's motion | — | — | motion blur from the shutter, parallax, camera follow | the environment moves past | speed lines or shake without a stylistic or physical reason |

## 3. Story scale versus render scale
- Build and simulate at the story's real-world size. Gravity-driven motion scales with time: an object k times smaller falls and splashes in about 1/√k of the time, so a large event simulated small looks like a miniature.
- When the shot is slowed down, author everything in story time and remap time at bake (see `references/techniques.md`, time remapping). The Blender fluid domain also exposes a Time Scale setting (manual: "Low values result in a slow motion simulation"); check it against the shot's remap, never both silently.
- Check the effect's projected size in the delivery camera before tuning it: an effect hidden behind the subject or outside the frame is wasted budget.

## 4. Caches: deterministic, versioned, resumable
- Bake to a versioned folder named with the effect, version, seed and frame range; never overwrite an approved cache. Record Blender version, seed and a hash of the settings.
- Start the cache before the first frame of the shot (pre-roll: a point cache start frame one or two seconds before the shot, negative if needed) so the effect is established when the shot begins.
- Rebake after any change of geometry, collider placement, scale or frame range; a rebuild of the scene does not recompute an old cache.
- Determinism check: bake twice (or on two machines) and compare samples at a few frames before relying on resumed renders.
- Blender fluid caches have Replay, Modular and All types, and a Resumable option that writes extra data to resume baking (Blender manual). Choose deliberately and note it.
- Point caches of cloth, soft body, particles and rigid bodies that are not on disk are saved inside the .blend; on 5.3 an in-memory cloth bake stayed baked after save and reopen in a separate process (asserted by the recipe `cloth_cache_after_reopen` of `scripts/blender_recipe_check.py`). Fluid domains and Geometry Nodes simulation or bake nodes are not covered by that recipe: `scripts/blender_scene_audit.py` reports a Replay or unbaked fluid domain as unbaked and Geometry Nodes bakes as not observed.

## 5. Cost and level of detail
- Measure cost per frame on representative frames at final settings: volumes, refraction and motion-blurred volumes dominate.
- Fit domain size tightly to the visible effect; set resolution from its screen size, not from a habit.
- Distant effects can be cheaper approximations once the close version is approved; keep the same colour, speed and scale cues.

## 6. Proof ladder before any large budget
1. **Unit test in an empty scene:** one emitter or object and one force, bake briefly, print measurements (displacement, spread, maximum jump per frame, lifetime). Sweep values in one run. Defaults often produce no visible effect; cloth mass is set per vertex in Blender (Vertex Mass), so total mass grows with resolution.
2. **Probe in the real scene:** same measurements on the evaluated objects of the integrated scene, in the file the renderer opens. For a quick motion read, render a fast-engine crop of the area as a sheet of consecutive frames (with volumes hidden).
3. **Still proof:** one key frame at final look, reviewed against the reference at the same quality target as the rest of the shot.
4. **Micro clip of about 3 s** at delivery frame rate and final look, watched in real time by the named reviewer, plus dense frames around birth and dissipation.
5. Only then the full shot. Never tune a simulation by re-rendering full beauty frames.
Criteria at each step: visible at delivery size; no interpenetration with supports; no explosion or one-frame jump; established at the first frame; light, shadow and reflection interactions present.

## 7. Tested Blender recipes (5.3; re-check on your version)
`scripts/blender_recipe_check.py` exercises these on the local Blender without rendering.
- Create force fields with the operator: `bpy.ops.object.effector_add(type='WIND', location=...)`, then `bpy.context.active_object`. A bare empty from `bpy.data.objects.new(name, None)` has no usable field (`field` was `None` on 5.3; the recipe `wind_effector` asserts "None or type NONE").
- The Wind field pushes along the force object's local Z axis (Blender manual). Orient it (for example from a direction vector with `direction.to_track_quat('Z', 'Y')`), then verify the direction on a short test bake by printing displacement.
- Bake in background: `with bpy.context.temp_override(scene=scene): bpy.ops.ptcache.free_bake_all(); bpy.ops.ptcache.bake_all(bake=True)`, then check `point_cache.is_baked`.
- Pin cloth through a vertex group set as the pin (mass) group of the cloth settings.

### Tuning cloth in wind
- Sweep wind strength over orders of magnitude, not small steps: a light strip can stay still across the whole low range, float at a much higher value and stay taut beyond. Re-measure for every new scale, mass or resolution; never carry the numbers to another setup.
- Flutter comes from low air damping; high air damping makes the strip align with the wind and freeze. Low bending stiffness gives a soft, twisting paper; gusts (field noise plus a strength varying over time) make it snap.
- Turbulence and an oscillating wind direction can have little measurable effect on thin cloth: tune strength, mass and damping first.
Anything else (gas domains, liquid meshing, Geometry Nodes simulation zones) must be checked in the official manual and API of the installed version and proven by its own micro-fixture before it is presented as a recipe.

## 8. Settling stacked or resting objects
Use when several separate pieces rest on each other (a stack, a pile, a layered assembly) and must touch credibly.
- **Fix resting contacts with a settle simulation, not with offsets.** Lifting pieces to remove an overlap makes them float above their support, which the viewer notices at once.
- **A full simulation of a detailed stack diverges:** pieces get ejected or flipped, cloth crumples into a ball, the top piece tilts. Do not simulate everything together and hope.
- **Recipe that converges:** the top piece is not simulated; lower it by ray casting until it touches (2–3 support points, small tilt cap). Rigid pieces start only 1–2 mm above their rest pose, with translation locked to a few mm, high linear and angular damping, more solver iterations, zero collision margin and few frames. Thin flexible pieces are stiff cloth on a low-resolution proxy driving the detailed mesh (Surface Deform), for a few frames only: a slight sag under the load, not a crumple. Settle from bottom to top, supports as passive colliders.
- **Fallback per piece:** if a piece drifts beyond a threshold (displacement or tilt), reject its result and place it by ray casting (lower until contact, tilt on three supports).
- **Freeze the equilibrium:** apply the settled frame, then remove simulation modifiers, caches and the rigid body world so the scene stays static and its render cost unchanged. Keep each piece under its animated parent.
- **Timebox the physics** (for example under an hour); past that, switch to the fallback rather than tuning further.
- **Check both directions:** interpenetration below a threshold *and* maximum gap between each piece and its support; prove it with a side close-up before/after.
- `BVHTree.overlap` reports intersecting *surfaces*, so a legitimate resting contact also shows up. Tolerate it by checking that the contact area only moved upward in the frame of the piece below, not by comparing triangle sets.
- **Check contacts on every vertex, not on a sample.** A piece placed from a few thousand sampled points lets a crest of the support slip between two samples and end up inside the piece above. Run a dense check after placement.
- **If raising the clearance does not change the measured penetration depth, the fix does not reach the fault.** Typical causes: the correction only pushes points that are still near the surface (its search range is shorter than the penetration), or, on a thickened (solidified) sheet, it is driven by the wrong shell and pushes the other one in. The shell that touches the support must govern the lift.
- **Order for layered stacks with flexible sheets:** drape the sheets, place the pieces resting on them, run a dense contact check, then press the sheets out of the pieces above.
- Keep the authored motion keyframed: physics settles the rest state; a fully simulated assembly or drop is unpredictable and hard to direct.

## Pitfalls
- An effect without a visible cause reads as a showreel: steam comes from a visible drink, wind from a source, and all touched elements agree on its direction.
- A catalogue of effects is not a story. Tie each effect to a discovery, threat, action or consequence (`three-d-staging`).
- Glow and bloom do not make fire; they hide the lack of shape and light interaction.
- Volumes render as opaque boxes in fast viewport previews: hide them there or judge them in a real render.
- A stalled render or a frozen shot shows up as byte-identical consecutive frames: `scripts/approval_manifest.py sequence` reports such runs; intended holds are fine.
