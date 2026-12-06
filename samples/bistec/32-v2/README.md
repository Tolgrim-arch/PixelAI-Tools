# Bistec · 32×32 V2 · referencia de PixelBot Craft

Redibujo de las cuatro cocciones con un lóbulo ancho, un extremo angosto y un canto frontal más grueso. El plano iluminado, el bisel y la cara en sombra están separados por grupos de color para que el volumen se lea a 1×. La luz de arriba a la izquierda se concentra en la grasa y deja el contorno inferior oscuro, sin negro puro ni AA automático.

**Orden de trabajo:** diseñar la silueta asimétrica, bloquear la cara superior y el canto con grupos de valor, aclarar el borde que recibe luz, poner el tono puente dentro de la sombra y dejar la grasa más brillante. Variar el tamaño del centro y los acentos tostados para la cocción, sin redibujar la máscara. Este ejemplo no necesita tramado: conserva la superficie limpia.

Las cuatro recetas usan `craft.pixel_perfect` y `craft.lock_canvas_size`. Las pruebas de PixelBot rehacen cada render y lo comparan píxel por píxel con los PNG aprobados y con su celda en la hoja. Revisa primero la lectura a 1×.

La hoja transparente de 128×32 trae **crudo**, **jugoso**, **a punto** y **bien cocido**, de izquierda a derecha. Comparten la misma máscara alfa. La silueta nueva difiere de la V1, que sigue disponible en `../32/`.

```sh
pixelai validate samples/bistec/32-v2/jugoso.json --fresh
pixelai render samples/bistec/32-v2/jugoso.json -o jugoso.png --fresh
```
