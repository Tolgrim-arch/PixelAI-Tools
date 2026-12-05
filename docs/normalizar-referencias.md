# Limpiar referencias de pixel art escaladas o comprimidas

Una captura o un JPEG de Pinterest sirve como referencia visual, no como
copia del sprite nativo. Un recorte puede contener distintos tamaños de
píxel, el JPEG agrega colores que no pertenecen a la paleta y la
interpolación puede haber borrado detalles. Trabaja sobre una salida
separada y no confundas una reconstrucción con el original.

## Reparar referencias ampliadas o borrosas

Empieza con `repair-reference`, no con una limpieza de paleta:

```sh
pixelai workflow repair-reference referencia.jpg --crop 24 32 96 72 -o reparada --json
pixelai workflow repair-reference lamina.gif --frame 0 --regions recortes.json -o reparada
```

Este flujo exige una retícula menor **por defecto**. Para un JPG o PNG,
prueba la estimación conservadora o pasa `--native-size W H` si comprobaste
la cuadrícula. Para un GIF, cada recorte en `recortes.json` necesita
`native_size`. Si falta evidencia, no crea la carpeta de salida ni
presenta una limpieza de color como una reparación. Usa el flujo de
diagnóstico de abajo para revisar el problema sin afirmar que se resolvió.

Con una retícula reconstruida, revisa la forma y detalles a 1× y con zoom
entero. El JPG o PNG obtiene `cleaned.png` y, si se detectó un fondo plano,
una propuesta transparente `sprite.png`. El GIF obtiene un PNG estático
transparente por región y registra el cuadro elegido. No se modifican los
originales ni se presupone una recuperación exacta.

## Workflow recomendado

Empieza por un solo motivo y abre la hoja de revisión antes de dibujar:

```sh
pixelai workflow reference referencia.jpg -o revision --output-colors 16 --json
```

Usa una carpeta nueva por intento, por ejemplo `revision-w48`.
El flujo produce:

- `review.png`: selección de entrada, resultado y muestras. Identifica si
  la vista es a 1×, ampliada con factor entero o reducida para mostrar el conjunto.
- `cleaned.png`: resultado sin anotaciones. Si la retícula es incierta
  mantiene el tamaño de la selección; no es una afirmación de tamaño nativo.
- `palette.json`: colores finales reutilizables con `--palette-file`.
- `report.json`: decisión, dimensiones, recorte, paleta y siguiente paso.
- `grid.png`: aparece solo cuando el flujo usó una retícula distinta de
  la fuente. Revisa que sus líneas coincidan con bordes reales del motivo.
- `background.png`: aparece solo si se aplicó `--reserve-background`.
  Los píxeles blancos marcan el fondo asignado; los negros quedan fuera.
- `background-review.png`: la misma máscara en cian sobre la selección
  original si la retícula se conservó, o sobre la imagen limpia si cambió.
  La lámina `review.png` incluye una vista reducida o ampliada sin suavizado;
  abre este PNG para comprobar el marcado a tamaño completo.

Si aparece `palette_only_uncertain_grid`, usa la paleta como estudio o
vuelve a ejecutar con `--crop X Y W H` sobre una sola pieza. Si sabes su
tamaño nativo, prueba otra carpeta con `--native-size W H`. Con
`--keep-grid` la geometría queda fuera del análisis y se limpian solo
los colores. Una retícula estimada o manual requiere revisión de la
silueta y los detalles finos a 1×. Para trasladar el hallazgo a PixelBot,
dibuja una receta original y verifica esa receta por separado; no tomes
las salidas de este flujo como arte aprobado ni publiques una referencia ajena.

## Reservar un color para un fondo plano

Si el JPG tiene un motivo sobre un fondo casi uniforme, la cuantización
normal puede gastar varios colores en variaciones invisibles del fondo.
Recorta una pieza dejando fondo visible a los cuatro lados y prueba:

```sh
pixelai workflow reference referencia.jpg -o revision-fondo \
  --crop 32 48 480 320 --output-colors 10 --reserve-background --json
```

Con diez colores, el flujo reserva uno para el fondo y hasta nueve para
los píxeles restantes. Solo asigna al fondo píxeles opacos de color parecido
conectados por sus lados al borde de la imagen; un gris encerrado dentro del
motivo no se marca como fondo solo por su color. No recorta, rellena de
transparencia ni cambia el alfa en el paso de paleta. Si falta evidencia de
fondo plano en algún lado o no se distingue otro motivo, usa la reducción
normal e informa el motivo en `normalize.palette_cleanup.background.status`.

En `review.png`, comprueba si el cian invade brillos, bordes o huecos.
Abre `background-review.png` para revisar el detalle a 1×. Si la máscara se come parte del motivo, repite sin la opción o usa
`--palette-file` con muestras confiables; la paleta fija es una alternativa,
no se combina con la reserva. Esta opción no decide la retícula ni recupera
los colores originales del artista.

