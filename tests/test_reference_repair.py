from PIL import Image

from pixelai.reference_repair import repair_interior_pixels


def test_repair_changes_only_enclosed_near_color_and_preserves_alpha():
    base = (130, 80, 42, 255)
    near = (148, 92, 51, 255)
    bright = (250, 210, 130, 255)
    image = Image.new("RGBA", (19, 9), base)
    image.putpixel((2, 2), near)
    image.putpixel((1, 1), bright)  # One differing diagonal is allowed.
    image.putpixel((7, 2), bright)  # Intentional highlight.
    image.putpixel((11, 2), near)
    image.putpixel((12, 3), near)  # Diagonal pattern.
    image.putpixel((16, 2), (150, 92, 51, 128))
    image.putpixel((16, 6), near)
    image.putpixel((17, 7), (130, 80, 42, 0))  # Silhouette, including diagonal edge.
    image.putpixel((1, 6), near)
    image.putpixel((6, 0), near)
    mask = Image.new("L", image.size)
    mask.putpixel((2, 7), 255)
    proposal, count = repair_interior_pixels(image, mask)
    expected = image.copy()
    expected.putpixel((2, 2), base)
    assert count == 1
    assert proposal.tobytes() == expected.tobytes()
    assert image.getpixel((2, 2)) == near
