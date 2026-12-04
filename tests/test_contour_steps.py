"""Native silhouette cadence, including clipped selections and axis changes."""
from pixelai.canvas import Canvas
from pixelai.contour_steps import analyze_steps


def flank(lengths, *, transpose=False, reverse=False, levels=None):
    levels = list(range(len(lengths))) if levels is None else levels
    depths = [depth for length, depth in zip(lengths, levels, strict=True) for _ in range(length)]
    span, thick = len(depths), max(depths) + 3
    canvas = Canvas(thick, span) if transpose else Canvas(span, thick)
    for offset, depth in enumerate(depths):
        for z in range(depth, thick):
            z = thick-1-z if reverse else z
            x, y = (z, offset) if transpose else (offset, z)
            canvas.set_pixel(x, y, (9, 50, 100, 255))
    return canvas


def review(canvas, side="top"):
    return analyze_steps(canvas, side, (0, 0, canvas.width, canvas.height))


def test_step_rhythm_checks_adjacent_equal_lengths_and_ignores_endpoints():
    result = review(flank([1, 2, 5, 5, 2, 1]))
    assert result["status"] == "reviewed"
    assert result["findings"] == [{"kind": "long_run", "run_indices": [2, 3], "neighbor_lengths": [2, 2]}]
    assert result["runs"][2] == {"start": [3, 2], "end": [7, 2], "length": 5}
    assert not review(flank([9, 2, 3, 4, 5, 1]))["findings"]
    assert not review(flank([2, 2, 2, 2, 2]))["findings"]
    assert review(flank([12]))["status"] == "flat"
    assert review(flank([1, 2, 3, 4]))["status"] == "insufficient"


def test_all_four_sides_use_native_coordinates_with_identical_lengths():
    for side, transpose, reverse in (("top", False, False), ("bottom", False, True),
                                     ("left", True, False), ("right", True, True)):
        canvas = flank([1, 3, 1, 3, 4], transpose=transpose, reverse=reverse)
        result = review(canvas, side)
        assert result["status"] == "reviewed"
        assert result["findings"][0]["run_indices"] == [2]
        p = result["runs"][2]["start"]
        assert p == ([4 if reverse else 2, 4] if transpose else [4, 4 if reverse else 2])


def test_reselect_when_profile_reverses_jumps_or_leaves_selection():
    assert review(flank([3, 1, 3], levels=[2, 1, 2]))["reason"] == "direction_change"
    jump = review(flank([2, 2], levels=[0, 2]))
    assert jump["reason"] == "depth_jump" and jump["at"] == [2, 2]
    canvas = flank([2, 3, 2])
    clipped = analyze_steps(canvas, "top", (0, 1, canvas.width, 3))
    assert clipped["reason"] == "missing_outline"
    assert clipped["missing_at"] == [0, 1] and not clipped["findings"]
    for y in range(canvas.height):
        canvas.set_pixel(2, y, (0, 0, 0, 0))
    assert review(canvas)["missing_at"] == [2]
