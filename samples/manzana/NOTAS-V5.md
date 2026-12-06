# Flujo V5: tramado por pares

La V4 tenía un damero de alto contraste que se leía como puntos sueltos.
Se probaron grupos de dos píxeles y píxeles espaciados con el mismo tono
intermedio, conservando la silueta de 32×32. Los pares fueron la variante
elegida. [Comparación ampliada y a tamaño real](manzana-pruebas-dithering.png).

1. Dibujar el paso de luz a sombra con bloques claros, sin tramado.
2. Añadir un tono intermedio de **bajo contraste** y dibujar los pares en el
   interior de la transición, sin expandirlos por toda la superficie.
3. Comparar con la alternativa espaciada y el original a tamaño real. Si un
   grupo parece una mancha o rompe la lectura a 1×, bajar contraste o quitarlo.

La [V5](manzana-v5.json) contiene cuatro pares horizontales. La operación
`dither_pairs` verifica la luminancia del tono intermedio, los colores
permitidos y que los pares no toquen bordes o transparencias. La capa de
luz rebotada se conserva por separado. La [prueba espaciada](prueba-espaciada.json)
sigue siendo reproducible y no es el comportamiento por defecto.

```bash
pixelai guide --op dither_pairs
pixelai render samples/manzana/manzana-v5.json -o manzana-v5.png --fresh
```
