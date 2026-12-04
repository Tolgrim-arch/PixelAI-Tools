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
