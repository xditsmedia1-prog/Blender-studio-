# Faithfully Reproducing a Reference Character

Load when the client requires the model to "look exactly like" reference sheets or images (face, proportions, colors, curves).

## What can and cannot be measured
- An outline overlay (semi-transparent reference over an orthographic render) measures the **silhouette**: masses, heights, widths. It does not see the **interior relief** (depth of the eye sockets, projection of the brow ridge and muzzle, mouth creases), which is nonetheless what makes a face recognizable.
- To measure this relief: annotate 2D landmarks on each reference view (eye corners, lower edge of the brow ridge, tip of the muzzle, nostrils, mouth corners, base of the ears, base of the hair tuft), project the corresponding 3D vertices with the same orthographic cameras, and report the offsets in pixels. Correct until the offsets are small in every view.
- Also judge the hero image under the same conditions as the reference (camera angle, focal length, lighting): a different angle makes the comparison unusable.
- Look at comparisons at a size where facial features are readable (head crops), not only full sheets scaled down.

## Choosing the construction method per zone
- **Body masses**: merged implicit primitives (ellipsoids, rounded cones, field + meshing) or quick sculpting work well; they fit a silhouette quickly.
- **Face and hands**: these fine forms cannot be obtained by tweaking merged blobs. Use a modeled or sculpted subdivision surface, integrated into the head or arm.
- Build features **into** the head, not placed on top: carved eye sockets with the eye set back, the brow ridge as an overhang of the forehead covering the top of the eye, a muzzle that emerges from the volume. Rigid pieces added on the surface (spherical eyes, sausage-like brow ridges) read as relief and stick out of the face.
- Hand separate from the arm: visible cut at the wrist. Integrate the hand into the arm mesh, or hide the seam with an element the reference has (cuff, fur bracelet).

## Inherited constraints
- Before asking to "keep the old rig's interface", list what is kept (names, conventions, API) and what is **released**. Otherwise the agent carries over constraints from a previous test (separate hand, perfectly flat palm for a contact), which degrade fidelity without serving the new shot.
- Explicitly arbitrate inconsistencies between sheets (most reliable view per zone) and record them in the handoff.

## Fast route to likeness
- A multi-view image-to-3D conversion (front, profile, back, 3/4) quickly gives the form and the look; its mesh is not animatable as is. Use it as a form base: retopologize or rebuild a clean surface fitted onto it, then connect it to the existing rig.
- Before proposing a paid service: first search any API catalog or marketplace available to the agent; otherwise point to a direct provider with its verified public pricing, noting that the client must create the account and store the key themselves. Announce the cost before any call.

## Budget
A faithful remodel of a complete stylized character easily exceeds one hour of agent time. Prioritize: silhouette and proportions, then head and face, then colors and materials, then hands, then curve refinement; deliver a working rig at each step.
