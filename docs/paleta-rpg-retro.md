# Rangos de combate · retro_rpg24

Paleta integrada para personajes de RPG de perfil con tres rellenos
planos y contorno negro por sprite. Usa colores planos, sin sombras ni
suavizado, cuando el estilo pida un límite de cuatro colores.

```sh
pixelai palette search retro_rpg24 --json
pixelai render personaje.json -o personaje.png
```

`retro_rpg24` es una paleta integrada. Los 24 colores se calibraron con
muestras del interior de manchas visibles de una lámina JPEG de referencia.
Son valores representativos, no una recuperación exacta de los colores
originales. Se excluyeron el tablero del fondo y los bordes de compresión.
La tinta se fijó a negro puro por diseño. La lámina de referencia no se distribuye.

| Rango | Rellenos de la paleta |
|---|---|
| Campesino | `cream`, `leaf`, `ochre` |
| Escudero | `cream`, `teal`, `orange` |
| Soldado | `cream`, `sky`, `blue` |
| Guerrero | `cream`, `gray`, `vermilion` |
| Caballero | `yellow`, `ice`, `violet` |
| Comandante | `cream`, `white`, `berry` |

Pon `"palette": "retro_rpg24"` en la receta. Para recolorear por material, conserva `rows`, `ink` y la transparencia,
y cambia los nombres de relleno en `ops[].colors`, no los píxeles. Revisa
cada celda a 1× en fondo claro y oscuro: el arma, la cara y el equipo
deben distinguirse con tres rellenos. El límite del atlas cuenta todos los
colores que usa la hoja; el límite de cuatro se verifica por celda.
