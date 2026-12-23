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
    small = width <= 10
    center = mid + round(lateral * (width * 0.36))
    if front >= 0.87:
        center = max(left + 3, min(right - 3, center))
    row = top + height // 2 - 1
    if height <= 10:
        row = top + 2 + (height >= 9)
    lid = (43, 32, 57, 255)
    white = (255, 255, 255, 255)
    iris = ImageColor.getrgb(face["iris"])
    dark = tuple(round(c * 0.47) for c in iris) + (255,)
    light = tuple(round(c + (255 - c) * 0.45) for c in iris) + (255,)
    color = iris + (255,)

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
        # Keep the near eye intact at oblique angles. Occlude the far eye
        # when the face turns beyond the curved side of the head.
        if (
            front < 0.87
            and side * lateral > 0
            and (eye + side < left or eye + side >= right)
        ):
            continue
        columns = [eye, eye + side]
        # Work from the nose outwards. The two inner columns are the iris.
        # The remaining columns are the whites, shaded under the upper lid.
        length = 3 if small or (front < 0.87 and side * lateral > 0) else 4
        if face.get("closed") or expression == "happy":
            for i in range(length):
                arc = int(expression == "happy" and i in (0, length - 1))
                dot(eye + i * side, row + 2 + arc, lid)
            continue
        for i in range(length):
            dot(eye + i * side, row, lid)
        if expression == "serious":
            dot(eye + side, row - 1, lid)
            dot(eye + 2 * side, row - 1, lid)
        if not small and length == 4 and expression in ("smile", "serious"):
            dot(eye + 3 * side, row - 1, (81, 58, 83, 255))
            dot(eye + 4 * side, row, lid)
        for i in range(2, length):
            dot(
                eye + i * side,
                row + 1,
                (149, 131, 151, 255) if i == 2 else (82, 64, 83, 255),
            )
            dot(eye + i * side, row + 2, white)
            dot(eye + i * side, row + 3, white)
        for j, pair in enumerate(((dark, dark), (color, color), (color, light)), 1):
            for x, ink in zip(columns, pair):
                dot(x, row + j, ink)
    if expression == "neutral":
        return
    if front < 0.32:
        return
    if height <= 7:
        dot(center - 1, bottom - 2, lid)
        dot(center, bottom - 2 if expression != "surprised" else bottom - 1, lid)
        return
    y = min(bottom - (1 if height <= 8 else 2), row + 6)
    if y <= row + 3:
        return
    if expression == "happy" and y > row + 4:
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
                y - int(dx != 0 and expression != "serious" and y > row + 4),
                lid,
            )
