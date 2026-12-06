# Pasto con variantes que comparten borde

Las cuatro baldosas son de 24×24: regular, tranquila, densa y con brotes.
Comparten una base con dos grupos que cruzan los límites. Cada variante
sella esa base y cambia solo el interior. La referencia de densidades y
suelo en capas es [Top Down Tiles Part 2, de Raymond Schlitter](https://www.slynyrd.com/blog/2023/3/26/pixelblog-43-top-down-tiles-part-2);
el dibujo y la receta de este estudio son originales.

```sh
pixelai validate samples/tiles-variants/grass-variants.json --fresh
pixelai render samples/tiles-variants/grass-variants.json --fresh -o /tmp/pasto-variantes.png
```

La izquierda repite una baldosa; la derecha mezcla cuatro. Revisa el
ritmo de zonas tranquilas y densas a 1×. Si aparece una cuadrícula,
primero revisa los grupos compartidos del borde: el control evita
cambiar una unión entre variantes, pero no corrige una mala unión que
ya tenga la base. Añade un acento nuevo solo si falta variedad y conserva
zonas tranquilas para que el suelo no compita con sprites encima.

## Para aplicarlo a otro terreno

1. Haz que tu baldosa base funcione en un mosaico a 1× y revisa
   `tilecheck --center-seams`. Mantén la proyección ortogonal.
2. Sella la base en cada definición alternativa. Cambia densidad y
   agrupación en el interior, conservando los dos píxeles exteriores.
   La validación señala la primera coordenada que no coincide.
3. En `tilemap`, mapea el token a la base y da los nombres de las
   alternativas en `variants`. No repitas la base en esa lista.
   Cada celda se decide por token, coordenadas locales y `variant_seed`.
   Dos recetas con los mismos datos dan la misma distribución, y un
   hueco nuevo no recoloca las demás celdas.

### Darle espacio al pasto y dejar los brotes como acento

[grass-weights.json](grass-weights.json) reutiliza las cuatro baldosas y la
semilla, pero favorece las tranquilas. Izquierda: pesos iguales. Derecha:
regular 4, tranquila 8, densa 3 y brotes 1. En esta muestra de 24 celdas,
las baldosas con brotes bajan de 5 a 1. Los pesos cambian la frecuencia
esperada, no garantizan la cantidad en cualquier mapa. Este uso de zonas
tranquilas y floración ocasional sigue la recomendación del
[tutorial de baldosas de Raymond Schlitter](https://www.slynyrd.com/blog/2019/8/27/pixelblog-20-top-down-tiles).

```sh
pixelai validate samples/tiles-variants/grass-weights.json
pixelai render samples/tiles-variants/grass-weights.json -o /tmp/pasto-pesos.png
```

Usa `variant_weights` por token y nombre de definición. Un peso omitido
vale 1. Todos son enteros positivos entre 1 y 1000. Multiplicar todos por
el mismo número conserva la proporción y la distribución exacta, siempre
que los valores sigan dentro del rango.
