#!/usr/bin/env bash
# Generate a 3D character reference pack from an approved hero image.
# Copy into the project, edit ID (identity paragraph) and the per-sheet prompts, then run with bash.
# Works with any image model that accepts a reference image. Provide a wrapper command:
#   GEN_CMD  executable called as:  $GEN_CMD --out <file.png> --size <WxH> --ref <ref.png> --prompt "<text>"
#            (e.g. a small script around the OpenAI Images edit endpoint, or your agent's image tool)
#   O        output folder for the generated sheets
set -u
GEN_CMD="${GEN_CMD:?set GEN_CMD to an image-generation wrapper (see header)}"
O="${O:?set O to the output folder}"
REF="$O/01_hero.png"   # generate and approve this one first (with blockout renders as --ref)
ID="Same exact character as the reference image (<4-6 strong identifiers: colors in hex, silhouette, face, hair, hands>). Keep identical proportions, colors and design. No text labels, no logo."
gen () { "$GEN_CMD" --out "$O/$1" --size "$2" --ref "$REF" --prompt "$ID $3" > "$O/$1.log" 2>&1 \
           && echo "$1 ok" || echo "$1 FAILED (see $O/$1.log)"; }

gen 02_turnaround_front_side_back.png 1536x1024 "Orthographic turnaround for 3D modeling: FRONT, LEFT SIDE, BACK on one shared ground line, identical scale, no perspective. A-pose: arms ~45 deg, palms toward thighs, thumbs forward. White background, flat light, faint horizontal guide lines at top of head, chin, shoulders, elbows, hips, wrists, knees, ground." &
gen 03_turnaround_34.png 1536x1024 "Orthographic turnaround: 3/4 FRONT and 3/4 BACK, same A-pose and scale, white background, flat light." &
gen 04_head.png 1536x1024 "Head model sheet: front, side profile, 3/4 front, top view, same scale, neutral expression, white background." &
wait
gen 05_hands.png 1024x1024 "RIGHT hand model sheet: palm side, back side, thumb-side profile, relaxed half-closed, fist. 4 fingers + thumb. White background." &
gen 06_skeleton_rig.png 1536x1024 "Technical rigging blueprint: FRONT and SIDE views in A-pose, body semi-transparent, animation skeleton overlaid (pelvis, spine, neck, head, clavicles, shoulders, elbows, wrists, fingers, hips, knees, ankles, toes), joints as circles, bones as thin lines, white background." &
gen 07_action_side.png 1536x1024 "Animation key pose sheet, four poses in a row seen from the SIDE on one ground line: <list the key poses of the action>. Plain light grey background." &
wait
echo ALL_DONE
# Then: assemble "$O"/0[1-7]_*.png into one contact sheet and check every sheet with vision (see references/reference-sheets.md).
