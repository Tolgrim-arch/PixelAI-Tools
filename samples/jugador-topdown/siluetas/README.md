# Jugador top-down · 10 siluetas frontales

Exploración de la base humana antes de dibujar cara, pelo, ropa, luces o sombras. Las diez poses son simétricas, de color plano y tienen el mismo lienzo de 16×32 y el ancla de suelo `(8, 30)`. Las formas altas/largas y las compactas exploran distintas proporciones, no distintas direcciones. «Cámara alta» propone más escorzo mediante una cabeza dominante y piernas cortas; el ángulo se definirá al pintar.

![Siluetas 01 a 05 a 4× y 1×](siluetas-01-05.png)
![Siluetas 06 a 10 a 4× y 1×](siluetas-06-10.png)

El [atlas transparente](atlas.png) mide 160×32: diez celdas de 16×32 en orden de 01 a 10, sin separación. Cada opción tiene su propia receta editable.

```sh
pixelai render samples/jugador-topdown/siluetas/silueta-05.json -o silueta-05.png --fresh --qa-strict
```

Son propuestas de pose frontal, no un personaje terminado ni un sistema modular. Elegir primero la forma; después validar el volumen y la lectura top-down antes de añadir piezas intercambiables.
