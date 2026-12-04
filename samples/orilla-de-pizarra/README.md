# Orilla de pizarra: transición con fragmentos

Estudio original de 16 baldosas Wang de 24×24. La base tiene una orilla
sólida. En la versión nueva, el sedimento recibe fragmentos de dos o tres
píxeles, más probables cerca del cambio de material y más escasos al
alejarse. La idea es probar una transición de textura, no difuminar
el borde ni hacer una franja paralela.

```sh
pixelai validate samples/orilla-de-pizarra/shore.json --fresh
pixelai render samples/orilla-de-pizarra/shore.json --fresh -o /tmp/orilla.png
pixelai tilecheck /tmp/orilla.png --mode wang16 --tile-size 24 --seed 18 --output /tmp/orilla-review
```

Abre el mosaico a 1×. Para una comparación, quita `shore_fragments` de
una copia y repite con la misma semilla. El primer paso es conservar
la lectura de la masa; los fragmentos tienen que quedar separados, no
crear una segunda línea. Baja `density` si la orilla compite con un
personaje. `reach` limita la distancia desde el material opuesto y
`color` y `shadow` deben ser colores opacos.

PixelBot no modifica las orillas de las celdas ni los píxeles de la
orilla principal: reserva los dos píxeles exteriores, empieza a
distancia 2 y cambia solo píxeles del color base interior. Las 128
comparaciones legales de bordes coinciden con la versión sin fragmentos;
eso no significa que un atlas base deficiente quede reparado ni que
la textura ya esté aprobada.

Para estudiar cómo agrupar texturas y conectarlas entre terrenos, compáralo
con el [tutorial de baldosas de Raymond Schlitter](https://www.slynyrd.com/blog/2019/8/27/pixelblog-20-top-down-tiles).
La receta no importa imágenes de referencia ni copia sus píxeles.
