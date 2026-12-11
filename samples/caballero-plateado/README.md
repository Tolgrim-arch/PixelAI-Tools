# Caballero plateado: rig nativo 2D

Sprite lateral de **32×32** con casco de visera y armadura plateada. Las 15 capas se articulan con los mismos **17 huesos** mediante `bone_rig`. PixelBot posa las piezas al renderizar en la cuadrícula nativa; no hay fotogramas pintados de antemano ni PNG base que importar.

| Ataque | Daño | Carrera | Muerte |
| :---: | :---: | :---: | :---: |
| ![El caballero carga y barre con la espada](ataque-4x.gif) | ![La armadura destella y el caballero se tambalea](dano-4x.gif) | ![El caballero corre en el sitio](carrera-4x.gif) | ![El caballero cae de espaldas](muerte-4x.gif) |

Los GIF de muestra se repiten para facilitar la comparación y se ven a **4× sin suavizado**. El atlas del juego conserva los **51 fotogramas de 32×32** y los ocho clips:

- **Bucles:** reposo, guardia, marcha y carrera. Los dos últimos se animan en el sitio; el motor del juego aplica el desplazamiento.
- **Una sola vez:** retroceso, ataque, daño y muerte. El último cuadro de muerte es la pose que debe mantenerse.

## Reproducir el atlas

Desde la raíz de PixelBot, con el CLI instalado:

```sh
python samples/caballero-plateado/build_recipe.py -o build/caballero/recipe.json
pixelai validate build/caballero/recipe.json
pixelai render build/caballero/recipe.json -o build/caballero/atlas.png --manifest build/caballero/manifest.json --qa-strict
pixelai animation-check build/caballero/manifest.json --strict
```

El PNG tiene ocho columnas de celdas de 32×32; el manifiesto da los rectángulos efectivos, los tiempos por fotograma, los clips con sus modos de repetición y el pivote de juego en `[17, 30]`.

Para regenerar la vista de un clip:

```sh
python samples/caballero-plateado/build_recipe.py --clip ataque -o build/caballero/ataque.json
pixelai render build/caballero/ataque.json -o build/caballero/ataque-4x.gif --gif-scale 4 --qa-strict
```

## Editar el rig

En [caballero.json](caballero.json), `parts` contiene las cuadrículas de las piezas, `bones` el esqueleto y `clips` las poses. Cada pose se escribe como `[nombre, milisegundos, huesos, opciones?]`. Un número gira ese hueso en grados; un objeto como `{"a":-8,"dy":1}` añade un desplazamiento en píxeles. Por ejemplo, cambia `casco` para inclinar solo la cabeza, o `codo` para mover también su mano y la espada que lleva. En las poses activas del ataque, `sword_in_front` dibuja el brazo de la espada encima del escudo.

El [generador](build_recipe.py) solo expande los datos compartidos a la receta nativa de PixelBot. Tras editar las poses, vuelve a exportar con `--qa-strict` y revisa las uniones y la silueta a 1×, sobre todo si amplías el alcance de la espada.
