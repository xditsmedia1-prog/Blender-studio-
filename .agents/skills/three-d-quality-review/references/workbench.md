# Independent review workbench

Proposed method. The exercises below are not declared as executed. No universal style, character, set, frame rate or threshold is prescribed.

## Coverage matrix
Build one row per criterion × shot/range × region × version. Fields: importance per brief, camera, visibility (visible/partial/occluded/off-screen), available evidence, real speed, slow motion, dense frames, probe, status and limit. Distinguish "not visible in the final view" from "geometry proven correct". Obtain an authorized diagnostic view if needed; do not touch the delivery camera to hide the defect.

Contact events require approach, establishment, loading, hold and separation. Between-frame defects can slip past a few extremes; densify around the risk and state the intervals actually seen. A full real-speed playback judges rhythm but does not guarantee detection of every geometric defect.

## Three families of evidence
1. **Temporal playback**: file, version, range, frame rate and speed actually played. Required for timing, weight, continuity and stability. Do not call a series of captures real playback.
2. **Images**: full view for context, crop for detail, frame indices, consecutive sequence for transitions. A silhouette can hide a contact; describe what is observable.
3. **Probes**: inputs, units, reference frames, method, frames, tolerances, output and limits. A numerical distance does not prove the feeling of weight, the acting or the quality of a support.

Use the accessible tools without inventing their capabilities: `vision_analyze` allows examining real images; video/audio playback requires a means that is actually available. `terminal` allows discovering a tool and running a confirmed check. Do not claim playback or listening based solely on a decoding log.

## Diagnosis by discipline
- **Rig/deformation**: visible break → weights, limit or interpolation possible → compare authorized poses and transitions; rig owner, not a fix by the critic.
- **Body**: floating support → trajectory, timing or weight transfer possible → watch at real speed, observe pelvis/supports and compare dense frames; body owner.
- **Hands/contact**: visible penetration or sliding → anchoring, orientation or geometry possible → examine contact before/during/after and reference frames; hands/contacts owner, with rig if the interface is faulty.
- **Look**: flickering → lighting, material, sampling or compositing possible → isolate stages via authorized versions; look/finishing owner per diagnosis.
- **Finishing**: break → cut, range, color or conversion possible → compare sources and delivered file around the cut; finishing owner.
These causes remain hypotheses until verified. Separate the observed symptom from the proposed intervention.

## Contact audit provided by the hands specialist
The three-d-hands-contacts skill provides `three-d-hands-contacts/scripts/audit_contacts.py`. Load its contact-audit.md reference with skill_view and verify its presence in the current profile before any use. Its script accepts an evaluated JSON track; do not invent an exporter for an unknown rig. If absent: tooled audit BLOCKED/NOT_OBSERVED; continue whatever visual review is possible without claiming the numerical result.

Expected conceptual contract: evaluated JSON carrying contact points, anchors and normals at the sampled frames; checks of position, normal and clearance tolerance. Values must represent the evaluated state, not just unevaluated keys. Confirm units, common space, normal conventions, scale and frame correspondence in the real contract. Thresholds must be justified by the brief, the geometry and the view, not copied from a past project.

Keep the exact input and output if the tool is actually run. This audit covers **neither the whole surface nor unsampled motion**; on its own it does not demonstrate the absence of collision, weight, pressure, readability or the naturalness of a contact. Even all-green probes do not give a motion GO. An inconsistent result must first trigger a check of reference frames, normals and tolerances, without denying the visual defect.

## Observed probe pitfalls
- A skinned mesh keeps a fixed object matrix: measure a hand's rotation on the evaluated bone, not on the object, otherwise the probe returns 0° and masks everything.
- For a scrolling ground, measure sliding between consecutive samples on the vertices in contact in both, offset by the ground speed; a set frozen at the start of the support misses the toe pivot.
- Foot/ground contact probes and IK reach probes do not detect a hand passing through the face: add a distance probe between limbs and head/torso before concluding.
- An angular gap computed between two quaternions can exceed 180° when their signs differ: take min(a, 360° − a) before comparing against a threshold, otherwise the probe reports a false flip.
- A probe whose value is exactly zero or absurd must be checked before being reported: it is more often the probe than the animation.

- Run probes on every motion-blur sub-sample, not only on whole frames: a short interpenetration can fall between frames and still be rendered.
- Probes and contact sheets cover different defects: a probe finds an interpenetration invisible in a thumbnail; a contact sheet shows twisted or messy geometry that no probe measures. Use both.
- Group probe failures by object pair and time interval before fixing: a single systematic cause often explains dozens of failing frames.

## Reproducible ticket
- Identifier, exact version, scene/shot, view, range and source/timeline frames.
- Expected per the brief criterion; observed fact without vague judgment.
- Evidence: media/capture/log and location, playback mode, coverage and occlusions.
- Reproduction: open version, go to range, play under the stated conditions.
- Severity: blocking/major/minor with concrete consequence and priority.
- Possible cause explicitly hypothetical; owner and dependencies.
- Revalidation: same condition, affected range and nearby transitions; new evidence required.

## Neutral exercise — to be done, not executed
Input: a short authorized motion with a support or contact, its delivery view and its criteria. If unavailable, note the dependency without inventing images. The reviewer does not create the animation they certify; a separate author provides the version.

1. Define scope, independence and a report/evidence-only writer.
2. Watch the full sequence at real speed; note intent and risky moments.
3. Examine those moments in slow motion and in consecutive frames; build the visibility matrix.
4. Produce at least one ticket if a defect is actually observed; do not invent one to fill the exercise.
5. If a real numerical result is available, compare it without confusing it with the visual reading; otherwise mark the check NOT_OBSERVED.
6. Receive a new version from an owner, redo the check and look for a regression in nearby transitions.

Exercise success criteria: versioned evidence; fact/hypothesis separation; explicit coverage; no mutation of sources; no GO on stills alone; independent critic and a decision proportionate to the observations. Exercise defects to detect in the method: frame missing from the evidence, ambiguous version, occluded contact presented as validated, arbitrary threshold, probes alone used as a verdict, hidden self-review. These are criteria to test, not presumed defects in the inputs.
