# Quality contract — {project} / {deliverable}

Fill this before building, keep it in the project folder, and update it at every gate. The machine-checkable part is a JSON file with the shape of `quality-contract.example.json` (an imaginary brief: replace every value). Lint it via `terminal`:
`python3 "<pilot_skill_dir>/scripts/quality_contract.py" "<project>/quality_contract.json"`.
A linter PASS means the contract can judge the work; it never means the work is good.

## 1. Deliverable
- Type: {still / clip / film}; resolution: {W×H}; render resolution if different (declared upscale only): {…}
- Frame rate, frame count, duration (count = rate × duration): {…}
- Stop points where work waits for the client: {after baseline still / after storyboard / …}
- Human reviewer for real-time playback and listening, if the agent cannot do it: {name}

## 2. References (inspect before coding)
| id | source | purpose (what it is a reference FOR) | inspected (full size + crops) | observations |
|---|---|---|---|---|
| R1 | {path/URL} | {set density / material / light / framing / motion / effect} | {yes} | {what is visible} |

## 3. Observable criteria
One line per criterion: axis, what is visible, where, at what size, evidence. Axes: mass_scale, detail_macro, detail_meso, detail_micro, materials, lighting, composition, atmosphere, motion, fx, delivery. Evidence: still_full, crop_1to1, clay, reference_side_by_side, turntable, clip_realtime, frames_dense, probe, metadata, manifest.
| id | axis | observable criterion | evidence | refs |
|---|---|---|---|---|
| C1 | {axis} | {visible condition, location, size} | {evidence} | {R1} |
Mood words ("cinematic", "premium") may appear only next to such conditions.

## 4. Fidelity tier
{high / stylized / proxy_preview} and why. Proxies in a high-fidelity contract: id, label and the gate before which each is replaced.

## 5. Assets
| id | role | source (procedural / library / scan / generated / client / commissioned) | fidelity (final / proxy) | licence | provenance URL | sha256 of the file used |
|---|---|---|---|---|---|---|

## 6. Budgets
Measured on a representative frame: time per frame {…}, peak GPU/CPU memory {…}, triangles {…}, texture memory {…}. Level-of-detail and culling decisions, with the render check that culling hid nothing visible.

## 7. Gates
| id | stage (baseline_still / integration_still / motion_clip / fx_test / final) | criteria | owner | temporal reviewer + real-time playback | status | evidence paths | NOT_OBSERVED follow-up owner |
|---|---|---|---|---|---|---|---|
Rules: approvals follow the stage order; PASS lists evidence; temporal stages never PASS on stills; the final gate cannot PASS while a proxy remains.

## 8. Effects
One `templates/fx-contract.md` per effect, referenced here with its still-proof gate and micro-clip gate.

## 9. Approved files
Manifest path and label for each approved milestone (`scripts/approval_manifest.py create`), and the last `verify` result.
