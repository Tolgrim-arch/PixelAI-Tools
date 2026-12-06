# Bistec jugoso · estudio de contorno selectivo

La [V2 original](../32-v2/) sigue intacta. Esta variante de 32×32 conserva
exactamente su máscara y no reemplaza las cuatro cocciones existentes.

El borde irregular de V2 salía del espacio entre dos polígonos dibujados por
separado. Para corregirlo, la forma base ahora es un solo plano de color. Sobre
ella se colocan los planos de carne, grasa y sombra, sin usar otra forma casi
idéntica para simular el contorno. La capa final pinta la tinta solo en
píxeles de borde seleccionados del lado inferior y derecho. Una capa de
transición enlaza el borde miel de la parte iluminada con los marrones y la
penumbra de los giros, sin tocar píxeles interiores ni ensanchar la silueta.
Al usar `lineless`, el motor no agrega una segunda pasada.

```sh
pixelai validate samples/bistec/estudio-borde/jugoso.json --fresh
pixelai render samples/bistec/estudio-borde/jugoso.json --fresh -o jugoso.png
pixelai workflow preview samples/bistec/estudio-borde/jugoso.json --against samples/bistec/32-v2/jugoso.json --fresh -o revision-borde.png
```

La prueba verifica la máscara exacta y que cada píxel de tinta oscura toque
transparencia por un lado. No supone que todo borde manual deba ser de un píxel
ni puede detectar cualquier doble línea de otro color. La revisión visual sigue
siendo necesaria.
