# Temas aplicados del semestre

Mapa de los 16 temas y laboratorios del curso (Tópicos Especiales II, 1GS-241) contra BagTrack. Los materiales de cada laboratorio están en `TEMAS/temaN/`. Este documento solo declara como aplicado lo que existe en este repositorio; los temas que no se aplican se indican con su motivo.

**Estado de revisión (Fase 8, 2026-12-05):** actualizado por el agente `docs-writer` contra la evidencia del repositorio. La lista de temas sigue pendiente de confirmación del director (ver el final del documento) y no debe presentarse como definitiva hasta que la confirme.

Estados: **Aplicado** (evidencia en el repo), **Aplicado con reservas** (existe, pero parte de la verificación quedó pendiente; la reserva se indica), **Herramienta** (apoyo del desarrollo, sin ser parte del producto; no verificable desde el repositorio), **No aplicado**.

## Resumen

| N.º | Tema | Estado | Dónde se aplica |
|---|---|---|---|
| 1 | Autocompletar con IA | Herramienta | Asistencia durante la escritura de código y pruebas; sin evidencia en el repositorio, por confirmar |
| 2 | Chat web con IA | No aplicado | No hay chat en el producto |
| 3 | Editor con IA | Herramienta | Edición asistida con agentes de Claude Code; sin evidencia propia en el repositorio, por confirmar |
| 4 | Web builder con IA | No aplicado | El frontend se escribe a mano con HTML y JavaScript |
| 5 | IA local y privada | No aplicado | El producto no usa modelos de lenguaje |
| 6 | RAG | No aplicado | No hay recuperación sobre documentos |
| 7 | MCP | Aplicado con reservas | `.mcp.json` con GitHub MCP configurado y usado puntualmente (creación del issue #3 en la Fase 1 con la herramienta `create_issue`); el resto de las operaciones de GitHub se hicieron con `git` y `gh` |
| 8 | Agentes | Aplicado | Nueve subagentes en `.claude/agents/`, con intervenciones registradas en `docs/ai-log.md` y en los trailers `Authored-by` |
| 9 | Skills | Aplicado con reservas | Tres skills en `.claude/skills/`; existen, pero no hay registro de su invocación |
| 10 | CLI agent | Aplicado | Claude Code como agente de línea de comandos |
| 11 | Prompt injection | No aplicado al producto | Sin modelo de lenguaje expuesto; la revisión de seguridad de la Fase 6 cubre vulnerabilidades del código |
| 12 | Agente cloud | No aplicado | Desarrollo con agentes locales |
| 13 | Spec-Driven Development | Aplicado | PRD y `docs/specs/` como fuente de verdad; cada CA-01 a CA-10 tiene pruebas y trazabilidad verificada automáticamente |
| 14 | Clasificador con n8n | No aplicado | Sin automatización n8n |
| 15 | JEV vs LLM | No aplicado | Sin evaluación comparativa en el producto |
| 16 | Multiagentes, PR, CI/CD, MCP | Aplicado (MCP con reservas) | 27 PR integrados mediante issues y ramas, CI con GitHub Actions y despliegue con Docker Compose en Ubuntu bajo WSL; MCP según el tema 7 |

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

Aplicado con reservas. Se configuró el servidor GitHub MCP en `.mcp.json` (sin token; la variable `GITHUB_PERSONAL_ACCESS_TOKEN` se define en el entorno) para que los agentes gestionen issues, ramas y PRs. El servidor cargó correctamente al reiniciar Claude Code al inicio de la Fase 1 y se usó para crear el issue #3 (herramienta `create_issue`); el repositorio no puede mostrarlo porque el MCP opera con la misma cuenta que `gh`. Limitación: el resto de issues, ramas y PRs se gestionaron con `git` y `gh`, por lo que el uso del MCP fue puntual. El servidor de PostgreSQL de solo lectura es opcional en el PRD y no se implementó.

### 8. Agentes

Aplicado. Nueve subagentes de Claude Code con descripción, herramientas y reglas propias: `product-analyst`, `architect`, `ux-designer`, `backend-dev`, `frontend-dev`, `qa-engineer`, `code-reviewer`, `devops` y `docs-writer`, definidos en `.claude/agents/`. El director decide cuándo interviene cada uno. Evidencia de uso: 61 commits sin contar fusiones, todos con `Authored-by: agent:<rol>` (devops 11, backend-dev 32, architect 6, frontend-dev 4, product-analyst 3, qa-engineer 2, ux-designer 1, docs-writer 2 antes de la Fase 8) y entradas por rol en `docs/ai-log.md`. El `code-reviewer` publicó una única revisión consolidada (comentario del issue #26), no una por PR.

### 9. Skills

Aplicado con reservas. Tres skills en `.claude/skills/`: `pr-checklist`, `conventional-commits` y `ai-log-entry`; el PRD exige al menos dos. Existen y su contenido se refleja en la plantilla de PR, el formato de commits y las entradas del AI Log, pero no hay registro de que se hayan invocado como skills durante el desarrollo.

### 10. CLI agent

Aplicado. Todo el ciclo se ejecuta desde la terminal con Claude Code, usando `git` y `gh` para ramas, issues y PRs.

### 11. Prompt injection

No aplicado al producto. BagTrack no expone un modelo de lenguaje a entrada de usuarios, por lo que no hay superficie de prompt injection en el producto. El tema se relaciona con el uso de agentes: los agentes leen contenido del repositorio y de issues, y se tratan como datos y no como instrucciones; esa práctica no se probó con ningún ejercicio de inyección. La revisión de seguridad de la Fase 6 (`code-reviewer` y `bandit`, issue #26) cubre las vulnerabilidades del código (SQL, XSS, JWT, dependencias), que es una materia distinta. No se afirma más cobertura de la que existe.

### 12. Agente cloud

No aplicado. El desarrollo usa agentes ejecutados desde la terminal local. El despliegue en Ubuntu (Fase 7) es de la aplicación, no de un agente en la nube.

### 13. Spec-Driven Development

Aplicado. `docs/specs/PRD.md` es la fuente de verdad. Los documentos `outcome.md`, `business-rules.md` y `acceptance-criteria.md` derivan del PRD; cada issue enlaza RF, BR y CA; cada CA-01 a CA-10 tiene pruebas automatizadas con el identificador en el nombre y `tests/test_ca_traceability.py` falla si la tabla de trazabilidad y el código divergen. Además, `tests/test_openapi_contract.py` compara el OpenAPI real con `docs/specs/api.md`. Referencia: `TEMAS/tema13/`.

### 14. Clasificador con n8n

No aplicado. No hay flujos de automatización con n8n en el alcance del MVP.

### 15. JEV vs LLM

No aplicado. El producto no incluye clasificación o evaluación con modelos de lenguaje. Las reglas de negocio (por ejemplo BR-03 y BR-05) se implementan como lógica determinista en código, lo cual es coherente con la preferencia por reglas verificables cuando el problema lo permite, pero no constituye una aplicación del laboratorio.

### 16. Multiagentes, PR, CI/CD y MCP

Aplicado. Trabajo por issues, ramas `feat/<n>-nombre` desde `develop`, 27 PRs integrados, commits con trailers de autoría (los 61 commits sin contar fusiones llevan `Authored-by: agent:<rol>` y ninguno `Authored-by: human`) y plantillas de PR e issues. GitHub Actions ejecuta `ruff`, `bandit` y `pytest` con cobertura mínima del 80% (`.github/workflows/ci.yml`) y el despliegue con Docker Compose se verificó en Ubuntu 24.04 bajo WSL 2 con una prueba de humo de 12 pasos (`docs/deployment.md`). Reservas: el uso del MCP de GitHub fue puntual (tema 7), no hay servidor remoto y la aprobación de los PR la dio el director por delegación (comentario "Approved by director" publicado por el agente).

## Cobertura mínima sugerida por el PRD (sección 4.1)

| Cobertura | Estado | Fase |
|---|---|---|
| Diseño de API REST y modelo de datos relacional | Aplicado | 2 y 3: `docs/specs/api.md`, `docs/specs/data-model.md`, migración `0001` |
| Autenticación y autorización | Aplicado | 3 y 4: JWT, bcrypt y roles (ADR-0002) |
| Pruebas unitarias e integración | Aplicado | 3 a 6: 490 pruebas, cobertura de `app/` del 99,66 % (SQLite; sin pruebas contra PostgreSQL) |
| Control de versiones con ramas, issues y PRs | Aplicado | Desde la Fase 0 |
| CI/CD y contenedores | Aplicado | 6 y 7 (despliegue verificado bajo WSL, no en un servidor remoto) |
| Agentes, MCP, skills y markdowns de contexto | Aplicado con reservas | Fase 0; MCP usado puntualmente (issue #3); skills sin evidencia de uso |
| Revisión de código y seguridad | Aplicado | 6: revisión del `code-reviewer` (issue #26), remediación (PR #60) y `bandit` |

## Pendiente de confirmar con el director

La lista oficial de temas y laboratorios fue provista por el director como mapa de 16 laboratorios; este documento se puede ajustar si el profesor evalúa un conjunto distinto. La actualización de la Fase 8 solo cambió estados con evidencia verificable en el repositorio; queda pendiente que el director confirme:

1. Que los 16 temas listados son los que evalúa el profesor.
2. Si los temas 1 y 3 (autocompletar y editor con IA) se pueden declarar como herramientas usadas, porque el repositorio no contiene evidencia propia de ellos.
3. Si el tema 7 (MCP) se declara como aplicado con las reservas indicadas o se presenta solo como configurado.
