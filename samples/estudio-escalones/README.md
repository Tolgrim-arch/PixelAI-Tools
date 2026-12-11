# Estudio del ritmo del contorno: jade de 44 × 30

La [pieza de jade](jade.json) y su [variante con quiebre](jade-quiebre.json)
usan la misma paleta. En el flanco superior izquierdo de la segunda, un
escalón se alarga y el siguiente se acorta antes de que la curva recupere su
ritmo. Ajusta primero el borde de la máscara; no tapes el quiebre con más
colores ni con otra franja de contorno.

```sh
pixelai workflow preview samples/estudio-escalones/jade.json \
  --against samples/estudio-escalones/jade-quiebre.json \
  --steps top 3 6 24 8 --fresh -o /tmp/jade-escalones.png
pixelai validate samples/estudio-escalones/jade.json --fresh
pixelai render samples/estudio-escalones/jade.json --fresh -o /tmp/jade.png
```

En la hoja, la fila anterior tiene longitudes **1, 1, 2, 6, 1, 6, 7**.
El mapa señala en coral el escalón de 6 píxeles que va entre 2 y 1, y el de
1 píxel entre dos de 6. La fila actual mide **1, 1, 2, 3, 4, 6, 7** y no
tiene esos quiebres. Revisa ambas a 1× antes de decidir qué cambia realmente
la lectura. El mapa se inspira en el método de escalones de
[Pedro Medeiros](https://saint11.art/pixel_art_articles/article2/).
