# Revisión de movimiento con PixelBot

```sh
pixelai motion-check samples/goblin/animaciones/goblin-motion-check.json
```

El comando lee un archivo de reglas y los manifiestos y PNG que este referencia. Imprime un informe JSON con cada revisión y falla con código 1 al encontrar problemas. No modifica el arte. Ejemplo real: [reglas del goblin](../samples/goblin/animaciones/goblin-motion-check.json).

## Preparar las anclas

Dentro de la receta del sprite, usa `runtime.sockets` para puntos comunes o `runtime.frame_overrides` para poses concretas. Por ejemplo, en el cuadro 2 del atlas:

```json
{"frame_overrides":{"2":{"sockets":{"hand":[18,20],"grip":[20,19],"foot_near":[11,29]}}}}
```

Las coordenadas se miden en píxeles enteros dentro de cada celda, desde la esquina superior izquierda, y deben caer sobre arte visible. Define cada punto según lo que representa: mano, empuñadura, apoyo, hombro, etc. Los anclajes se exportan con `pixelai render ... --manifest ...`. No se infieren a partir del nombre de un píxel.

## Reglas y lectura del informe

El archivo de reglas tiene `schema_version: 1`, un objeto `assets` (alias → ruta de manifiesto relativa al archivo de reglas) y un arreglo `checks`. Cada revisión tiene un `id` único:

| Tipo | Campos | Qué comprueba |
| --- | --- | --- |
| `plant` | `asset`, `clip`, `frames`, `socket`, `max_px`, `root_steps`, `floor_offset_y` | El apoyo queda fijo respecto al suelo. `root_steps` declara el avance del juego entre cuadros seleccionados (si se omite, es cero). `floor_offset_y: -1` comprueba que el píxel de la suela esté justo encima del ancla de suelo. |
| `connection` | `asset`, `clip`, `sockets: [a,b]`, `max_px`, `frames` | Ambos puntos pisan píxeles visibles, quedan a la distancia indicada y están unidos por arte contiguo, incluidas diagonales. |
| `transition` | `from`, `to` con `{asset,clip,frame?}`; `max_changed_pixels`, `max_ground_px` | Compara poses alineadas por pivote y detecta cambios en la altura o posición del suelo. Por defecto toma el último cuadro del origen y el primero del destino. Puede enlazar clips de hojas distintas. |

`frames` y `frame` son índices **dentro del clip** y empiezan en cero, no son celdas del atlas. Si no se indica `frames`, se comprueba el clip completo (para un apoyo, selecciona solo su contacto con el suelo). Las tolerancias omitidas valen cero. Las distancias se miden por el mayor desplazamiento de los dos ejes. Conserva el PNG y el manifiesto juntos.

La carrera del goblin usa el mismo avance de 3 y 5 px para ambos pies, con tolerancia de 1 px. El ataque verifica el agarre y la unión hombro-codo; los empalmes con guardia se comparan píxel a píxel. Estas comprobaciones no reemplazan la revisión visual a 1× ni simulan la física, el desplazamiento o las colisiones del juego.


## Demostración visual

[Original y copia con fallos controlados](../samples/goblin/animaciones/motion-check-demo.png) · [Informe JSON](../samples/goblin/animaciones/motion-check-demo.json).

La copia altera tres poses de forma temporal: desplaza la suela del apoyo, separa la daga de la mano y termina el ataque en la pose de anticipación en vez de la guardia. El original pasa ocho revisiones; la copia pasa cinco y el comando señala los tres fallos.

Para repetir la prueba desde la raíz, con PixelBot instalado:

```sh
python samples/goblin/animaciones/demostrar_motion_check.py /tmp/pixelbot-motion-demo
```
