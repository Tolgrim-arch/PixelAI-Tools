# Detector de fallos de animación

`animation-check` encuentra defectos medibles en los **cuadros exportados**, sin necesitar anotar cada pose. Añade las reglas de `motion-check` cuando quieras comprobar pies, agarres y empalmes específicos. No cambia el sprite ni juzga si una pose o efecto intencional se ve bien.

Para personajes y criaturas empieza por la [guía de personajes y movimiento](characters-and-motion.md): `pixelai act` da las acciones ya con sus tiempos, y
`pixelai check` escribe `film.png`, con cada cuadro, su duración y su silueta, y mide si el golpe se anticipa, se sostiene y se lee. Este detector viene después:
busca fallos de exportación y de continuidad.

## Cómo usarlo

Pasa directamente el `sheet.json` de `act` o `render --meta`, o el JSON de
Aseprite junto al PNG. Se recuperan los tiempos de cada pose, los pivotes,
los cuadros recortados en su posición original y los clips, incluidos los
que se reproducen al revés o en ida y vuelta. Exporta sin rotación. También
se pueden revisar archivos animados APNG y WebP con sus tiempos.

```sh
pixelai act "caballero" --acts idle,walk -o hero/
pixelai animation-check hero/sheet.json --strict --sheet hero/review.png
```

```sh
# Auditar el atlas del goblin y sus 8 anclajes / empalmes de referencia.
pixelai animation-check samples/goblin/animaciones/goblin-acciones-manifest.json \
  --rules samples/goblin/animaciones/goblin-motion-check.json --strict

# Ver los fallos en una copia alterada a propósito, con cuadros vecinos marcados.
pixelai animation-check samples/animation-check/goblin-fallos.gif \
  --json --sheet /tmp/reporte.png

# PNG en cuadrícula: indica el ancho y alto nativos de la celda, cuántas utilizas y su FPS.
pixelai animation-check tira.png --cell 32 32 --frames 8 --fps 10 --loop
```

Para GIF se respetan sus duraciones y el indicador de repetición. Usa `--once` si el GIF se repite solo para la galería, o `--loop` para forzar la revisión del empalme. Con manifiesto se usan sus nombres de clips, rectángulos, tiempos, pivotes y bandera de bucle; el hash protege la asociación con el atlas. Una cuadrícula PNG se lee de izquierda a derecha y de arriba abajo. Para detectar un píxel aislado a tamaño del juego, analiza el **export nativo**, no un GIF ampliado previamente.

## Flujo de entrega de PixelBot

1. Valida la receta: `pixelai validate animacion.json`.
2. Revisa antes de exportar: `pixelai render animacion.json -o animacion.gif --qa-strict --qa-sheet revision.png`.
3. Abre el resultado a 1×. Si hay un manifiesto con anclajes, comprueba el archivo final con `pixelai animation-check atlas-manifest.json --rules anclajes.json --strict`.

Todo render de varios cuadros ejecuta el detector sobre los píxeles finales antes de codificar el archivo. Por defecto **informa, sin bloquear**. Con `--qa-strict` bloquea la escritura del sprite y sus metadatos si encuentra errores o avisos, pero conserva la hoja solicitada para localizar el problema. Con `--json`, las mediciones aparecen en `animation_qa`; un bloqueo tiene `exported: false`. Los paquetes de revisión de `pixelai workflow` también incluyen el resultado sobre su GIF o su atlas con manifiesto, sin tratarlo como aprobación artística.

Para una galería, usa `pixelai render animacion.json --gif-scale 4 --qa-strict -o vista.gif`.
Solo cambia el tamaño del GIF exportado, después de cuantizar sus colores nativos.
La receta, los anclajes y los controles siguen a 1×. Con `--json`, `width` y `height`
siguen describiendo el cuadro nativo; `gif_preview` identifica el tamaño de presentación.

Para efectos translúcidos, la comprobación de alfa de PixelBot Craft es independiente. En una receta de partículas o destello puedes guardar `"animation_qa":{"profile":"vfx"}`. El mismo objeto permite `strict: true` para hacer obligatorio el filtro y `ignore: ["duplicate_frame"]` cuando el diseño justifica un caso concreto. `--animation-qa sprite|vfx` cambia el perfil de un render y `--animation-qa off` desactiva el chequeo de ese render para compatibilidad. En animaciones nuevas, documenta el motivo de cualquier excepción en vez de desactivar el detector.

