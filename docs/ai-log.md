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

## 2026-12-05 · Fase 1 · agente: product-analyst
- Objetivo: convertir el PRD en especificaciones, mapa de temas aplicados y backlog de issues (Fase 1).
- Prompt/instrucción (resumen): el director pidió, por medio del orquestador, crear `outcome.md`, `business-rules.md` (BR-01 a BR-10 tal como las define el PRD), `acceptance-criteria.md` (CA-01 a CA-08 en formato Dado/Cuando/Entonces con trazabilidad a RF y BR) y `temas-aplicados.md` con el mapa de 16 laboratorios, y crear un issue por RF más las tareas de infraestructura, calidad, despliegue y cierre del plan por fases, sin duplicar los issues #1 y #3.
- Resultado: rama `feat/3-phase-1-discovery` con tres documentos de `docs/specs/` más `temas-aplicados.md`; 29 issues de GitHub (#4 a #32) etiquetados por fase, prioridad, tipo y agente, uno por RF-01 a RF-11 y 18 de infraestructura, pruebas, CI/CD, despliegue y cierre. Se marcaron como no aplicados los temas que el producto no usa (chat, web builder, IA local, RAG, agente cloud, n8n, JEV vs LLM) y como parcial el de prompt injection.
- Revisión humana: el director aprobó la Fase 1 en el chat el 2026-12-05 ("ok"); la aprobación y el merge los ejecutó Claude con la cuenta del director. Puntos aún sin decidir explícitamente: propuestas CA-09 (BR-01) y CA-10 (BR-06), que el PRD no cubre con criterio propio; transiciones intermedias de estado de reclamo, no definidas en el PRD; código de respuesta para accesos denegados (CA-08); y si la lista de laboratorios aplicables es la correcta.
- Aprendizaje: al transcribir las reglas del PRD sin modificarlas se detectaron dos reglas sin criterio de aceptación y una laguna en el ciclo de vida del reclamo; conviene resolverlas con el architect en la Fase 2 en lugar de asumirlas. Un error de redacción repetido en los issues se corrigió en bloque con `gh issue edit`.
