# Releasing a pack on itch.io

`pixelai release` turns approved sprites into a ZIP to sell, with its cover, screenshots and page text. It never publishes.

```sh
pixelai release preview sprites/ -o look.png                     # numbered sheet to show the user, and look.gif if something moves
pixelai release approve sprites/sword sprites/key --said "1 y 4 sí"  # only what they approved, with their words
pixelai release status sprites/                                  # what is approved, pending or changed
pixelai release build sprites/sword sprites/key --title "Iron Tools" -o release/
```

A source is the folder of a sprite (`spec.json`), a spec, a finished PNG or GIF, the folder of `tileset`, `landscape`, `ui` or
`effects`, or a folder with many of them. `NAME=PATH` gives a piece the name the buyer will read. File names are part of the product:
use one language and say what the thing is (`iron-sword`, not `sprite2`).

A set made by `pixelai act` is sold as one character: one row per act on its sheet, a name for each frame (`knight-walk-0`), the frame of the blow in the JSON,
and one line on the page with its real size and every act. Make the whole cast with the same `--cell`, so that a game can swap one character for another.

## Approval

- **Only the user approves.** A clean `check`, an empty `critique` or a `judge` verdict is not approval. Show the sheet, wait for the answer, and quote it in `--said`.
- `approve` freezes a copy next to the source (`approved/` or `NAME.approved/`). The pack ships that copy. Commit it with the spec.
- If the spec changes later, `build` stops until the new version is approved.
- If only the engine changed, the pack ships the approved drawing and says so.

## What the build writes

| File | Use |
| --- | --- |
| `TITLE-vX.zip` | `sprites/`, `animations/` (sheet, Aseprite-style JSON, Godot 4 `.tres`, GIF), `tilesets/`, `landscapes/`, `interfaces/`, one sheet per size, palette, `README.txt`, `LICENSE.txt` |
| `cover.png` | 630x500. Choose the sprites with `--cover sword,key` |
| `screenshots/` | Upload in the order of their numbers |
| `page.md` | Text to paste, and every choice of the itch.io form |

The PNG files inside carry no recipe: a normal render embeds its spec, and that is not for sale. The same input gives the same ZIP, byte by byte.

Open the cover and every screenshot before you deliver. Work through `warnings`: repeated drawings, many sizes, too many colors.

## License

The user chose `commercial` for their packs on 2026-12-27: use in free and paid games, no credit required, no resale. `library/release/house.json`
holds that choice and the author name, so `build` needs no flag. For one pack with other terms use `--license credit`, `--license cc0` or a text file, only
if the user asks. If `house.json` had no license, the ZIP would say `DRAFT`. These are plain-language terms, not legal advice.

## Rules of itch.io that affect a pack

Checked in December 2026 in the [quality guidelines](https://itch.io/docs/creators/quality-guidelines) and the
[announcement of AI tagging](https://itch.io/t/4309690/generative-ai-disclosure-tagging). Read them again before a release.

- **AI disclosure is enforced on asset pages.** Untagged pages can be delisted, and a false "No" makes a page ineligible for search. When an agent designed the sprites, the honest answer is Yes, Graphics. Tell the user before they publish: they answer for it.
- Do not mark a platform (Windows, Linux) for files that are not programs.
- Prefer suggested tags. Do not use the name of the pack or the author as a tag.
- Screenshots may be GIFs. Avoid strong flashes in the cover.
- The cover size (630x500, shown at 315x250) comes from the upload form as users describe it, not from the guidelines.
