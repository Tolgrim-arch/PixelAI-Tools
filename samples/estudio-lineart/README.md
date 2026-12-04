# Estudio de lineart: hoja ornamental de 44 × 40

La [hoja de trazo bruto](hoja-bruto.json) y la [hoja de trazo fino](hoja-limpio.json)
parten de las mismas coordenadas y la misma paleta. En la segunda, PixelBot
omite los codos redundantes antes de pintar. La punta superior de la hoja y
los ángulos rectos de los adornos dorados están protegidos con `keep`.
Las curvas interiores usan Bézier de un píxel. No se añadieron píxeles
suavizados ni se cambió el color de tinta.

```sh
pixelai guide --op stroke
pixelai workflow preview samples/estudio-lineart/hoja-limpio.json \
  --against samples/estudio-lineart/hoja-bruto.json --mark-changes --fresh --zoom 5 -o /tmp/hoja-lineart.png
pixelai validate samples/estudio-lineart/hoja-limpio.json --fresh
pixelai render samples/estudio-lineart/hoja-limpio.json --fresh -o /tmp/hoja.png
```

Compara primero a 1×, después ampliado. Si falta una punta o debe mantenerse
un giro duro, protege ese punto en la receta; no apliques una limpieza global
al sprite final. Para una curva que aún se ve irregular, revisa el ritmo de
los escalones en vez de añadir una franja de antialias.


## Prueba de recorrido estable

Al invertir los puntos, cambiar el inicio del contorno cerrado y mantener
los mismos vértices protegidos, la hoja del estudio cambió 34 píxeles con
el recorrido original. Con `stable: true` en los trazos y las Bézier, ambos
recorridos produjeron **exactamente los mismos píxeles**. El
[control de regresión](../../tests/test_lineart.py) reproduce la comparación
sin cambiar las recetas de esta muestra.
