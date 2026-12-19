# FX contract — {effect id} in {shot}

Method: `references/fx-and-simulation.md`. One contract per effect; mirror its key fields in the `fx` list of the quality contract JSON so the linter checks them.

## Story
- Why the effect happens (cause the viewer can see or infer): {story_cause}
- What the viewer must read from it: {discovery / threat / action / consequence}
- Style: {physically based / stylised — approved where?}

## Physics
- Class: {fire / explosion / smoke / dust / rain / spray / splash / sparks / debris / particles / speed / other}
- Source and emitter: {surface, object, impact point}
- Forces and fields: {gravity, buoyancy, wind with direction, turbulence, drag, collisions}
- Birth → motion → dissipation: {how it starts, how it is carried, how it fades or settles}
- Story scale (metres) and timing cues: {size, speed, duration; time remap if slowed}
- Interactions: {light emitted, shadows cast and received, reflections, wetting, dust, occlusion}

## Method
- {simulation / artistic approximation / hybrid}; if approximation: why not simulated, and which reference it is compared to in motion.
- Cache: path {versioned folder}, seed {…}, frame range with pre-roll {…}, deterministic re-bake check {done / not done}.
- Cost measured per frame at final settings: {…}; level of detail at distance: {…}.

## Proof ladder (evidence paths)
1. Unit test in an empty scene, measurements printed: {log}
2. Probe in the integrated scene: {log}
3. Still proof at final look, reviewed against the reference: {image, reviewer, status}
4. Micro clip ~3 s at delivery frame rate, watched in real time by {reviewer}: {clip, status}
5. Authorisation for the full shot: {who, when}

## Cheap tells checked
- [ ] No glowing spheres, sine scaling or bloom standing in for shape, unless approved as style.
- [ ] Light, shadow and reflection interactions visible where the cause is.
- [ ] Established at the first frame; no one-frame jump; dissipates believably.
- [ ] Readable at delivery size in the shot camera; not hidden behind the subject.
