# Manzana V4: tramado localizado

Sprite de 32×32 con la misma máscara alfa que V3. Usa el perfil
`pixelbot_craft`, los 13 tonos compartidos y un tono extra para la luz rebotada.
Las tres capas del JSON son editables por separado:

- **`dither_transition_bayer2x2`:** doce píxeles nuevos repartidos en una banda
  interior. Usa un patrón ordenado 2×2 con densidades de 25%, 50% y 75% para
  entrelazar los rojos y simular una transición. No cubre toda la piel.
- **`broken_bounce_light`:** reflejo inferior más oscuro que el plano iluminado.
  Se corta en ambos extremos para no formar otra banda paralela al contorno.
- **`selective_edge_and_highlight`:** menor contraste en el hombro iluminado,
  borde oscuro en la base y un brillo de piel definido por un pequeño cluster.

```bash
pixelai validate samples/manzana/manzana-v4.json --fresh
pixelai render samples/manzana/manzana-v4.json -o manzana-v4.png --fresh
```

V4 es la variante con textura. V3 queda como opción limpia para iconos pequeños.
Referencias: [Pixel Parmesan, Dithering for Pixel Artists](https://pixelparmesan.com/blog/dithering-for-pixel-artists)
y [Pedro Medeiros, Anti-Alias and Banding](https://saint11.art/pixel_art_articles/article5/).
