# PixelBot desde un agente

Un agente puede consultar la interfaz de la versión instalada antes de ejecutar
comandos. El catálogo se genera desde el mismo parser que valida las llamadas:
no es una lista de opciones mantenida por separado.

```sh
pixelai commands --json
pixelai commands workflow --json
pixelai commands workflow preview --json
pixelai commands --recursive --json
```

Para escoger una operación concreta, consulta su ruta en vez de cargar todo
el catálogo. La respuesta incluye `schema_version`, la versión de PixelBot,
la ruta exacta, el uso, las opciones con aliases y valores permitidos, los
argumentos obligatorios, su aridad y los grupos mutuamente excluyentes.
`repeatable` indica opciones acumulables, como repetir `--keep-open X Y`.
`supports_json_flag` significa que el parser registra esa opción; no indica
que todas las operaciones compartan el mismo esquema de salida. Las reglas
de dominio que se comprueban al ejecutar (por ejemplo, `--outline-check`
requiere un borrador en `--against`) se describen en la ayuda y en las guías.

## Errores y archivos

Las respuestas correctas del catálogo se emiten como JSON en stdout. Una
llamada con `--json` y argumentos inválidos devuelve un JSON en stderr con
`error_code: "invalid_arguments"` y código de salida **2**; por ejemplo,
omitir `--output` en una vista previa. Los fallos de una operación que ya
empezó conservan el contrato de ese comando. En particular, una comparación
de contorno puede devolver un informe y una lámina aun cuando falle el
control. No interpretes un PNG escrito como una aprobación.

Usa un arreglo de argumentos en lugar de un comando de shell concatenado.
Prueba el flujo real con una salida nueva:

```sh
pixelai workflow preview samples/manzana/manzana-v5.json --profile item --cue "tallo corto" --fresh --json -o build/revision-agent.png
```

Abre el PNG indicado por `artifact` a 1×. El informe ordena la construcción
del sprite: silueta, contorno exterior e interior cuando corresponde, y
detalles. El [flujo visual](pixel-art-workflow.md) explica cómo revisar cada
etapa.

## Prueba del ejecutable instalado

Con `pixelai` instalado y en PATH:

```sh
python tests/smoke_agent_cli.py
```

La prueba parte desde un directorio temporal con espacios, descubre el
comando, comprueba un error de sintaxis y genera un PNG real con el motor.
La ejecuta también la matriz de GitHub Actions.

La guía de [CLI-Anything](https://github.com/HKUDS/CLI-Anything/blob/34f519533bc175d2fe287ab8316b0dd99bb9cc43/cli-anything-plugin/HARNESS.md)
sirvió como referencia para las respuestas JSON, la documentación para
agentes y la prueba del ejecutable instalado. PixelBot conserva su flujo
basado en recetas y no necesita instalar un wrapper ni abrir un REPL.
