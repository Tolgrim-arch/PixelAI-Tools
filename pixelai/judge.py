"""A judge that rejects by default.

Agents are poor judges of their own pictures: they praise, they explain defects
as choices, and a score they give today changes tomorrow. Comparing two images
without knowing which is which is far more reliable. So nothing here is scored:
a sprite only passes when honest attempts to beat it have failed.
"""

from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import shutil

from PIL import Image, ImageDraw

from pixelai.criterion import CAUSES, MOTION_CAUSES, PLACE_CAUSES, blank_plan, check_plan, mask_of, plain_words, tally
from pixelai.film import TALLEST, WIDEST, clips_of, fits, picture, show, stand_in, zoom_for
from pixelai.finished import gather, name_of
from pixelai.motion_review import clip_records, title_of
from pixelai.place_plan import blank_place_plan, check_place_plan, is_place, plan_rows
from pixelai.quality import assess_artifact, record_assessment, review_template
from pixelai.scene_review import is_whole_picture, judged_views
from pixelai.subject import words_of
from pixelai.world_request import names_a_place, place_names

DEFECTS = 3  # each round names at least this many
DEFENSES = 2  # versions that must lose against the best one before it is a candidate
GROUNDS = ("#6aa84f", "#2b2a3a", "#d9cfb4")  # grass, dungeon, parchment
_PAPER, _INK = "#8b8f97", "#14141c"
_CAUSES = {**CAUSES, **MOTION_CAUSES, **PLACE_CAUSES}
_PRAISE = plain_words("good great nice beautiful perfect excellent fine correct lovely none nothing bien bueno buena bonito perfecto excelente correcto nada ninguno")


def _load(path) -> Image.Image:
    with Image.open(path) as image:
        return image.convert("RGBA")


def _digest(image: Image.Image, told="") -> str:
    return hashlib.sha256(f"{image.size}".encode() + image.tobytes() + told.encode()).hexdigest()


class Version:
    """A drawing under judgment. One that moves is kept as a strip, its frames side by side, with its clips."""

    def __init__(self, image, motion=None):
        self.image, self.motion = image, motion or {"count": 1, "clips": []}
        count = self.motion["count"]
        self.size = image.width // count, image.height
        self.frames = [image.crop((k * self.size[0], 0, (k + 1) * self.size[0], self.size[1])) for k in range(count)] if count > 1 else [image]
        self.digest = _digest(image, json.dumps(self.motion["clips"], sort_keys=True) if self.motion["clips"] else "")
        self.place = count == 1 and is_whole_picture(image)

    @classmethod
    def kept(cls, work, name, state):
        path = work / f"{name}.png"
        return cls(_load(path), state.get("motion", {}).get(name)) if path.exists() else None

    def clips(self):
        return {clip["name"]: clip for clip in clips_of(self.frames, self.motion["clips"])}

    def causes(self):
        return PLACE_CAUSES if self.place else {**CAUSES, **MOTION_CAUSES} if self.motion["clips"] else CAUSES

    def key(self):
        """The frame that sells it."""
        strike = next((clip for clip in self.motion["clips"] if "hit_frame" in clip), None)
        return stand_in(self.frames, strike and strike["frames"][strike["hit_frame"]])


def _what_changed(one, other):
    """Names of the clips that differ between two versions: the rest would only fill the sheet."""
    def told(version):
        return {name: (clip["times"], clip["loop"], [image.tobytes() for image in clip["images"]]) for name, clip in version.clips().items()}

    a, b = told(one), told(other)
    return [name for name in {**a, **b} if a.get(name) != b.get(name)]


def _on(image, color):
    paper = Image.new("RGBA", image.size, color)
    paper.alpha_composite(image)
    return paper


def _shape(image):
    solid = image.getchannel("A").point(lambda alpha: 255 if alpha == 255 else 0)
    paper = Image.new("RGBA", image.size, "#e8e6e0")
    paper.paste(Image.new("RGBA", image.size, _INK), (0, 0), solid)
    return paper


def _gray(image):
    return _on(image, _PAPER).convert("L").convert("RGBA")


