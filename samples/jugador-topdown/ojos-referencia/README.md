# Ojos de referencia · maniquí chibi

Cuatro adaptaciones a **16×32** del gesto de los ojos: esmeralda abierto, azul inclinado, rosa rasgado y ámbar entornado. Son formas distintas, no solo cambios de color. El resto de las capas del maniquí se mantiene, incluida su silueta. Para cambiar una expresión, reemplaza solo la capa `ojos_anime` y su paleta.

La [hoja transparente](ojos-spritesheet.png) mide 64×32; cada pose ocupa 16×32. [Vista comparativa a 7× y 1×](comparacion.png).

```sh
pixelai render samples/jugador-topdown/ojos-referencia/ojos-esmeralda.json -o esmeralda.png --fresh --qa-strict
```

## Ámbar entornado v2

Conserva la expresión entornada con un escalón en la esquina externa de la pestaña superior, blanco cálido a ambos lados del iris y sin línea oscura inferior. La silueta, las cejas, la nariz y la boca no cambian. La hoja de las cuatro expresiones anteriores se conserva.

[Comparación](ambar-v2-comparacion.png) · [PNG transparente de 16×32](ojos-ambar-v2.png) · [Receta editable](ojos-ambar-v2.json)

## Ámbar entornado v3

La pestaña superior tiene un escalón en el extremo; la ceja más corta deja aire encima. El iris tiene una columna continua de color, con sombra arriba y ámbar abajo, y la esclera forma bloques claros a ambos lados en vez de puntos alternados. El borde inferior queda sin trazar.

[Comparación con v2](ambar-v3-comparacion.png) · [PNG transparente de 16×32](ojos-ambar-v3.png) · [Receta editable](ojos-ambar-v3.json)

## Ámbar entornado v4

Reduce cada ojo de 5×4 a 4×2 píxeles, sin contar la ceja. Una sola fila de pestaña negra y un iris ámbar de un píxel entre dos blancos mantienen el gesto entornado sin que los ojos dominen la cara.

[Comparación con v3](ambar-v4-comparacion.png) · [PNG transparente de 16×32](ojos-ambar-v4.png) · [Receta editable](ojos-ambar-v4.json)
