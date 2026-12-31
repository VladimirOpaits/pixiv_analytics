# Pixiv Analytics y Manga RAG

[PIXIV_RAG_PLAN.md](PIXIV_RAG_PLAN.md) es la especificación técnica de Vova.
Este archivo mantiene responsables, dependencias y estado de entrega.
Las propuestas anteriores de PARA_CODEX.md son históricas cuando difieren del plan.

1. Vova prepara el corpus y analiza las páginas con WD14 v3 (SwinV2).
2. Las colecciones previstas son `scenarios`, `dialogues` y `visual_beats`.
   Las referencias visuales por página son el primer prototipo. Las novelas
   y las viñetas con OCR son fuentes adicionales previstas.
3. Story Bible fija personajes y estilo. Beat Sheet organiza las páginas.
   Panel Director define encuadres, acciones, cortes y diálogos originales.
   Por ahora Vova prepara esos datos en JSON. El compilador determinista
   produce el guion para `manga.py` y mantiene el estado de escena entre cortes.
4. Vova renderiza con ComfyUI (GUIA_DIBUJO.md). Tras revisar las viñetas,
   `publicar.py` prepara el paquete y Aslam revisa y publica.

## Reparto

| # | Tarea | Quién | Estado |
|---|---|---|---|
| 1 | De prompts a páginas con bocadillos | Claude | Hecha; falta probar con un generador real |
| 2 | Paquete para publicar | Claude | Hecha |
| 3 | Instalar ComfyUI y Animagine XL 4.0 con `GUIA_DIBUJO.md` y dibujar la página de prueba | Vova | Pendiente |
| 4 | Una página real con Story Bible y Beat Sheet | Vova | Pendiente |
| 5 | Flujo de ComfyUI que mantenga iguales a los personajes entre viñetas, para `--flujo` | Codex | Pendiente de la 3 |
| 6 | Control de calidad: pasar WD14 a cada viñeta y avisar si faltan tags del prompt | Codex | En curso |
| 7 | Ajustar tamaños, tramas y colocación de bocadillos con páginas reales | Claude | Pendiente de la 3 y la 4 |
| 8 | PageUnit, búsqueda por ventanas y compilador con estado de escena | Codex | Prototipo probado con datos simulados |
| 9 | Corpus de más de 100 obras, taxonomía estática y dinámica y validación del piloto | Vova | Pendiente |
| 10 | Segmentación de viñetas, OCR y vinculación de diálogos | Por asignar | Pendiente |
| 11 | Colecciones narrativas y de diálogos, búsqueda de transiciones con beam search y crítica de secuencias | Por asignar | Pendiente |

La tarea 6 se desarrolla por separado en el PR #2. La 8 funciona sin ese PR.

## Reglas de las plataformas (consultadas el 31-12-2026)

**Pixiv**
- Permite obras de IA, pero exige marcar la casilla de IA. Desde el 18-03-2026, marcar mal la IA,
  la edad o las etiquetas es conducta prohibida. [1][2]
- Prohíbe realizar mecánicamente muchas acciones en poco tiempo, cargar en exceso los servidores y
  publicar repetidamente obras parecidas a las de un tercero concreto. [3]
- Antes de usar el recolector de Vova, verifica los permisos sobre las obras y el método de
  acceso permitido por la plataforma [3]. Una sesión iniciada por sí sola no acredita esos permisos.
  Se puede ejecutar el análisis sobre un corpus local autorizado.
- No encontramos una API oficial para subir obras; las librerías que existen no son oficiales. Por
  eso el último clic lo da una persona.

**Dónde cobrar** [2][4]
- No sirven para obras de IA: pixivFANBOX, Pixiv Requests, Skeb, Ci-en y casi todo Fantia.
- Las aceptan con condiciones: BOOTH (puede ocultar tiendas con obras repetitivas), DLsite (hay que
  declararlo; máximo 3 obras de IA al mes) y Amazon KDP (hay que declararlo).

Las reglas marcadas con [1], [2] y [4] salen de artículos que resumen los textos oficiales. Leed el
texto oficial de cada sitio antes de vender.

[1]: https://aiteller.jp/blog/news-pixiv-ai-guideline-2026
[2]: https://note.com/hiyokomaru1/n/ncb43a863aaf3
[3]: https://policies.pixiv.net/en.html
[4]: https://aiteller.jp/blog/ai-sakuhin-hanbai-platform
