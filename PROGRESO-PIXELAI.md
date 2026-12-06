# Progreso de DotBot en PixelAI

Registro separado del proyecto original. Repositorio de referencia: [PixelAI-Tools](https://github.com/Tolgrim-arch/PixelAI-Tools), versión 0.9.0, [commit c03171a](https://github.com/Tolgrim-arch/PixelAI-Tools/commit/c03171afbab2e6b419b026e0112f1090d3bcf952).

## Verificado

- En Python 3.12 con Pillow 13.0.0: **367 pruebas y 1.520 subtests aprobados**. Se registraron siete avisos de deprecación de `Image.getdata()`: cuatro de pruebas y tres de una misma línea de `pixelai/style_ingest.py`. Revisar compatibilidad con la versión mínima admitida de Pillow antes de migrar a `get_flattened_data()`.
- La CLI generó una isla isométrica PNG desde un JSON nuevo y una gema GIF. Cada exportación resultó idéntica byte por byte al repetirla con la misma entrada.
- Se generó un granjero top-down con caminata e idle en cuatro direcciones: 32 celdas de 32 × 32 px. La revisión del idle conserva los pies y la silueta, con un parpadeo sutil en frente/perfiles y variación de sombreado en la espalda. Los fotogramas de caminata no cambiaron en esa revisión.
- Se reprodujo un problema de exportación: con `auto_pad`, dos fotogramas inicialmente de 8 × 8 px pueden quedar en 8 × 8 y 10 × 10 px si solo uno toca el borde. El spritesheet toma el tamaño inicial y, cuando el primero mide 8 × 8, recorta el segundo sin avisar. Este defecto es distinto de la deformación observada en el idle inicial del granjero.

## Próximos cambios (no implementados)

1. **Margen común por animación.** Aplicar el mismo margen a todos los fotogramas y desplazar sus anclajes por igual. Probar ambos órdenes de fotogramas, los bordes opuestos, PNG/GIF y los metadatos. No alterar exportaciones que no necesiten margen.
2. **Contorno solo exterior opcional.** Distinguir la transparencia conectada al borde de los huecos cerrados, sin modificar los resultados existentes por defecto.
3. **Máscara compartida de silueta.** Separar la detección del contorno de su color y unificar el cálculo entre 2D, stack y SDF. Añadir comparativas para alfa parcial, sombras, diagonales y huecos de 1 px, manteniendo inicialmente los umbrales de cada flujo.

## Alcance del respaldo

Esta rama de PixelBot contiene una copia de los 429 archivos del commit `c03171a` de PixelAI-Tools, además de este registro. No se importaron las demás ramas ni el historial de commits de PixelAI-Tools. El repositorio original no se modificó.