def _views(version, zoom, only=None, film_zoom=None):
    """1x on three grounds, then the shape, the values, the color and its mirror image enlarged. What moves also shows its film.

    A place has no shape and stands on no ground: it is seen in gray, in three masses, from afar and in a mirror.
    """
    if version.place:
        return judged_views(version.image).convert("RGBA")
    image, clips = version.key(), [clip for name, clip in version.clips().items() if only is None or name in only]
    if clips and fits(*version.size, len(version.frames), version.clips()):
        strips = show(clips, zoom=film_zoom or zoom_for(clips))[0].convert("RGBA")
        still = _views(Version(image), max(1, 160 // max(image.size)))
        both = Image.new("RGBA", (max(still.width, strips.width), still.height + 8 + strips.height), "#3a3b42")
        both.alpha_composite(still, (0, 0))
        both.alpha_composite(strips, (0, still.height + 8))
        return both
    w, h = image.size
    big = [view.resize((w * zoom, h * zoom), Image.Resampling.NEAREST) for view in (_shape(image), _gray(image), _on(image, _PAPER),
                                                                                         _on(image.transpose(Image.Transpose.FLIP_LEFT_RIGHT), _PAPER))]
    row = Image.new("RGBA", (w + 8 + sum(view.width + 8 for view in big), max(h * zoom, 3 * (h + 6))), "#3a3b42")
    for k, ground in enumerate(GROUNDS):
        row.alpha_composite(_on(image, ground), (0, k * (h + 6)))
    x = w + 8
    for view in big:
        row.alpha_composite(view, (x, 0))
        x += view.width + 8
    return row


def _sheet(rows, path):
    """``rows`` is a list of (label, image), one under the other, or side by side when that would be too tall to look at."""
    wide, tall = [image.width + 28 for _, image in rows], [image.height + 10 for _, image in rows]
    beside = sum(tall) > TALLEST and sum(wide) <= WIDEST
    sheet = Image.new("RGBA", (sum(wide), max(tall) + 10) if beside else (max(wide), sum(tall) + 10), "#3a3b42")
    draw, x, y = ImageDraw.Draw(sheet), 0, 10
    for (label, image), across, down in zip(rows, wide, tall):
        draw.text((x + 8, y), label, fill="white")
        sheet.alpha_composite(image, (x + 24, y))
        x, y = (x + across, y) if beside else (x, y + down)
    path.parent.mkdir(parents=True, exist_ok=True)
    sheet.convert("RGB").save(path)


def _write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _read(path):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise ValueError(f"{path} is not valid JSON: {error}") from error
    if not isinstance(data, dict):
        raise ValueError(f"{path} must hold a JSON object")
    return data


def _learned_causes(state):
    """Summarize recurring, recorded defects so later rounds target known weaknesses."""
    rounds = Counter()
    for entry in state.get("history", []):
        if not isinstance(entry, dict):
            continue
        defects = entry.get("defects")
        causes = {one.get("cause") for one in defects if isinstance(one, dict)} if isinstance(defects, list) else set(entry.get("causes", []))
        rounds.update(cause for cause in causes if cause in _CAUSES)
    return [{"cause": cause, "rounds": count, "usual_fix": _CAUSES[cause][2]}
            for cause, count in rounds.most_common()]


# --- before drawing ---------------------------------------------------------

def _checked(plan):
    return check_place_plan(plan) if is_place(plan) else check_plan(plan)


def _shapes(plan):
    """The black thumbnails of a sprite at 1x and enlarged, one row for each."""
    rows = []
    for number, idea in enumerate(plan.get("ideas") or [], 1):
        mask = mask_of(idea.get("rows") or []) if isinstance(idea, dict) else ()
        if mask:
            thumb = Image.new("RGBA", (16, 16), "#e8e6e0")
            for x, y in mask:
                if x < 15 and y < 15:
                    thumb.putpixel((x + 1, y + 1), (20, 20, 28, 255))
            row = Image.new("RGBA", (16 + 8 + 128, 128), "#3a3b42")
            row.alpha_composite(thumb, (0, 0))
            row.alpha_composite(thumb.resize((128, 128), Image.Resampling.NEAREST), (24, 0))
            rows.append((str(number), row))
    return rows


def plan_sprite(subject, directory, size=None, place=False):
    """Start the plan of a sprite or of a place, or check the one that is there."""
    directory = Path(directory)
    path = directory / "plan.json"
    if not path.exists():
        if not subject:
            raise ValueError('No plan here yet. Start one: pixelai plan "old anvil" -o anvil/')
        place = place or names_a_place(words_of(subject))
        _write(path, blank_place_plan(subject) if place else blank_plan(subject, size or 16))
        return {"ok": True, "schema_version": 1, "command": "plan", "plan": str(path.resolve()), "kind": "place" if place else "sprite", "ready": False,
                "stops": [], "doubts": [], "next": f"Fill every field of the plan (`help` explains each one), then run: pixelai plan -o {directory}"}
    plan = _read(path)
    if subject and plan.get("subject") != subject:
        raise ValueError(f"{path} already plans {plan.get('subject')!r}. Use another directory.")
    found = _checked(plan)
    rows = plan_rows(plan) if is_place(plan) else _shapes(plan)
    result = {"ok": True, "schema_version": 1, "command": "plan", "plan": str(path.resolve()), "kind": "place" if is_place(plan) else "sprite", **found}
    if rows:
        _sheet(rows, directory / "plan.png")
        result["sheet"] = str((directory / "plan.png").resolve())
    if not found["ready"]:
        result["next"] = f"Fix stops[0] ({found['stops'][0]['field']}) and run plan again. Do not draw yet."
    elif is_place(plan):
        result["next"] = (f"Open the sheet: the small views tell whether the masses read from afar. Then draw it. pixelai new \"{plan['subject']}\" -o {directory} starts from the nearest "
                          f"finished place: move its ground (ops[0].rows) and its props to the masses of sketch {plan['chosen']}, run pixelai check {directory / 'spec.json'} and then "
                          f"pixelai judge {directory}")
    else:
        result["next"] = f"Open the sheet and check at 1x that the chosen shape names the subject. Then draw it, starting from that shape, and run: pixelai judge {directory}"
    return result


# --- one sprite -------------------------------------------------------------

def _measured(directory):
    """The rendered file, the version it shows, what the critique says of it and the films of a set that looks in several directions."""
    from pixelai.cli import _read_spec
    from pixelai.runner import run_frames_with_spec
    from pixelai.sprite_cli import check_sprite

    path = directory / "spec.json"
    result = check_sprite(path)
    sprite, issues, films = Path(result["sprite"]), result.get("critique") or [], result.get("films") or {}
    first = _load(sprite)
    if result["frame_count"] < 2 or is_whole_picture(first):  # a place is composed in its first moment
        return sprite, Version(first), issues, films
    canvases, _, effective = run_frames_with_spec(_read_spec(str(path)))
    frames = [picture(canvas) for canvas in canvases]
    strip = Image.new("RGBA", (frames[0].width * len(frames), frames[0].height))
    for index, frame in enumerate(frames):
        strip.paste(frame, (index * frame.width, 0))
    return sprite, Version(strip, {"count": len(frames), "clips": clip_records(effective, len(frames), title_of(path))}), issues, films


def _subject(directory):
    """What the sprite has to be read as, once its drawing was decided: by a ready plan, or by a recipe when only its acts are judged.

    The acts of a character share the plan of its drawing, one directory up.
    """
    spec, home = _read(directory / "spec.json"), directory
    acts = any(isinstance(op, dict) and op.get("act") for op in spec.get("ops", []))
    above = directory.resolve().parent
    if acts and not (home / "plan.json").exists() and any((above / name).exists() for name in ("plan.json", "spec.json")):
        home = above
    if (home / "plan.json").exists():
        plan = _read(home / "plan.json")
        stops = _checked(plan)["stops"]
        if not stops:
            return plan["subject"]
        what = f"Its plan is not ready ({stops[0]['field']}: {stops[0]['problem']})"
    elif acts and spec.get("subject"):
        return spec["subject"]
    else:
        what = "It has no plan"
    raise ValueError(f"{what}. A sprite is decided before it is drawn: pixelai plan \"SUBJECT\" -o {home}")


def _pair(first, second):
    """A and B in an order that depends only on the pixels, so it says nothing about which is newer."""
    return (first, second) if int(first.digest[:8], 16) < int(second.digest[:8], 16) else (second, first)


def judge_sprite(directory):
    """Open a round: measure the sprite, set it against the best version so far and leave a form to fill."""
    directory = Path(directory)
    if not (directory / "spec.json").exists():
        raise ValueError(f"{directory} has no spec.json. Use the directory of pixelai new, or several PNG files to rank a set.")
    _subject(directory)
    work = directory / "judge"
    state = _read(work / "state.json") if (work / "state.json").exists() else {"round": 0, "defenses": 0, "history": []}
    if state.get("open"):
        raise ValueError(f"Round {state.get('round', 0) + 1} is still open. Finish it with: pixelai judge {directory} --answers {work / 'answers.json'}")
    sprite, now, measured, films = _measured(directory)
    best = Version.kept(work, "best", state)
    if best and best.digest == now.digest:
        raise ValueError("This is the version already judged. Change the drawing first: attack open_defects in judge/state.json.")
    seen = state.get("seen_versions", [])
    if not isinstance(seen, list) or not all(isinstance(value, str) for value in seen):
        raise ValueError(f"{work / 'state.json'} has an invalid seen_versions list.")
    if best and best.digest not in seen:
        seen.append(best.digest)
    if now.digest in seen:
        raise ValueError("This exact drawing was already reviewed. It cannot count as another distinct version; make a meaningful change.")
    learned = _learned_causes(state)
    zoom, moves = max(1, 256 // max(now.size)), bool(now.motion["clips"])
    form = {"reads_as": "", "could_be": ""}
    if best:
        only = _what_changed(best, now) or None
        moving = [clip for version in (best, now) for name, clip in version.clips().items() if only is None or name in only]
        rows = [(label, _views(version, zoom, only, zoom_for(moving) if moving else None)) for label, version in zip("AB", _pair(best, now))]
        form["pick"] = ""
    else:
        rows = [("", _views(now, zoom))]
    if measured:
        form["keep"] = {one["measure"]: "" for one in measured}
    form["remove"] = ""
    at = {"clip": "", "frame": 0} if moves else {}
    form["defects"] = [{"cause": "", **at, "where": [0, 0, 0, 0], "see": "", "change": ""} for _ in range(DEFECTS)]
    _sheet(rows, work / "sheet.png")
    _write(work / "answers.json", form)
    now.image.save(work / "now.png")
    if moves:
        shutil.copyfile(sprite, work / "now.gif")
    shutil.copyfile(directory / "spec.json", work / "now.json")
    state["motion"] = {**state.get("motion", {}), "now": now.motion}
    state["measured"] = [{"measure": one["measure"], "fix": one.get("fix", "")} for one in measured]
    state["seen_versions"] = [*seen, now.digest]
    state["open"] = True
    _write(work / "state.json", state)
    return {"ok": True, "schema_version": 1, "command": "judge", "verdict": "reject", "reason": "Not judged yet.", "round": state["round"] + 1,
            "sheet": str((work / "sheet.png").resolve()), "answers": str((work / "answers.json").resolve()), "critique": measured,
            "causes": {name: ("blocks: " if stops else "") + seen for name, (stops, seen, _) in now.causes().items()},
            "next": _how_to_judge_a_place(directory, work, best, measured, learned) if now.place else ("Open the sheet, left column first (1x). " + (f"Below it, the clips{' that changed' if best else ''}: numbered frames, times (red is the blow), black shapes, and all shapes together. " if moves else "")
                     + (f"A set in several directions shows a row per act and a column per direction instead: its numbered frames are in {', '.join(Path(one).name for one in films.values())}. " if films else "")
                     + f"Fill answers.json: reads_as (what you see{' it do' if moves else ''}, not what you meant), could_be (another thing it could be), "
                     + ("pick (A or B: the one a buyer would take, no ties; do not look up which is newer), " if best else "")
                     + f"and at least {DEFECTS} defects of {'the picked one' if best else 'the sprite'}: cause, {'clip and frame, ' if moves else ''}where [x0, y0, x1, y1] in sprite pixels, what you see, what to change. "
                     "remove: the detail this sprite can lose and still be recognized; there is always one. The last column is the mirror image: it shows crooked proportions you stopped seeing. "
                     + ("keep: leave the reasons empty unless a measure is wrong for this subject (a heart is symmetrical), then say why in a sentence. " if measured else "")
                     + (f"Prior rounds repeatedly found {', '.join(one['cause'] for one in learned[:3])}; check and fix these before polishing anything else. " if learned else "")
                     + f"Then run: pixelai judge {directory} --answers {work / 'answers.json'}")}


def _how_to_judge_a_place(directory, work, best, measured, learned):
    return ("Open the sheet. First the picture; beside it, in gray, in three masses, in a mirror and from afar. Look at the small ones first: they show the composition without the props. "
            "Fill answers.json: reads_as (which place it is and what happens in it, as a stranger would say it), could_be (another place it could be), "
            + ("pick (A or B: the one a buyer would take, no ties; do not look up which is newer), " if best else "")
            + f"and at least {DEFECTS} defects of {'the picked one' if best else 'the picture'}: cause, where [x0, y0, x1, y1] in pixels of the picture, what you see, what to change. "
            "remove: the thing that this place can lose without being missed; there is always one. "
            + ("keep: leave the reasons empty unless a measure is wrong for this place (fog is flat), then say why in a sentence. " if measured else "")
            + (f"Prior rounds repeatedly found {', '.join(one['cause'] for one in learned[:3])}; check and fix these before polishing anything else. " if learned else "")
            + f"Then run: pixelai judge {directory} --answers {work / 'answers.json'}")


def _defects(entries, version, needed=DEFECTS):
    """Validate the defects: placed, concrete and not compliments."""
    size, clips = version.size, {clip["name"]: len(clip["frames"]) for clip in version.motion["clips"]}
    known = version.causes()
    if not isinstance(entries, list) or len(entries) < needed:
        raise ValueError(f"Name at least {needed} defects. Every sprite has them: compare it with the best pack you know, not with an empty canvas.")
    seen = set()
    for k, one in enumerate(entries):
        at = f"defects[{k}]"
        if not isinstance(one, dict) or one.get("cause") not in known:
            raise ValueError(f"{at}.cause must be one of {', '.join(known)}")
        if clips and (one.get("clip") not in clips or type(one.get("frame")) is not int or not 0 <= one["frame"] < clips[one["clip"]]):
            raise ValueError(f"{at} needs the clip ({', '.join(clips)}) and the number of the frame printed in its corner")
        box = one.get("where")
        if not (isinstance(box, list) and len(box) == 4 and all(isinstance(v, int) for v in box) and 0 <= box[0] <= box[2] < size[0]
                and 0 <= box[1] <= box[3] < size[1]) or box == [0, 0, 0, 0]:
            raise ValueError(f"{at}.where must be [x0, y0, x1, y1] inside the {size[0]}x{size[1]} sprite")
        for field in ("see", "change"):
            words = plain_words(one.get(field, ""))
            if len(words) < 3 or words & _PRAISE and len(words - _PRAISE) < 3:
                raise ValueError(f"{at}.{field} is empty or vague. Name the part and what is wrong with it, or the exact edit.")
        key = (one["cause"], one.get("clip"), one.get("frame"), tuple(box))
        if key in seen:
            raise ValueError(f"{at} repeats another defect")
        seen.add(key)
    return entries


def _named(reading, subject) -> bool:
    """Whether the reading names the subject, in any language the recipes know."""
    from pixelai.character_request import figures
    from pixelai.item_library import recipes

    words = plain_words(subject)
    for aliases in (*(plain_words(" ".join(recipe["aliases"])) for recipe in (*recipes().values(), *figures().values())), *map(plain_words, place_names())):
        if aliases & words:
            words |= aliases
    return bool(words & plain_words(reading))


def _best_file(work):
    """What a buyer would open: the GIF of a sprite that moves, the PNG of a still."""
    return work / "best.gif" if (work / "best.gif").exists() else work / "best.png"


def close_round(directory, answers):
    """Turn the filled form into a verdict. Independent commercial review is a separate final gate."""
    directory, work = Path(directory), Path(directory) / "judge"
    if not (work / "state.json").exists() or not _read(work / "state.json").get("open"):
        raise ValueError(f"No open round. Start one: pixelai judge {directory}")
    state, form = _read(work / "state.json"), _read(answers)
    subject = _subject(directory)
    now, best = Version.kept(work, "now", state), Version.kept(work, "best", state)
    for field in ("reads_as", "could_be"):
        if not plain_words(form.get(field, "")):
            raise ValueError(f"{field} is empty")
    if len(plain_words(form.get("remove", ""))) < 2 or plain_words(form["remove"]) <= _PRAISE:
        raise ValueError("remove must name a detail to delete and where it is. Artists take marks away before they add any.")
    won = True
    if best:
        if form.get("pick") not in ("A", "B"):
            raise ValueError("pick must be A or B. There are no ties: if they look the same, the change was too small.")
        won = _pair(best, now)["AB".index(form["pick"])].digest == now.digest
    selected = now if won else best
    defects = _defects(form.get("defects"), selected)
    state["round"] += 1
    if won:
        (work / "best.gif").unlink(missing_ok=True)
        for kind in ("png", "json", *(("gif",) if now.motion["clips"] else ())):
            shutil.copyfile(work / f"now.{kind}", work / f"best.{kind}")
        state.setdefault("motion", {})["best"] = now.motion
        keep = form.get("keep") if isinstance(form.get("keep"), dict) else {}
        state["kept"] = {name: why for name, why in keep.items() if len(plain_words(why)) >= 4}
        state["defenses"], state["best_measured"] = 0, [one for one in state["measured"] if one["measure"] not in state["kept"]]
    else:
        state["defenses"] += 1
    state["open"], state["open_defects"] = False, defects
    state["history"].append({"round": state["round"], "new_version_won": won, "reads_as": form["reads_as"],
                             "candidate_sha256": now.digest, "selected_sha256": selected.digest,
                             "causes": tally(one["cause"] for one in defects), "defects": defects, "remove": form["remove"]})
    blocking = [one for one in defects if _CAUSES[one["cause"]][0]]
    reasons = []
    if not _named(form["reads_as"], subject):
        reasons.append(f"It reads as {form['reads_as']!r}, not as {subject!r}. Go back to the silhouette and its plan.")
    reasons += [f"{one['cause']} at {one['where']}{' of {} {}'.format(one['clip'], one['frame']) if one.get('clip') else ''}: {one['see']}" for one in blocking]
    reasons += [f"measured {one['measure']}: {one['fix']}" for one in state.get("best_measured", [])]
    versions_reviewed = len(state.get("seen_versions", []))
    if versions_reviewed < 3:
        reasons.append(f"Only {versions_reviewed} distinct versions have been reviewed; compare at least three before a candidate verdict.")
    if state["defenses"] < DEFENSES:
        reasons.append(f"The best version has beaten {state['defenses']} of the {DEFENSES} challengers it needs.")
    verdict = "reject" if reasons else "needs_commercial_review"
    state["verdict"] = verdict
    commercial_review_path = work / f"commercial-review-{selected.digest[:12]}.json"
    if verdict == "needs_commercial_review" and not commercial_review_path.exists():
        _write(commercial_review_path, review_template(_best_file(work)))
    _write(work / "state.json", state)
    result = {"ok": True, "schema_version": 1, "command": "judge", "verdict": verdict, "round": state["round"], "new_version_won": won if best else None,
              "versions_reviewed": versions_reviewed, "learned_causes": _learned_causes(state),
              "defenses": state["defenses"], "reasons": reasons, "work_on": [{**one, "usual_fix": _CAUSES[one["cause"]][2]} for one in
              sorted(defects, key=lambda one: not _CAUSES[one["cause"]][0])], "best": str(_best_file(work).resolve())}
    if verdict == "needs_commercial_review":
        result["commercial_review"] = str(commercial_review_path.resolve())
        result["next"] = (f"The blind rounds are only a shortlist, not commercial approval. Have someone other than the generator inspect judge/{_best_file(work).name} at native size and integer zoom, "
                          f"complete all eleven criteria and the named-reference/delivery contract in {commercial_review_path}, then run: "
                          f"pixelai judge {directory} --commercial-review {commercial_review_path}")
    else:
        back = "" if won else "The new version lost: start again from judge/best.json. "
        redraw = "Two changes in a row lost: stop polishing and try another idea of the plan. " if state["defenses"] >= DEFENSES else ""
        result["next"] = f"{back}{redraw}First delete this and see if anything is missed: {form['remove']}. Then make one bold change that removes work_on[0], render, look, and run: pixelai judge {directory}"
    return result


def close_commercial_review(directory, review_path, catalog_path=None):
    """Require independent, evidence-backed QA before calling a shortlist commercial-ready."""
    directory, work = Path(directory), Path(directory) / "judge"
    state_path = work / "state.json"
    if not state_path.exists():
        raise ValueError(f"No blind-judged sprite is ready for commercial review: {directory}")
    state = _read(state_path)
    if state.get("open") or state.get("verdict") != "needs_commercial_review" or not (work / "best.png").exists():
        raise ValueError("Finish the blind challenge rounds first; only their shortlist can enter commercial review.")
    review = _read(review_path)
    catalog = None
    if catalog_path:
        catalog = _read(catalog_path)
    assessment = assess_artifact(_best_file(work), review, catalog)
    if assessment["status"] == "approved" and catalog_path:
        record_assessment(catalog_path, _best_file(work), assessment)
    state["commercial_assessment"] = assessment
    state["verdict"] = "candidate" if assessment["commercial_ready"] else (
        "reject" if assessment["status"] == "rejected" else "needs_commercial_review"
    )
    _write(state_path, state)
    result = {"ok": True, "schema_version": 1, "command": "judge",
              "verdict": state["verdict"], "commercial_ready": assessment["commercial_ready"],
              "assessment": assessment, "best": str(_best_file(work).resolve())}
    if assessment["status"] == "needs_review":
        result["next"] = "Complete all pending review evidence, then rerun the same --commercial-review command."
    elif assessment["status"] == "rejected":
        result["next"] = "Do not ship this art. Fix the cited failures, render a new distinct version, and restart blind judging."
    else:
        result["next"] = "Independent commercial review passed. This is still only a candidate; the user makes the final approval."
    return result


# --- a set ------------------------------------------------------------------

def judge_set(images, output):
    """Mix the sprites and hide their names: read each one, then order them from worst to best."""
    output = Path(output)
    paths = sorted({Path(path).resolve() for path in images}, key=lambda path: hashlib.sha256(_load(path).tobytes()).hexdigest())
    if len(paths) < 4:
        raise ValueError(f"A ranking needs at least 4 sprites and got {len(paths)}. One sprite is judged from the folder of pixelai new, with its spec.json and plan.json")
    loaded = [_load(path) for path in paths]
    side = max(max(image.size) for image in loaded)
    zoom, columns = max(2, 96 // side), 8
    cell = side * zoom + 12
    height = side + side * zoom + 34
    sheet = Image.new("RGBA", (columns * cell, -(-len(paths) // columns) * height), "#3a3b42")
    draw = ImageDraw.Draw(sheet)
    for k, image in enumerate(loaded):
        x, y = k % columns * cell + 6, k // columns * height + 4
        draw.text((x, y), str(k + 1), fill="white")
        sheet.alpha_composite(_on(image, GROUNDS[0]), (x + 20, y))
        sheet.alpha_composite(_shape(image), (x + 26 + side, y))
        big = _on(image, _PAPER)
        sheet.alpha_composite(big.resize((big.width * zoom, big.height * zoom), Image.Resampling.NEAREST), (x, y + side + 12))
    output.mkdir(parents=True, exist_ok=True)
    sheet.convert("RGB").save(output / "lineup.png")
    _write(output / "lineup-key.json", {str(k): str(path) for k, path in enumerate(paths, 1)})
    _write(output / "lineup-answers.json", {"reads_as": {str(k): "" for k in range(1, len(paths) + 1)}, "worst_first": []})
    return {"ok": True, "schema_version": 1, "command": "judge", "verdict": "reject", "reason": "Not judged yet.", "sheet": str((output / "lineup.png").resolve()),
            "answers": str((output / "lineup-answers.json").resolve()),
            "next": "Open the sheet without opening the key. Name each number from its small view, then list the numbers from worst to best in worst_first, no ties. "
                    f"Fresh eyes judge better: if another agent or person can see the sheet, let them fill it. Then run: pixelai judge --answers {output / 'lineup-answers.json'}"}


def close_set(answers):
    answers = Path(answers)
    form, key = _read(answers), _read(answers.with_name("lineup-key.json"))
    order, reads = [str(one) for one in form.get("worst_first") or []], form.get("reads_as") or {}
    if sorted(order) != sorted(key):
        raise ValueError(f"worst_first must list each number from 1 to {len(key)} once")
    if any(not plain_words(reads.get(number, "")) for number in key):
        raise ValueError("reads_as needs a name for every number")
    names = {number: name_of(path) for number, path in key.items()}
    misread = [{"sprite": key[number], "is": names[number], "reads_as": reads[number]} for number in order if not _named(reads[number], names[number])]
    worst = order[:max(1, len(order) // 4)]
    redo = list(dict.fromkeys([one["sprite"] for one in misread] + [key[number] for number in worst]))
    return {"ok": True, "schema_version": 1, "command": "judge", "verdict": "reject", "misread": misread, "worst_quarter": [key[number] for number in worst], "redo": redo,
            "best": key[order[-1]],
            "next": "Redraw everything in redo: misread ones from a new plan, the rest until they stand next to the best one. Then rank the set again. "
                    "There is always a worst quarter: stop when a round no longer improves it, and let the user decide."}


def register(sub):
    plan = sub.add_parser("plan", help="Decide a sprite or a place before drawing it: three sketches, the feature or the heart, separated values.",
                          description="Run once with a subject to get plan.json, fill it, then run again without the subject to check it. "
                          "A map, a landscape or a battle ground gets the plan of a place: three sketches of masses, its heart, the way in, the light and the colors.")
    plan.add_argument("subject", nargs="?", default=None, help='What it is, e.g. "old anvil" or "fishing village at sunset".')
    plan.add_argument("-o", "--output", required=True, help="Directory of the drawing; the same one you give to new.")
    plan.add_argument("--size", type=int, choices=(16, 32), default=None, help="Native size of a sprite (default: 16).")
    plan.add_argument("--place", action="store_true", help="Plan a whole place even if the subject does not name one that the tool knows.")
    plan.add_argument("--json", action="store_true", help="Use JSON for errors; results are always JSON.")

    def run_plan(args: argparse.Namespace) -> int:
        print(json.dumps(plan_sprite(args.subject, args.output, args.size, args.place), ensure_ascii=False))
        return 0

    plan.set_defaults(func=run_plan)

    judge = sub.add_parser("judge", help="Compare distinct versions of a sprite or a place blind, then require independent commercial review.",
                           description="Give one sprite or map directory and review at least three distinct rendered versions blind. The shortlist is not commercially ready until an independent reviewer completes all eleven QA criteria. Or give four or more PNG files to rank as a set.")
    judge.add_argument("target", nargs="*", help="Directory with spec.json and plan.json; or a set: several PNG files, or the folder that holds them.")
    judge.add_argument("--answers", default=None, help="The filled form: closes the round and returns the verdict.")
    judge.add_argument("--commercial-review", default=None, help="Independent QA review JSON for the blind-judged shortlist.")
    judge.add_argument("--catalog", default=None, help="Optional rejection/approval catalog used by the commercial review.")
    judge.add_argument("-o", "--output", default="judge-set", help="Directory for the sheet of a set (default: judge-set).")
    judge.add_argument("--json", action="store_true", help="Use JSON for errors; results are always JSON.")

    def run_judge(args: argparse.Namespace) -> int:
        single = len(args.target) == 1 and any((Path(args.target[0]) / name).exists() for name in ("spec.json", "plan.json"))
        if args.commercial_review:
            if not single or args.answers:
                raise ValueError("--commercial-review requires one sprite directory and cannot be combined with --answers")
            result = close_commercial_review(args.target[0], args.commercial_review, args.catalog)
        elif args.catalog:
            raise ValueError("--catalog requires --commercial-review")
        elif args.answers:
            result = close_round(args.target[0], args.answers) if single else close_set(args.answers)
        elif single:
            result = judge_sprite(args.target[0])
        else:
            result = judge_set(gather(args.target), args.output)
        print(json.dumps(result, ensure_ascii=False))
        return 0

    judge.set_defaults(func=run_judge)
