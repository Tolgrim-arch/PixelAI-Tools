"""Regression coverage for the compact 32px eight-way idle, including wrap."""

import json

from PIL import Image

from pixelai.cli import main
from pixelai.stack_reduce import supports_idle


def test_idle_directions(tmp_path):
    args = [
        "stack",
        "animate",
        "--angle",
        "0",
        "--slot",
        "32",
        "--clip",
        "idle",
        "--outline",
        "cool",
        "--scale",
        "1",
    ]
    main(
        args
        + [
            "--preset",
            "compact",
            "--face",
            "anime",
            "--blink",
            "--directions",
            "8",
            "-o",
            str(tmp_path),
        ]
    )
    meta = json.loads((tmp_path / "animation.json").read_text())
    assert meta["anchor"] == [16, 29]
    with Image.open(tmp_path / "sheet.png") as sheet:
        assert sheet.size == (1024, 256)
        for row, n_eyes in enumerate((2, 2, 1, 0, 0, 0, 1, 2)):
            frames = [
                sheet.crop((32 * i, 32 * row, 32 * i + 32, 32 * row + 32))
                for i in range(32)
            ]
            # Foot contact and breathing must both survive fitting.
            assert len({f.crop((0, 26, 32, 32)).tobytes() for f in frames}) == 1
            heights = [f.getbbox()[1] for f in frames]
            assert max(heights) - min(heights) == 1
            assert sum(h != heights[i - 1] for i, h in enumerate(heights)) == 2
            for i, f in enumerate(frames):
                iris = sum(
                    n
                    for n, c in f.getcolors()
                    if c in {(35, 138, 255, 255), (16, 65, 120, 255)}
                )
                assert iris == (0 if i == 23 else 2 * n_eyes)
                # A silhouette pixel may not reverse for a single tick,
                # including across the loop seam. Blinks affect RGB only.
                prev, after = frames[i - 1], frames[(i + 1) % 32]
                assert not any(
                    a == c and a != b
                    for a, b, c in zip(
                        prev.getchannel("A").tobytes(),
                        f.getchannel("A").tobytes(),
                        after.getchannel("A").tobytes(),
                    )
                )
        front = sheet.crop((0, 0, 1024, 32))
    main(
        args
        + [
            "--from-manifest",
            str(tmp_path / "rig.json"),
            "--compact-detail",
            "-o",
            str(tmp_path / "front"),
        ]
    )
    with Image.open(tmp_path / "front" / "sheet.png") as single:
        assert single.tobytes() == front.tobytes()


def test_wide_motion_uses_full_projection():
    data = dict(
        name="compact", frame_size=[48, 64], rounded_voxels=True, ground_margin=20
    )
    poses = [{"neck": -5}, {"neck": 8}]
    assert supports_idle(data, 32, "idle", poses)
    assert not supports_idle(data, 32, "walk", poses)
    assert not supports_idle(data, 32, "idle", poses + [{"neck": 45}])
    assert not supports_idle(data, 64, "idle", poses)
    assert not supports_idle(dict(data, idle_sampling="raw"), 32, "idle", poses)
