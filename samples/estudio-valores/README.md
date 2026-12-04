# Lineart que se lee en el escenario

Las dos runas tienen el mismo trazo Pixel Perfect de un píxel y los mismos
30 píxeles ocupados. Solo cambia la tinta. Sobre el fondo oscuro de revisión,
ambas se reconocen. En el muro, el naranja de la primera y el violeta de la
piedra principal comparten el mismo gris sRGB, `#626262`: en la vista de
valores se pierde buena parte del dibujo aunque sigan siendo tonos distintos.

La segunda conserva la geometría. Aclara el trazo y reserva el brillo más
alto para la punta superior y el centro. Al comparar a 1×, el símbolo se
distingue sin engrosar las líneas ni añadir un halo. Las juntas del muro
siguen siendo visibles, pero ya no compiten por la atención.

Desde la raíz del repositorio, con rutas de salida nuevas:

```sh
pixelai render samples/estudio-valores/muro.json -o muro-40x26.png --fresh
pixelai workflow preview samples/estudio-valores/runa.json \
  --against samples/estudio-valores/runa-isoluminante.json \
  --scene muro-40x26.png --at 15 6 --values -o revision-runa.png
```

Lee primero **1X Scene** y **1X Values** en ambas filas; usa **4X Values**
para localizar las partes que se confunden con la piedra. El reporte
`same_silhouette` confirma que no se añadió ni quitó ningún píxel. Puedes
sumar `--mark-changes` si necesitas saber dónde cambió la tinta. La vista en
gris es una prueba de lectura, no una regla que invalide el contraste de tono
ni una aprobación automática.
