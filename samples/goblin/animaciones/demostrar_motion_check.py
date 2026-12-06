"""Re-create the visual motion-check demo without editing committed animations."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from PIL import Image, ImageDraw, ImageFont

SOURCE = Path(__file__).resolve().parent
RULES = "goblin-motion-check.json"
RECIPE = "goblin-acciones.json"
ATLAS = "goblin-acciones.png"
MANIFEST = "goblin-acciones-manifest.json"


def cli(*args, expected=0):
    proc = subprocess.run([sys.executable, "-m", "pixelai", *map(str, args)],
                          capture_output=True, text=True)
    if proc.returncode != expected:
        raise RuntimeError(proc.stderr or proc.stdout)
    return proc.stdout


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def introduce_faults(spec):
    clips = spec["clips"]
    motion = spec["runtime"]["frame_overrides"]
    foot_i = clips["run_crouched"]["frames"][2]
    foot = spec["frames"][foot_i]["ops"]
    # Move the near ankle and sole to the right in the third contact frame.
    for j in (9, 12):
        foot[j]["x1"] += 3
    foot[10]["points"] = [[x + 3, y] for x, y in foot[10]["points"]]
    for j in (13, 14):
        foot[j]["x"] += 3
    motion[str(foot_i)]["sockets"]["foot_near"][0] += 3

    hand_i, end_i = clips["attack"]["frames"][1], clips["attack"]["frames"][-1]
    # End the attack on its unmodified wind-up pose rather than guard.
    spec["frames"][end_i]["ops"] = deepcopy(spec["frames"][hand_i]["ops"])
    motion[str(end_i)]["sockets"] = deepcopy(motion[str(hand_i)]["sockets"])
    # Pull the stone prop away from the hand in the actual wind-up frame.
    grip = motion[str(hand_i)]["sockets"]["grip"]
    grip[0] += 5
    grip[1] -= 1
    for op in spec["frames"][hand_i]["ops"][17:21]:
        if op["op"] == "polygon":
            op["points"] = [[x + 5, y - 1] for x, y in op["points"]]
        elif op["op"] == "line":
            for k in ("0", "1"):
                op["x" + k] += 5
                op["y" + k] -= 1
        elif op["op"] == "rect":
            op["x"] += 5
            op["y"] -= 1
        else:
            raise ValueError("Unexpected prop operation")
    return (foot_i, hand_i, end_i)


def show(clean, broken, compare_to, indices, reports, output):
    scale = 4
    width, height = 720, 762
    panel, page, ink = "#202D30", "#141C1E", "#F2F3E5"
    subtle, good, bad = "#A9BABB", "#BDE58A", "#F59C89"
    im = Image.new("RGB", (width, height), page)
    d = ImageDraw.Draw(im)

    def font(n, size):
        try:
            return ImageFont.truetype(n, size)
        except OSError:
            try:
                return ImageFont.load_default(size=size)
            except TypeError:  # Pillow 10.0
                return ImageFont.load_default()

    regular = lambda size: font("DejaVuSans.ttf", size)
    bold = lambda size: font("DejaVuSans-Bold.ttf", size)
    mono = lambda size: font("DejaVuSansMono.ttf", size)

    d.text((22, 12), "PRUEBA DE MOVIMIENTO", font=bold(26), fill=ink)
    d.text((23, 50), "PixelBot  /  Goblin lateral 32×32  /  Ampliación 4×", font=regular(15), fill=subtle)
    clean_n = sum(c["passed"] for c in reports["original"]["checks"])
    broken_n = sum(c["passed"] for c in reports["alterado"]["checks"])
    d.text((23, 86), f"ORIGINAL    {clean_n}/8 OK", font=bold(16), fill=good)
    d.text((367, 86), f"COPIA ALTERADA    {broken_n}/8 OK", font=bold(16), fill=bad)
    issues = {a["reason"]: a for a in reports["alterado"]["issues"]}
    labels = [
        ("01  Apoyo en carrera", "La suela coincide con el apoyo.",
         f"Suela desplazada {issues['foot_slip']['distance_px']} px."),
        ("02  Agarre en el ataque", "Mano y empuñadura juntas.",
         f"Distancia de {issues['socket_gap']['distance_px']} px (límite: 2)."),
        ("03  Ataque → reposo", "Termina en la misma guardia.",
         f"{issues['pose_jump']['changed_pixels']} píxeles cambian al enlazar."),
    ]
    for row, (index, (title, ok, fail)) in enumerate(zip(indices, labels, strict=True)):
        y = 121 + row * 204
        d.text((23, y), title, font=bold(17), fill=ink)
        for col, (source, caption) in enumerate(((clean, ok), (broken, fail))):
            x = 22 + 345 * col
            border = "#405552" if not col else "#644B48"
            d.rounded_rectangle((x, y+26, x+327, y+185), radius=9, fill=panel, outline=border)
            d.text((x+12, y+35), caption, font=regular(13), fill=good if not col else bad)
            sx, sy = x+108, y+55
            tile, record = source(index)
            up = tile.resize((128, 128), Image.Resampling.NEAREST)
            d.line((sx+6, sy+120, sx+121, sy+120), fill="#57706E", width=1)
            im.paste(up, (sx, sy), up)

            def coord(pt):
                return sx+pt[0]*scale+2, sy+pt[1]*scale+2

            if row == 0:
                real = coord(record["sockets"]["foot_near"])
                goal = coord(clean(index)[1]["sockets"]["foot_near"])
                if col:
                    d.line((goal, real), fill=bad, width=2)
                    d.ellipse((goal[0]-3, goal[1]-3, goal[0]+3, goal[1]+3), outline=good, width=1)
                d.ellipse((real[0]-3, real[1]-3, real[0]+3, real[1]+3), fill=bad if col else good)
            elif row == 1:
                hand = coord(record["sockets"]["hand"])
                grip = coord(record["sockets"]["grip"])
                d.line((hand, grip), fill=bad if col else good, width=2)
                for u, v in (hand, grip):
                    d.ellipse((u-3, v-3, u+3, v+3), outline=ink, width=1)
            else:
                a, b = tile.tobytes(), compare_to.tobytes()
                aligned = [(i // 4 % 32, i // 128) for i in range(0, len(a), 4)
                           if a[i:i+4] != b[i:i+4] and (a[i+3] or b[i+3])]
                if col:
                    # Draw only the visible boundary of the per-pixel difference.
                    delta = set(aligned)
                    for u, v in aligned:
                        if any(q not in delta for q in ((u+1, v), (u-1, v), (u, v+1), (u, v-1))):
                            px, py = coord((u, v))
                            d.point((px, py), fill=bad)
    d.text((23, 738), "Fallos introducidos solo en la copia de prueba; la animación original no se alteró.",
           font=mono(12), fill=subtle)
    im.save(output / "motion-check-demo.png", optimize=True)


def cell_reader(folder):
    data = read(folder / MANIFEST)
    with Image.open(folder / ATLAS) as src:
        atlas = src.convert("RGBA")

    def cell(i):
        record = data["frames"][i]
        x, y, w, h = record["rect"]
        return atlas.crop((x, y, x+w, y+h)), record

    return cell


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="Folder for the side-by-side PNG and JSON reports")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    original = json.loads(cli("motion-check", SOURCE / RULES))
    with TemporaryDirectory() as temp:
        directory = Path(temp)
        for n in (RULES, "goblin-idle-agresivo.png", "goblin-idle-agresivo-manifest.json"):
            shutil.copyfile(SOURCE / n, directory / n)
        spec = read(SOURCE / RECIPE)
        indices = introduce_faults(spec)
        (directory / RECIPE).write_text(json.dumps(spec), encoding="utf-8")
        cli("render", directory / RECIPE, "-o", directory / ATLAS, "--fresh",
            "--columns", "8", "--manifest", directory / MANIFEST)
        altered = json.loads(cli("motion-check", directory / RULES, expected=1))
        assert original["passed"] and len(original["checks"]) == 8
        assert {a["reason"] for a in altered["issues"]} == {"foot_slip", "socket_gap", "pose_jump"}
        assert len(altered["issues"]) == 3
        reports = {"original": original, "alterado": altered}
        with Image.open(SOURCE / "goblin-idle-agresivo.png") as atlas:
            guard = atlas.convert("RGBA").crop((0, 0, 32, 32))
        show(cell_reader(SOURCE), cell_reader(directory), guard, indices, reports, args.output)
    (args.output / "motion-check-demo.json").write_text(
        json.dumps(reports, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
