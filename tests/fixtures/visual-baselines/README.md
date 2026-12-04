# Referencias visuales a tamaño nativo

`python -m pytest -q tests/test_visual_baselines.py` vuelve a generar las
muestras con la CLI real y las compara con referencias guardadas mediante
`pixelai visual-check`. Este mismo comando se puede usar para cualquier
PNG estático o GIF: `pixelai visual-check nuevo.gif --against referencia.gif`. La
comparación usa los píxeles decodificados, no la compresión del archivo ni
sus metadatos. Ignora el RGB solo cuando ambos píxeles son invisibles. En
una animación también comprueba el orden de los cuadros, los milisegundos
por cuadro y la repetición del GIF.

| Referencia | Qué protege |
| --- | --- |
| `pluma.png` | El trazo corregido y la punta de la pluma de 38×24. |
| `runa-en-muro.png` | La runa compuesta a (15,6) sobre el muro de 40×26, incluidos los valores que la hacen legible a 1×. |
| `samples/cascada/cascada.gif` | La versión publicada, de 32×36, con ocho cuadros de 90 ms y bucle continuo. |
| `samples/cascada/cascada-preview-4x.gif` | La versión de galería, que debe ser una ampliación entera del GIF nativo, sin cambiar sus tiempos. |

La suite de GitHub ejecuta estas comprobaciones con el resto de las pruebas.
Si falla una comparación, el informe da el cuadro y ejemplos de los píxeles
que cambiaron, con coordenadas desde cero y valores RGBA anterior y nuevo.
Corrige una regresión en el motor: no actualices las referencias para ocultar
el fallo.

Para un cambio artístico deliberado y aprobado, exporta primero a una ruta
nueva, compara con la referencia a 1× y zoom entero, y revisa el bucle si
es animación. Solo entonces actualiza la referencia junto con la receta y
anota por qué cambió.
