# Goblin malvado · 32×32

Sprite estático para plataformas 2D, de perfil hacia la derecha. Fondo transparente y cinco capas editables: pierna lejana, cuerpo y pierna cercana, cuchilla, brazo y agarre, y cabeza. La oreja, la nariz y la cuchilla quedan separadas en la silueta. La pose apoya los pies en la fila 29 (origen arriba a la izquierda). La vista ampliada conserva los píxeles con vecino más cercano.

```sh
pixelai validate samples/goblin/goblin.json --fresh
pixelai render samples/goblin/goblin.json -o goblin.png --fresh
```
