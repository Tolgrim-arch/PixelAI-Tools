# Hongos del bosque · 21 × 19

![Dos hongos ocres de distinta altura sobre un pequeño macizo de musgo](hongos.png)

Receta original y editable, dibujada a tamaño nativo. Un sombrero alto lleva
la silueta; el más bajo la contrapesa. La luz llega desde arriba a la izquierda.
Las transiciones van de ocre cálido a tierra y ciruela sin una segunda línea
de contorno. El espacio entre los tallos hace que se lean por separado a 1×.

- `defs.tall` y `defs.low`: modifica la silueta y la luz de cada hongo por separado.
- `defs.moss`: modifica el suelo sin volver a dibujar los hongos.
- `runtime.ground_anchor`: apoyo común en `[11, 16]`.

Desde la raíz de PixelBot:

```sh
pixelai validate samples/hongos-del-bosque/hongos.json
pixelai render samples/hongos-del-bosque/hongos.json --fresh -o hongos.png
pixelai workflow preview samples/hongos-del-bosque/hongos.json --fresh --values -o revision.png
```

Añade `--reference /ruta/privada/referencia.png` al último comando para poner un
PNG en su propia fila, sin cambiar su escala ni importar píxeles a la receta.
La referencia usada para el estudio y su comparativa no forman parte de este
ejemplo público.
