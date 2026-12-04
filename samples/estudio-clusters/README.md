# Estudio de grupos de color: roca de 32 × 32

Dos recetas originales con la misma silueta y la misma paleta. La versión
[dispersa](roca-dispersa.json) reparte puntos por varias caras. En la versión
[agrupada](roca.json), esos puntos dejan paso a facetas más legibles: arriba
la luz recorre la arista, y abajo la textura se concentra donde gira el plano.
Se conserva un destello puntual. El recuento baja de **24 a 2 aislados** y
mantiene **15 conexiones solo diagonales** en ambos casos; son señales para
revisar, no una nota de calidad.

```sh
pixelai workflow preview samples/estudio-clusters/roca.json \
  --against samples/estudio-clusters/roca-dispersa.json \
  --clusters --fresh -o /tmp/roca-revision.png
pixelai validate samples/estudio-clusters/roca.json --fresh
pixelai render samples/estudio-clusters/roca.json --fresh -o /tmp/roca.png
```

Mira primero las dos versiones a 1×, después usa el mapa de la derecha para
localizar los puntos. Cuando no haya una mejora visible, no edites el arte
solo para bajar el contador. Consulta las
[técnicas y sus fuentes](../../docs/tecnicas-pixel-art.md).