### Comparar las dos paletas

Añade `--compare-background` al mismo comando para ver la reducción normal
y la reserva de fondo lado a lado en `palette-comparison.png`. Ambas usan la
misma retícula y el mismo límite de colores. `cleaned-regular.png` conserva
la variante sin reserva; `cleaned.png` sigue siendo la variante con reserva.
El informe cuenta los RGB distintos dentro y fuera de la **misma** máscara
para ambas variantes. Un color puede aparecer en ambas regiones, por lo que
esos recuentos no siempre suman el total. Si no se detecta un fondo, no se
guardan comparativas duplicadas.

## Proponer reparaciones de píxeles

Añade `--repair-pixels` después de elegir una retícula. Si el tamaño nativo
está documentado o comprobaste las celdas, puedes indicar `--native-size W H`.
Con una retícula incierta o con `--keep-grid` solo, la reparación se omite:
un píxel del JPEG ampliado no equivale a un píxel del sprite.

El paso propone recolorear un píxel opaco sin vecinos de su mismo color si
al menos siete vecinos opacos coinciden (incluidos los cuatro laterales) y
el color es cercano (distancia RGB de hasta 48). No toca el
borde del lienzo, el alfa ni los píxeles que están en o junto a la máscara de
fondo. No recupera información perdida ni reconstruye contornos. Todavía
puede confundir un acento tenue con ruido: inspecciona `repair-review.png`
y las coordenadas de ejemplo de `pixel_repair` antes de aceptar `repaired.png`.
`cleaned.png`, la paleta y la referencia de entrada siguen intactos. Si
no hay candidatos, no se guarda una copia idéntica.

## Proponer un sprite con fondo transparente

Con una retícula estimada aceptada por el flujo o un tamaño nativo comprobado,
añade `--extract-sprite` junto con `--reserve-background`. Si se detecta
un fondo, `sprite.png` vuelve transparentes únicamente los píxeles blancos
de `background.png`, sin recortar ni desplazar el motivo. El resto conserva
el RGBA de `cleaned.png`. Si además pides `--repair-pixels` y hay cambios,
`sprite-repaired.png` aplica la misma máscara a `repaired.png`, junto con
`sprite-repaired-review.png`. Usa esa variante solo tras aprobar los píxeles
cambiados; `sprite.png` conserva la alternativa sin reparar.
Ante una retícula o máscara incierta,
no se genera el sprite y el informe explica por qué.

Abre `sprite-review.png` sobre claro y oscuro. Busca halos heredados del JPG,
bordes que perdieron píxeles y huecos opacos que siguen dentro de la silueta.
El flujo no inventa el alfa original ni borra por color los detalles interiores.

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


## Obtener referencias estáticas de una lámina animada

Si el objetivo son sprites reutilizables, entrega un PNG estático por motivo;
la animación puede quedar como material auxiliar. Elige un cuadro nítido,
recorta cada motivo completo y conserva el GIF fuente:

```sh
pixelai workflow split-animation lamina.gif --regions recortes.json \
  --still 0 --still-colors 48 --clean-matte-fringe -o sprites
```

La opción `--still` registra el índice del cuadro desde cero. Detecta un
fondo plano conectado al borde y limita los colores visibles sin tramado.
Para reconstruir los píxeles de una referencia ampliada, pasa un tamaño
comprobado por recorte, por ejemplo
`{"objeto":{"crop":[24,32,96,72],"native_size":[32,24]}}`. Retira el
fondo antes de reconstruir las celdas cuando las muestras estén mezcladas,
para no volver a teñir el contorno. Si reducir al tamaño pedido y reampliar
por vecino más cercano reproduce exactamente el recorte (también con un
factor fraccionario), PixelBot solo
borra el color exacto del fondo conectado al borde. Así conserva detalles
de poco contraste y píxeles separados. El informe lo indica con
`matte_cleanup: exact_grid_color`; un recorte interpolado puede seguir
mostrando `estimated_fringe` y requiere revisión del contorno.
Valida la silueta y la textura con las dos imágenes a un tamaño
comparable, y luego revisa el resultado a 1× y con zoom entero. Esto no
promete recuperar los píxeles originales exactos.

Sin `native_size` el PNG conserva la escala de la fuente: recortar, reducir
la paleta o poder editarlo **no corrige el escalado borroso**. El informe
distingue `source_scale_not_reconstructed` de
`reconstructed_check_at_1x`. Si la fuente estaba borrosa y sigue en su
escala, úsala solo como auxiliar: no la marques como procesada. Usa
`--require-reconstructed-grid` para rechazar ese caso tanto con
`workflow reference` como con `workflow split-animation --still`.
La opción verifica que se remuestreó a una retícula menor; no sustituye
la revisión visual de esa retícula. Si no detecta un fondo plano ni
un margen ya transparente, detiene la extracción en vez de borrar partes
del motivo. `--clean-matte-fringe` propone una limpieza adicional de los
bordes contaminados por ese fondo; revisa silueta y tramado intencional
sobre fondo claro y oscuro antes de aceptar. El informe identifica la
retícula de la fuente, las dimensiones del recorte, la paleta y los píxeles
de borde eliminados. No llames nativa a esta retícula sin comprobarla.

