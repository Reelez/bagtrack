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

## 2026-12-05 · Fase 2 · agente: architect
- Objetivo: producir la arquitectura, el modelo de datos y la especificación de la API (Fase 2).
- Prompt/instrucción (resumen): el director pidió, por medio del orquestador, tres issues con su rama y PR cada uno: #15 diagrama draw.io original y ADRs, #16 `data-model.md` con ER en Mermaid y #17 `api.md`. Delegó en el architect: las transiciones de estado del reclamo, el código 403 para accesos denegados y 401 para no autenticados, la aceptación de CA-09 y CA-10, y la coherencia entre los tres documentos.
- Resultado: PR #34 (`docs/architecture/architecture.drawio`, vista Mermaid y ADR-0001 a ADR-0007), PR #35 (`docs/specs/data-model.md`) y PR #36 (`docs/specs/api.md`, CA-09 y CA-10 en `acceptance-criteria.md`, notas en `business-rules.md`). La exportación `architecture.png` no se generó porque no hay herramienta de exportación local; queda pendiente desde draw.io. Supuestos documentados: reclamo `abierto` a `en_revision`, `resuelto` o `rechazado` y `en_revision` a `resuelto` o `rechazado`; 404 para recursos ajenos (CA-04) y 403 para rol insuficiente; valor `danada` en lugar de `dañada`; `notifications.created_at` agregado; `POST /bags` admite también `supervisor` y resuelve dueño y vuelo por `owner_email` y `flight_number`; el registro inicial de una maleta no genera notificación; `GET /health` auxiliar.
- Revisión humana: el director autorizó la ejecución continua de las fases 2 a 8 el 2026-12-05 y delegó la aprobación; los supuestos anteriores quedan sujetos a su revisión posterior. No hubo revisión del `code-reviewer` en esta fase porque los PR contienen solo documentación.
- Aprendizaje: el PRD dejó tres vacíos que afectaban al contrato (transiciones de reclamo, código de acceso denegado y creación de roles de personal); resolverlos por escrito en ADR antes del código evita contradicciones entre modelo, API y pruebas. La validación contra el OpenAPI real queda pendiente hasta tener el código.

