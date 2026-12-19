# Blind comparison with masked analysis (OPTIONAL)

**Not part of the default workflow.** The directing role delivers one staging and submits its animatic to the client. Use this protocol only when the client asks to compare versions (for example two stagings, or a new staging against an existing cut) or to arbitrate an existing film. Otherwise skip it entirely.

The editor knows what it changed: call it a **blind evaluation with masked analysis**, not a double-blind test. If the director read the audit, the test measures the "audit + method" flow. To isolate the method, add a third version produced by the usual flow with the same budget.

## Roles for a comparison (one agent per role per test)
| Role | Delivers | Does not see |
|---|---|---|
| **Coordinator** (pilot) | frozen contract, comparable exports, opaque codes, private key, presentation order | — |
| **Auditor** (when an existing cut is compared) | timeline, measures, time-stamped observations, strengths to preserve, 3 testable hypotheses | — |
| **Director** | the staging(s) to compare, measures, trade-offs | final judges' scores |
| **Final judges** | locked sheets (first viewing, then grid) | audit, this skill, provenance, EDL |

Final judges are neither the auditor nor the director. Fresh sessions, same instructions, same access to the media.

## Order of operations
1. **Freeze** (coordinator, before any candidate render): brief, main effect, budget, allowed tracks, duration, primary metric, secondary criteria, decision rule and margin (e.g. "keep B if the main effect gains at least one median point without a comprehension drop above 0.5").
2. **Audit** the original (when there is one), then modify a copy with another agent; save states, model versions, prompts and parameters. Render the original cut, expressed as an EDL, **with the same preview settings** as the candidates: comparing a polished final to a draft makes the original win for the wrong reasons.
3. **Mask**: `scripts/blind_pack.py`. Same resolution, frame rate, encoder, CRF and loudness; metadata stripped; neutral codes; private key outside the judges' folder. No "old", "fixed" or "improved" in names or instructions.
4. **Balance the order**: half X→Y, half Y→X. Comprehension: answer after the **first** viewing, compared between groups. Preference: see both, scores locked before comparing.
5. **Judge independently**: agents in fresh sessions, identical instructions and access. When the goal is the effect on an audience, favour humans; agents diagnose, they do not replace viewers.
6. **Lock before unmasking**: free answers, scores, abstentions, preference, time-stamped observations. Never pick the winner with the score that selected the cut.

## Reading the results
Per scene: sample size, technical/artistic scores apart, paired differences for judges who saw both, preferences and ties, causes of disagreement. Comprehension at first viewing: count of correct answers against a key fixed in advance. Small sample: observations + uncertainty, not "proof". Several passes of the same model, or frames of one video, are not independent viewers. A more intense version can be less readable: keep both. Always include a plain version among the candidates: it can beat the ambitious one, and the next iteration starts from the best of the two.

## Agent judges: practical constraints
- An agent without a video player sees images: give it the **same** kit for every clip (sheets at the same rate + dense frames at the same rate over the whole clip + neutral audio metrics when audio matters) and have it declare these limits.
- Agent judges on stills score in a compressed band (often 4): plan human viewers or precise comprehension questions to separate versions.
- Do not give it the EDL, the audit, the director report, this skill, or the original file names.
- Vary the order between judges; one judge per session; no exchange between judges before locking.

## Ready-to-copy instructions
**Auditor agent**
> Analyse the original without modifying it. Return a timeline with timecodes, the neutral technical and artistic grid, reproducible measures and three testable hypotheses. Separate observation, interpretation and conjecture. Mark N/A what you cannot observe. List the strengths to preserve.

**Final judge**: send only this block, `templates/judge-sheet.md` and the anonymised media
> Evaluate each clip without trying to guess its provenance. After the first viewing, state what you understood, felt and remembered. Then fill in the grid and give time-stamped examples. If you see two clips, lock each sheet before comparing them. Ties are allowed. State the playback limits of your tool.

## Primary references (what they allow to claim)
1. Galvane, Ronfard, Lino, Christie (2015), *Continuity Editing for 3D Animation*: editing candidate takes by dynamic programming (content, continuity, rhythm); limited perceptual study; not a universal model of tension.
2. Galvane et al., *Camera-on-rails*: path and orientation on a rail under speed/acceleration constraints; chooses neither the intent nor the duration.
3. He, Cohen, Salesin (1996), *The Virtual Cinematographer*: a film grammar as state machines.
4. Smith & Henderson (2008), *Edit Blindness*: a cut during the start of a movement can go unnoticed; invisibility is not always the goal.
5. Magliano & Zacks (2011): action boundaries explain perceived segmentation beyond camera or space-time changes.
6. Cutting et al. (2011), *Quicker, Faster, Darker*: corpus measures; not a cutting rate that causes engagement.
7. Bezdek et al. (2015): suspense narrows peripheral attention; no universal placement rule.
8. Hammerschmidt & Wollner (2018): slow motion and music, pupil and eye effects; no ideal speed prescribed.
9. Holden, Komura, Saito (2017), *Phase-Functioned Neural Networks*: phase-conditioned locomotion; no universal ratio.
10. Lasseter (1987): animation principles (timing, anticipation, staging); a practice grammar, not experimental validation.
