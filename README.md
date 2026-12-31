# Pixiv Analytics y Manga RAG

El [plan de Vova](PIXIV_RAG_PLAN.md) define la arquitectura. Consulta
[PLAN.md](PLAN.md) para el estado y las responsabilidades.

## Probar una página sin GPU, credenciales ni modelos

Desde la raíz, con Python 3.10 o posterior y una carpeta de destino vacía para el paquete:

```bash
python -m pip install -r requirements.txt
python compilar.py ejemplos/beat_sheet.json
python manga.py salida/capitulo.json
python publicar.py salida/capitulo.json
```

La maqueta usa texto en lugar del dibujo. Para generar imágenes sigue
[GUIA_DIBUJO.md](GUIA_DIBUJO.md) con el guion compilado.
El ejemplo incluye una ficha global (`story_bible`) y páginas (`beat_sheet`).
Cada viñeta conserva sus personajes y textos. El primer `scene_state` fija
lugar e iluminación incluso al pasar de página. Para cambiarlos usa
`scene_cut: true` junto a un nuevo estado. Reserva `dynamic_tags` para la
acción y el encuadre. El compilador mantiene los tags de escena, aunque la
continuidad de las imágenes aún requiere revisión.

## Análisis WD14 y referencias por página

En un entorno aparte instala `python -m pip install -r requirements-rag.txt`.
Con un corpus autorizado en `data/r18_manga/mangas.json` ejecuta desde la raíz:

```bash
python analyze_wd14.py --data-dir data/r18_manga
```

Usa el manifiesto de Vova con rutas locales `pNNN.ext`, identificadores de obra y autor,
título, rango y número total de páginas. WD14 SwinV2 v3 descarga pesos al primer uso.
La fila i de `page_features.parquet` corresponde al vector i de
`page_embeddings.npy` y `page_tag_probs.npy`. Regenera los tres juntos.
La portada p0 queda fuera del ritmo y la búsqueda. La primera página de historia
vale 0 y la última 1, con 0 para historias de una sola página. Los recortes
incompletos conservan su posición original. La audiencia indica el ranking de origen.

`references_w1.json`, `references_w2.json` y `references_w3.json` guardan índices
de filas para páginas individuales y secuencias contiguas. Se excluyen la misma obra
y autor. El prototipo usa similitud coseno en [0, 0.95), hasta cinco vecinos y
MMR con peso 0.75. Son parámetros iniciales. W=2 y W=3 sirven para análisis,
sin selección automática de la secuencia del capítulo.

Para usar un vecino W=1, añade al nivel raíz del ejemplo `"scenario_donor_id": 101`
y en una viñeta `"visual_beat": {"query_page": 1, "manga_id": 202, "page_idx": 3}`.
Sustituye los números por los identificadores y páginas de un par recuperado.
Ejecuta `python compilar.py mi_plan.json --data-dir data/r18_manga`.
Solo se importan poses, encuadres y expresiones de la lista de `compilar.py`,
con dos usos como máximo por manga y capítulo. Escribe los diálogos originales en
`textos`. La revisión humana de similitud y permisos sigue siendo necesaria.

## Renderizar un guion existente

Recibe prompts ya terminados (por ejemplo, tags de WD14 Tagger), dibuja cada viñeta con tu
generador de imágenes y monta las páginas con bocadillos, en orden de lectura japonés.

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

Para incluir el análisis simulado en la suite, instala primero
`python -m pip install numpy pandas pyarrow`. Sin ellas se omiten los casos correspondientes.

## Pruebas

`pip install pytest && python -m pytest`
