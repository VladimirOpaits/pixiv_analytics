# De prompts a manga

Recibe prompts ya terminados (por ejemplo, tags de WD14 Tagger), dibuja cada viñeta con tu
generador de imágenes y monta las páginas con bocadillos, en orden de lectura japonés.

## Uso

```
pip install -r requirements.txt
python manga.py ejemplos/capitulo.json                     # prueba de maquetación, sin GPU
python manga.py capitulo.json --motor comfyui --modelo TU_MODELO.safetensors
python manga.py capitulo.json --motor a1111                # WebUI arrancado con --api
```

Las páginas quedan en `salida/`. Si se corta a medias, repite el comando: las viñetas ya
dibujadas se reutilizan. Para redibujar una, cambia su `semilla`.

Después, `python publicar.py capitulo.json` crea en `salida/publicar/` las páginas numeradas, un
PDF, un CBZ y una ficha con título, etiquetas y lista de comprobación. No sube nada.

## Entrada

- `.txt`: un prompt por párrafo, separados por una línea en blanco. Cinco viñetas por página.
- `.json`: control completo. Mira `ejemplos/capitulo.json`.
  - `personajes`: tags fijos que se añaden cada vez que aparece ese personaje.
  - `filas`: viñetas por fila, por ejemplo `[1, 2, 1]`.
  - `textos`: `tipo` es `dialogo`, `pensamiento` o `narracion`; `posicion` es `arriba-derecha`,
    `centro`, `abajo-izquierda`, etc.
  - `publicacion`: título, descripción, etiquetas y edad; solo lo usa `publicar.py`.
  - `semilla`: opcional, general o por viñeta.

Con `--flujo` puedes usar tu propio flujo de ComfyUI (exportado en formato API). Pon en él
`%prompt%`, `%negativo%`, `%ancho%`, `%alto%` y `%semilla%` donde corresponda.

## Pruebas

`pip install pytest && python -m pytest`

## Control de calidad opcional

Después de dibujar las viñetas con un generador real, ejecuta desde la raíz del proyecto

    python -m pip install -r requirements-calidad.txt
    python calidad.py --indice salida/indice.json --umbral 0.35

La primera ejecución descarga los pesos ONNX y el vocabulario de
SmilingWolf/wd-swinv2-tagger-v3, el modelo predeterminado de wd14_tagger.py.
Puedes elegir otro modelo WD14 compatible con --modelo. El análisis se ejecuta en CPU
y evalúa etiquetas generales y de personajes con el mismo umbral inclusivo.
Muestra las ausencias y sugiere revisar para redibujo si falta más del 30 % de
las etiquetas únicas evaluables. Excluye del cálculo los tags desconocidos y
los indicadores de calidad definidos en calidad.py. Revisa las sugerencias antes
de cambiar semillas. No modifica el guion ni las imágenes.

El código de salida es 0 al completar la revisión, 1 si alguna entrada falla
y 2 si el índice o el modelo no se pueden cargar.
