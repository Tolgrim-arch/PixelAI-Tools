# Goblin salvaje · animaciones laterales

[Galería del README: los diez GIF independientes](../../../README.md#goblin-salvaje--animaciones-2d). Para regenerarlos desde la raíz, con PixelBot instalado: `python samples/goblin/animaciones/exportar_gifs.py`.

El hombro de la pose base se une al pecho con un grupo continuo de tonos verdes en lugar de un contorno oscuro interior. Se mantienen las proporciones, la vista hacia la derecha, el taparrabos y la daga de piedra.

| Clip | Celdas de 32×32 | Hoja | Duración |
| --- | ---: | --- | --- |
| Reposo (`idle`) | 5 | 160×32 | 1,60 s (500, 200, 500, 100 y 300 ms) |
| Caminata (`walk`) | 8 | 256×32 | 0,80 s (100 ms por cuadro) |

Las dos hojas van de izquierda a derecha, sin márgenes ni separación. Comparten pivote y ancla de suelo **(12, 30)**; la última fila visible de los pies es la 29. La caminata es en el sitio: el motor del juego mueve al personaje. El reposo mantiene exactamente la silueta y cambia como máximo cuatro píxeles de color por cuadro. Los manifiestos incluyen rectángulos, duración y ancla de cada cuadro.

Para regenerar las hojas con PixelBot desde la raíz:

```sh
cd samples/goblin/animaciones
pixelai render goblin-idle.json -o goblin-idle.png --fresh --columns 5 --manifest goblin-idle-manifest.json
pixelai render goblin-walk.json -o goblin-walk.png --fresh --columns 8 --manifest goblin-walk-manifest.json
```

### Reposo agresivo
`goblin-idle-agresivo` reemplaza el cambio de brillo del hombro por seis poses con una inhalación corta, elevación del pecho, un bufido con la cabeza hacia delante y una recuperación más lenta. El brazo sigue al torso, las piernas conservan el apoyo y la silueta cambia solo de forma intencional. Hoja **192×32**, ciclo **0,98 s**, mismo pivote **(12, 30)**. El reposo más sutil y la caminata siguen disponibles.

```sh
pixelai render goblin-idle-agresivo.json -o goblin-idle-agresivo.png --fresh --columns 6 --manifest goblin-idle-agresivo-manifest.json
```

### Acciones de plataformas
`goblin-acciones.png` es un atlas transparente de **256×160**, con 34 celdas de **32×32** en ocho columnas y el mismo ancla **(12, 30)**. Carga el PNG y su manifiesto juntos. El motor del juego sigue controlando el desplazamiento y la gravedad.

| Clip | Cuadros | Total | Comportamiento |
| --- | ---: | ---: | --- |
| `run_crouched` | 8 | 540 ms | Bucle |
| `jump` | 4 | 410 ms | Carga, impulso, subida y ápice |
| `fall` | 3 | 330 ms | Empieza en el mismo ápice; sostén el último cuadro hasta tocar suelo |
| `land` | 4 | 360 ms | Contacto, compresión y vuelta a guardia |
| `attack` | 6 | 540 ms | Anticipación, arco visual y recuperación |
| `hurt` | 4 | 360 ms | Retroceso y recuperación |
| `death` | 5 | 1060 ms | Caída; conserva el último cuadro, sin bucle |

Aterrizaje, ataque y golpe terminan en la primera pose de `idle_agresivo`. Los GIF individuales se repiten para la galería; los indicadores de bucle del juego están en el manifiesto. Los clips son visuales, sin lógica de colisión.

```sh
pixelai validate goblin-acciones.json --fresh
pixelai render goblin-acciones.json -o goblin-acciones.png --fresh --columns 8 --manifest goblin-acciones-manifest.json
```

El PNG publicado conserva la receta incrustada comprimida. Al regenerarlo puedes obtener el mismo atlas de píxeles con un archivo PNG de distinto tamaño; usa siempre el manifiesto generado junto con su PNG.
