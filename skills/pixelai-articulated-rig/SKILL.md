---
name: pixelai-articulated-rig
description: Build and inspect articulated 2D pixel-art characters and creatures with pixelai rig, especially side-view platformer, metroidvania, and RPG sprites with readable limbs, held tools, and layered attack poses. Use when a user asks for a custom bone rig, posed PNG, animated GIF, or articulated spritesheet. For preset characters use the relevant character skill first.
---

# Articulated 2D sprites with `pixelai rig`

`pixelai rig` binds independently drawn transparent PNG parts to named bones
(or infers ownership from one PNG for simpler legacy assets), poses the bones,
and exports a PNG, GIF, contact sheet, or game sheet. A bone has a parent,
start and end coordinates, and integer `z` draw order. The rig uses nearest-bone
ownership unless `paint` polygons override it. `--owner-map` shows the assigned
pixels and a bone legend. Poses supply local rotations in **radians**, optional
translations and scale, or two-bone IK targets. This is 2D posing, not automatic
anatomy, perspective, hand grip, or in-between animation.

## Decide whether rigging fits

Rigging works best when the body parts are visually distinct in the source:
limbs have visible gaps or clear color boundaries, joints have enough pixels to
turn, and the silhouette stays readable at native size. Side-view platformer and
metroidvania characters, 3/4 RPG characters, and creatures with clear legs,
tails, or wings are good candidates. Very small, tightly overlapped sprites
often need hand-drawn key poses. If the action changes foreshortening or reveals
hidden anatomy, draw that pose explicitly rather than forcing a rotated limb.

Start with the requested camera and size. Draw **each part as its own transparent
native-resolution PNG**: pelvis, torso, head, far/near upper arms, forearms,
thighs and shins. All part PNGs use the same canvas dimensions and native
coordinate system. Sketch and finish the head by itself first, then the torso,
then each limb segment. Inspect every part alone at 1x and integer zoom before
assembling it. Give each piece a complete silhouette, planned light/shadow
clusters and a real hinge overlap; a recolored flattened sprite is not a
piece-based rig. Reserve room for the full motion arc;
`pixelai rig` cannot invent pixels cut off by the canvas. Inspect at 1x and an
integer zoom. Do not place both arms on top of the torso in the source and
expect `z` to separate them later: each source pixel has one owner. Use a pose
with separated parts. Set `rig.parts` to a mapping of every bone name to its
part PNG path (relative to the rig JSON), then inspect `--owner-map`. This
preserves pixels hidden behind other parts and avoids nearest-bone guessing.
Use `paint` polygons only for the legacy single-PNG binding workflow.

Before animation, render a neutral pose and inspect the assembled silhouette.
Reject it if the head looks buried in the chest, a shoulder/hip has a visible
gap, a hand or foot is misplaced, or the body no longer reads as the requested
species. Correct the individual part or its pivot before drawing more frames.
Next pose one bent elbow and one bent knee as a hinge test. If either joint
stays straight, the character is not ready for a walk cycle. Only then author
the full walk: alternate foot contact, bent swing knee, counter-swinging arms,
weight shift, and a seamless last-to-first transition. Review all frames at 1x.

## Side-view humanoid construction

For a human, goblin, or orc with four limbs, plan this hierarchy before drawing:

1. Root at pelvis or waist; torso above it; neck and head attached above the
   torso. Keep the head in front of or clearly above the torso in the actual
   pixels. Ears, jaw, muzzle, beak, tail, and wings may need their own bones if
   they move; static details can stay with head or torso.
2. Each upper arm pivots at a shoulder and owns an elbow child (forearm). Each
   thigh pivots at a hip and owns a shin child (calf). Draw the shoulder/hip
   attachments wide enough to survive rotation without a visible crack.
3. At low resolution, include a simple round hand at the end of its forearm and
   a rounded rectangle or compact foot at the end of its shin. Give hands or
   feet separate bones only when their independent rotation is legible and
   required by the action. Do not draw individual fingers that collapse at 1x.
4. Pose the center of mass and planted foot as well as the arms. For an axe
   strike, create readable anticipation above the head, downward swing,
   contact with the trunk, and recovery. Check the axe head and hands in every
   frame; do not rely on arm rotation alone to communicate impact.

