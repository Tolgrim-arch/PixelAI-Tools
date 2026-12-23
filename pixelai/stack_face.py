"""Pixel clusters for the compact mannequin, evaluated at final cell resolution."""

import re
from PIL import ImageColor

EXPRESSIONS = ("neutral", "smile", "serious", "surprised", "happy")


def configure(data, args):
    mark = data.get("face_mark")
    requested = args.face or args.iris or args.expression or args.blink is not None
    if not mark:
        if requested:
            raise ValueError("Face options require a compact rig with face_mark")
        return None
    face = dict(mark.get("anime", {}))
    if args.face == "classic":
        if args.iris or args.expression or args.blink is not None:
            raise ValueError("Use --face anime for iris, expression or blink")
        return None
    if not requested and "anime" not in mark:
        return None
    iris = args.iris or face.get("iris", "#238aff")
    if not re.fullmatch("#?[0-9a-fA-F]{6}", iris):
        raise ValueError("Use six hexadecimal digits for --iris")
    expression = args.expression or face.get("expression", "neutral")
    if expression not in EXPRESSIONS:
        raise ValueError("Unknown anime expression")
    blink = args.blink if args.blink is not None else face.get("blink", False)
    return dict(iris="#" + iris.lstrip("#"), expression=expression, blink=blink)


def draw(image, mask, front, lateral, face):
    bounds = mask.getbbox()
    if not bounds or front < -0.32:
        return
    left, top, right, bottom = bounds
    width = right - left
    height = bottom - top
    mid = (left + right) // 2
    # Select by final cell, never by a changing head silhouette or GIF zoom.
    size = min(image.size)
    tiny = size < 24
    small = size < 40
    center = mid + round(lateral * (width * 0.36))
    row = top + height // 2 - 1
    lid = (43, 32, 57, 255)
    white = (255, 255, 255, 255)
    iris = ImageColor.getrgb(face["iris"])
    dark = tuple(round(c * 0.47) for c in iris) + (255,)
    light = tuple(round(c + (255 - c) * 0.45) for c in iris) + (255,)
    color = iris + (255,)

    if tiny:
        pattern = ((color,),)
    elif small:
        pattern = ((dark,), (color,))
    elif size < 56:
        pattern = ((dark, dark), (color, color), (color, light))
    else:
        black = (0, 0, 0, 255)
        pattern = (
            (dark, dark, dark),
            (color, black, light),
            (color, black, color),
            (color, light, color),
        )
    iris_width = len(pattern[0])
    iris_height = len(pattern)
    if front >= 0.87:
        margin = (1 if small else 2) + iris_width + 1
        center = max(left + margin, min(right - margin, center))
    if small:
        row = top + (height - iris_height) // 2
    elif iris_height == 4:
        row -= 1

    def dot(x, y, ink):
        if left <= x < right and top <= y < bottom and mask.getpixel((x, y)):
            image.putpixel((x, y), ink)

    expression = face["expression"]
    for side in (-1, 1):
        if front - side * lateral * 0.45 < 0.08:
            continue
        spread = 2 if small else 3
        eye = center + side * spread - (side == 1)
        if front < 0.87:
            eye = round(mid - 0.5 + lateral * (width * 0.38) + side * spread * front)
        if small and not tiny:
            # Reserve an uninked temple. Quantize yaw symmetrically so that
            # the two profiles never differ by a clipped column of iris.
            facing = 1 if lateral > 0 else -1
            if front >= 0.87:
                eye = mid - 2 if side < 0 else mid + 1
            elif front > 0.38:
                along = 1 if side == facing else 4
                eye = right - 1 - along if facing > 0 else left + along
            else:
                if side == facing:
                    continue
                eye = right - 2 if facing > 0 else left + 1
        # Keep the near eye intact at oblique angles. Occlude the far eye
        # when the face turns beyond the curved side of the head.
        if (
            front < 0.87
            and side * lateral > 0
            and not left <= eye + (iris_width - 1) * side < right
        ):
            continue
        # Narrow the whites first when the far eye turns away.
        far = front < 0.87 and side * lateral > 0
        length = (
            1 if small and not tiny and far else iris_width + (1 if small or far else 2)
        )
        if face.get("closed") or expression == "happy":
            for i in range(length):
                arc = int(expression == "happy" and i in (0, length - 1) and length > 2)
                dot(eye + i * side, row + (iris_height + 1) // 2 + arc, lid)
            continue
        for i in range(length):
            dot(eye + i * side, row, lid)
        if expression == "serious":
            for i in range(1, min(3, length)):
                dot(eye + i * side, row - 1, lid)
        if iris_width == 2 and not far and expression in ("smile", "serious"):
            dot(eye + (length - 1) * side, row - 1, (81, 58, 83, 255))
            dot(eye + length * side, row, lid)
        for i in range(iris_width, length):
            for j in range(1, iris_height + 1):
                shade = (149, 131, 151, 255) if i == iris_width else (82, 64, 83, 255)
                dot(eye + i * side, row + j, shade if j == 1 and not small else white)
        for j, stripe in enumerate(pattern, 1):
            for i, ink in enumerate(stripe):
                dot(eye + i * side, row + j, ink)
    if expression == "neutral":
        return
    if front < 0.32:
        return
    if height <= 7:
        dot(center - 1, bottom - 2, lid)
        dot(center, bottom - 2 if expression != "surprised" else bottom - 1, lid)
        return
    y = min(bottom - (1 if height <= 8 else 2), row + iris_height + 3)
    if y <= row + iris_height:
        return
    if expression == "happy" and y > row + iris_height + 1:
        for dx in (-1, 0, 1):
            dot(center + dx, y - 1, lid)
        dot(center, y, lid)
        return
    if expression == "surprised":
        dot(center, y, lid)
        dot(center, y + 1, lid)
    else:
        for dx in (-1, 0, 1):
            dot(
                center + dx,
                y
                - int(
                    dx != 0 and expression != "serious" and y > row + iris_height + 1
                ),
                lid,
            )
