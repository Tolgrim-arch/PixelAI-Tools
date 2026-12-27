# Interfaces: how professional game UI is built

Measured on four references after recovering their real pixel grid: a red metal HUD
sheet, an illustrated menu, a classic battle panel and an editor window. These notes
describe technique. The designs in `pixelai ui` are our own.

![The four styles, one command each](https://raw.githubusercontent.com/Tolgrim-arch/PixelAI-Tools/master/samples/interface/styles.png)

## What artists say

| Lesson | Who says it | What you do with it |
| --- | --- | --- |
| "Color, shape, size, fonts, and positioning of all UI elements should follow consistent rules." Do not mix vertical and horizontal gauges | [Raymond Schlitter](https://www.slynyrd.com/blog/2020/2/23/pixelblog-26-uxui-design-basics), Slynyrd | One kit for one game. Change `look`, not single parts |
| A gauge may take any shape, but "you must be careful the gauge is still readable". Health is the first thing to read and never distracts | Raymond Schlitter | The empty part is dark, the front of the fill is the brightest spot, and nothing else in the corner competes with it |
| Strong feedback belongs over the character, not in the interface | Raymond Schlitter | A hit is an effect in the scene (`pixelai new "impacto"`). The bar only drops |
| Detail goes in the corners of a panel that resizes. The edges stay plain | [Pedro Medeiros](https://saint11.art/blog/pixel-art-tutorials/), Celeste | Next section, and *Panels that resize* |

## A metal frame is three to four rings

| Ring | Lightness (OKLab) | Job |
| --- | --- | --- |
| Border | 0.22, cool | Separates the part from any background |
| Outer rail | 0.99 on top, 0.85 toward the light, 0.67 below | The bevel |
| Inner rail (parts 13 px or taller) | 0.85 on top, 0.67 to 0.50 below | Thickness |
| Well | 0.20, tinted with the **content** color | Sinks the content into the frame |

- Steps between metal tones are hard. A smooth gradient reads as plastic.
- The long rail is broken by two or three short runs near the corners. An even white line looks printed.
- Under a fill, the lower rail takes on its color **only as far as the fill reaches**.

## A fill has a top, a body, a foot and a front

Measured from the top of a full bar: 0.62 (one row, warmer), 0.50 (body), 0.37 (foot, cooler).
The empty part is the same hue at 0.37 to 0.28, never gray and never black.
The front of the fill is one near-white column with a wedge behind it, wider at the top.
That small wedge shows the level at a glance, so it is the brightest thing in the bar.

Round vessels use the same tones as clusters: a glint of two to four pixels, a lit patch,
the body, a shaded far side, and a returned light opposite the glint. In a half-empty orb
the surface is one bright row, and the glass keeps its own glint in the color of the frame.

## States

| State | What changes | What must not change |
| --- | --- | --- |
| Hover | Face half a tone lighter | Size, text position |
| Pressed | The part drops onto its lower edge, which disappears; face darker | Canvas size |
| Focus | One light ring outside the border | Colors of the face |
| Disabled | Color and contrast fall toward the panel; text at half contrast | Shape. Do not just darken it |
| Selected slot | Light ring plus four corner marks | Slot color stays quiet under the item |

## Panels that resize

A slice repeats its center, so **every pixel that is not uniform must be inside the fixed corners**:
plates, broken highlights, brackets. Patterns repeat every 32 pixels, start at the left and top
corner, and leave a plain margin so that the far corners never hold a piece of them.
`tests/test_ui_kit.py` checks that a resized slice is identical, pixel by pixel, to a panel drawn at that size.

A large panel needs a quiet surface: one thin engraved line close to the content color, or small marks such
as stars. Big shapes such as clouds belong on buttons, because behind slots they read as noise.

## Sizes

Orbs, slots, icons, hearts and knobs are at most 32x32, and most are 15 to 24. Item icons inside slots are 16x16.
Only assembled pieces (panels, bars, buttons, banners) are longer. For a bigger interface scale the whole
screen by an integer; do not draw a bigger orb.

## Text

- Light text gets a one-pixel shadow down and to the right in the darkest tone of the frame. Dark text on a light face gets none.
- One label color for all states. A press that inverts the text looks like a different button.
- Text directly on a panel uses `"on": "panel"`: no outline. The outlined version is for text over the game scene.
- Patterns behind text stay within 0.6 of a tone step.

## Adding to the engine

| To add | Edit |
| --- | --- |
| A frame material: five tones from ink to white | `FRAMES` in `pixelai/ui_look.py` |
| A style: rings, corner, lower edge, pattern, volume | `STYLES` in `pixelai/ui_look.py`, its words in `STYLE_WORDS` and a backdrop in `pixelai/ui_kit.py` |
| A gauge silhouette | `shape_mask` in `pixelai/ui_shapes.py`; every ring and fill then works |
| An icon | `ICONS` in `pixelai/ui_parts.py` |
| A part | A painter that returns pixels and layout data, in `_PARTS` and `_PART_FIELDS` |

The tests run every part, state, style and size, so a new entry is checked without new test code.