## Layering and pixel ownership

Bone `z` is a fixed integer draw order: lower values are drawn first, higher
values cover them. Bones with the same `z` follow declaration order. These are
**visual near/far labels**, not guaranteed anatomical left/right. For a side
view facing the opposite direction, decide near/far again after mirroring.

| `z` | Typical side-view use |
| --- | --- |
| `-1` | Far arm and leg, behind the torso. |
| `0` | Pelvis, torso, neck, head, and attached static details. |
| `+1` | A held object that should pass in front of the face but behind the near hand. |
| `+2` | Near arm and leg, including the hand in front of torso and object. |
| `+3` | Optional foreground piece, such as a weapon head that must cover the near hand. |

Place a weapon's pixels in the source sprite and bind them to a weapon bone or
an appropriate hand bone. The `pixelai rig` PNG workflow does not attach a new
separate image automatically. `z` belongs to the bone and stays fixed across
poses: if a sword or axe must move from behind the head to in front of it during
one swing, author separate source/rig variants or compose the affected key
frames explicitly. Inspect the rendered overlap at every pose. No layer label
alone proves that the head, hands, or tool remain visible.

## Minimal rig and review loop

Use real pixel coordinates measured on `hero.png`; the numbers here illustrate
the hierarchy for a 32x48 side-view source and must be adapted to its anatomy.
The parent bone must appear before each child.

```json
{
  "joint": 1,
  "bones": [
    {"name": "pelvis", "parent": null, "x": 16, "y": 29, "ex": 16, "ey": 26, "z": 0},
    {"name": "torso", "parent": "pelvis", "x": 16, "y": 26, "ex": 16, "ey": 16, "z": 0},
    {"name": "head", "parent": "torso", "x": 16, "y": 16, "ex": 16, "ey": 8, "z": 0},
    {"name": "far_arm", "parent": "torso", "x": 15, "y": 18, "ex": 13, "ey": 24, "z": -1},
    {"name": "far_forearm", "parent": "far_arm", "x": 13, "y": 24, "ex": 12, "ey": 30, "z": -1},
    {"name": "far_leg", "parent": "pelvis", "x": 15, "y": 29, "ex": 14, "ey": 36, "z": -1},
    {"name": "far_shin", "parent": "far_leg", "x": 14, "y": 36, "ex": 14, "ey": 43, "z": -1},
    {"name": "near_arm", "parent": "torso", "x": 18, "y": 18, "ex": 20, "ey": 24, "z": 2},
    {"name": "near_forearm", "parent": "near_arm", "x": 20, "y": 24, "ex": 22, "ey": 29, "z": 2},
    {"name": "axe", "parent": "near_forearm", "x": 22, "y": 29, "ex": 24, "ey": 18, "z": 1},
    {"name": "near_leg", "parent": "pelvis", "x": 17, "y": 29, "ex": 19, "ey": 36, "z": 2},
    {"name": "near_shin", "parent": "near_leg", "x": 19, "y": 36, "ex": 20, "ey": 43, "z": 2}
  ]
}
```

For independent layers, add a `parts` object beside `bones`, with one PNG path
per bone, for example `"near_forearm": "parts/near_forearm.png"`. The `axe` bone follows its `near_forearm` parent in the definition. Its `z`
is still lower than the near hand's `z`, so it appears behind that hand. Run:

```sh
python -m pixelai rig hero.png --rig hero-rig.json --owner-map owners.png --ruler --scale 4 --json
python -m pixelai rig hero.png --rig hero-rig.json --poses strike-poses.json -o strike.gif --sheet strike-review.png --pack strike-pack.png --fps 8 --json
```

Verify that every visible hand, foot, face, and tool pixel belongs to the
intended bone in `owners.png`. Review all key poses and the loop at 1x on the
actual game background. Check for covered faces, arms crossing through the
torso, broken elbows/knees, drifting feet, clipping, and a tool that changes
grip. Adjust source pixels, ownership polygons, pivots, poses, or layers and
rerender. If a major pose still needs perspective or anatomy that the source
never contained, draw that frame separately.
