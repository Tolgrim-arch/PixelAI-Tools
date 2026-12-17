# Manzana roja · sprite stack

![Manzana roja a 1× y 3× sobre fondos claros y oscuros](vista.png)

**22 capas de 22×22**, de abajo arriba, en una tira PNG transparente. El tramado Bayer 2×2 tiene fase fija en el volumen y mezcla solo dos transiciones de sombra. Los reflejos quedan lisos. El contorno externo, de un píxel nativo, sigue rampas distintas para la manzana, el tallo y la hoja; no cambia la silueta ni pinta el interior.

- [Capas editables](capas.png)
- [Hoja de 16 direcciones](16-angulos.png) y [metadatos](16-angulos.json): celdas de 40×45, fila por fila.
- [Giro de 32 cuadros](giro.gif)

Desde la raíz del repositorio, con PixelAI-Tools instalado:

```sh
PYTHONPATH=. python samples/manzana-stack/build.py
pixelai stack qa samples/manzana-stack/capas.png --slices 22 --strict
```

El script usa el renderizador de stacks de PixelAI y exporta el GIF con una paleta exacta compartida. El estilo de contorno es propio de esta receta, no cambia el estilo por defecto de la CLI.
