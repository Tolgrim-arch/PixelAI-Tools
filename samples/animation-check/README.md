# Detector de fallos de animación · prueba visual

El GIF es una **copia de prueba** del goblin con defectos introducidos a propósito. No sustituye ninguna animación de juego.

![Informe de cuadros del detector de animación](reporte.png)

```sh
pixelai animation-check samples/animation-check/goblin-fallos.gif --json --sheet /tmp/reporte.png
```

El comando devuelve código 1 porque encuentra un cuadro vacío. También marca los avisos de borde, píxel suelto, color, silueta y tiempo. Consulta el [informe JSON](reporte.json) para ver las mediciones. La [guía completa](../../docs/animation-check.md) explica cómo usar el detector en tus propias animaciones.
