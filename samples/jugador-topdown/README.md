# Jugador humano top-down · 16×32

Pose base de frente, mirando al sur, en vista top-down de tres cuartos. El PNG tiene fondo transparente y el JSON conserva cuatro capas editables: pantalón y botas, chaqueta y manos, pañuelo y bolsillo, y cabeza y cabello. El dibujo usa masas de color limpias y luz superior izquierda, sin suavizado ni tramado. El anclaje de suelo es **(8, 31)**, justo debajo de la fila visible de los pies.

```sh
pixelai validate samples/jugador-topdown/jugador-frente.json --fresh
pixelai render samples/jugador-topdown/jugador-frente.json -o jugador-frente.png --fresh
```
