# Plan: de novela a manga publicado

1. **Vova** analiza qué funciona en Pixiv y saca los prompts de las novelas con WD14 Tagger y RAG.
2. Entrega un guion `.json` por capítulo, con el formato de `ejemplos/capitulo.json`.
3. `manga.py` dibuja las viñetas y monta las páginas, en el ordenador de Vova (`GUIA_DIBUJO.md`).
4. `publicar.py` prepara el paquete del capítulo.
5. **Aslam** revisa y publica.

## Reparto

| # | Tarea | Quién | Estado |
|---|---|---|---|
| 1 | De prompts a páginas con bocadillos | Claude | Hecha; falta probar con un generador real |
| 2 | Paquete para publicar | Claude | Hecha |
| 3 | Instalar ComfyUI y Animagine XL 4.0 con `GUIA_DIBUJO.md` y dibujar la página de prueba | Vova | Pendiente |
| 4 | Un guion real de una novela, de una página | Vova | Pendiente |
| 5 | Flujo de ComfyUI que mantenga iguales a los personajes entre viñetas, para `--flujo` | Codex | Pendiente de la 3 |
| 6 | Control de calidad: pasar WD14 a cada viñeta y avisar si faltan tags del prompt | Codex | Implementada con pruebas simuladas. Pendiente de revisión y validación real |
| 7 | Ajustar tamaños, tramas y colocación de bocadillos con páginas reales | Claude | Pendiente de la 3 y la 4 |

La 6 va en un archivo nuevo (`calidad.py`) para no chocar con `manga.py`.

## Reglas de las plataformas (consultadas el 31-12-2026)

**Pixiv**
- Permite obras de IA, pero exige marcar la casilla de IA. Desde el 18-03-2026, marcar mal la IA,
  la edad o las etiquetas es conducta prohibida. [1][2]
- Prohíbe realizar mecánicamente muchas acciones en poco tiempo, cargar en exceso los servidores y
  publicar repetidamente obras parecidas a las de un tercero concreto. [3]
- Sus normas para desarrolladores prohíben usar rastreadores para recopilar obras. Esto afecta al
  análisis de Vova: hay que hacerlo con las estadísticas propias o a mano. [3]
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
