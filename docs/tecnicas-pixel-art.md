# Técnicas de pixel art para PixelBot

El objetivo no es imitar la obra de otro artista: es convertir técnicas en
recetas reproducibles y comprobaciones que ayuden al agente a decidir dónde
editar. Los recuentos nunca sustituyen la lectura a tamaño nativo.

| Técnica y fuente primaria | Cómo llevarla a PixelBot | Cómo comprobarla |
| --- | --- | --- |
| **Bloquear por masas y refinar por grupos.** [Pedro Medeiros, *Cluster Sketching and Painting*](https://saint11.art/pixel_art_articles/article2/). | Empieza con silueta y grandes planos en `polygon`. Para el detalle, usa pequeños grupos del mismo color en vez de puntos dispersos. **Implementado:** `workflow preview --clusters` localiza dos tipos de píxeles que conviene revisar. | Compara la [roca de 32×32](../samples/estudio-clusters/README.md) con la variante dispersa. Debe leerse mejor a 1× sin cambiar su silueta. Conserva un destello aislado si cumple una función. |
| **Ritmo de escalones.** [Medeiros, *Cluster Sketching and Painting*](https://saint11.art/pixel_art_articles/article2/). | En tramos rectos, compara con `line`; en una curva deliberada, ordena la longitud de los escalones en vez de aplicar suavizado global. **Implementado:** `workflow preview --steps` mide un flanco de la silueta; `--stroke-steps` revisa los trazos dibujados, incluso en el interior. | Una secuencia regular no debería marcarse; una interrupción introducida debe localizarse. Un quiebre intencional de roca no es un fallo. |
| **Antialias selectivo, sin bandas.** [Medeiros, *Anti-Alias and Banding*](https://saint11.art/pixel_art_articles/article5/). | Primero corrige la geometría. Donde la forma gira, usa pocos tonos intermedios opacos en el contorno, nunca una segunda franja. PixelBot ya permite comprobar una pasada de color con `--edge-only --against`. | La máscara se conserva y no se pinta el interior. Revisa a 1× sobre fondos claro y oscuro: la transición debe ser natural, nunca brusca ni borrosa. |
| **Contraste que dirija la vista.** [Medeiros, *Basic Color Theory*](https://saint11.art/pixel_art_articles/article6/). | Da menos contraste a los detalles secundarios y reserva el mayor para el foco. `palette check-ramp` compara los tonos de una rampa; `workflow preview --values` lleva la revisión a la composición completa con fondo real. | [Runa sobre un muro](../samples/estudio-valores/README.md): dos tonos se confunden en gris; se recupera el foco sin sumar ni quitar píxeles. |
| **Piedra por planos, textura al final.** [Raymond Schlitter, *Rocks*](https://www.slynyrd.com/blog/2019/1/22/pixelblog-13-rocks). | Elige una silueta angulosa y una paleta que encaje con el terreno. Bloquea cima, cara y sombra; luego talla facetas con grupos localizados. La roca de estudio lo reproduce con polígonos editables. | Si al quitar el detalle desaparece el volumen, corrige los planos; si aún se lee con claridad, afina solo los grupos que siguen la cara. |

## Cómo usar el mapa de grupos

Añade `--clusters` a `pixelai workflow preview`. En el mapa, **coral** marca
un píxel sin ningún vecino del mismo RGBA; **cian** marca uno que solo toca el
mismo RGBA por una diagonal; el gris es el resto del dibujo. El fondo y los
píxeles totalmente transparentes no cuentan. La comparación es exacta:
dos píxeles del mismo RGB con alfa distinto no son el mismo color.

El JSON da el recuento total por clase y hasta 24 coordenadas nativas de cada
clase, en orden de lectura. Con `--against` se separan las revisiones. Reducir
el recuento no es un objetivo en sí mismo: un ojo de un píxel, un reflejo o
un escalón diagonal pueden estar exactamente donde deben. El comando no
cambia el sprite ni bloquea la exportación.

## Cómo revisar curvas de un píxel sin tocar las esquinas

Añade `--stroke-steps` a `workflow preview`. No necesitas delimitar un
recuadro: usa el orden de los píxeles rasterizados por `stroke` y por las
Bézier de 1 px con `pixel_perfect` o `stable`. Revisa tramos monotónicos con
saltos de un píxel. Los puntos `keep` cortan la medición, al igual que los
huecos por recorte o profundidad y los puntos retrazados. No se juzgan
extremos ni secuencias de menos de cinco escalones.

El mapa separa el trazo (cian), los escalones señalados (coral) y las
esquinas fijadas (dorado). El JSON da una coordenada `at` en el escalón, su
inicio y fin, y el índice de la operación en el orden de dibujo de ese
cuadro. Las coordenadas pertenecen al lienzo de dibujo: el mapa no intenta
seguir un `pad`, giro u otro filtro posterior ni comprobar si otra operación
pinta encima. Revisa los trazos directos del cuadro, incluidas capas y
operaciones por cuadro; no los generados dentro de `defs` o piezas.
Para recetas con `fx`, desactiva los efectos en una copia de revisión.
Con `--against` compara ambas versiones; con `--frame` acota los cuadros.

Cuando un escalón largo y uno corto son vecinos, el informe puede incluir
`suggestions`: un reparto alternativo que conserva la longitud total,
los extremos y las esquinas protegidas. Cada opción enumera las coordenadas
`from` y `to` de los píxeles implicados. Si los escalones vecinos no admiten
un reparto gradual, harían falta demasiados cambios o el trazo se cruza
consigo mismo en esa zona, solo se emite el aviso.

Antes de editar, usa `--stroke-option N` para ver el trazo original y el
propuesto lado a lado a 1×, además de los píxeles que se moverían, ampliados
sin suavizado. La numeración es de 1 en adelante y se reinicia por cuadro
y revisión. Si una fila no tiene esa opción, queda sin simulación. La hoja
muestra la tinta aislada sobre fondo oscuro y no aplica los cambios. El
mapa añade un punto dorado si un destino ya tiene tinta, el recorte o la
profundidad impedirían pintarlo, una operación posterior cambió el píxel de
origen o el movimiento añadiría un contacto lateral con otra parte del
dibujo. El informe da sus coordenadas en `option_preview.context.warnings`.
Siguiendo la distinción de [Medeiros entre uniones por lado y por diagonal](https://saint11.art/pixel_art_articles/article2/),
el aviso de contacto se limita a vecinos por lado; no confunde el contacto
diagonal con una unión de ese tipo.

La revisión se hace antes de filtros. Ignora el color declarado en
`background` como fondo plano y no distingue una sobrepintura del mismo
RGBA ni reconstruye lo que quedaría debajo de la línea. Cero avisos no
aprueba el cambio: todavía hay que mirar el sprite completo a 1×.

Si la prueba visual convence, prueba **una opción a la vez** en una copia.
Cambia los puntos de control
o los puntos de paso del trazo, no pintes encima para borrar el aviso.
Compara contra la receta original con `--stroke-steps --mark-changes`:
comprueba que el cambio quedó donde esperabas y que la lectura a 1× mejora.
Las propuestas solo conocen ese trazo en la etapa de dibujo; confirma
también que ningún otro trazo, relleno o filtro entre en conflicto.

En la [pluma de 38×24](../samples/estudio-ritmo-trazo/README.md), dos avisos
desaparecen al repartir los escalones sin redondear la punta. Un aviso es una
invitación a mirar a 1×, no una orden de cambiar el dibujo.

## Cómo revisar los escalones de una curva

Usa `pixelai workflow preview receta.json --steps SIDE X Y W H -o revision.png`.
Elige `top`, `bottom`, `left` o `right` y delimita **un solo flanco** de la
curva con un rectángulo en píxeles nativos. Para arriba y abajo se lee por
columnas; para izquierda y derecha, por filas. El detector busca el primer
píxel visible desde afuera del lienzo en cada corte, de modo que el recuadro
no convierte un borde recortado o un hueco interior en un contorno falso.

El mapa marca en cian el perfil medido y en coral los escalones internos que
son localmente más largos o cortos que los vecinos. El JSON da la longitud
y las coordenadas inicial y final de todos los escalones. Los dos extremos
no intervienen en la comparación porque pueden quedar cortados. Con menos
de cinco tramos se conservan las medidas, pero no se juzga el ritmo; una
línea plana se informa por separado.

Si el informe pide volver a seleccionar (`reselect`), estrecha el recuadro
para no mezclar dos giros. Si un salto perpendicular es de más de un píxel
(`depth_jump`), prueba mirar el mismo flanco desde el lado perpendicular. Si
no se halló borde (`missing_outline`), mueve el recuadro hasta incluir el
contorno exterior. No endereces una esquina deliberada. Usa
[el estudio del jade](../samples/estudio-escalones/README.md) como control y
revisa el cambio a 1× antes de añadir tonos intermedios al borde.

## Dibujar lineart de un píxel, sin limpiar el sprite entero

El [modo Pixel Perfect de Aseprite](https://aseprite.org/docs/context-bar/#pixel-perfect-mode)
es una opción del trazo, no una regla para todas las capas. El
[ejemplo de línea de Pedro Medeiros](https://saint11.art/pixel_art_articles/article1/)
explica por qué un enlace diagonal de un píxel puede leerse mejor que un codo
redundante. PixelBot adopta ese criterio con una implementación propia:

- `stroke` conecta puntos enteros en orden. Omite codos redundantes por defecto,
  salvo puntas abiertas, cruces, tramos repasados y puntos protegidos con
  `keep` (índices desde 0). Usa `closed: true` para un contorno cerrado y
  `pixel_perfect: false` para ver el trazo original.
- `bezier` admite `pixel_perfect: true` con `thickness: 1`. Los trazos Bézier
  existentes mantienen su comportamiento si no se activa la opción.
- El filtro decide qué puntos del nuevo trazo pintar. Un punto omitido no
  se borra del lienzo. No se inventan colores ni suavizado. Para un contorno
  ya dibujado a mano, usa estilo `lineless` y evita una segunda pasada de tinta.
- Compara contra la versión bruta antes de aplicar el ajuste a más trazos.
  Conserva las esquinas intencionales y comprueba la silueta a 1×. Véase
  [el estudio de la hoja](../samples/estudio-lineart/README.md).

### Estabilizar un trazado antes de afinarlo

Si el agente invierte el orden de un contorno al reescribir la receta, un
empate de rasterización o el orden de los recortes puede mover unos píxeles
aunque la forma descrita sea la misma. Añade `"stable": true` a `stroke` o a
una `bezier` de grosor 1: PixelBot resuelve esos empates con un recorrido fijo.
Un camino abierto se ve igual al invertir sus puntos; un cerrado también
conserva el resultado si empiezas en otro vértice. Al reordenar los puntos,
actualiza los índices de `keep` para proteger las mismas coordenadas.
Mantén la opción igual en ambos lados de una comparación bruto/fino.
Los trazos guardados que no usan esta opción conservan su raster anterior.

```sh
pixelai workflow preview nueva.json --against anterior.json --mark-changes -o /tmp/trazo-diff.png
```

En el mapa, el coral indica píxeles que desaparecen, el cian los que aparecen
y el amarillo cambios de color o alfa en posiciones todavía visibles. El
informe conserva los recuentos y da hasta 24 coordenadas de cada tipo. Si
solo quitaste codos de una línea, busca añadidos inesperados; si ya había
pintura debajo, un cambio amarillo puede ser esa tinta anterior que vuelve
a quedar visible. El mapa nunca modifica ni aprueba el sprite.
