# PixelBot desde un agente

## Un sprite desde un pedido

```sh
pixelai new "poción roja" -o pocion/
pixelai check pocion/spec.json
```

`new` escribe la receta y dice la ruta: `item` (ítem de inventario editable por
partes), `preset` (hay un generador) o `draw` (describes el sujeto por partes y
el motor lo sombrea; ver [shading.md](shading.md)). `check` valida, exporta y crea `review.png` para mirarlo.
Detalle en [agent-quickstart.md](agent-quickstart.md). Todos los comandos
aceptan `--json`.

Un personaje con todas sus acciones (reposo, caminar, correr, saltar, atacar, daño y derrota), con una fila por acción, tiempos y recursos de Godot:

```sh
pixelai new "caballero azul" -o heroe/
pixelai act heroe/spec.json                 # heroe/acts/: sheet.png, sheet.json, sheet.tres, un GIF por acción y film.png
pixelai act heroe/spec.json --views all     # lo mismo de frente, de espaldas y hacia los dos lados, para un mapa visto desde arriba
pixelai judge heroe/acts/                   # antes y después de cambiar una pose
```

`film.png` es la imagen que se abre para juzgar: cada cuadro con sus milisegundos y su silueta. Las reglas y sus fuentes están en
[characters-and-motion.md](characters-and-motion.md), y las de los personajes que giran en
[characters-in-four-directions.md](characters-in-four-directions.md). También sirven los pedidos con palabras: `"mago de espaldas"`, `"caballero en cuatro direcciones"`.

## Instalar las instrucciones del agente

Comprueba primero el entorno y previsualiza qué instalar:

```sh
pixelai doctor --json
pixelai install codex --project . --dry-run --json
pixelai install codex --project . --json
pixelai doctor --agent codex --project . --json
```

Usa `codex` (.agents/skills), `claude` (.claude/skills), `antigravity` (.agent/skills),
`gemini` (.gemini/skills) o `cursor` (.cursor/rules). Omite `--project` para
instalar en tu perfil o elige la carpeta de la skill con `--target`. El rig se
instala como carpeta hermana salvo en Cursor.

La vista previa enumera archivos que faltan, actualizaciones y conflictos.
Un registro local permite actualizar las copias sin cambios. Si alguien
modificó una guía o la instalación es anterior al registro, compara las
diferencias antes de usar `--force`. Los archivos ajenos quedan intactos.
Repite `doctor` después de instalar y recarga el agente para que vea la skill.

La instalación incluye `SKILL.md`, las guías enlazadas, los playbooks
especializados, los roles y el hook de inspección. Los wheels incluyen esos
recursos, así que el comando también funciona fuera del checkout del proyecto.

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

Las respuestas correctas del catálogo se emiten como JSON en stdout. El
catálogo incluye el contrato de salida y los códigos de retorno para que el
agente no tenga que inferirlos desde texto. Una llamada con `--json` y
argumentos inválidos devuelve un JSON en stderr con
`error_code: "invalid_arguments"` y código de salida **2**; por ejemplo,
omitir `--output` en una vista previa. Los fallos de una operación que ya
empezó conservan el contrato de ese comando. En particular, una comparación
de contorno puede devolver un informe y una lámina aun cuando falle el
control. No interpretes un PNG escrito como una aprobación.

## Planes reproducibles

Para encadenar operaciones, guarda una lista de argumentos en un archivo JSON.
Cada paso se valida con el mismo parser que ejecuta PixelAI:

```json
{
  "schema_version": 1,
  "steps": [
    {"id": "catalog", "args": ["commands", "--json"]},
    {"id": "render", "args": ["render", "spec.json", "-o", "out.png", "--json"]}
  ]
}
```

Valida el plan sin invocar comandos ni crear archivos:

```sh
pixelai pipeline plan.json --dry-run --protect-existing --json
```

Después ejecútalo y revisa `steps[*].ok`, `steps[*].exit_code` y
`steps[*].result`. El ejecutor se detiene en el primer fallo, salvo que se
indique `--continue-on-error`. Cada ejecución guarda un diario atómico en
`plan.json.run.json` por defecto; usa `--state ruta.json` para elegir otro.
Si el proceso se interrumpe o un paso falla, `--resume` salta solo los pasos
registrados como exitosos y vuelve a ejecutar los demás. El diario está ligado
a una huella del plan: si cambian los argumentos, PixelAI rechaza reutilizarlo.
Un paso que se interrumpió mientras corría puede haber dejado archivos
parciales; revisa o elimina esos artefactos antes de reanudarlo.
`--protect-existing` también permite detectar durante la validación las rutas
de salida conocidas que ya existen y bloquea el pipeline completo antes de
ejecutar su primer paso.

```sh
pixelai pipeline plan.json --resume --json
```

Usa un arreglo de argumentos en lugar de un comando de shell concatenado.
Prueba el flujo real con una salida nueva:

```sh
pixelai workflow preview samples/manzana/manzana-v5.json --profile item --cue "tallo corto" --fresh --json -o build/revision-agent.png
```

Abre el PNG indicado por `artifact` a 1×. El informe ordena la construcción
del sprite: silueta, contorno exterior e interior cuando corresponde, y
detalles. El [flujo visual](pixel-art-workflow.md) explica cómo revisar cada
etapa.

## Entregar una revisión a otro agente

Para conservar la lámina y su informe juntos, usa `--bundle` **en lugar de**
`-o` y elige un directorio nuevo:

```sh
pixelai workflow preview samples/revision-de-fallos/llave-contorno.json --against samples/revision-de-fallos/llave-silueta.json --outline-check --keep-open 5 6 --keep-open 14 10 --profile item --mark-changes --bundle build/llave-revision --json
pixelai workflow verify-preview build/llave-revision --json
```

`review.png` es la lámina; `report.json` guarda los cuadros, mapas y avisos
de esa revisión, más el tamaño y SHA-256 del PNG. El informe usa nombres
relativos, así que puedes mover la carpeta completa y verificarla sin las
recetas originales. No incluye la receta, el historial de comandos ni una
copia de los insumos. Si la vista contiene una referencia privada, la lámina
también: revisa su audiencia antes de compartirla.

`verify-preview` verifica que el PNG coincida con el informe. No autentica
al autor ni concede aprobación artística. Si falla el control de contorno,
se guarda igualmente la lámina con un código de salida no cero; puedes
verificar la integridad de ese paquete sin convertir el fallo en aprobado.

## Prueba del ejecutable instalado

Con `pixelai` instalado y en PATH:

```sh
python tests/smoke_agent_cli.py
```

La prueba parte desde un directorio temporal con espacios, descubre el
comando, comprueba un error de sintaxis, genera un PNG real con el motor y verifica un paquete después de moverlo.
La ejecuta también la matriz de GitHub Actions.

La guía de [CLI-Anything](https://github.com/HKUDS/CLI-Anything/blob/34f519533bc175d2fe287ab8316b0dd99bb9cc43/cli-anything-plugin/HARNESS.md)
sirvió como referencia para las respuestas JSON, la documentación para
agentes, los paquetes portátiles de revisión y la prueba del ejecutable instalado. PixelBot conserva su flujo
basado en recetas y no necesita instalar un wrapper ni abrir un REPL.
