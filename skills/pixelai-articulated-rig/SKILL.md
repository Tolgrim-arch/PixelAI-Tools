---
name: pixelai-articulated-rig
description: Use when a character or creature already exists as separate PNG parts, or the user asks for bones, a rig, a puppet or cutout animation, or a movement that the usual acts do not cover - climbing, chopping a tree, a long tail - in side view. Not for idle, walk, run, jump, attack, hurt or defeat of a figure made with this tool (pixelai-characters-enemies).
---

# Rigs made of PNG parts

**First ask whether you need it.** `pixelai act` already moves a figure drawn with `pixel_figure` or `cel_parts` and keeps every pixel on the grid.
To add a movement of its own to such a figure, change poses in `ops[0].acting.poses` ([characters and motion](../../docs/characters-and-motion.md)).
Use `pixelai rig` when the drawing exists only as PNG files.

A rotated limb loses pixels, so a rig gives you strong poses and never finished frames: clean the frames that matter by hand in the spec.

```sh
pixelai plan "leñador talando" -o chop/                                     # the three poses of the movement, as black shapes
pixelai rig hero.png --rig hero-rig.json --owner-map owners.png --scale 4   # which bone owns each pixel
pixelai rig hero.png --rig hero-rig.json --poses chop.json -o chop.gif --sheet review.png --pack chop.png --fps 8
pixelai motion-check rules.json                                             # planted feet and grips that must not move
```

To compare versions blind, render the sheet as a spec of `frames` with `image` ops: then `pixelai check` writes its film.png and `pixelai judge` keeps the rounds.

## The parts

- One transparent PNG for each part, all with the same canvas as the assembled figure and 32 pixels at most. `rig.parts` maps every bone to its file.
  Pixels hidden behind another part survive, and no pixel is guessed. `paint` polygons are only for a drawing that comes as a single PNG.
- Each limb has two parts and overlaps its neighbor by one or two pixels at the joint: without the overlap a bent knee shows a crack.
- Assemble them at rest and look at 1x. If the head sinks into the chest or a hip shows a gap, fix the part or its pivot before any pose.
- Bend one elbow and one knee as a test. If they stay straight, the figure is not ready for a walk.

## The bones

Every bone has a parent (declared before it), a start and an end in pixels of the canvas, and a layer `z` that never changes:

| `z` | Side view |
| --- | --- |
| `-1` | Far arm and far leg |
| `0` | Hips, torso, neck, head |
| `1` | What the hand holds |
| `2` | Near arm and near leg, with the hand over the handle |

```json
{
  "joint": 1,
  "bones": [
    {"name": "hips", "parent": null, "x": 15, "y": 21, "ex": 15, "ey": 19, "z": 0},
    {"name": "torso", "parent": "hips", "x": 15, "y": 19, "ex": 15, "ey": 13, "z": 0},
    {"name": "head", "parent": "torso", "x": 15, "y": 13, "ex": 15, "ey": 5, "z": 0},
    {"name": "far_leg", "parent": "hips", "x": 14, "y": 21, "ex": 13, "ey": 25, "z": -1},
    {"name": "far_shin", "parent": "far_leg", "x": 13, "y": 25, "ex": 13, "ey": 29, "z": -1},
    {"name": "near_leg", "parent": "hips", "x": 16, "y": 21, "ex": 17, "ey": 25, "z": 2},
    {"name": "near_shin", "parent": "near_leg", "x": 17, "y": 25, "ex": 17, "ey": 29, "z": 2},
    {"name": "near_arm", "parent": "torso", "x": 16, "y": 14, "ex": 18, "ey": 17, "z": 2},
    {"name": "near_forearm", "parent": "near_arm", "x": 18, "y": 17, "ex": 20, "ey": 20, "z": 2},
    {"name": "axe", "parent": "near_forearm", "x": 20, "y": 20, "ex": 21, "ey": 10, "z": 1}
  ]
}
```

Poses give each bone a rotation in **radians**, an optional shift and scale, or a target for two bones (inverse kinematics): `pixelai rig --help`.

## The poses

1. The wind-up, the blow and the recovery first, as black shapes. Only then a frame between them, and only where the eye gets lost.
2. The weight leads: move the hips and the standing foot before the arm. An arm that turns over a still body does not hit anything.
3. Uneven times: wind-up 120 ms, smear 40, blow 130, recovery 80.
4. A new angle of the body (a turn, a foot toward the viewer) is a new drawing, not a rotation.
