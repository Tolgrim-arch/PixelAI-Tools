# Flujo de reconocimiento de fallos

**Alcance:** ítems y personajes revisados con `pixelai workflow preview --profile item|character`. El flujo separa tres cosas: lo que el motor detecta, lo que el revisor confirma y lo que se comprueba después de editar. Una señal no es un fallo y una lámina sin señales no equivale a una aprobación.

| Paso | Acción | Evidencia para continuar |
| --- | --- | --- |
| 1. Detectar | Conserva la receta original. Genera una vista nueva con el perfil de arte y un `--cue` que describa un rasgo identificable. | PNG y reporte con los cuadros analizados y las coordenadas nativas de las señales. |
| 2. Inspeccionar a 1× | Abre la lámina al 100 %. Empieza por **1X Shape**, luego por ambas vistas de color. Usa **Review Map** para ubicar la señal, no para reemplazar el dibujo. | El rasgo se reconoce sin leer el nombre; o se identifica qué parte no se entiende antes de pulirla. |
| 3. Clasificar | Para cada señal relevante, anota el cuadro, la coordenada, el tipo y por qué es **defecto**, **intencional** o **dudosa**. | Un diente roto puede ser un defecto; un destello aislado puede ser intencional. Si falta contexto, no toques el píxel. Busca otra vista o la referencia. |
| 4. Corregir una copia | Si hay un defecto confirmado, edita solo esa zona. Conserva el tamaño nativo, el fondo y los rasgos no afectados. Si el lienzo necesita otro tamaño, haz una revisión de encuadre aparte. | Receta revisada distinta del original. Una decisión intencional no requiere editar. |
| 5. Volver a comparar | Repite la revisión con el mismo perfil, cuadros y contexto. Si editaste, usa `--against ORIGINAL --mark-changes` con otra ruta de salida. | La comparativa muestra el cambio previsto y conserva los detalles aprobados. Si la marca solo se movió, vuelve a inspeccionar; no lo declares resuelto. |

El mapa usa **ámbar** para contacto con el lienzo, **coral** para aislamiento y **cian** para alfa parcial. Una coordenada puede mostrar varias señales. Si no aparece el mapa no hay señales de esos tres tipos en los cuadros seleccionados, pero aún hay que revisar el arte.

## Ejemplo reproducible: una llave y dos píxeles sueltos

Para construir el objeto, empieza por [la silueta sin contorno](pixel-art-workflow.md#primero-la-silueta-después-el-contorno). Esta revisión de fallos se hace sobre la llave ya construida.

Desde la raíz de PixelBot y con rutas de salida nuevas:

```sh
pixelai workflow preview samples/revision-de-fallos/llave-borrador.json --profile item --cue "aro hueco y dos dientes" --fresh -o build/fallos/deteccion.png --json
pixelai workflow preview samples/revision-de-fallos/llave-revisada.json --against samples/revision-de-fallos/llave-borrador.json --mark-changes --profile item --cue "aro hueco y dos dientes" --fresh -o build/fallos/verificacion.png --json
```

- **Cuadro 0, (19, 4):** residuo accidental en el extremo derecho; está aislado y toca el lienzo. Se retira solo de la copia.
- **Cuadro 0, (14, 2):** destello de recogida intencional; está aislado pero se conserva.
- **Resultado esperado:** cambia **un** píxel de la silueta y la marca del destello se mantiene. La ausencia de esa marca no sería una mejora.

## Para agentes y automatizaciones

El JSON de los perfiles `item` y `character` incluye `guided_review.workflow`:
`detect → inspect_native → classify → repair_copy → verify`.
Los pasos manuales quedan pendientes aunque el motor genere una lámina.
`verify.comparison_ready` en el último paso significa únicamente que hay
una comparación disponible. `review_map.coordinate_changes` cuenta marcas
en las mismas coordenadas entre revisiones, no certifica que se resolvieron
defectos. PixelBot no cambia recetas ni registra aprobación artística.

Para otras clases de arte, usa las [rutas especializadas](pixel-art-workflow.md#guía-según-el-tipo-de-arte): uniones para tiles, poses y tiempos para animaciones, y reconstrucción de retícula antes de la paleta para referencias.
