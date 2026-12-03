# Goblin salvaje · animaciones laterales

[Galería del README: los once GIF independientes](../../../README.md#goblin-salvaje--animaciones-2d). Para regenerarlos desde la raíz, con PixelBot instalado: `python samples/goblin/animaciones/exportar_gifs.py`.

El hombro de la pose base se une al pecho con un grupo continuo de tonos verdes en lugar de un contorno oscuro interior. Se mantienen las proporciones, la vista hacia la derecha, el taparrabos y la daga de piedra.

| Clip | Celdas de 32×32 | Hoja | Duración |
| --- | ---: | --- | --- |
| Reposo (`idle`) | 5 | 160×32 | 1,60 s (580, 180, 230, 490 y 120 ms) |
| Caminata (`walk`) | 8 | 256×32 | 0,80 s (120, 100, 100 y 80 ms por medio paso) |

Las dos hojas van de izquierda a derecha, sin márgenes ni separación. Comparten pivote y ancla de suelo **(12, 30)**; la última fila visible de los pies es la 29. La caminata es en el sitio: el motor del juego mueve al personaje. El reposo tranquilo mantiene fijos los pies y dibuja la respiración con una elevación corta del torso, sin desplazar un brillo por el hombro. Los manifiestos incluyen rectángulos, duración y ancla de cada cuadro.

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

Revisión de movimiento: carrera más baja con un apoyo claro y una fase aérea, salto con piernas recogidas, caída que las estira, y aterrizaje que amortigua. El ataque tiene un gesto más amplio y un arco pequeño al borde de la daga; las poses dejan libre la cara. Al recibir un golpe, la cara y el torso retroceden; la muerte sostiene la pose final. El reposo agresivo se conserva sin cambios.
`goblin-acciones.png` es un atlas transparente de **256×160**, con 39 celdas de **32×32** en ocho columnas y el mismo ancla **(12, 30)**. Carga el PNG y su manifiesto juntos. El motor del juego sigue controlando el desplazamiento y la gravedad.

| Clip | Cuadros | Total | Comportamiento |
| --- | ---: | ---: | --- |
| `run_crouched` | 8 | 520 ms | Bucle |
| `jump` | 4 | 390 ms | Carga, impulso, subida y ápice |
| `fall` | 3 | 300 ms | Empieza en el mismo ápice; sostén el último cuadro hasta tocar suelo |
| `land` | 4 | 390 ms | Contacto, compresión y vuelta a guardia |
| `attack` | 8 | 750 ms | Guardia, carga, tajo breve y apoyo bajo antes de volver a guardia |
| `hurt` | 5 | 520 ms | Retroceso, paso atrás, apoyo y recuperación |
| `death` | 7 | 1240 ms | Cede de rodillas, se apoya un instante, cae y queda inmóvil; sin bucle |

Aterrizaje, ataque y golpe terminan en la primera pose de `idle_agresivo`. Los GIF individuales se repiten para la galería; los indicadores de bucle del juego están en el manifiesto. Los clips son visuales, sin lógica de colisión.

```sh
pixelai validate goblin-acciones.json --fresh
pixelai render goblin-acciones.json -o goblin-acciones.png --fresh --columns 8 --manifest goblin-acciones-manifest.json
```

El PNG publicado conserva la receta incrustada comprimida. Al regenerarlo puedes obtener el mismo atlas de píxeles con un archivo PNG de distinto tamaño; usa siempre el manifiesto generado junto con su PNG.


### Muerte alternativa: estallido
`goblin-muerte-estallido.png` es una hoja independiente de **288×32**, con nueve cuadros de **32×32** y un ciclo de **1,32 s**. Comienza en la pose de guardia, se comprime, estalla en un destello verde y abre una sola onda de humo que se deshace en trozos. La daga cae, rebota y queda en el suelo. El clip `death_burst` comparte el anclaje **(12, 30)** y no se repite en el juego. La muerte por caída se conserva en el atlas de acciones. El destello y el humo ahora usan el op reutilizable `pixel_burst`; la daga y las poses se mantienen en la receta del personaje. El GIF aprobado no cambió.

```sh
pixelai render goblin-muerte-estallido.json -o goblin-muerte-estallido.png --fresh --columns 9 --manifest goblin-muerte-estallido-manifest.json
```