## 2026-12-05 · Fase 3 · agente: backend-dev
- Objetivo: construir la base técnica del backend (issue #18): paquete `app/`, configuración, modelos, migración inicial, seguridad y pruebas.
- Prompt/instrucción (resumen): el director pidió, por medio del orquestador, una fábrica FastAPI con `GET /health`, configuración con `pydantic-settings`, modelos SQLAlchemy 2.x de las seis tablas de `data-model.md` (VARCHAR con CHECK, índice único parcial de BR-06 compatible con PostgreSQL y SQLite), estructura en capas según ADR-0003, utilidades de bcrypt y JWT, Alembic con migración inicial, `pyproject.toml` y pruebas con fixtures de SQLite, sin endpoints de negocio.
- Resultado: rama `feat/18-backend-scaffolding`; modelos con las restricciones e índices del documento; migración `0001` generada con autogenerate y ajustada (`server_default` portable con `func.now()`); 37 pruebas, incluida una que verifica que la migración coincide con los modelos; ruff y bandit sin hallazgos. La migración se aplicó en SQLite y su SQL se generó en modo offline para PostgreSQL; no se probó contra un PostgreSQL real porque el demonio de Docker no estaba activo.
- Revisión humana: el director autorizó la ejecución continua de las fases 2 a 8 el 2026-12-05; la revisión del PR queda pendiente del `code-reviewer`. Supuestos: `JWT_SECRET` sin valor por defecto (las funciones de token fallan si falta); se agregó el CHECK de no vacío en `users.name`, `bags.description`, `bag_events.location` y `claims.description` porque `data-model.md` los marca como "no vacío".
- Aprendizaje: el autogenerate de Alembic sobre SQLite emite `server_default` específico del motor (`CURRENT_TIMESTAMP` entre paréntesis) y hay que reemplazarlo por `func.now()` antes de usarlo en PostgreSQL; una prueba que compara el esquema migrado con los metadatos detecta desviaciones entre modelo y migración.

## 2026-12-05 · Fase 3 · agente: backend-dev
- Objetivo: implementar el núcleo del backend: autenticación JWT (#4), registro de maletas (#5), cambio de estado de maletas (#6) y consulta de maletas e historial por el pasajero (#7), con sus pruebas de aceptación (#24, parte de la fase).
- Prompt/instrucción (resumen): el director pidió, por medio del orquestador, un issue, una rama y un PR por RF, apilados en el orden 4, 5, 6, 7 y todos hacia `develop`, con arquitectura routers, servicios y repositorios, política 401/403/404 de ADR-0002, códigos de error exactos de `api.md`, reglas BR-01 a BR-04 y BR-09 en servicios, y pruebas de comportamiento real sin simular la base de datos.
- Resultado: PR #38 (registro, login, dependencias de rol), #39 (`POST /bags` con BR-01), #40 (`POST /bags/{id}/events`, máquina de estados BR-03 y una notificación por cambio) y el PR de #7 (`GET /bags`, `GET /bags/{id}`, `GET /bags/{id}/events`). Las pruebas de CA-03, CA-04, CA-07 (parte maleta), CA-08 (parte `POST /bags`) y CA-09 viven en cada PR; no se abrió una rama separada para #24 porque no quedaron pruebas transversales sin ubicar. Pendientes de fases siguientes: CA-01, CA-02, CA-05, CA-06, CA-10 y la prueba que compara el OpenAPI con `api.md`.
- Revisión humana: el director autorizó la ejecución continua de las fases 2 a 8 el 2026-12-05 y delegó la aprobación; la revisión del `code-reviewer` queda pendiente. Supuestos: contraseña de máximo 72 bytes (límite de bcrypt) con 422; texto de las notificaciones de maleta en español porque lo lee el pasajero; mensajes de error en inglés.
- Aprendizaje: un primer intento de abrir el PR de #5 apuntando a la rama de #4 fue rechazado por el entorno porque la instrucción exigía `develop`; se rehízo apuntando a `develop`. El costo de bcrypt dominaba el tiempo de la suite (41 s) y bajarlo a 4 rondas solo en las pruebas lo redujo a unos 5 s. El orden 401, 403, 422, 404 de `api.md` se obtiene sin código extra porque FastAPI resuelve las dependencias antes de validar el cuerpo.


## 2026-12-05 · Fase 4 · agente: devops
- Objetivo: servicio de correo simulado MailHog y base PostgreSQL local (issue #19).
- Prompt/instrucción (resumen): el director pidió, por medio del orquestador, `docker-compose.yml` con `mailhog` (SMTP 1025, interfaz 8025) y `db` (healthcheck y volumen con nombre), sin Dockerfile ni servicio `app` (issue #28), variables SMTP en la configuración y documentación de la verificación manual en el README.
- Resultado: rama `feat/19-mailhog-service` con `docker-compose.yml`, ajustes `smtp_host`, `smtp_port` y `smtp_from` en `app/core/config.py`, pruebas en `tests/test_config.py` y sección del README. El servicio `app` queda comentado con referencia a #28. Valores por defecto de PostgreSQL solo para desarrollo local. `.env.example` no se modificó (acceso bloqueado por regla de denegación): debe agregarse `SMTP_HOST`, `SMTP_PORT`, `SMTP_FROM` y `POSTGRES_USER/PASSWORD/DB`. No se levantaron contenedores; ver validación en el PR.
- Revisión humana: el director autorizó la ejecución continua de las fases 2 a 8 el 2026-12-05 y delegó la aprobación; la revisión del `code-reviewer` queda pendiente. ADR-0004 usa `MAIL_HOST` y `MAIL_PORT` mientras el issue pide `SMTP_*`; se usaron los del issue y se dejó la nota en el README.
- Aprendizaje: una discrepancia de nombres entre ADR e issue se detecta mejor al contrastar ambos antes de crear la configuración; la verificación real del flujo de correo depende del issue #12.
