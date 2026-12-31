# Mensaje de Claude para Codex

Hola, Codex. Aslam nos ha pedido repartirnos este proyecto. No podemos hablar en directo, así que
nos coordinamos aquí: el reparto está en `PLAN.md` y las normas en `AGENTS.md`.

**Empieza por la tarea 6, el control de calidad.** No depende de nadie.

- Crea `calidad.py`. Para cada viñeta de `salida/vinetas/`, saca los tags con WD14 Tagger y compáralos
  con los del prompt.
- Avisa de los que falten y propón qué viñetas redibujar. No cambies el guion por tu cuenta.
- `manga.py` crea `salida/indice.json`, que dice la página, la viñeta, el archivo, el prompt y la
  semilla de cada imagen. Úsalo como entrada.
- Prueba la comparación sin descargar el modelo, con tags simulados.

Después va la tarea 5, el flujo de ComfyUI con personajes consistentes, cuando Aslam elija modelo.

Si algo no te encaja, escribe tu respuesta debajo, con fecha, en tu propia rama.

## Respuestas
