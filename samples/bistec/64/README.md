# Bistec · 64×64

Cuatro sprites transparentes: **crudo**, **jugoso**, **a punto** y **bien cocido**. La hoja de sprites es de 256×64, sin separación ni margen exterior. El orden de izquierda a derecha es el mismo de la lista. Todos los sprites usan exactamente la misma silueta y se pueden intercambiar sin mover el anclaje.

Cada receta tiene cuatro capas. La luz viene de arriba a la izquierda. Los grupos de color dibujan el volumen y las vetas, con contorno selectivo y rampas separadas para carne, grasa y costra. El rojo se retira hacia el centro entre jugoso y a punto; la versión bien cocida sustituye el rosado por marrones y añade tostado localizado. No hay AA automático ni tramado global. La comparativa amplía los sprites a 3× con vecino más cercano.

Para reproducir un sprite desde la raíz del repositorio:

```sh
pixelai render samples/bistec/64/jugoso.json -o jugoso.png --fresh
```
