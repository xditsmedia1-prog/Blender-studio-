# Quality pipeline: deliverables, dependencies and validations

This framework applies to any subject and any art direction. The current brief determines the number of shots, the crafts needed and the budget. No earlier film is a model to reproduce.

## Stages and gate criteria
| Stage | Work | Verifiable deliverable | Condition to move on |
|---|---|---|---|
| Brief | Goal, constraints, rights, quality target | Brief and success criteria | Structuring ambiguities resolved or assumptions made explicit |
| Visual target | Inspect references; criteria, fidelity tier, asset strategy, budgets, gates | Quality contract (`references/visual-quality-contract.md`), linted | References inspected, criteria observable, stop points agreed |
| Design | Action, poses, transitions, framing | Beat sheet and poses in the planned cameras | Readable intention, feasibility demonstrated |
| Rig capabilities | Ranges of motion, contacts, deformations and controls | Stress tests suited to the actions | No hidden limitation compromising the shot |
| Blocking | Durations, poses, passages, continuity | Simple animated preview | Action understandable at real-time speed |
| Animation | Paths, spacing, weight, contacts | Animated preview and targeted checks | Convincing mechanics and blocking defects resolved |
| Look | Set, palette, lighting, materials, compositing | Baseline still, then integration still, then an animated excerpt | Criteria of the contract met on each still; temporally stable in motion |
| Critique | Review of images and motion | Located findings and prioritised fixes | Evidence of resolution or accepted limitations |
| Finishing | Render, edit, sound, encode | Final media and reproducible sources | Check of the encoded deliverable passed |

Look can be explored in parallel with blocking if the interfaces are stable. Do not push ahead with a costly render to bypass a missing motion validation. When the client sets the order (for example the set's visual level before the story, or a storyboard stop), follow it: approve each still before animating, and produce no video while a requested stop is pending.

## Pose check
Evaluate poses in their planned framing; add a diagnostic view if the camera hides the mechanics.
- Intention: does the pose express the requested action or state?
- Line of action: does the organisation of masses carry this intention? A C/S line is not mandatory for every shape or style.
- Silhouette: is the main action distinct from neighbouring masses?
- Balance: is a hold supported? Is a dynamic instability intentional and followed by a response?
- Asymmetry: avoid unintended mirroring without banning intentional symmetry.
- Contacts: are orientation, position and support area plausible?
- Deformation: do volumes and joints behave according to the design?
- Expression: do gaze, face or other expressive means carry the right state?
- Composition: do framing, tangents and occlusions serve the read?
- Continuity: do the entry and exit poses respect the intended flow?

A passing pose does not necessarily need to be held. Choose durations according to frame rate, intention and actual readability, not a fixed number of frames.

## Principles translated into production questions
| Principle | Decision to make | Evidence sought |
|---|---|---|
| Squash/stretch | Which parts can deform, by how much, and why? | Deformations compatible with material and volumes |
| Anticipation | What preparation lets the action be read or felt? | Perceptible preparation, or deliberate surprise |
| Staging | Where should attention go? | Clear read in the final framing |
| Pose-to-pose / straight-ahead | Which approach best serves the action? | Editable source and controlled transitions |
| Follow-through and overlap | Which masses follow, which stay anchored? | Temporal hierarchy and contacts preserved |
| Slow in / slow out | Where is speed gained or lost? | Intentional spacing, not uniform easing |
| Arcs | What path does the element follow in the world and on screen? | Justified arcs or mechanical paths |
| Secondary action | Which detail enriches without distracting? | Main gesture always dominant |
| Timing | What duration gives the intended meaning and energy? | Real-time playback read |
| Exaggeration | What must be accentuated for this style? | Useful accent, with no universal percentage |
| Solid drawing | Which masses and forces are perceived? | Consistent weight, supports, volumes and perspective |
| Appeal | Why do the subject and its acting hold attention? | Design and intention consistent with the audience |

## Contacts and extremities
- Define the local reference frames of the current rig; document surface normal, finger direction or equivalent, and handedness. Do not inherit historical axes.
- Check position AND orientation, contact area/zone and sliding for the whole duration of the support.
- Choose a tolerance according to the subject's scale and the delivery resolution, not a universal absolute distance.
- Examine a crop at sufficient resolution in the most revealing framing.
- Check the approach, hold and exit of the contact, including in-between frames.
- Any change to the body or parent can move the extremity: retest after integration.
- A hidden shape must not produce false results in probes; evaluate the actually visible state and the relevant geometry.

### Hands: diagnosis in the evaluated context
- Load the three-d-hands-contacts skill for the detailed method and the tools it actually provides.
- Check the evaluated motion of the extremity in world space, not just the local wrist rotation: the parent's motion can be the cause of a flip.
- Examine orientation, target, relevant visibility and useful surfaces while respecting the project's conventions. Visibility evaluation strategies depend on the software and must be tested before they are used as evidence.
- A velocity limit or smoothing must not destroy an accent or a contact; if the transition is impossible, redesign it with the body's owner.
- A signed distance on an open surface or a cavity can be ambiguous: check the probe's definition and complement it with suitable inspection.

## Independent critique
The critic receives the brief, the known constraints and the useful visual evidence. For each defect it returns:
- a precise observation and the image/timecode concerned;
- the impact on readability or quality;
- the probable cause, kept separate from the finding;
- a feasible proposal and a success check;
- a priority: blocking, important or polish.

No arbitrary "studio quality" score, no confident diagnosis of the rig from a render. A geometric impossibility calls for adapting the pose, framing, design or rig; do not demand unachievable angles.

Keep two passes apart: the technical audit (probes, manifests, metadata, contract lint) and the artistic review against the references and the story (`three-d-quality-review/templates/artistic-review.md`). Neither stands for the other.

## Multi-agent contract
- Choose roles according to risks, not a fixed chain.
- Give each one: brief, exact inputs, interfaces, allowed files, deliverable and definition of done.
- A single owner per output. Explorations use isolated variants.
- The pilot integrates and reruns the checks: two separately validated components do not make a validated integration.
- The critic does not modify sources unless explicitly mandated; the implementer returns a done/partial/not-done report with evidence and reasons.
- Declare budgets and checkpoints in the current brief. Do not import old durations as client requirements.

## Stop rules
- Do not render the final while a known blocking defect remains without a decision.
- When the budget is exhausted: lay out the trade-off and ask for a decision if needed; do not claim the target was reached.
- An approved version cannot be silently replaced. Global changes require an impact check on the other shots; approved files are verified against their hash manifest before and after each stage (`scripts/approval_manifest.py`).
