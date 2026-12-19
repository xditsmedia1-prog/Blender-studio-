# Image Reference Pack for a 3D Character

Goal: give modeling, rigging and animation clear sources (look, orthographic views, head, hands, joint map, key poses) before rebuilding the character. Tool: any image model that accepts a reference image (for example OpenAI GPT Image, used through whatever access the environment provides). Discover what is available; do not assume a specific wrapper or account. Assemble the sheets into one contact sheet for review with any image tool.

## Procedure
1. **Hero image first**, with one or two renders of the current blockout as `--ref` (front + one action pose): the generated character thus keeps the proportions and colors of the existing model, but cleaner. Describe 4-6 strong identifiers (colors in hex, silhouette, mask/face, hairstyle, hands) and ask for an original design, plain background, no text or logo.
2. **Look at the hero (vision) before continuing**: it is the anchor for all the other sheets.
3. **Subsequent sheets with the hero as `--ref`** and the same identity paragraph at the start of every prompt; run in batches of 3 in parallel (script: `templates/gen_reference_pack.sh`). Useful sheets:
   - orthographic turnaround front / side / back, A-pose, same ground line, level lines (head, chin, shoulders, elbows, hips, wrists, knees, ground);
   - 3/4 front and back views;
   - head front / profile / 3/4 / top;
   - hands (palm, back, thumb-side profile, relaxed, fist);
   - joint map overlaid on front + profile;
   - key poses of the action to animate (for a run: contact, down, passing, up/flight, in profile).
4. **Vision check of each sheet** against the defects listed below, then a summary contact sheet and presentation to the client with a sheet → use → defects table.

## Recurring defects to check before use
- **Hand handedness**: a "right hand" sheet often comes out as a left hand. Check the thumb side in palm view and back view; mirror rather than regenerate.
- **Turnaround not strictly orthographic**: the profile often keeps the arms hanging (not the A-pose) and the head further forward than in the front view. Take heights and widths from the front view, head projection and depth from the profile, and note the discrepancy.
- **Skeleton map = drawing**, not measurements: profile often without arms, spine stuck to the back. Use it for the front-view placement intent; place the real pivots on the mesh.
- **Action poses in 3/4**: arm/leg opposition is often lost (both fists in front). Judge the mechanics on the profile sheet.
- **Size and quality chosen by the backend**: read `pixel_size` (wide sheets often rendered at 2172x724 or 1920x819); do not assume the requested format.

## What the pack does not provide
GPT Image delivers neither a 3D model nor a rig. Two routes, to propose to the client with their cost:
1. remodel in Blender from the turnaround (free, clean animation-ready topology, rig refitted to the new proportions);
2. multi-view image-to-3D conversion through a paid service: fast and faithful to the look, but the mesh must be cleaned/retopologized before rigging; first search the available catalog, otherwise a direct provider (account created by the client), and announce the verified price before launching. Details: `references/likeness-matching.md`.
