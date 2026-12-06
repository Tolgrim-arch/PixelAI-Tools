# Cascada de 32 × 36 px

![Bucle de cascada a tamaño nativo](cascada.gif)

Estudio reutilizable de ocho cuadros opacos (90 ms por cuadro). La roca y la
boca de la caída quedan quietas; solo bajan los reflejos y se mueve la espuma.
Así se lee la dirección sin hacer vibrar toda la silueta.

1. **Boca:** bloquea las masas de roca y agua en `ops`. La cresta clara y el
   recodo estrecho dan perspectiva. Evita mover la boca cuando edites el ritmo.
2. **Caída:** en `frames[].ops`, las líneas verticales entre las filas 9 y 26
   descienden un píxel por fase y se repiten cada ocho filas. Los desfases entre
   columnas hacen que la banda se combe en vez de caer como una sola raya.
3. **Espuma:** un grupo claro corta la caída al pie. En la poza, los grupos
   secundarios se separan, se aplanan y oscurecen con colores opacos de la misma
   paleta. No los espejes ni cambies toda la poza de color en cada cuadro.

La división boca, caída y salpicadura parte de
[Water in Motion, de Raymond Schlitter](https://www.slynyrd.com/blog/2018/10/12/pixelblog-10-water-in-motion).
Para adaptar el tamaño, vuelve a dibujar las masas a resolución nativa. No
escales el GIF como atajo. Para cambiar la velocidad sin alterar la dirección,
ajusta `durations_ms` antes de agregar o quitar poses.

Desde la raíz del repositorio:

```sh
pixelai validate samples/cascada/cascada.json
pixelai render samples/cascada/cascada.json --qa-strict --qa-sheet /tmp/cascada-qa.png -o /tmp/cascada.gif
pixelai animation-check /tmp/cascada.gif --profile vfx --strict
pixelai render samples/cascada/cascada.json --gif-scale 4 --qa-strict -o /tmp/cascada-vista.gif
pixelai workflow preview samples/cascada/cascada.json --frame 0 --frame 4 --frame 7 -o /tmp/cascada-revision.png
```

La vista de galería usa `--gif-scale 4`: conserva el ritmo y amplía los píxeles
sin suavizado ni cambios en la receta. Usa el GIF nativo para comprobar defectos
de un solo píxel. Este uso de la escala al exportar sigue la distinción entre
sprite de trabajo y copia de presentación de la
[guía de exportación de Aseprite](https://www.aseprite.org/docs/exporting/).

Reproduce el GIF a 1×. Observa el paso del cuadro 7 al 0: debe seguir cayendo
el agua; si retrocede, corrige la fase del reflejo antes de retocar los colores.
El perfil VFX acepta salpicaduras separadas del cuerpo; la receta mantiene el
alfa binario y no ignora ningún aviso de empalme.
