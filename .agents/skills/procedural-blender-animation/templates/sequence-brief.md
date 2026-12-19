# Production brief — {project} / {shot_or_sequence}

This brief is the source of the current work. Load the `procedural-blender-animation` skill. Do not infer content, style, settings or rig architecture from a previous film.

## Goal and scope
- Purpose, audience and message/action to convey: {goal}
- Work type: {new / continuation / revision}
- Included: {scope}
- Excluded, and versions to preserve: {exclusions}
- Duration, format, resolution, frame rate, sound and platforms: {deliverables}
- Budget, priorities and agreed checkpoints: {constraints}
- Reversible assumptions / structuring questions: {assumptions}

## Sources and artistic intent
- Subject, characteristics and invariants: {subject}
- References chosen for THIS project, provenance and purpose of each: {references}
- Usage rights and restrictions: {rights}
- Palette, materials, lighting, motion style and editing: {art_direction}
- What must not be reproduced: {artistic_exclusions}
- Observable success criteria: {criteria}
- Visual quality contract (references inspected, criteria, fidelity tier, asset sources, gates, stop points): `templates/quality-contract.md`, linted with `scripts/quality_contract.py`: {contract_path}
- Effects, each with its FX contract (`templates/fx-contract.md`): {fx_contracts}
- Approved milestones and their hash manifests (`scripts/approval_manifest.py`): {approved_manifests}

## Actual state and environment
- Working folder and documentation: {verified_paths}
- State of sources and pre-existing changes: {state}
- Verified software, versions and hardware: {environment}
- Units, frame rate, axes and conventions: {conventions}
- Available assets, approval status and interfaces: {assets}
- Actually verified commands for build, preview, checks, render and encode: {commands}
- Reused elements and justification of their relevance: {reuse}

## Action and breakdown
For each beat: intention, trigger, focus of attention, starting state, key transition, end state, duration and any accent.
{beat_sheet}

For each shot: what it must show, planned camera, framing, continuity and justification of any cut.
{shots}

No gesture, shot count, expression type or narrative structure is mandatory by inheritance.

## Capabilities and risks
- Actions required from the rig: {capabilities}
- Minimal feasibility test: {test}
- Deformations and rigid/soft areas: {deformations}
- Contacts: objects/surfaces, reference frames, interval, orientation and tolerance at the subject's scale: {contacts}
- Risks: reach, collision, path, framing, temporal stability or cost: {risks}
- Check methods and expected evidence: {checks}

## Continuity, only if needed
- Exact state to pick up: pose, transform, relevant velocity, contacts, props, appearance, lighting and sound: {entry_state}
- Verified source of that state: {entry_source}
- Desired match and exit state: {match}
- Do not confuse a project's continuity with an obligation to copy its acting.

## Sound and expression, only if present
- Source, any script and rights: {audio}
- Timings and accents taken from the actual sound: {timings}
- Expression system and sync checks: {expression}
- Mix and verification of the final media: {mix}

## Delegation contract
Load the pilot skill's inter-agent contract and the chosen craft skill. Do not assume the role name is enough to convey its method.
- Craft skill loaded and responsibility: {skill_and_role}
- Owner of each shared control, notably wrist/IK target/prop: {control_ownership}
- Allowed statuses: PASS / REVISE / BLOCKED / NOT_OBSERVED; specify the observed scope.
- Agent's role and goal: {role}
- Exact inputs: {inputs}
- Files it owns / forbidden files: {ownership}
- Interfaces and dependencies to respect: {interfaces}
- Expected outputs with paths: {outputs}
- Definition of done and evidence: {definition_done}
- Budget and behaviour when blocked: {budget_and_blocking}
- The pilot integrates; do not write into another agent's outputs.

## Validation before final
- Poses and feasibility examined.
- Full low-cost animated preview as soon as motion changes.
- Real-time critique, then inspection of risky moments.
- Contacts, deformations and paths verified by measurements and images.
- Look validated on stills, then in motion depending on risk.
- Blocking defects resolved, or an explicit decision on the trade-off.
- Long render authorised within the agreed scope.

## Delivery
- Final files and reproducible sources: {files}
- Checks on the encoded media: {final_evidence}
- Short report: changed / verified / limitations / remaining decisions.
- Reusable lessons in general form; specific diagnostics and settings kept only in the project folder.
