# Temas aplicados del semestre

Mapa de los 16 temas y laboratorios del curso (Tópicos Especiales II, 1GS-241) contra BagTrack. Los materiales de cada laboratorio están en `TEMAS/temaN/`. Este documento solo declara como aplicado lo que existe o está planificado en este repositorio; los temas que no se aplican se indican con su motivo.

Estados: **Aplicado** (evidencia en el repo), **Planificado** (se aplicará en una fase posterior, con la fase indicada), **Herramienta** (se usó como apoyo del desarrollo, sin ser parte del producto), **No aplicado**.

## Resumen

| N.º | Tema | Estado | Dónde se aplica |
|---|---|---|---|
| 1 | Autocompletar con IA | Herramienta | Asistencia durante la escritura de código y pruebas |
| 2 | Chat web con IA | No aplicado | No hay chat en el producto |
| 3 | Editor con IA | Herramienta | Edición asistida de código y documentos con agentes |
| 4 | Web builder con IA | No aplicado | El frontend se escribe a mano con HTML y JavaScript |
| 5 | IA local y privada | No aplicado | El producto no usa modelos de lenguaje |
| 6 | RAG | No aplicado | No hay recuperación sobre documentos |
| 7 | MCP | Aplicado | `.mcp.json` con GitHub MCP |
| 8 | Agentes | Aplicado | Nueve subagentes en `.claude/agents/` |
| 9 | Skills | Aplicado | Tres skills en `.claude/skills/` |
| 10 | CLI agent | Aplicado | Claude Code como agente de línea de comandos |
| 11 | Prompt injection | Planificado (parcial) | Revisión de seguridad en Fase 6 |
| 12 | Agente cloud | No aplicado | Desarrollo con agentes locales |
| 13 | Spec-Driven Development | Aplicado | PRD y `docs/specs/` como fuente de verdad |
| 14 | Clasificador con n8n | No aplicado | Sin automatización n8n |
| 15 | JEV vs LLM | No aplicado | Sin evaluación comparativa en el producto |
| 16 | Multiagentes, PR, CI/CD, MCP | Aplicado y planificado | Flujo por issues, ramas y PRs; CI/CD en Fase 6 y 7 |

## Detalle

### 1. Autocompletar con IA

Herramienta. El código se escribe con asistencia de IA, pero BagTrack no contiene una funcionalidad de autocompletado. La decisión de aceptar o corregir las sugerencias se registra en `docs/ai-log.md`, como se practicó en el laboratorio 1 (`TEMAS/tema1/descisiones.md`).

### 2. Chat web con IA

No aplicado. El producto no incluye interfaz conversacional ni llamadas a un modelo de lenguaje; está fuera del alcance del PRD.

### 3. Editor con IA

Herramienta. La edición de código y de documentos se realiza con agentes de IA integrados al flujo de trabajo. No es una característica del producto.

### 4. Web builder con IA

No aplicado. El PRD pide un frontend de HTML y JavaScript simple servido por FastAPI, escrito por el agente `frontend-dev`, no generado con un constructor web.

### 5. IA local y privada

No aplicado. BagTrack no ejecuta modelos de lenguaje locales. Los datos son simulados y no contienen información personal real.

### 6. RAG

No aplicado. El producto no recupera información de documentos para responder consultas.

### 7. MCP

Aplicado. Se configura el servidor GitHub MCP en `.mcp.json` (sin token; la variable `GITHUB_PERSONAL_ACCESS_TOKEN` se define en el entorno) para que los agentes gestionen issues, ramas y PRs. Limitación conocida: la validación del arranque del servidor quedó pendiente en la Fase 0 (ver `docs/ai-log.md`). El servidor de PostgreSQL de solo lectura es opcional en el PRD y no está planificado por ahora.

### 8. Agentes

Aplicado. Nueve subagentes de Claude Code con descripción, herramientas y reglas propias: `product-analyst`, `architect`, `ux-designer`, `backend-dev`, `frontend-dev`, `qa-engineer`, `code-reviewer`, `devops` y `docs-writer`, definidos en `.claude/agents/`. El director decide cuándo interviene cada uno.

### 9. Skills

Aplicado. Tres skills en `.claude/skills/`: `pr-checklist`, `conventional-commits` y `ai-log-entry`. El PRD exige al menos dos.

### 10. CLI agent

Aplicado. Todo el ciclo se ejecuta desde la terminal con Claude Code, usando `git` y `gh` para ramas, issues y PRs.

### 11. Prompt injection

Planificado, con alcance parcial. BagTrack no expone un modelo de lenguaje a entrada de usuarios, por lo que no hay superficie de prompt injection en el producto. El tema se relaciona con el uso de agentes: los agentes leen contenido del repositorio y de issues, y se tratan como datos y no como instrucciones. La revisión de seguridad de la Fase 6 (`code-reviewer` y `bandit`) cubre las vulnerabilidades del código, que es una materia distinta. No se afirma más cobertura de la que existe.

### 12. Agente cloud

No aplicado. El desarrollo usa agentes ejecutados desde la terminal local. El despliegue en Ubuntu (Fase 7) es de la aplicación, no de un agente en la nube.

### 13. Spec-Driven Development

Aplicado. `docs/specs/PRD.md` es la fuente de verdad. Los documentos `outcome.md`, `business-rules.md` y `acceptance-criteria.md` derivan del PRD; cada issue enlaza RF, BR y CA; cada CA se implementará como prueba automatizada (Fases 3 y 4). Referencia: `TEMAS/tema13/`.

### 14. Clasificador con n8n

No aplicado. No hay flujos de automatización con n8n en el alcance del MVP.

### 15. JEV vs LLM

No aplicado. El producto no incluye clasificación o evaluación con modelos de lenguaje. Las reglas de negocio (por ejemplo BR-03 y BR-05) se implementan como lógica determinista en código, lo cual es coherente con la preferencia por reglas verificables cuando el problema lo permite, pero no constituye una aplicación del laboratorio.

### 16. Multiagentes, PR, CI/CD y MCP

Aplicado y planificado. Aplicado: trabajo por issues, ramas `feat/<n>-nombre` desde `develop`, PRs, commits con trailers de autoría humano o agente y plantillas de PR e issues. Planificado: GitHub Actions con `ruff`, `bandit` y `pytest` con cobertura (Fase 6) y despliegue con Docker Compose (Fase 7).

## Cobertura mínima sugerida por el PRD (sección 4.1)

| Cobertura | Estado | Fase |
|---|---|---|
| Diseño de API REST y modelo de datos relacional | Planificado | 2 y 3 |
| Autenticación y autorización | Planificado | 3 y 4 |
| Pruebas unitarias e integración | Planificado | 3 a 6 |
| Control de versiones con ramas, issues y PRs | Aplicado | Desde la Fase 0 |
| CI/CD y contenedores | Planificado | 6 y 7 |
| Agentes, MCP, skills y markdowns de contexto | Aplicado | Fase 0 |
| Revisión de código y seguridad | Planificado | 6 |

## Pendiente de confirmar con el director

La lista oficial de temas y laboratorios fue provista por el director como mapa de 16 laboratorios; este documento se puede ajustar si el profesor evalúa un conjunto distinto.
