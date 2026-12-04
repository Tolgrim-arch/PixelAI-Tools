# Limpiar referencias de pixel art escaladas o comprimidas

Una captura o un JPEG de Pinterest sirve como referencia visual, no como
copia del sprite nativo. Un recorte puede contener distintos tamaños de
píxel, el JPEG agrega colores que no pertenecen a la paleta y la
interpolación puede haber borrado detalles. Trabaja sobre una salida
separada y no confundas una reconstrucción con el original.

## Primero la retícula, luego el color

1. **Recorta un motivo.** `--crop X Y W H` mide en píxeles de la imagen
   de entrada, con origen arriba a la izquierda. Elimina texto, separadores
   y sprites con otra escala antes de inferir.
2. **Prueba el análisis conservador.** `--reference` no modifica el
   fondo automáticamente y conserva el tamaño cuando el análisis no
   reúne señales suficientes, cuando los ejes discrepan o cuando el
   período coincide con posibles bloques JPEG. El JSON conserva la
   propuesta descartada como `candidate_grid`. No tomes una estimación
   aceptada como prueba del tamaño nativo: compara la retícula con los
   límites reales y revisa el resultado a 1×.
3. **Corrige o conserva la geometría.** Da `--native-size W H` si conoces
   el número de píxeles, o `--step S` si conoces el tamaño aproximado
   de las celdas en el archivo. Usa `--keep-grid` si solo quieres
   arreglar la paleta. No aumentes la resolución con la expectativa de
   recuperar información perdida.
4. **Limpia los colores por separado.** `--output-colors N` limita los
   RGB visibles a un máximo de 2–64 sin tramado; elige un límite inicial
   razonable y verifica que no desaparezcan acentos importantes. Si
   tienes muestras confiables, usa `--palette-file` con una lista JSON
   de colores opacos o un objeto con `colors` o `palette`: no inventa
   tonos entre las muestras. La limpieza de paleta conserva el canal
   alfa de la imagen a la que se aplica. La reconstrucción geométrica
   de `normalize` puede binarizar el alfa, por lo que conviene usar
   `--keep-grid` si no quieres tocar una máscara semitransparente.
   `--colors` es el parámetro de agrupación previo, no el límite final.

```sh
pixelai normalize referencia.jpg --reference --crop 32 48 480 320 \
  --output-colors 16 --overlay reticula.png --extract-palette paleta.json \
  -o referencia-limpia.png --json
pixelai normalize otra.png --reference --keep-grid --palette-file paleta.json \
  -o otra-con-paleta.png --json
```

Si conoces el tamaño final, añade por ejemplo `--native-size 48 32`
al primer comando. Si se conserva la retícula de la fuente, la imagen
de revisión no marca líneas: `overlay_marked: false`. El informe
distingue las decisiones `kept`, `estimate` y `manual`, y mide cuántos
colores visibles había **después** de reconstruir la retícula y cuántos
quedan tras limpiar la paleta.

El paso final usa reducción *median cut* sin tramado o una paleta fija;
véase la [documentación de Pillow sobre cuantización](https://pillow.readthedocs.io/en/stable/reference/Image.html#PIL.Image.Image.quantize).
Para probar la recuperación con un original conocido, usa el PNG de la
[pluma](../tests/fixtures/visual-baselines/README.md), escálalo con
interpolación bilineal y guarda una copia JPEG. Compara la limpieza
contra el original, no contra el JPEG ampliado, y examina por separado
los bordes y los colores débiles. No incluyas las referencias de
terceros al publicar una receta.
