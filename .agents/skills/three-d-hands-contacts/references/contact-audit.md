# Contact point audit: input contract and limits

## What the tool does
`scripts/audit_contacts.py` computes, over the active samples supplied for ONE track: point–anchor distance, angle between the normal and the expected orientation, and signed clearance violation if that data is supplied. It outputs the metrics, localized findings and the actual coverage. Points must come from an evaluated scene; the tool does not export that scene and does not compute its geometry.

## Input data
Strict JSON, no duplicate keys. **Synthetic example for the software contract**, not recommended artistic settings:

```json
{
  "schema_version": 1,
  "units": "m",
  "fps": 24,
  "position_tolerance": 0.002,
  "angle_tolerance_degrees": 10,
  "penetration_tolerance": 0.001,
  "require_clearance": true,
  "samples": [
    {
      "frame": 1,
      "active": true,
      "contact_id": "contact_a",
      "point": [0, 0, 0],
      "anchor": [0, 0, 0],
      "normal": [0, 0, -1],
      "expected_normal": [0, 0, -1],
      "min_clearance": 0
    },
    {"frame": 2, "active": false}
  ]
}
```

- `schema_version`: integer 1; `units`: m, no implicit conversion.
- `fps` positive: used to describe the interval between the first and last samples, not the exact duration of an encoded film.
- Explicit, non-negative tolerances; angle between 0 and 180 degrees. Choosing them is a matter of the brief and the scale.
- `frame`: finite number, integer or subframe; strictly increasing order within a track. Several points on the same frame require separate files/tracks.
- `active`: boolean; false may omit the geometry.
- `contact_id`: non-empty phase/area identifier on active samples. A change of identifier or an inactive sample splits segments.
- `point`: evaluated contact point on the hand/extremity side, world space in meters.
- `anchor`: expected world position, **computed independently on the target side** from a local anchor held on the surface. Carry position AND orientation if the target moves. For intentional sliding, export the expected relative trajectory.
- `normal`: effective direction on the hand/extremity side; normalized by the tool, must be non-zero.
- `expected_normal`: expected direction for THIS hand-side axis. It is not necessarily the surface normal: for two opposing faces it may be its opposite. The exporter decides and documents the convention.
- `min_clearance`: signed distance evaluated by another tool for an explicitly documented area; negative means penetration. Mandatory if `require_clearance` is true. A point measurement does not prove the absence of penetration across the whole mesh.

## Exporting from a project
The project's exporter must document: scene and rig versions, Blender units→meters, the evaluation chain used, surface and local anchor, points and normals, the clearance definition, range, sampling rate and any subsamples. Do not copy `point` into `anchor`: that tautology would hide sliding. No exporter is provided for an unknown rig.

To export a normal under non-uniform scale, use the normal transform appropriate to the geometry (inverse-transpose of the linear part), then normalize; a control axis and a surface normal are not interchangeable. Check the convention in the scene.

## Running
Resolve the skill's installed folder with skill_view, then invoke via `terminal`:

```text
python3 "<skill_dir>/scripts/audit_contacts.py" "<track.json>" --report "<new_report.json>"
python3 "<skill_dir>/scripts/test_audit_contacts.py"
```

The tool refuses to overwrite an existing report. JSON standard output is available without `--report`.
Exit codes: 0 = PASS on the sampled criteria; 1 = REVISE, defects found; 2 = invalid input/access error; 3 = NOT_OBSERVED, no active contact.

## Exercise on evaluated Blender geometry
The script `scripts/blender_contact_exercise.py` creates a neutral scene: an animated plate and a rigid block. It exports evaluated points/normals and the clearance of every block vertex against the plate's plane. No character animation or final render is produced.

Via `terminal`, with the actually resolved paths:
```text
"<blender_executable>" --background --factory-startup --python "<skill_dir>/scripts/blender_contact_exercise.py" -- --output-dir "<new_exercise_folder>"
python3 "<skill_dir>/scripts/audit_contacts.py" "<new_exercise_folder>/baseline.json" --report "<new_exercise_folder>/baseline_report.json"
```
Also audit sliding.json, reversed.json and penetrating.json. Expected results: baseline PASS; sliding REVISE with anchor_distance; reversed REVISE with normal_angle; penetrating REVISE with penetration. Other findings may accumulate. Compare the results actually returned; do not report these expectations as an execution.

The exercise's numeric values are fixture parameters, not recommendations for a character. The plane/vertex computation does not cover general mesh-to-mesh collision or contact area. Opening the scene lets you inspect the anchor; judging hand performance requires a different animated exercise and a visual review.

## What a PASS does not prove
- Neither the contact extent, nor the grip, nor the fingers, nor the volume is computed.
- No check between the supplied samples; subframes and missing intervals remain unobserved.
- No identification of the model and no automatic verification of the tracks' provenance.
- A wrongly exported anchor can hide real sliding.
- If clearance is optional and absent, penetration was not observed on those samples.
- The unit-test fixtures are built to test the computation, not to simulate a production result.
- Reviewing the frames and the animated preview remains mandatory.
