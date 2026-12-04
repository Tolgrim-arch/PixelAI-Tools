# Pasto repetible de 24×24 con grupos que cruzan los bordes

En este estudio nuevo, dos grupos de pasto atraviesan bordes distintos. Cada
uno se dibuja una vez y `stamp.wrap` lleva los píxeles sobrantes al lado
contrario. Conserva el color, los píxeles transparentes y la cuadrícula: no
difumina, no espeja por defecto y no inventa una segunda mitad. Se pueden
usar `flip_x`, `flip_y` y `remap` al mismo tiempo. El eje se refiere al
lienzo donde se ejecuta el sello, no al atlas final.

```sh
pixelai validate samples/tiles-wrap/grass.json --fresh
pixelai render samples/tiles-wrap/grass.json --fresh -o grass.png
pixelai tilecheck grass.png --mode repeat --output grass-review --focus 4 --center-seams
```

Revisa `mosaic.png` a 1×: los grupos deben continuar al cruzar el empalme,
sin aparecer cortados por una cuadrícula. Revisa también el ritmo de las
zonas vacías. La idea de hacer que los grupos continúen de un borde al otro
viene de la [guía de baldosas top-down de Raymond Schlitter](https://www.slynyrd.com/blog/2019/8/27/pixelblog-20-top-down-tiles).
El patrón es original de este ejemplo.

Usa `"wrap": "x"`, `"y"` o `"xy"` para un motivo sin rotación. Si necesitas
otra orientación, dibújala en su definición antes de sellar. La huella del
motivo debe caber en los ejes que envuelves. No significa que una baldosa
combine con cualquier variante: comprueba por separado las parejas de un atlas.

### Ver el empalme en el centro

Abre `seam_center.png` a 1× y `seam_center_4x.png` de cerca. PixelBot
desplaza los píxeles en ciclo: lo que sale por un lado reaparece en el
opuesto. En esta baldosa de 24×24, los antiguos bordes se juntan justo
antes de la columna y fila 12 (índices desde cero). No hay marcas ni
suavizado sobre el arte. Sigue los grupos de pasto al cruzar esas líneas:
si un tallo se corta, revisa `stamp.wrap` en vez de igualar los colores de
borde por fuerza. Vuelve al mosaico para comprobar el ritmo del patrón.
