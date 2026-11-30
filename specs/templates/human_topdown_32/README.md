# Top-Down Human Template (32x32 px, Modular Paper-Doll)

Template modular de humano en vista **3/4 top-down** a **32x32 px** nativos, diseñado para añadir en el futuro diferentes **peinados, rasgos faciales y ropa** mediante capas apilables alineadas píxel a píxel.

## Estructura del Spritesheet (`128x256` px)
- **Columnas (4):** Frames `0, 1, 2, 3` (`x = col * 32`)
- **Filas (8):** (`y = row * 32`)
  - Fila `0`: `idle` — `down`
  - Fila `1`: `idle` — `up`
  - Fila `2`: `idle` — `left`
  - Fila `3`: `idle` — `right`
  - Fila `4`: `walk` — `down`
  - Fila `5`: `walk` — `up`
  - Fila `6`: `walk` — `left`
  - Fila `7`: `walk` — `right`

## Orden de Capas (Z-Order)
De atrás hacia adelante:
1. `shadow` — Sombra de contacto en el suelo
2. `legs` — Piernas / pantalones / calzado
3. `arms_far` — Brazo trasero
4. `torso` — Torso / camisa / abrigo / delantal
5. `arms_near` — Brazo delantero
6. `head` — Cabeza y cuello base
7. `face` — Rasgos faciales (ojos, rubor, nariz)
8. `hair` — Peinado
9. `hat` — Sombreros / accesorios de cabeza

## Archivos del Template
- `human_base_sheet.json` — Cuerpo base completo (calvo, sin ropa, con rasgos base y `ext_outline`).
- `layer_body.json` — Capa base aislada (`layers: ["shadow", "body"]`, sin rostro ni cabello).
- `layer_face.json` — Capa aislada de rasgos faciales (`layers: ["face"]`).
- `layer_hair_sample.json` — Capa de ejemplo de peinado (`layers: ["hair"]`).
- `layer_torso_sample.json` — Capa de ejemplo de ropa superior (`layers: ["arms_far", "torso", "arms_near"]`).
- `layer_legs_sample.json` — Capa de ejemplo de piernas/calzado (`layers: ["legs"]`).
- `anchors.json` — Coordenadas exactas por frame (`ground`, `legs`, `torso`, `neck`, `head`, `face`, `hair`, `hat`, `hand_far`, `hand_near`) para alinear accesorios externos.

## Comandos Rápidos (`pixelai`)
Renderizar el cuerpo base:
```bash
python3 -m pixelai render specs/templates/human_topdown_32/human_base_sheet.json -o output/human_topdown_32/human_base_sheet.png
```

Componer capas separadas:
```bash
python3 -m pixelai composite \
  --layer output/human_topdown_32/layer_body.png \
  --layer output/human_topdown_32/layer_legs_sample.png \
  --layer output/human_topdown_32/layer_torso_sample.png \
  --layer output/human_topdown_32/layer_face.png \
  --layer output/human_topdown_32/layer_hair_sample.png \
  -o output/human_topdown_32/composed.png
```
