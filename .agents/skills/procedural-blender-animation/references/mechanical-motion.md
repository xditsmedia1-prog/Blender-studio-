# Mechanical motion: machines, vehicles and objects on paths

Load this when the shot moves machines, vehicles, rolling or orbiting objects, or anything whose motion follows mechanics rather than acting. Vehicles are one case among others: nothing here asks a film to contain a car.

## Choose the method
- A deterministic integration (rolling along a curve, ballistic flight, motion on a surface of revolution, kinematic steering) is often more art-directable and repeatable than a rigid-body solver. Choose by the need for exactness, repetition and art direction.
- When motion drives the layout, simulate first and place the receiving geometry (ramps, landing zones, obstacles, the road) where the object actually arrives. Building the set first and forcing the trajectory produces visible cheats.
- Keep the motion parameters (speed profile, path, radii) in the source and bake keys for rendering; the baked file must replay without the script.

## Periodic flows and junctions
- Identical moving objects can be exact time-shifted copies of one trajectory. If their release period equals the period of every periodic mechanism along the path, they cannot collide on shared paths by construction. Still check queues, end points and 2D surfaces, where shifted copies can cross; test every pair of shifts, not only neighbours.
- In a periodic flow, any dwell (a stop, a wait for a mechanism) must be shorter than the period minus the time to clear the object's size.
- Symptom: a speed spike at a junction between two segments. Cause: a position jump between the end of one segment and the start of the next. Diagnostic: finite-difference speed at every boundary. Validation: speed continuous across junctions.
- The support orientation of a track (banking) can follow apparent gravity (gravity plus centripetal acceleration), smoothed. A rotation-minimising frame drifts in twist along a helix; in very tight curves the apparent-gravity frame twists geometry visibly, so blend toward vertical there and check the render.
- Every integration loop needs a time guard and an explicit error: an orbit that never decays or an object that stalls otherwise hangs the script silently.
- Probes must evaluate the same geometry the build produces (including trimmed or removed parts).

## Wheeled vehicles, when the brief has them
### Rolling
- Wheel angle = distance travelled by THAT wheel / rolling radius. The rolling radius is the free radius minus part of the static tyre deflection; inner and outer wheels travel different distances in a turn.
- Sign convention: the top of the tyre moves forward. Verify it by computation on one frame, not by eye on a blurred render.
- Spoked wheels can strobe: when the rotation per frame is close to a multiple of the spoke spacing, the wheel looks frozen or reversed. Check the per-frame angle against the spoke pitch, then judge the clip with its motion blur.
### Contact patch
- If the tyre's flattened contact is modelled, apply it after the rotation, in world space, every frame and sub-frame (a modifier evaluated after the wheel transform, such as a Geometry Nodes deformer on the tyre). A flat modelled into the rest mesh rotates with the wheel.
- Probe each frame: lowest tyre point at the ground height, flat centred under the axle, axle height constant on a flat road.
### Path, heading, steering and slip
- Without sliding, the body heading follows its velocity and the yaw rate matches the steering: kinematic bicycle model, yaw rate = v · tan(steer) / wheelbase. Front wheels steer; the inner wheel turns more (Ackermann).
- A drift or skid is a declared interval: heading and velocity diverge (body slip angle), the front wheels counter-steer into the slide, the rear wheels slide laterally, and the speed drops. Outside declared intervals, lateral wheel slip reads as a floating car.
- Acceleration, braking, cornering and bumps create pitch, roll and suspension motion. Compute their size from the actual accelerations: a gentle slowdown gives a pitch far below a degree, and adding arbitrary bobbing then reads as noise. Motivate each body motion by an event.
- Speed reads through parallax, motion blur from the shutter and camera behaviour. Keep camera offsets expressed in the vehicle frame when the camera follows; parent it only if it must be rigid.
### Occupants and props
- Occupants and props that ride along are rigid in the vehicle frame unless animated on purpose; re-parent them with preserved world matrices (`references/visual-quality-contract.md` §7).
- Hands on a steering wheel carry their contact in the steering-wheel frame and follow its rotation; see `three-d-hands-contacts`.
- Acting inside a vehicle is a decision (look at an event, react to a bump), not continuous head noise.
- A rig added to an approved posed character must reproduce the approved pose at the first frame: compare world matrices or the rendered still before animating. A rig that cannot hold the approved pose is not inherited.

## Audit tool
`scripts/vehicle_motion_audit.py` checks sampled kinematics: rolling consistency per wheel, lateral slip outside declared slides, yaw rate against steering, acceleration spikes and spoke strobing. Via `terminal`: `python3 "<pilot_skill_dir>/scripts/vehicle_motion_audit.py" "<track.json>" --report "<new_report.json>"`.

Input contract (metres, radians, world XY ground plane):
```json
{"fps": 24, "wheelbase_m": 2.8,
 "tolerances": {"roll_slip_ratio": 0.05, "slip_angle_deg": 3.0, "yaw_rate_rel": 0.25, "max_accel_mps2": 12.0},
 "declared_slides": [[40, 70]],
 "wheels": [{"id": "FL", "offset": [1.4, 0.8], "radius_m": 0.33, "steers": true, "spokes": 5}],
 "frames": [{"f": 0, "x": 0.0, "y": 0.0, "yaw": 0.0, "steer": 0.0, "spin": {"FL": 0.0}}]}
```
- `offset` = [forward, left] of the wheel centre in the body frame; `yaw` = body heading, counter-clockwise from +X; `spin` = cumulative unwrapped wheel angle, positive when rolling forward; `steer` = one angle or one per steered wheel.
- Export from the evaluated scene at every frame (and sub-frames if motion blur matters): body world translation and heading, wheel rotation accumulated without wrapping. The tolerances above are the script defaults, not production values; set them for the project's scale and style.
- A PASS proves the sampled numbers agree. It proves neither suspension, tyre contact with the real ground mesh, nor how the shot reads: watch the clip.