En GIF, añade `--review-grid` a `repair-reference` para revisar cada recorte
antes de darlo por listo. Abre `_grid_review/<nombre>/grid.png`: las líneas
marcan los cortes que realmente usó PixelBot, incluidas escalas fraccionarias.
`review.png` compara el recorte fuente y el PNG a igual tamaño y muestra
el PNG a 1× sobre claro y oscuro. En el informe, `geometry_review` registra
el paso horizontal y vertical, el cuadro y si el recorte incluye un
`matte_patch`. Si las líneas se desvían de los bordes, ajusta el recorte o
`native_size` y vuelve a revisar; la lámina no certifica la retícula.
Si alguna celda visible toca el límite del recorte, `crop_edge_review`
indica el lado y los tramos exactos, marcados en ámbar en la lámina. Si hay
espacio en la fuente, amplía el recorte por ese lado sin cambiar el paso
de la retícula. Si ya toca el borde del GIF y falta parte del motivo,
busca una copia sin recortar. El aviso no declara un corte por sí solo
ni cambia el PNG.

Para un GIF ampliado con suavizado, añade `--compare-matte` si faltan
acentos de un píxel:

```sh
pixelai workflow repair-reference lamina.gif --frame 0 --regions recortes.json \
  --compare-matte -o revision --json
```

El PNG principal no cambia. Si hay diferencias, `matte_comparison` indica
el candidato que borra solo el color exacto del fondo, una lámina a 1× y
con zoom entero y ejemplos de coordenadas en la retícula reconstruida.
Revisa primero `outside_outline_samples`: muestra hasta doce celdas
recuperadas fuera del vecindario inmediato de la silueta principal. Eso
ayuda a encontrar un destello separado, pero no distingue arte de ruido.
El cian de la lámina indica píxeles añadidos respecto al PNG principal.
Compara con la fuente y conserva solo los detalles intencionales; el
candidato también puede retener halos. Si la reducción ya era exacta, no
genera otro PNG.

Después de comparar con la fuente, puedes copiar únicamente las celdas
elegidas. Añade `restore_matte_cells` al recorte y repite el mismo comando
con `--compare-matte` y un directorio de salida nuevo:

```json
{"objeto":{"crop":[0,0,96,72],"native_size":[16,12],"restore_matte_cells":[[13,3],[12,8]]}}
```

Las coordenadas se miden desde cero en el PNG reconstruido, no en el GIF.
PixelBot admite solo celdas transparentes en la limpieza normal y opacas
en el candidato. Guarda `restored.png` y `restored-changes.png` en
`_matte_review/objeto/` y registra las coordenadas en
`matte_comparison.restoration`. No modifica el PNG principal ni copia
el resto del halo. Comprueba el resultado a 1× y sobre claro y oscuro;
seleccionar celdas no demuestra que fueran píxeles originales exactos.

## Separar elementos de un GIF animado

No envíes un GIF animado al flujo estático. Selecciona una caja fija para
cada motivo, lo bastante grande para contenerlo en **todos** los cuadros.
Evita incluir etiquetas u otros objetos. Guarda un JSON como
`{"pocion":[32,40,48,52]}` (coordenadas y tamaño en la fuente) y ejecuta:

```sh
pixelai workflow split-animation lamina.gif --regions recortes.json -o piezas --json
```

No hay recorte variable, escalado ni eliminación de fondo. Si una etiqueta
invade un margen sin tocar el motivo, especifica solo esa zona como
`{"crop":[32,40,48,52],"matte_patch":{"rect":[4,48,20,4],"color":"#64acc9"}}`.
La zona del parche se mide dentro del recorte. Es una edición explícita,
se registra en el informe y no debe cubrir ningún píxel del sprite.
PixelBot compara
los píxeles visibles y la duración de cada estado del recorte al decodificar
el resultado. Puede fusionar cuadros consecutivos idénticos sin acortar
el tiempo de pantalla. Guarda GIF solo si pasa esa comparación; para bucles
infinitos prueba PNG animado (APNG) sin pérdida si GIF cambia colores. Una
región que no se mueve se exporta como PNG estático y se marca en el informe.
El fuente y las carpetas existentes nunca se sobrescriben. El informe
diferencia la cantidad original y exportada de cuadros.
Consulta el [formato PNG animado en Pillow](https://pillow.readthedocs.io/en/stable/handbook/image-file-formats.html#apng-sequences)
para los detalles del formato y la reproducción.
