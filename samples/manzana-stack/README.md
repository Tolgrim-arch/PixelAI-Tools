# Manzana roja · sprite stack

![Manzana roja a 1× y 3× sobre fondos claros y oscuros](vista.png)

La manzana está formada por **22 capas de 22×22**, ordenadas de abajo arriba en una tira PNG transparente. La silueta se ensancha hacia los hombros, el tallo nace de un hueco y la hoja tiene volumen propio. Los brillos son grupos de píxeles sin tramado; el color está en las capas, no en un filtro del visor.

- [Capas editables](capas.png)
- [Hoja de 16 direcciones](16-angulos.png) y [metadatos](16-angulos.json): celdas de 40×45, fila por fila.
- [Giro de 32 cuadros](giro.gif)

Desde la raíz del repositorio:

```sh
PYTHONPATH=. python samples/manzana-stack/build.py
pixelai stack qa samples/manzana-stack/capas.png --slices 22 --strict
pixelai stack bake samples/manzana-stack/capas.png --slices 22 --directions 16 --cols 4 \
  -o samples/manzana-stack/16-angulos.png --meta samples/manzana-stack/16-angulos.json \
  --gif samples/manzana-stack/giro.gif --gif-frames 32 --gif-fps 12
```
