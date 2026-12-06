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

En el informe de la primera versión, `suggestions` propone pasar
`[11,16]`, `[12,16]` y `[13,16]` a la fila 15, sin variar sus columnas.
Eso coincide con las dos carreras de la receta corregida: 3 y 4 píxeles.
Suma `--mark-changes` para verificar el área del cambio y mira el resto de
la silueta antes de conservar la edición.

## Ver la propuesta sin editar nada

La receta irregular basta por sí sola. Selecciona la primera sugerencia:

```sh
pixelai workflow preview samples/estudio-ritmo-trazo/pluma-tirones.json   --stroke-option 1 --fresh -o propuesta-pluma.png
```

La hoja añade **1X Original Stroke**, **1X Proposed Stroke** y un mapa
ampliado: el coral muestra dónde estaban los tres píxeles y el cian dónde
quedarían. Las dos vistas a 1× muestran solo el trazo seleccionado con su
tinta original. No se guardan cambios en el JSON, y la simulación no recompone el resto de la pluma.

En esta opción hay un aviso en `[11,15]`: el destino ya tiene tinta violeta
y el movimiento haría contacto lateral con la barba en `[11,14]`. El mapa
lo señala en dorado, y `option_preview.context.warnings` explica ambos
motivos. Puede ser una unión intencional: decide viendo la pluma completa
y compara las dos recetas a 1× antes de conservar el ajuste.

Edita los puntos del trazo inferior para ensayar otro ritmo. Conserva el
mismo anclaje y marca `keep` solo donde el quiebre sea deliberado, no para
silenciar irregularidades de una curva suave.
