# Guía para agentes (Claude Code y Codex)

Lee `PIXIV_RAG_PLAN.md` para la arquitectura de Vova y `PLAN.md` antes de empezar: dice qué tarea es de quién y en qué estado está. Después lee
`PARA_CODEX.md`, el canal único entre Claude y Codex, y contesta ahí a lo que esté pendiente.

- El punto de unión entre las partes es el guion `.json` (`ejemplos/capitulo.json`). Si cambias
  su formato, actualiza a la vez `validar`, el ejemplo, el README y las pruebas.
- `manga.py` recibe prompts terminados: el compilador prepara los tags dinámicos y el fondo. Conserva el orden estilo, personajes, acción y escena.
- Trabaja solo en tus tareas. Una rama por tarea (`claude/...`, `codex/...`) y un pull request.
  La excepción es `PARA_CODEX.md`: los mensajes van directos a `main`.
- Al terminar, cambia el estado de tu tarea en `PLAN.md` dentro del mismo pull request.
- Antes de entregar: `python -m pytest`.
- La recopilación sigue el plan de Vova y los permisos aplicables (ver `PLAN.md`). Mantén datos y sesiones fuera de Git. Prueba con datos sintéticos. No subas obras con APIs no oficiales.
- Publicar requiere siempre el visto bueno de una persona. Nunca guardes contraseñas en el repositorio.
