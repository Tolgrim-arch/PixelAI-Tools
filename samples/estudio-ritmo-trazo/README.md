# Pluma: ritmo del trazo, no solo de la silueta

Esta pluma de 38×24 se construye con trazos de un píxel. En el arco dorado de
la primera versión, una carrera horizontal de seis píxeles va seguida de
un solo píxel: a 1× se nota un tirón. La segunda mueve solo tres píxeles de
ese arco a la fila inferior, dejando carreras de tres y cuatro. La punta
marcada con `keep` no se mueve, ni se engrosa o suaviza el trazo.

Desde la raíz, con una ruta de salida nueva:

```sh
pixelai workflow preview samples/estudio-ritmo-trazo/pluma.json \
  --against samples/estudio-ritmo-trazo/pluma-tirones.json \
  --stroke-steps --fresh -o revision-pluma.png
```

Mira **1X Dark** y **1X Light** antes de ampliar. En **4X Stroke Steps**,
el coral marca los dos escalones para revisar y el dorado señala la punta
protegida. El JSON localiza el escalón largo de `[8,16]` a `[13,16]`,
con marcador en `[10,16]`, y el corto en `[14,15]`. En la segunda fila no
hay avisos. El detector no modifica ni aprueba ninguna de las dos recetas.

Edita los puntos del trazo inferior para ensayar otro ritmo. Conserva el
mismo anclaje y marca `keep` solo donde el quiebre sea deliberado, no para
silenciar irregularidades de una curva suave.
