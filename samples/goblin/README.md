# Goblin malvado · 32×32

Sprite estático para plataformas 2D, de perfil hacia la derecha. Fondo transparente y cinco capas editables: pierna lejana, cuerpo y pierna cercana, cuchilla, brazo y agarre, y cabeza. La oreja, la nariz y la cuchilla quedan separadas en la silueta. La pose apoya los pies en la fila 29 (origen arriba a la izquierda). La vista ampliada conserva los píxeles con vecino más cercano.

```sh
pixelai validate samples/goblin/goblin.json --fresh
pixelai render samples/goblin/goblin.json -o goblin.png --fresh
```

- **V2** (`goblin-v2.json`): redibujo de la cuchilla de fantasía con punta angular, una muesca y un reflejo interrumpido. No cambia la pose ni el cuerpo.
- **Salvaje** (`goblin-salvaje.json`): torso, brazos y pies descubiertos, con un único taparrabos. Mantiene la cara de perfil, la altura de apoyo y la cuchilla de V2.
- **Silueta angulosa** (`goblin-flaco.json`): redibujo entero a 32×32. Torso estrecho, codos y rodillas marcados, aire entre las piernas y daga delgada de piedra mate. Conserva el perfil hacia la derecha, el taparrabos y el apoyo en la fila 29.