## Qué busca

| Código | Señal que verifica |
| --- | --- |
| `empty_frame` | No hay píxeles visibles en un cuadro de personaje. |
| `duration_missing` | El cuadro no tiene un tiempo positivo. |
| `partial_alpha` | Hay píxeles semitransparentes en el perfil de personaje. |
| `duplicate_frame` | Dos cuadros seguidos son idénticos, incluido su pivote. Una pausa larga puede ser intencional. |
| `timing_spike` | Un cuadro interior dura al menos 320 ms y al menos cuatro veces lo que dura el vecino más largo. |
| `border_pop` | Una pose toca un borde que ninguno de sus vecinos toca. Es un indicio, no prueba de recorte. |
| `stray_pixel` | Un grupo separado de uno o dos píxeles aparece solo en el cuadro central. |
| `silhouette_pop` | El cuadro central cambia el área de silueta al menos 35 % frente a ambos vecinos, los cuales se parecen entre sí. |
| `palette_flicker` | Al menos 42 % de los píxeles cambian y vuelven a su color anterior, con siluetas casi iguales entre los tres cuadros. |
| `rough_loop_seam` | En un bucle, el corte final→inicio cambia al menos 40 % y más de 1,8 veces el salto típico (mediana) del clip. |

Los porcentajes usan la unión de los píxeles visibles de dos cuadros. El análisis los alinea por pivote si hay un manifiesto. Las reglas explícitas comprueban apoyos plantados, puntos visibles y contiguos, y diferencias de pose/suelo entre clips: [documentación de motion-check](motion-check.md).

### Aviso frente a error

- Un cuadro vacío en perfil `sprite`, una duración ausente o una regla de anclaje incumplida hacen fallar el comando. El resto son avisos. `--strict` también falla con avisos; en JSON, `gate_passed` refleja ese resultado.
- Para efectos como humo, destellos o partículas, usa `--profile vfx`. Permite cuadros vacíos y no marca semitransparencia, fragmentos, cambios de silueta/color ni bordes de un solo cuadro. La comprobación de tiempos y el empalme del bucle siguen activos.
- Usa `--ignore CÓDIGO` para una decisión artística documentada. Puede repetirse. No silencia una regla explícita de movimiento.
- El informe muestra índices de cuadro desde **0 dentro del clip**, más el ID de la celda del atlas. El PNG muestra hasta 18 hallazgos y sus cuadros vecinos; el JSON lista todos. Una regla de otro asset aparece como texto para no mostrar por error un cuadro de otra hoja.

### Cómo corregir un empalme brusco

Cuando hay un aviso `rough_loop_seam`, la hoja muestra el último cuadro, el primero y, a la derecha, un mapa alineado por los pivotes. Coral: posiciones que se apagan al reiniciar. Cian: posiciones que aparecen. Amarillo: color o alfa distintos donde ambos cuadros tienen un píxel. Usa el gris estable como referencia. El JSON conserva los recuentos completos en `changed_pixels_by_kind` incluso si el mapa está recortado o si los pivotes desplazan los cuadros a rejillas distintas y solo es posible mostrar recuentos sin redondear.

Si el mapa marca solo un detalle, revisa ese grupo; si marca toda la figura, comprueba primero si el cuerpo vuelve a su pose inicial o si el pivote cambió. Luego reproduce el bucle varias veces a 1×: el mapa indica **dónde** cambia, no si el cambio rítmico es intencional. Esta revisión sigue el énfasis en los pequeños cambios visibles tras varias repeticiones de [Raymond Schlitter, *Intro to Animation*](https://www.slynyrd.com/blog/2018/8/19/pixelblog-8-intro-to-animation).

## Casos de verificación

El [goblin alterado](../samples/animation-check/README.md) prueba seis fallos visibles. El goblin aprobado, su reposo agresivo y el estallido VFX sirven de controles limpios. Las pruebas también cubren alfa parcial, duración ausente, cuadros repetidos, bucles, lectura de PNG/GIF, y el uso de reglas de anclajes sin cambiar el arte. La revisión a 1× sigue siendo el paso final para actuación, intención, anatomía y física.
