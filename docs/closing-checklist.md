# Lista de cierre: entregables del profesor y evidencia

Fase 8, issue #30. Relaciona cada elemento de la sección 12 del PRD con su evidencia en el repositorio o en GitHub, e indica de forma explícita lo que no está hecho o no se pudo verificar. Cifras al 2026-12-05, obtenidas con `gh`, `git` y `pytest` en el momento de escribir este documento.

Estados: **Cumple** (evidencia verificada), **Parcial** (existe, con una limitación indicada) y **Pendiente** (no hecho).

## 1. Checklist de la sección 12 del PRD

| Entregable | Estado | Evidencia |
|---|---|---|
| Repositorio Git con uso de ramas | Cumple | `main` y `develop`, 27 ramas `feat/<n>-nombre` (una por PR integrado) creadas desde `develop`; `git branch -a` |
| Issues | Cumple | 36 issues (#1 a #32 y #55 a #59), con etiquetas de fase, prioridad, tipo y agente; `gh issue list --state all` |
| Commits identificables (humano y agente) | Parcial | 61 commits sin contar fusiones, todos con `Authored-by: agent:<rol>` y `Co-Authored-By`; ninguno `Authored-by: human`. Todos comparten el autor de Git `Claude (agent:devops)`; el rol solo se distingue por el trailer. Ver `docs/ai-log.md` |
| PRs (humano y/o agente) | Cumple | 27 PR integrados (#2, #33 a #54, #60 a #63) hacia `develop`, todos de agentes; `gh pr list --state merged` |
| Pruebas automatizadas y unitarias | Cumple | 490 pruebas en `tests/` (unitarias, de integración, de contrato OpenAPI, de trazabilidad CA, de rendimiento y de ayudantes de JavaScript), cobertura de `app/` del 99,66 %; `docs/quality-report.md`. Las pruebas usan SQLite, no PostgreSQL |
| Historial de cambios (`CHANGELOG.md`) | Cumple | `CHANGELOG.md` con la entrada 1.0.0 agrupada por fase |
| Modelo de datos | Cumple | `docs/specs/data-model.md` con ER en Mermaid (issue #16, PR #35) y migración `migrations/versions/0001_initial_schema.py` |
| Diagrama de arquitectura final | Parcial | `docs/architecture/architecture-final.drawio` y vista Mermaid en `docs/architecture/README.md`. Falta la exportación `.png` (ver sección 3) |
| README (qué es, instalación y ejecución, pruebas, roles de agentes) | Cumple | `README.md` |
| AI Development Log | Cumple | `docs/ai-log.md` con 18 entradas en el formato del PRD y retrospectiva; ver la auditoría en el propio archivo |
| Specs (outcome, architecture, business-rules, api, acceptance-criteria, ai-log) | Parcial | `outcome.md`, `business-rules.md`, `api.md`, `acceptance-criteria.md`, `data-model.md` y `temas-aplicados.md` están en `docs/specs/`. La arquitectura está en `docs/architecture/README.md` y el AI Log en `docs/ai-log.md`, no dentro de `docs/specs/`, tal como indica el árbol del propio PRD |

## 2. Estructura objetivo del repositorio (PRD, sección 12)

| Elemento | Estado | Ubicación |
|---|---|---|
| `README.md`, `CHANGELOG.md`, `CLAUDE.md` | Cumple | Raíz |
| `.claude/agents/` y `.claude/skills/` | Cumple | Nueve subagentes y tres skills |
| `app/`, `tests/`, `migrations/` | Cumple | Raíz |
| `docs/ai-log.md` | Cumple | `docs/` |
| `docs/architecture/` (original y final, `.drawio` y `.png`) | Parcial | Dos `.drawio`; ningún `.png` |
| `docs/specs/` | Cumple | Ver el apartado anterior |
| `docs/adr/` | Cumple | ADR-0001 a ADR-0007 |
| `.github/workflows/ci.yml` | Cumple | Último run en `develop` en verde (PR #63) |
| `docker-compose.yml` | Cumple | Más `Dockerfile` y `docker/entrypoint.sh` |

## 3. Entregables de la Fase 8 y de la definición de terminado

| Elemento | Estado | Evidencia o limitación |
|---|---|---|
| README final, CHANGELOG, AI Log completo, diagrama final | Cumple, con las reservas de esta lista | Issue #30 |
| Guion y láminas de la presentación | Cumple (sin ensayo cronometrado ni exportación) | `docs/presentation/`, issue #31 |
| 2 o 3 mejoras documentadas como issues futuros | Cumple | `docs/future-improvements.md`; issues #55, #57 y #59 priorizados, #56 y #58 registrados |
| Issue y PR enlazados | Cumple | Los issues #1 a #29 están cerrados y enlazados a su PR |
| Pruebas pasando en CI | Cumple | Run de CI en verde sobre `develop` tras el PR #63 y en cada PR |
| Revisión del `code-reviewer` | Parcial | Una revisión consolidada (comentario del issue #26) sobre los PR #33 a #53; los PR #54 y #60 a #63 no tienen comentario de revisión |
| Revisión del director | Parcial | Solo por aprobación delegada: los 27 PR llevan el comentario "Approved by director (executed by Claude on the user's behalf ...)" publicado por el agente. No hay revisión humana PR por PR |
| Entrada en `docs/ai-log.md` | Cumple | Una o más entradas por fase |

## 4. Requisitos no funcionales (PRD, sección 9)

| Requisito | Estado | Evidencia |
|---|---|---|
| Cobertura mínima del 80 % en servicios | Cumple | 100 % en `app/services`; 99,66 % total |
| `ruff` y `bandit` sin errores | Cumple | CI y `docs/quality-report.md` |
| API por debajo de 500 ms con datos simulados | Parcial | Medianas de 4 a 6 ms por endpoint y unos 195 ms en el inicio de sesión (bcrypt de producción), medidas con SQLite y un solo cliente; no se midió contra PostgreSQL ni bajo carga |
| Contraseñas nunca en texto plano | Cumple | bcrypt; `tests/test_security.py` |

## 5. Lo que no está hecho o no está verificado

1. **Exportaciones `.png` de los diagramas.** El PRD las pide (`.drawio` y `.png`). No hay herramienta de exportación local (draw.io, Mermaid CLI e Inkscape no están instalados) y no se generó ninguna imagen de forma artificial. Acción del director: abrir `architecture.drawio` y `architecture-final.drawio` en draw.io y exportar a PNG.
2. **`.env.example` sin actualizar por los agentes.** Una regla de denegación impide a los agentes leerlo y editarlo. Faltan en él, según las entradas del AI Log, las variables `SMTP_HOST`, `SMTP_PORT`, `SMTP_FROM`, `POSTGRES_USER`, `POSTGRES_PASSWORD` y `POSTGRES_DB` (entradas de las fases 4 y 7), además de un valor de ejemplo de `JWT_SECRET` que la aplicación rechace y un comentario sobre cómo generarlo (entrada de la Fase 6). No se leyó el archivo para esta lista: lo que se indica proviene de esos registros y puede haber cambiado. Acción del director.
3. **Sin servidor Ubuntu remoto.** El despliegue se verificó en Ubuntu 24.04 bajo WSL 2 con el `docker.exe` de Windows. No se verificaron cortafuegos, DNS, acceso por red ni el reinicio del anfitrión (`restart: unless-stopped`).
4. **Sin TLS ni proxy inverso.** El puerto 8000 se publica en todas las interfaces.
5. **Pruebas de concurrencia en PostgreSQL pendientes** (issue #57). Todas las pruebas usan SQLite. La corrección del `FOR UPDATE` tiene solo una prueba que compila la sentencia con el dialecto de PostgreSQL.
6. **Revisión del director por aprobación delegada.** No hubo revisión humana de cada PR; los supuestos tomados por delegación (ADR-0006 y ADR-0007, CA-09 y CA-10, texto de las notificaciones) están sujetos a su revisión.
7. **Revisión de código única y posterior a la fusión** (issue #26), y sin comentario de revisión en los PR #54 y #60 a #63.
8. **Uso del MCP de GitHub y de los skills solo parcialmente verificable.** El MCP de GitHub se cargó y se usó en la Fase 1 para crear el issue #3 (herramienta `create_issue`, sesión del orquestador); como actúa con la cuenta del director, el repositorio no distingue ese issue de uno creado con `gh`. El resto de las operaciones de GitHub se hicieron con `git` y `gh`. Los skills están definidos y los agentes recibieron la instrucción de leerlos, pero el repositorio no contiene evidencia de su invocación.
9. **Interfaz sin navegador automatizado ni revisión visual y de teclado.** Los flujos se comprobaron con pruebas de rutas, funciones puras de JavaScript y recorridos con `curl`. La prueba de humo cubre la API, no las pantallas.
10. **Fusión a `main` y etiqueta de versión.** `main` contiene solo el andamiaje inicial; `develop` lleva 88 commits por delante. La fusión de `develop` a `main` y la etiqueta `v1.0.0` no se realizaron y requieren decisión del director.
11. **Lista de temas aplicados pendiente de confirmación** del director (`docs/specs/temas-aplicados.md`).
12. **Presentación sin ensayo.** El guion tiene una estimación de duración por número de palabras, no una medición. Las láminas están en Markdown compatible con Marp y no se exportaron a PDF o PowerPoint.
13. **Riesgos aceptados y mejoras no implementadas:** limitación de intentos de inicio de sesión (#59), enumeración de correos en el registro (ADR-0002), cabeceras de seguridad y CSP (#56), notificaciones que nunca pasan a leídas (#55) y panel sin límite de reclamos atrasados (#58).
14. **Entrega en MS Teams el 16 de diciembre a las 5:30 PM** y presentación a las 6:30 PM en el salón 3-320: depende del director; ver `docs/presentation/entrega.md`.
