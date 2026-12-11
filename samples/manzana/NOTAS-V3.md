# Manzana V3: luz, color y brillo

Sprite de inventario de 32×32, transparente, dibujado con tramos de píxeles opacos en PixelBot. La V2 se conserva como referencia. En PixelBot, la V3 usa el perfil ejecutable `pixelbot_craft` con la paleta compartida `pixelbot13`. El GIF valida la misma máscara alfa que el primer fotograma y un presupuesto de hasta cuatro píxeles por fotograma, sin un segundo contorno automático.

| Técnica | Aplicación en V3 |
| --- | --- |
| Desplazamiento de tono | Luz superior izquierda coral y melocotón; sombra inferior derecha ciruela y baya. La luz ambiente del borde inferior queda más oscura que el plano iluminado. |
| Clusters | Masa iluminada amplia, sombra asimétrica que cruza el volumen y reflejo compacto. No se repite el contorno con bandas concéntricas. |
| AA selectivo | Cuatro píxeles carmín intermedios dentro de la unión rojo/baya en (22,18), (20,20), (16,22) y (13,23). No hay suavizado externo ni alfa parcial. |
| Contorno selectivo | Carmín en el hombro iluminado y ciruela o tinta en la base; se mantuvo el borde donde facilita la lectura. |
| Animación subpíxel | En cuatro fotogramas, el peso del reflejo pasa de un píxel a su vecino por cambios de color. Solo cambian cuatro posiciones en el interior; la máscara alfa es idéntica. |
| Tramado | Omitido intencionalmente en esta piel lisa a 32×32. Puede mezclar tonos ópticamente o sugerir textura, pero aquí distraería del foco. |
| Rampas compartidas | 13 colores visibles. El tono tinta se comparte entre fruta, tallo y hoja; oliva sirve tanto de borde iluminado como de sombra de la hoja. |

## Regenerar

Desde el directorio del repositorio:

```bash
pixelai render samples/manzana/manzana-v3.json -o /tmp/manzana-v3.png --fresh
pixelai render samples/manzana/manzana-v3-brillo.json -o /tmp/manzana-v3-brillo.gif
```

En Windows se puede sustituir `/tmp/` por una carpeta de salida local. La especificación del brillo hereda la del sprite estático.

## Referencias de artistas

- Pedro Medeiros, [Cluster Sketching and Painting](https://saint11.art/pixel_art_articles/article2/) y [Anti-Alias and Banding](https://saint11.art/pixel_art_articles/article5/).
- Raymond Schlitter, [Color Palettes](https://www.slynyrd.com/blog/2018/1/10/pixelblog-1-color-palettes).
- Pixel Parmesan, [Anti-Aliasing Fundamentals](https://pixelparmesan.com/blog/anti-aliasing-fundamentals-for-pixel-artists) y [Dithering for Pixel Artists](https://pixelparmesan.com/blog/dithering-for-pixel-artists).
- cure, [The Pixel Art Tutorial](https://pixeljoint.com/forum/printer_friendly_posts.asp?TID=11299).

El brillo usa una pausa inicial intencional de 760 ms antes de recorrer la superficie. La receta documenta la excepción `timing_spike` para la revisión estricta; no desactiva los demás controles.
