# Jugador humano top-down · 16×32

Pose base de frente, mirando al sur, en vista top-down de tres cuartos. El PNG tiene fondo transparente y el JSON conserva cuatro capas editables: pantalón y botas, chaqueta y manos, pañuelo y bolsillo, y cabeza y cabello. El dibujo usa masas de color limpias y luz superior izquierda, sin suavizado ni tramado. El anclaje de suelo es **(8, 31)**, justo debajo de la fila visible de los pies.

```sh
pixelai validate samples/jugador-topdown/jugador-frente.json --fresh
pixelai render samples/jugador-topdown/jugador-frente.json -o jugador-frente.png --fresh
```

## Maniquí humano simétrico

Base sin ropa ni cabello, con anatomía simplificada para superponer prendas y accesorios. Vista frontal top-down, con luz cenital frontal. El render es simétrico píxel por píxel sobre el eje central del lienzo de 16×32. Tres capas editables (torso y piernas, brazos y manos, cabeza y rostro), siete colores visibles, alfa binario y anclaje en (8, 31).

```sh
pixelai render samples/jugador-topdown/maniqui-frente.json -o maniqui-frente.png --fresh --qa-strict
```

## Maniquí chibi · rostro por capas

Base de frente a **16×32**, con cabeza más ancha, cuerpo corto y contorno cálido. Las capas **ojos_anime**, **nariz** y **boca** son independientes de la cabeza y del cuerpo. Los iris usan tres claves (`iris_sombra`, `iris`, `iris_luz`); los reflejos y pestañas no cambian al recolorearlos. Las dos variantes solo sustituyen esos tonos.

```sh
pixelai render samples/jugador-topdown/maniqui-chibi.json -o chibi.png --fresh --qa-strict
pixelai render samples/jugador-topdown/maniqui-chibi-jade.json -o chibi-jade.png --qa-strict
pixelai render samples/jugador-topdown/maniqui-chibi-ambar.json -o chibi-ambar.png --qa-strict
```
