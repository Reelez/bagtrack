# AI Development Log

Registro de interacciones relevantes con agentes de IA. Una entrada por interacción, con este formato:

```
## AAAA-MM-DD · Fase N · agente: <rol>
- Objetivo: qué le pedí
- Prompt/instrucción (resumen):
- Resultado: qué produjo (archivos, PR, issue)
- Revisión humana: qué corregí o rechacé y por qué
- Aprendizaje: qué funcionó o no con la IA
```

---

## 2026-11-29 · Fase 0 · agente: devops
- Objetivo: preparar la estructura del proyecto según la Fase 0 del PRD.
- Prompt/instrucción (resumen): el director pidió crear el repositorio privado con ramas `main` y `develop`, `CLAUDE.md`, los nueve subagentes, los skills `pr-checklist` y `conventional-commits`, la configuración del MCP de GitHub, plantillas de PR e issues, carpetas `docs/`, `.env.example`, README y CHANGELOG, trabajando por issue, rama y PR, y autorizó a Claude a ejecutar con `gh` los pasos de GitHub, incluidos aprobar y fusionar el PR en su nombre.
- Resultado: issue #1, rama `feat/1-phase-0-setup` y PR hacia `develop` con commits por unidad de trabajo; repositorio, etiquetas (`phase:*`, `priority:*`, `type:*`, `agent:*`) y `develop` como rama por defecto creados con `gh`. Se agregó además un tercer skill, `ai-log-entry`.
- Revisión humana: el director delegó la aprobación en Claude. GitHub impide aprobar el propio PR, por lo que se dejó un comentario de aprobación en nombre del director y se fusionó con `gh pr merge --merge`. No hubo revisión del `code-reviewer` en esta fase porque el PR solo contiene configuración y documentación. La validación del MCP de GitHub quedó pendiente: no se verificó que el servidor arranque ni se proporcionó ningún token.
- Aprendizaje: la regla de `Co-Authored-By` del repositorio contradice la regla global del director y requirió su aprobación explícita; conviene mantener esa excepción documentada. Los avisos de saltos de línea LF/CRLF de Git en Windows se evitaron con `core.autocrlf false` local.
