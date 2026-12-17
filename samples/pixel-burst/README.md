# Estallido de píxeles

Este cristal usa el mismo dibujo del destello, nube, onda y disipación que el goblin, con otros colores. Los seis cuadros del efecto no incluyen al goblin ni a su daga.

![Cristal con estallido violeta](cristal.gif)

```sh
pixelai guide --op pixel_burst
pixelai render samples/pixel-burst/cristal.json -o cristal.gif --fresh --gif-scale 4
```

Añade `{"op":"pixel_burst","x":20,"y":20,"start":1}` a los `ops` de tu propia animación. El efecto usa seis cuadros y empieza en el cuadro 1 (se cuenta desde 0). Deja suficientes cuadros en `frames` o `frame_count` para que termine. Para un cuadro suelto, reemplaza `start` por `age` (0–5). Puedes ajustar el tamaño con `scale` (entero, 1–8) y los tonos con `colors`. Los huecos no borran lo que hay debajo.
