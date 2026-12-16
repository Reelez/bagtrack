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

## 2026-12-05 · Fase 4 · agente: backend-dev
- Objetivo: implementar reclamos (#8 a #11) y notificaciones almacenadas y enviadas por SMTP (#12).
- Prompt/instrucción (resumen): el director pidió, por medio del orquestador, una rama y un PR por issue apilados en el orden 8, 9, 10, 11 y 12, todos hacia `develop` y sin fusionar, con los contratos exactos de `api.md`, la máquina de estados de ADR-0006, la notificación creada en la misma transacción del cambio, el correo enviado después del `commit` y un fallo de SMTP que no revierta nada, con pruebas sin servidor SMTP real y el CA en el nombre de las pruebas.
- Resultado: PR #43 (`POST /claims`, BR-04 a BR-06 y BR-10), #44 (`GET /claims` y `GET /claims/{id}`), #45 (filtros por estado y tipo), #46 (`PATCH /claims/{id}/status`, CA-06 y CA-07) y el PR de #12 (`GET /notifications`, `mailer` con `smtplib`, `deliver` posterior al `commit`, pruebas con un doble del límite SMTP y con un servidor SMTP falso local). CA-01, CA-02, CA-06 y CA-10 tienen pruebas con el identificador en el nombre; CA-05 y la prueba contra OpenAPI siguen pendientes (panel y fase de calidad).
- Revisión humana: el director autorizó la ejecución continua de las fases 2 a 8 el 2026-12-05 y delegó la aprobación; la revisión del `code-reviewer` queda pendiente. Supuestos: el texto de las notificaciones va en español; `deliver` captura cualquier excepción (no solo `OSError`) para que ningún error de envío llegue al cliente; el orden de validación de `PATCH` sigue `api.md` (422 por comentario antes de 409 por transición).
- Aprendizaje: editar archivos con scripts de Python en Windows convirtió finales de línea y codificación; el repositorio mezcla LF y CRLF, y hubo que restaurar el final de línea original de cada archivo (commit adicional en los PR #43 y #44 porque no se hizo `force push`). `fileConfig` de Alembic deshabilitaba los loggers existentes y hacía fallar la captura de logs en la suite completa; se corrigió con `disable_existing_loggers=False` en `migrations/env.py`.

## 2026-12-05 · Fase 5 · agente: backend-dev
- Objetivo: implementar el panel del supervisor (#13, RF-10) y el comando de datos simulados (#14, RF-11).
- Prompt/instrucción (resumen): el director pidió, por medio del orquestador, dos ramas apiladas con un PR cada una hacia `develop` y sin fusionar: `GET /dashboard` solo para `supervisor` con totales, reclamos abiertos y atrasados (CA-05 y CA-08, rendimiento y control del reloj), y `python -m app.seed` idempotente con usuarios de los tres roles, contraseñas de demostración documentadas, maletas en varios estados, reclamos atrasados y notificaciones, compatible con SQLite y PostgreSQL.
- Resultado: PR #48 (`dashboard_service` con reloj inyectable, umbral estricto de más de 48 horas, todas las claves de estado siempre presentes) y el PR de #14 (`app/seed.py` con 7 usuarios, 6 vuelos, 14 maletas, 7 reclamos y sus notificaciones, una sola transacción, `--reset` que solo borra las maletas del seed). CA-05 y CA-08 tienen pruebas con el identificador en el nombre; el seed se probó sobre SQLite (pruebas y ejecución real tras `alembic upgrade head`); PostgreSQL no se probó por falta de contenedor.
- Revisión humana: el director autorizó la ejecución continua de las fases 2 a 8 el 2026-12-05 y delegó la aprobación; la revisión del `code-reviewer` queda pendiente. Supuestos: no existe modelo de aerolíneas, por lo que la aerolínea se deduce del prefijo del número de vuelo; la contraseña de demostración es una constante pública con `# nosec B105` justificado (un solo hallazgo suprimido, con motivo).
- Aprendizaje: bandit y ruff marcan las contraseñas literales aunque sean de demostración; conviene suprimir solo esa línea con la justificación en el comentario. Las fechas de los datos simulados deben ser relativas al reloj inyectado para que los reclamos atrasados lo sean siempre, y los vuelos se identifican por número para que repetir el comando otro día no duplique nada.

## 2026-12-05 · Fase 5 · agente: ux-designer
- Objetivo: diseñar flujos, pantallas y guía de estilo para pasajero, agente y supervisor (issue #23).
- Prompt/instrucción (resumen): el director pidió, por medio del orquestador, `docs/design/ux-flows.md` con lista de pantallas, navegación, wireframes ASCII, endpoint por pantalla, estados (cargando, vacío, error, redirección por 401), validaciones alineadas con `api.md`, insignias de estado, guía de estilo accesible y estructura de `app/static/` para los issues #20, #21 y #22, sin escribir código de la aplicación.
- Resultado: `docs/design/ux-flows.md` con 15 pantallas, tabla de rutas de página, estructura de archivos HTML y JavaScript sin frameworks y 8 brechas de la API (B1 a B8), entre ellas filtro `bag_id` en `GET /claims`, marcado de notificaciones como leídas, datos del dueño para el personal y falta de montaje de estáticos en `app/main.py`.
- Revisión humana: el director autorizó la ejecución continua de las fases 2 a 8 el 2026-12-05 y delegó la aprobación; la revisión del `code-reviewer` queda pendiente. Supuestos: token en `sessionStorage`, identificador por parámetro de consulta, opciones de formulario filtradas según BR-03, BR-05 y ADR-0006 como ayuda visual y no como validación.
- Aprendizaje: contrastar el diseño con `api.md` pantalla por pantalla expuso las brechas antes de escribir el frontend; se propusieron soluciones provisionales en el cliente en lugar de ampliar el alcance del backend.

## 2026-12-05 · Fase 5 · agente: frontend-dev
- Objetivo: implementar las pantallas del pasajero, del agente y del supervisor (issues #20, #21 y #22) según `docs/design/ux-flows.md`.
- Prompt/instrucción (resumen): HTML y JavaScript sin frameworks ni CDN servidos por FastAPI; base común (montaje de estáticos, router de páginas fuera del OpenAPI, cliente de API con token en `sessionStorage`, diseño por rol, CSS único); texto dinámico solo con `textContent`; interfaz en español; pruebas de rutas, activos, OpenAPI y XSS; verificación manual con uvicorn sobre SQLite; tres ramas apiladas con un PR cada una hacia `develop`.
- Resultado: PR #51 (pasajero y base común), PR #52 (agente) y PR #53 (panel del supervisor), con `app/static/`, `app/routers/pages.py`, `tests/test_frontend_pages.py` y pruebas opcionales en Node (`tests/js/`) que comparan enumeraciones y transiciones del frontend con las del backend. Las páginas y los flujos de la API se comprobaron con curl contra una instancia real; no se dispuso de un navegador, por lo que la revisión visual y de teclado de las pantallas queda pendiente.
- Revisión humana: el director autorizó la ejecución continua de las fases 2 a 8 el 2026-12-05 y delegó la aprobación; la revisión del `code-reviewer` queda pendiente. Supuestos: el agente que abre el panel ve el 403 de la API en lugar de una redirección; los mensajes de error del backend (en inglés) se traducen en el cliente para 409 y 404 de las acciones principales; las brechas B1 a B7 se resolvieron con las soluciones provisionales del documento de diseño.
- Aprendizaje: una prueba de contrato entre las enumeraciones del frontend y las del backend evita que los textos y las transiciones diverjan sin que nadie lo note; sin navegador automatizado, la lógica ligada al DOM solo se valida por inspección y por pruebas de las funciones puras, por lo que conviene un recorrido manual antes de cerrar la fase.

## 2026-12-05 · Fase 6 · agente: devops
- Objetivo: crear el pipeline de CI en GitHub Actions (issue #25).
- Prompt/instrucción (resumen): workflow con ruff, bandit, pytest con cobertura mínima del 80%, prueba de humo de Alembic en SQLite y pruebas de JavaScript solo si hay Node; acciones con versión mayor fija y permisos mínimos; insignia y documentación en el README.
- Resultado: `.github/workflows/ci.yml` en un único job sobre Python 3.12 con caché de pip; los mismos comandos se verificaron en local (424 pruebas, cobertura 99,65%, ruff y bandit sin hallazgos, migración aplicada en SQLite); README y CHANGELOG actualizados. El resultado del run en GitHub se registra en el PR del issue #25.
- Revisión humana: el director autorizó la ejecución continua de las fases 2 a 8 el 2026-12-05 y delegó la aprobación; la revisión del `code-reviewer` queda pendiente.
- Aprendizaje: Alembic lee `DATABASE_URL` desde la configuración de la aplicación, de modo que la prueba de humo en SQLite solo requiere esa variable; instalar Node en el runner hace que las pruebas condicionales de JavaScript se ejecuten sin un job adicional.

## 2026-12-05 · Fase 6 · agente: backend-dev
- Objetivo: remediar los hallazgos de la revisión de código del issue #26.
- Prompt/instrucción (resumen): corregir I-1, I-2, M-2, M-3, M-5 y M-7 con pruebas; registrar I-3 y N-4 como riesgos aceptados en ADR-0002; abrir issues futuros para M-1, M-4, M-6, M-8 y la limitación de intentos de login; sin tocar `.env.example`.
- Resultado: validación del secreto JWT y algoritmo `Literal["HS256"]` en `Settings` (con pruebas en `tests/test_config.py`), dependencias saneadas, BR-01 en el servicio, normalización de `flight_number`, protección del `commit` de `sent_at`, puertos de compose en `127.0.0.1`, issues #55 a #59. Verificación local: ruff, bandit y pytest en verde. Comentario del revisor: https://github.com/Reelez/bagtrack/issues/26#issuecomment-7447777550
- Revisión humana: el director autorizó la ejecución continua de las fases 2 a 8 el 2026-12-05 y delegó la aprobación. Pendiente: actualizar `.env.example` (regla de denegación), con un valor que se detecte como inválido y un comentario sobre cómo generar el secreto.
- Aprendizaje: `validate_default=True` es necesario para que un validador de pydantic rechace también el valor por defecto vacío; compartir una sola constante de patrón entre esquema y servicio evita que BR-01 diverja.

## 2026-12-05 · Fase 6 · agente: qa-engineer
- Objetivo: puerta de calidad con comprobación de rendimiento (issue #27) y pruebas automatizadas de CA-01 a CA-10 (issue #24).
- Prompt/instrucción (resumen): tabla de trazabilidad CA a pruebas con verificación automática, prueba que compare el OpenAPI real con `api.md` (sección 9), prueba de rendimiento con la mediana menor que 500 ms sobre datos de `app.seed` en SQLite temporal e informe `docs/quality-report.md` con cifras reales.
- Resultado: `tests/test_openapi_contract.py` (rutas, métodos, códigos de respuesta, parámetros de consulta y roles por comportamiento), `tests/test_ca_traceability.py`, `tests/test_performance.py` con el marcador `performance`, tabla de trazabilidad en `docs/specs/acceptance-criteria.md` e informe de calidad. 488 pruebas aprobadas, cobertura 99,66 %, ruff y bandit sin hallazgos; medianas de 4 a 6 ms por endpoint y unos 195 ms en el inicio de sesión con bcrypt de producción. No hubo brechas de CA ni diferencias entre `api.md` y el código.
- Revisión humana: el director autorizó la ejecución continua de las fases 2 a 8 el 2026-12-05 y delegó la aprobación; la revisión del `code-reviewer` queda pendiente. Supuesto: la prueba de roles se hace por comportamiento porque la autorización no aparece en el esquema OpenAPI.
- Aprendizaje: la suite reduce el costo de bcrypt a 4 rondas y eso falsea la medición del inicio de sesión; la prueba de rendimiento restaura el costo de producción solo durante su ejecución. Un análisis sencillo del Markdown de `api.md` basta para detectar divergencias, pero hay que acotar la lectura de parámetros a la primera oración para no capturar nombres de roles.

## 2026-12-05 · Fase 7 · agente: devops
- Objetivo: contenerizar la aplicación con Dockerfile y servicio `app` en Docker Compose (issue #28).
- Prompt/instrucción (resumen): imagen `python:3.12-slim` con usuario sin privilegios y solo `requirements.txt`; healthcheck sobre `/health`; entrypoint que aplica migraciones y arranca uvicorn; `JWT_SECRET` obligatorio; `db` y `mailhog` solo en `127.0.0.1`; documentación en el README; sin tocar `.env.example`.
- Resultado: `Dockerfile`, `docker/entrypoint.sh`, `.dockerignore`, `.gitattributes`, servicio `app` en `docker-compose.yml`, sección de despliegue en el README y CHANGELOG. `docker compose config -q` valida con un `JWT_SECRET` ficticio y falla con mensaje claro sin él. El demonio de Docker no estaba disponible en la máquina de trabajo, de modo que no se ejecutaron `docker compose build` ni la prueba de humo; la imagen no se construyó y queda pendiente verificarla en un entorno con Docker.
- Revisión humana: el director autorizó la ejecución continua de las fases 2 a 8 el 2026-12-05 y delegó la aprobación; la revisión del `code-reviewer` queda pendiente. Pendiente del director: añadir a `.env.example` las variables de Compose (regla de denegación).
- Aprendizaje: la imagen slim no incluye curl, por lo que el healthcheck usa `urllib` de Python; el servicio `app` define `DATABASE_URL` y `SMTP_HOST` explícitamente para que un `.env` pensado para ejecución local no apunte a `localhost` dentro del contenedor.

## 2026-12-05 · Fase 7 · agente: devops
- Objetivo: desplegar en Ubuntu y ejecutar una prueba de humo (issue #29).
- Prompt/instrucción (resumen): clonar el repositorio en el Ubuntu local (WSL), crear `.env` con un secreto JWT generado, construir y levantar Compose, cargar el seed, escribir `scripts/smoke_test.py` solo con la biblioteca estándar, ejecutarlo y documentar el resultado real; corregir en una rama cualquier fallo de raíz.
- Resultado: la imagen se construyó y la pila levantó sin cambios (`app` y `db` en `healthy`, migración `0001` aplicada en PostgreSQL, proceso con `uid` 10001). El seed se cargó e hizo idempotente en PostgreSQL (segunda ejecución sin altas; `--reset` correcto). La primera prueba de humo detectó un fallo exclusivo de PostgreSQL: `FOR UPDATE` sobre una consulta con `LEFT OUTER JOIN` por las relaciones `lazy="joined"` producía HTTP 500 en `POST /bags/{id}/events` y `PATCH /claims/{id}/status`. Se corrigió con `with_for_update(of=...)` y una prueba de regresión con el dialecto de PostgreSQL; tras redesplegar, la prueba de humo pasó 12 de 12 pasos, dos veces. Documentación en `docs/deployment.md`, README y CHANGELOG.
- Revisión humana: el director autorizó la ejecución continua de las fases 2 a 8 el 2026-12-05 y delegó la aprobación; la revisión del `code-reviewer` queda pendiente. El destino fue el Ubuntu 24.04 local bajo WSL 2, no un servidor remoto: no se verificaron cortafuegos, TLS ni acceso por red. La integración de Docker Desktop con WSL no estaba activa, de modo que se usó `docker.exe` de Windows desde Ubuntu.
- Aprendizaje: las pruebas con SQLite no detectan bloqueos de filas ni otras diferencias del dialecto; la primera ejecución real sobre PostgreSQL es un control necesario y conviene cubrir esos casos con pruebas que compilen para el dialecto o, a futuro, con PostgreSQL en CI (issue #57).

## 2026-12-05 · Fase 6 · agente: code-reviewer
- Objetivo: revisar el código de los PR #33 a #53 ya integrados en `develop` y producir hallazgos accionables (issue #26). Esta entrada se agregó en la Fase 8: la auditoría del registro detectó que la revisión no tenía entrada propia.
- Prompt/instrucción (resumen): el director pidió, por medio del orquestador, una revisión adversarial de `app/`, `tests/`, `migrations/` y `app/static/` frente al PRD, BR-01 a BR-10, CA-01 a CA-10, ADR-0002 y ADR-0006, con evidencia por archivo y línea, sin modificar código (el agente solo dispone de herramientas de lectura y `Bash`).
- Resultado: revisión publicada como comentario del issue #26 con veredicto "aprobado con observaciones", sin bloqueantes, 3 hallazgos importantes (I-1 dependencias con vulnerabilidades conocidas, I-2 secreto JWT sin validar, I-3 sin limitación de intentos de login), 8 menores (M-1 a M-8) y 4 detalles menores (N-1 a N-4). Línea base que verificó: 424 pruebas aprobadas, cobertura del 99 %, ruff y bandit sin hallazgos. Los hallazgos dieron lugar al PR #60 y a los issues #55 a #59.
- Revisión humana: el director delegó la aprobación; la aprobación final de la revisión no se registró de forma explícita fuera de la delegación general. Limitación: fue una única revisión consolidada posterior a la fusión de 21 PR, no una revisión por PR antes de integrar como pide la definición de terminado; los PR #54 y #60 a #63 no tienen comentario de revisión del `code-reviewer`.
- Aprendizaje: la lectura manual encontró lo que las herramientas automáticas no podían ver: el secreto JWT de ejemplo válido (I-2) y que `read_at` nunca se escribe (M-1). También señaló desde entonces (M-6) la falta de pruebas del bloqueo de filas sobre PostgreSQL, que se manifestó como un fallo real en el despliegue de la Fase 7; la advertencia se registró como mejora futura y no se atendió antes.

## 2026-12-05 · Fase 8 · agente: docs-writer
- Objetivo: documentación de cierre (issue #30): README final, CHANGELOG 1.0.0, AI Log completo con retrospectiva, diagrama de arquitectura final, mapa de temas y lista de entregables.
- Prompt/instrucción (resumen): el director pidió, por medio del orquestador, auditar este registro contra el formato del PRD y los PR integrados, reescribir el README, dejar el CHANGELOG con una entrada 1.0.0 agrupada por fase con números reales, crear `docs/architecture/architecture-final.drawio` sin tocar el original, actualizar `temas-aplicados.md` solo con lo verificable y crear `docs/closing-checklist.md` con evidencia y pendientes, usando `gh` para las cifras y sin inventar datos.
- Resultado: rama `feat/30-final-docs` y PR #64; `README.md` reescrito (con finales de línea CRLF, como el original); `CHANGELOG.md`; entradas nuevas y retrospectiva en este archivo; `docs/architecture/architecture-final.drawio` (XML validado) y vista Mermaid en `docs/architecture/README.md`; `docs/specs/temas-aplicados.md` actualizado con reservas explícitas; `docs/closing-checklist.md`. No se generó ningún `.png` porque no hay herramienta de exportación local (draw.io, Mermaid CLI e Inkscape no están instalados). Cifras verificadas en el momento: `pytest --collect-only` reporta 490 pruebas y la suite pasa los 490 con 99,66 % de cobertura; `gh` cuenta 27 PR integrados y 36 issues.
- Revisión humana: pendiente. El director debe confirmar la lista de temas de `temas-aplicados.md`, los supuestos documentados y qué hacer con las exportaciones `.png`, `.env.example` y la fusión a `main`.
- Aprendizaje: auditar el registro contra los PR y los trailers de commit expuso una omisión (la revisión de código sin entrada) y varias entradas con "revisión pendiente" que ya estaban resueltas por otros documentos; conviene que cada PR actualice su propia entrada de resultado al cerrar.

## 2026-12-05 · Fase 8 · agente: docs-writer
- Objetivo: materiales de presentación (issue #31) y mejoras futuras (issue #32).
- Prompt/instrucción (resumen): el director pidió, por medio del orquestador, guion de máximo 4 minutos y cinco láminas compatibles con Marp según la sección 13 del PRD, plan de demostración, preguntas probables con respuestas honestas y una nota de entrega, además de verificar los issues #55 a #59, elegir las tres mejoras más valiosas, documentarlas en `docs/future-improvements.md` y completar los issues sin crear duplicados.
- Resultado: ramas `feat/31-presentation` (PR #65; `docs/presentation/guion.md`, `slides.md`, `preguntas.md` y `entrega.md`) y `feat/32-future-improvements` (PR #66; `docs/future-improvements.md` y criterios de aceptación agregados a los issues #55, #57 y #59). La tarea #32 está etiquetada para `product-analyst`, pero la ejecutó `docs-writer` por indicación del orquestador. Las láminas no se exportaron a PDF: no se instaló ninguna herramienta de Marp.
- Revisión humana: pendiente. El director debe ensayar el guion con cronómetro, porque el tiempo de 4 minutos es una estimación por número de palabras y no una medición, y confirmar la elección de las tres mejoras.
- Aprendizaje: las cifras de la presentación se tomaron de `gh`, `git log` y de la ejecución de la suite en el momento de escribirlas; si el repositorio cambia antes del 16 de diciembre hay que repetir esa verificación.

## 2026-12-05 · Fase 8 · agente: backend-dev
- Objetivo: corregir los hallazgos de una pasada de QA en navegador real (issue #67): caché de páginas privadas tras cerrar sesión (B1), textos de notificaciones con valores internos (C1) y botón Actualizar visible sin permiso en el panel (C3).
- Prompt/instrucción (resumen): el orquestador pidió `Cache-Control: no-store` en las páginas y en `/api/v1/*` (no en `/static` ni `/health`), un manejador `pageshow` que revalide la sesión, etiquetas legibles en español con una sola fuente de verdad y ocultar la barra de acciones del panel ante un 403.
- Resultado: rama `fix/67-qa-findings`; middleware en `app/main.py`, `app/core/labels.py` (mapa de etiquetas verificado contra `labels.js` por prueba), `shouldLeaveOnPageShow` en `auth.js` usado por `layout.js`, y `dashboard.js` oculta la barra con el 403. Pruebas nuevas en `tests/test_cache_headers.py` y `tests/test_labels.py`; 513 pruebas aprobadas, cobertura del 99,67 %.
- Revisión humana: el director autorizó la ejecución continua el 2026-12-05 y pidió que el proyecto funcione al 100 %; los hallazgos provienen de una pasada de QA en navegador hecha por un agente de propósito general. La verificación en navegador del arreglo queda pendiente tras el redespliegue. Las notificaciones sembradas conservan el texto anterior; los nombres de propietario o reclamante para el personal siguen como brecha B4.
- Aprendizaje: las pruebas con `TestClient` no ejercen la caché del navegador ni el bfcache; solo una pasada en navegador real los expuso. Además, la salida de Node en Windows no es UTF-8 por defecto, por lo que las pruebas que la leen deben fijar la codificación.

## 2026-12-06 · Fase 8 · agente: frontend-dev
- Objetivo: dividir la interfaz web en un portal público (pasajeros) y un portal de administración (agentes y supervisores) dentro de la misma aplicación FastAPI (issue #70).
- Prompt/instrucción (resumen): el orquestador pidió rutas `/admin/*` con redirecciones 308 desde `/staff/*` y `/supervisor/dashboard`, inicios de sesión que rechazan los roles del otro portal sin guardar la sesión, guardas de página por portal, un tema propio para la administración con contraste AA y objetivos táctiles de al menos 24 px, reutilización de los módulos compartidos, pruebas, ADR-0008 y actualización de README, ux-flows, CHANGELOG y este registro, sin modificar OpenAPI ni `api.md`.
- Resultado: rama `feat/70-public-admin-portals` y PR hacia `develop`; `app/routers/pages.py` (tablas de páginas públicas, de administración y de redirecciones), cabecera `no-store` también para las redirecciones, `app/static/css/admin.css`, módulos `auth.js`, `layout.js`, `ui.js`, `api.js` y `login.js` con lógica por portal (`data-portal`), páginas `index`, `admin/index`, `admin/login` y `admin/notifications`, y traslado de las pantallas del personal a `pages/admin` y `js/admin` con `git mv`. Pruebas nuevas de rutas, redirecciones, cabeceras y ayudantes puros de los guardas.
- Revisión humana: el director pidió la división el 2026-12-06 y eligió la opción 1 (dos puntos de entrada en la misma aplicación) en el chat. La revisión visual, la de teclado y las pruebas del flujo completo en un navegador real quedan pendientes: el agente no tiene navegador y solo verificó con pruebas automáticas, `curl` sobre una instancia local con SQLite y `node --check`.
- Aprendizaje: la separación por portal en el navegador no es un control de seguridad; quedó dicho en el ADR y en el README para no sobrestimarla. Escribir archivos con Python en Windows convierte los finales de línea, así que se editaron en modo binario para conservar CRLF y LF.

## 2026-12-06 · Fase 8 · agente: frontend-dev
- Objetivo: mejorar la calidad visual de los portales público y de administración sin cambiar API, rutas ni comportamiento (issue #72).
- Prompt/instrucción (resumen): el orquestador pidió aplicar la skill `interface-design` (brief de intención, exploración del dominio, elemento distintivo, jerarquía, tokens, estados) priorizando el portal de administración y el panel del supervisor, con contraste AA, foco visible, objetivos de 24 px y sin desbordamiento horizontal a 390 px.
- Resultado: rama `feat/72-visual-polish` y PR hacia `develop`; `styles.css` y `admin.css` rehechos sobre un sistema único de tokens, ayudantes `tagCode`, `tagLink` y `historyItem` en `labels.js`, columnas numéricas y clase de fila en `renderTable`, panel de atrasados reorganizado en `dashboard.js` y página de inicio con presentación. Verificado en navegador a 1400 px y a 390 px (marco de 390 px) y con las pruebas del repositorio.
- Revisión humana: el director instaló la skill `interface-design` y pidió las mejoras visuales el 2026-12-06; la revisión del PR queda pendiente.
- Aprendizaje: la ventana del navegador de pruebas no cambió el ancho de la ventana gráfica, por lo que el ancho móvil se emuló con un iframe del mismo origen; los módulos JavaScript quedan en la caché del navegador y hay que forzar la recarga para ver cambios.

## Retrospectiva

Cierre del proyecto al 2026-12-05, escrita por `docs-writer` con base en el repositorio y en GitHub. Pregunta guía del curso: ¿cómo utilizar IA con multiagentes para acelerar el ciclo completo de desarrollo de software sin sacrificar calidad?

### Cifras verificadas

| Medida | Valor | Cómo se verificó |
|---|---|---|
| Fases completadas | 0 a 7; la Fase 8 es este cierre | Plan del PRD, sección 11, y PR integrados |
| Pull Requests integrados | 27 (#2 y #33 a #54, #60 a #63), todos hacia `develop` | `gh pr list --state merged` |
| Issues | 36 en total: 28 cerrados antes del cierre y 8 abiertos (#30 a #32 y #55 a #59) | `gh issue list --state all` |
| Commits en `develop` | 89: 61 sin contar fusiones y 28 fusiones | `git log` |
| Autoría de los 61 commits | 100 % `Authored-by: agent:<rol>` (devops 11, backend-dev 32, architect 6, frontend-dev 4, product-analyst 3, qa-engineer 2, docs-writer 2, ux-designer 1); ninguno `Authored-by: human` | `git log --no-merges` |
| Pruebas | 490 aprobadas | `pytest` |
| Cobertura de `app/` | 99,66 % (umbral: 80 %) | `pytest --cov=app` |
| Calidad estática | ruff y bandit sin hallazgos | `docs/quality-report.md`, CI |
| Despliegue | Ubuntu 24.04 bajo WSL 2, prueba de humo 12 de 12 | `docs/deployment.md` |
| Entradas en este registro antes del cierre | 15 | Auditoría de este archivo |

Las fusiones de los PR #33 a #63 ocurrieron entre las 22:35 UTC del 2026-12-05 y las 00:13 UTC del 2026-12-06, con 27 comentarios de aprobación delegada. Esa ventana mide cuándo se integró el trabajo, no cuánto tardó escribirlo ni cuánto trabajo humano consumió; el tiempo de desarrollo no se midió.

### Auditoría de este registro

Se contrastó el registro con el formato del PRD (sección 12) y con los PR y los trailers de commit. Todas las entradas tienen los cinco campos. Brechas encontradas y su tratamiento:

| Brecha | Tratamiento |
|---|---|
| La revisión de código del `code-reviewer` (Fase 6, issue #26) no tenía entrada | Se agregó una entrada |
| No había entradas de la Fase 8 | Se agregaron dos entradas de `docs-writer` y esta retrospectiva |
| Varias entradas dicen "la revisión del `code-reviewer` queda pendiente" | Esa revisión se hizo después, de forma consolidada, en el issue #26; los PR #54 y #60 a #63 no recibieron comentario de revisión. Se deja constancia en lugar de reescribir las entradas anteriores |
| No existen entradas con agente `human` | Corresponde a los hechos: ningún commit tiene `Authored-by: human`; las decisiones del director se registran en el campo "Revisión humana" |
| Algunas entradas agrupan varios PR (por ejemplo, #38 a #41) | Se mantienen agrupadas porque la intervención fue una sola |
| El registro no contiene entradas de las conversaciones de aprobación | Las aprobaciones delegadas quedan documentadas en los comentarios de los PR y en las entradas |

### Qué funcionó

- Especificaciones primero. Partir del PRD y derivar `outcome.md`, reglas de negocio, criterios de aceptación y `api.md` antes del código redujo las contradicciones: las pruebas de contrato (`tests/test_openapi_contract.py` y `tests/test_ca_traceability.py`) no encontraron diferencias entre documento y código, y los diez criterios de aceptación tienen pruebas con su identificador. Los ADR resolvieron por escrito vacíos del PRD (transiciones del reclamo, códigos 401, 403 y 404) antes de implementarlos.
- Roles con entrega por documento. El `ux-designer` entregó `docs/design/ux-flows.md` con las brechas contra la API (B1 a B8) y el `frontend-dev` construyó sobre él; el `architect` fijó el contrato que el `backend-dev` implementó. Cada rol trabajó con un contexto acotado.
- Flujo de issues, ramas, PR y CI. Todo el trabajo quedó trazable a un issue y a un PR, con commits identificables por rol y un CI que impone ruff, bandit y cobertura mínima.
- Pruebas de comportamiento sin simular la base de datos. Las 490 pruebas ejercitan rutas, base de datos y notificaciones reales (SQLite); se mantuvo la cobertura en 99,66 %.
- Una verificación real al final. La prueba de humo del issue #29 sobre PostgreSQL y MailHog reales detectó un error que ninguna prueba anterior podía ver.
- Revisión adversarial. La lectura del `code-reviewer` identificó riesgos reales (secreto JWT de ejemplo, notificaciones que nunca se marcan como leídas) que luego se corrigieron o se registraron como mejoras.

### Qué falló o quedó limitado

- Error exclusivo de PostgreSQL detectado solo en el despliegue. `SELECT ... FOR UPDATE` sobre una consulta con `LEFT OUTER JOIN` devolvía HTTP 500 en `POST /bags/{id}/events` y `PATCH /claims/{id}/status` (issue #29, PR #63). SQLite ignora `FOR UPDATE`, así que 488 pruebas y 99,66 % de cobertura no lo detectaron: la cobertura mide líneas ejecutadas, no equivalencia con el motor de producción. La revisión ya había advertido la falta de pruebas contra PostgreSQL (M-6). La prueba de regresión solo compila la sentencia con el dialecto de PostgreSQL; la concurrencia real sigue sin probarse (issue #57).
- Revisión de código tardía y única. La definición de terminado pide revisión del `code-reviewer` en cada PR; ocurrió una vez, de forma consolidada, después de integrar 21 PR.
- Herramientas de los subagentes. Según lo reportado por el orquestador, en varias intervenciones el subagente que redactó el contenido no pudo ejecutar `git` o `gh` en su sesión y el orquestador hizo los commits, los push y los PR. El repositorio no permite distinguirlo: todos los commits de agentes comparten el autor de Git `Claude (agent:devops)` y solo el trailer `Authored-by` indica el rol. La autoría por rol es, por tanto, una convención declarada y no una prueba independiente.
- Finales de línea. Escribir archivos con scripts en Windows convirtió finales de línea y obligó a commits correctivos (PR #43 y #44); el repositorio mezcla LF y CRLF (el README y las primeras 50 líneas de este archivo usan CRLF) y `.gitattributes` solo fija LF para scripts y archivos de Docker.
- Reglas de denegación. Los agentes no pueden leer ni editar `.env.example`, de modo que las variables de Compose y SMTP y el valor de ejemplo del secreto JWT no se reflejaron allí; es una tarea pendiente del director y el README documenta las variables.
- Entorno de despliegue. No hubo servidor Ubuntu remoto: se usó Ubuntu 24.04 bajo WSL 2 con el `docker.exe` de Windows. No se verificaron cortafuegos, TLS, acceso por red ni reinicio del anfitrión. En las fases 3 y 7 el demonio de Docker no estaba disponible al inicio y la verificación se aplazó.
- Elementos sin verificar. Uso real del MCP de GitHub y de los skills; exportaciones `.png` de los diagramas; revisión visual y de teclado de la interfaz en un navegador; pruebas de carga; concurrencia en PostgreSQL; limitación de intentos de inicio de sesión (riesgo aceptado, ADR-0002).
- Contradicción de normas. La regla del repositorio sobre el trailer `Co-Authored-By` contradice la preferencia global del director y exigió su aprobación explícita (Fase 0).

### Reparto entre humano y agentes

| Quién | Qué hizo |
|---|---|
| Director (humano) | Definió el tema y el PRD, creó el repositorio y las reglas, delegó la aprobación de la Fase 0, dio su "ok" en el chat a la Fase 1 (cuya fusión ejecutó Claude con su cuenta) y el 2026-12-05 autorizó la ejecución continua de las fases 2 a 8 delegando las aprobaciones; sus decisiones quedan en el campo "Revisión humana" de cada entrada |
| Agentes (Claude Code) | Redactaron y escribieron el 100 % de los commits (61), las especificaciones, el código, las pruebas, el CI, el despliegue y la documentación, y ejecutaron los pasos de GitHub con `gh` |
| Aprobación de los PR | Los 27 PR llevan el comentario "Approved by director (executed by Claude on the user's behalf ...)"; GitHub impide aprobar el propio PR, y las fusiones las ejecutó el agente con la cuenta del director (27 fusiones con su nombre de autor) |

Aviso de honestidad: la supervisión humana efectiva fue menor que la que sugiere el flujo formal. El director delegó la aprobación de la Fase 0, aprobó en el chat la Fase 1 y, desde la Fase 2, delegó todas las aprobaciones en el agente, de modo que el control humano real fueron las reglas iniciales, el PRD y la revisión de los resultados finales, no la revisión de cada PR. Los supuestos tomados por delegación están marcados en los ADR y en las entradas de este registro y siguen sujetos a su revisión.

### Lecciones

1. La cobertura alta no sustituye la verificación en el entorno real: ejecutar la prueba de humo en PostgreSQL antes y no al final habría adelantado el hallazgo. Si el motor de pruebas difiere del de producción, hay que probar ambos en el CI (issue #57).
2. Las especificaciones verificables por máquina (contrato OpenAPI y trazabilidad de criterios de aceptación) son la mejor defensa contra la deriva entre documentos y código cuando varios agentes escriben por separado.
3. La revisión debe ocurrir por PR y antes de integrar; una revisión consolidada posterior convierte los hallazgos en deuda.
4. Los límites del entorno (reglas de denegación, herramientas disponibles por subagente, finales de línea) conviene comprobarlos al inicio con una tarea trivial, no descubrirlos a mitad del proyecto.
5. Delegar la aprobación acelera, pero traslada la responsabilidad de la calidad al diseño del proceso; por eso conviene registrar qué se verificó y qué no, como hace este registro.
6. Los agentes tienden a declarar lo que hicieron con confianza; las afirmaciones relevantes (cifras, resultados de despliegue) se verificaron con comandos y deben seguir verificándose.

### Mejoras futuras (issue #32)

Se priorizaron tres de las cinco mejoras registradas a partir de la revisión de código, documentadas en `docs/future-improvements.md`: pruebas de concurrencia en PostgreSQL (#57), limitación de intentos de inicio de sesión (#59) y marcado de notificaciones como leídas (#55). Quedan registradas sin priorizar las cabeceras de seguridad y CSP (#56) y el límite del panel (#58). Ninguna amplía el alcance del MVP.

## 2026-12-06 · Fase 8 · agente: frontend-dev
- Objetivo: que el portal público no exponga la URL del portal de administración y que los archivos locales del skill no entren al repositorio (issue #74).
- Prompt/instrucción (resumen): el director pidió eliminar el enlace directo al portal de administración de lo que ve el público, ignorar los archivos del skill instalado y abrir el PR a `main`.
- Resultado: se quitó el enlace de la portada, el rechazo de una cuenta de personal en `/login` usa un mensaje neutro sin enlace, se añadió una prueba que impide mencionar la administración en las páginas públicas y se actualizaron `.gitignore`, README, ADR-0008 y `ux-flows.md`. 572 pruebas, cobertura 99,67 %.
- Revisión humana: el director dio la instrucción en el chat el 2026-12-06; la ejecución la hizo el orquestador. Limitación: ocultar la URL es discreción del punto de entrada y no un control de acceso; la API sigue validando el rol en cada endpoint y la ruta `/admin/login` sigue existiendo para quien la conozca.
- Aprendizaje: la URL también se filtraba por el enlace del mensaje de rechazo del login público, no solo por la portada; conviene buscar todas las rutas del otro portal en los textos visibles.

## 2026-12-06 · Fase 8 · agente: frontend-dev
- Objetivo: rediseño visual v2 de ambos portales, con más color, imágenes nítidas y animaciones (issue #76).
- Prompt/instrucción (resumen): usar la skill `interface-design` para que la interfaz deje de verse simple: paleta más viva, ilustraciones propias, animaciones que respeten `prefers-reduced-motion`, contraste AA, 390 px sin desbordamiento y ningún cambio de comportamiento ni de API.
- Resultado: paleta de crepúsculo y amanecer, 16 ilustraciones SVG propias (unos 25 KB), animaciones de `transform` y `opacity`, esqueleto de carga, estados vacíos ilustrados, acceso con ilustración lateral, alertas con icono y cifras del panel que cuentan. Se añadieron pruebas de tipo de contenido, peso y recursos externos de los SVG y de que toda imagen referenciada existe. 575 pruebas, cobertura 99,67 %. Revisión en navegador a 1400 y 390 px de las 18 pantallas sin desbordamiento.
- Revisión humana: el director pidió el 2026-12-06 una interfaz más viva, con más color, imágenes nítidas 4K y animaciones; las imágenes son SVG propios en lugar de fotos rasterizadas porque son independientes de la resolución, pesan poco y no dependen de terceros. Pendiente la revisión visual del director.
- Aprendizaje: una animación con `fill-mode: both` mantiene el último fotograma y anula los estados `:hover` con `transform`; las entradas usan `backwards`. Las pruebas existentes prohíben `http` en el CSS, por lo que las ilustraciones van en archivos y no como URI de datos.

## 2026-12-06 · Fase 8 · agente: architect
- Objetivo: diseñar, antes de implementar, el cambio de alcance que elimina las cuentas de pasajero y permite consultar el equipaje con el código de compra del ticket y la cédula (issue #81).
- Prompt/instrucción (resumen): redactar ADR-0009 con alternativas, consecuencias, análisis de seguridad y límites; actualizar modelo de datos, API, reglas de negocio, criterios de aceptación, flujos de UX y una nota de cambio en el PRD; crear el backlog de implementación; sin tocar código ni pruebas.
- Resultado: ADR-0009 y el índice de ADR (con reemplazo parcial de ADR-0002, ADR-0004 y ADR-0008); entidad `tickets` con cédula guardada solo como HMAC-SHA256 con `ID_HASH_KEY`; token de consulta de 30 minutos con `typ="ticket"` aislado del token del personal; consulta `POST /tracking/lookup` con 404 uniforme y limitación por IP y por código con bloqueo y 429; contrato aprobado en la sección 10 de `api.md` (las secciones 1 a 9 siguen describiendo la versión 1.1.0 porque la prueba de contrato las compara con el OpenAPI); BR-04, BR-05, BR-09 y BR-10 reescritas y nuevas BR-11 y BR-12; CA-11 a CA-17; portal público con portada de consulta, ruta de la maleta y reclamos sin cuenta. Backlog: issues #82 a #88. Pruebas sin cambios y en verde.
- Revisión humana: el director decidió en el chat el 2026-12-06 eliminar las cuentas de pasajero y consultar con código de compra y cédula, con reclamos para el pasajero verificado. El resto (formato del código de compra, HMAC con clave propia, eliminación de `bags.flight_id`, `claims.ticket_id`, token con `typ`, 404 uniforme, parámetros de limitación, bandeja de notificaciones del personal, `GET /tracking/ticket`, migración que vacía los datos operativos) son decisiones por delegación pendientes de su revisión.
- Aprendizaje: las pruebas que leen la documentación (contrato OpenAPI y trazabilidad de criterios) impiden publicar un contrato futuro en las mismas secciones que describen el código vigente; diseñar antes de implementar exige separar "contrato aprobado" de "contrato implementado" y planificar en qué PR se mueve cada parte.

## 2026-12-06 · Fase 8 · agente: backend-dev
- Objetivo: implementar el modelo de tickets, la API del personal sin cuentas de pasajero (issue #82) y la API pública de consulta por código de compra y cédula (issue #83), según ADR-0009.
- Prompt/instrucción (resumen): seguir ADR-0009 y `docs/specs/api.md` sección 10 sin ampliar alcance; migración `0002` reversible en SQLite y PostgreSQL, `ID_HASH_KEY`, tokens tipados `staff` y `ticket`, 404 uniforme, HMAC en tiempo constante, limitador de fallos en memoria, reescritura de las pruebas existentes y trazabilidad CA-01 a CA-17, en dos ramas apiladas.
- Resultado: dos PR apilados. Entidad `tickets`, migración `0002`, endpoints del personal por ticket y `/tracking/*` con limitación por IP y por código. Ruff, bandit y pytest en verde con cobertura total superior al 99 % y servicios al 100 %; `alembic upgrade`, `downgrade` y `upgrade` comprobados en SQLite. PostgreSQL no se ejecutó (sin Docker): el SQL de la migración se revisó sin conexión.
- Revisión humana: el director decidió el alcance el 2026-12-06 (sin cuentas de pasajero, consulta con código de compra y cédula); los detalles de diseño se delegaron según ADR-0009 y quedan sujetos a su revisión.
- Aprendizaje: en Windows la escritura de texto de Python convierte LF en CRLF y genera diffs de archivo completo, por lo que hay que conservar el final de línea de cada archivo; el cuerpo 422 estándar de FastAPI repite la entrada del cliente, así que en una ruta que recibe un documento de identidad hay que sustituirlo; una prueba de contrato que lee la documentación obliga a mantener el contrato futuro fuera de las secciones leídas hasta implementarlo.

## 2026-12-06 · Fase 8 · agente: backend-dev
- Objetivo: completar la parte operativa de ADR-0009 (issue #84): seed de demostración, prueba de humo, variables de entorno y documentación del despliegue.
- Prompt/instrucción (resumen): reescribir el seed con 10 tickets de código fijo y cédulas ficticias guardadas solo como HMAC, maletas en los seis estados con rutas de eventos y reclamos en los cuatro estados (incluidos dos atrasados); reescribir `scripts/smoke_test.py` solo con la biblioteca estándar para los flujos de consulta, registro, reclamo y panel; actualizar compose, CI, README, `docs/deployment.md` y el CHANGELOG sin tocar `.env.example`.
- Resultado: seed idempotente con 3 usuarios, 6 vuelos, 10 tickets, 11 maletas, 32 eventos, 6 reclamos y 32 notificaciones (vuelve a calcular el hash si cambia `ID_HASH_KEY`); pruebas del seed ampliadas (consulta real con cada ticket, 404 uniforme, hashes sin cédula en claro, reclamos atrasados, roles); prueba de humo con `--skip-mailhog` y `--check-throttling`; compose con las variables de consulta; README con la tabla de tickets de demostración y la advertencia de la migración `0002`. Ruff, bandit y pytest en verde (777 pruebas, cobertura 99,76 %). La prueba de humo local pasó 14 de 16 pasos con 2 omitidos (MailHog y 429) y 15 de 16 con `--check-throttling`.
- Revisión humana: el director decidió el alcance el 2026-12-06 (sin cuentas de pasajero, consulta con código de compra y cédula); los detalles se delegaron y quedan sujetos a su revisión. No se verificó en Docker Compose ni en PostgreSQL, y el paso de MailHog no se ejecutó: la salida registrada es local sobre SQLite con un receptor SMTP mínimo.
- Aprendizaje: la prueba de humo comparte el contador de fallos por IP con quien la ejecuta, por lo que un 404 de verificación repetido bloquea las consultas de demostración; hubo que documentar el límite y probar el bloqueo solo con un código aleatorio inexistente. BR-03 impide repetir un estado, así que la ruta "registro, seguridad, carga, tránsito, llegada" se resolvió con la ubicación y la nota del evento `en_transito`. En esta máquina ya hay un MailHog real en el puerto 1025: una prueba local envía correo a él salvo que se cambie `SMTP_PORT`.

## 2026-12-06 · Fase 8 · agente: backend-dev
- Objetivo: corregir los hallazgos de la revisión de código del limitador de la consulta pública (issue #93, revisión de #83).
- Prompt/instrucción (resumen): verificar cada hallazgo con una prueba que falle antes de corregir; comprobación y conteo atómicos con una plaza de fallo reservada bajo el mismo cerrojo; no descartar bloqueos vigentes al llegar al tope de claves y fallar cerrado si todo está bloqueado; clientes IPv6 por prefijo /64; decidir el comportamiento sin `request.client`; que los registros de fallos de correo no contengan direcciones; que el 422 del inicio de sesión no repita la contraseña.
- Resultado: los nueve casos de prueba nuevos fallaron sobre el código anterior (40 de 40 hilos pasaron con límite 5; el bloqueo de una víctima desapareció tras inundar con 10 001 claves; con todas las entradas bloqueadas una clave nueva desalojaba un bloqueo; dos direcciones del mismo /64 no compartían contador; una petición sin cliente compartía el contador `unknown`; el traceback de `smtplib` registraba la dirección; el 422 de `/auth/login` devolvía la contraseña). Corregidos con `acquire` y `release_success` atómicos, desalojo por lotes de entradas no bloqueadas con fallo cerrado (429), `client_key` por /64, rechazo 400 sin cliente y registro solo del tipo de excepción. ADR-0009, `api.md` y CHANGELOG actualizados. Ruff, bandit y pytest en verde (797 pruebas, cobertura 99,72 %).
- Revisión humana: hallazgos del code-reviewer sobre #83; el director autorizó la ejecución continua. El diseño de la corrección (400 sin cliente, lote de desalojo del 1 %) queda sujeto a su revisión. No se probó con varios procesos ni en Docker.
- Aprendizaje: una comprobación seguida de un registro en dos pasos no es atómica aunque cada paso tenga su cerrojo; reservar antes de verificar y devolver en el éxito es el patrón. Un desalojo que mira solo la antigüedad puede borrar justo lo que el limitador debe conservar; el desalojo por lotes evita reexplorar una tabla llena en cada clave nueva.

## 2026-12-08 · Fase 8 · agente: frontend-dev
- Objetivo: implementar el portal público sin inicio de sesión de ADR-0009 (issue #85): consulta por código de compra y cédula, ruta de la maleta y reclamos.
- Prompt/instrucción (resumen): auditar el trabajo previo sin confirmar de la rama, completar lo faltante y ejecutar todas las comprobaciones; páginas `/`, `/track` y subrutas, redirecciones 308, `sessionStorage`, "Terminar consulta", 401 hacia la portada, solo `textContent` y accesibilidad.
- Resultado: el trabajo previo ya cubría rutas, páginas, módulos, estilos, pruebas y documentación; se verificó y se confirmó en cinco commits. Ruff, bandit, pytest (801 pruebas, cobertura 99 %) y pruebas de Node en verde.
- Revisión humana: pendiente la revisión del code-reviewer y del director; el recorrido manual (consulta en menos de 1 minuto, reclamo en menos de 3) no se realizó en un navegador.
- Aprendizaje: `node --test tests/js` falla en Windows con un directorio; hay que pasar los archivos `*.test.mjs`. Las herramientas de Python están en `.venv/Scripts` y no en el PATH.

## 2026-12-08 · Fase 8 · agente: frontend-dev
- Objetivo: modernizar el formulario de consulta de la portada pública (issue #85) sin cambiar rutas ni contrato de la API.
- Prompt/instrucción (resumen): tarjeta centrada con jerarquía, entradas de 48 px o más con iconos SVG, estados del botón (carga con spinner), errores por campo y alertas 404/429, ayuda de formato, vista previa de la normalización, nota de privacidad, móvil primero, contraste AA, foco visible y `prefers-reduced-motion`.
- Resultado: nueva tarjeta con franja de marca, insignia, iconos dentro de los campos, entradas de 56 px, botón con spinner y vista previa "Se leerá como ...", todo con `textContent` y sin `innerHTML`. Se agregó una prueba de marcado. Ruff, bandit, pytest y pruebas de Node en verde.
- Revisión humana: pendiente; no se verificó en un navegador real a 390 px ni con lector de pantalla. No existía el archivo de la habilidad `interface-design`, por lo que se siguió el lenguaje visual de `styles.css`.
- Aprendizaje: `setSubmitting` reemplaza el texto del botón, así que el spinner se añade con una clase y un pseudoelemento en lugar de insertar nodos. Las pruebas existentes exigen el marcado exacto de `label` e `input`, por lo que los iconos van en un contenedor aparte.

## 2026-12-08 · Fase 8 · agente: frontend-dev
- Objetivo: encapsular la consulta de la portada como un mini formulario con el mismo sistema de diseño (issue #85).
- Prompt/instrucción (resumen): usar el texto indicado, hacer un componente compacto y autocontenido con los tokens existentes y aplicar la habilidad `design-taste-frontend` solo en sus principios aplicables a un formulario funcional.
- Resultado: la tarjeta pasa a `.mini-form` (26 rem, radio y sombra del sistema, sin degradado ni insignia grande, campos y botón de 48 px, espaciado de 4 px). Se conservan ids, validación, vista previa, estado de carga y alertas. El texto ya coincidía con el solicitado. No se tocaron rutas, API ni administración.
- Revisión humana: pendiente; no se verificó visualmente en un navegador real ni a 390 px. No se ejecutaron los verificadores de la habilidad porque arman un gate y crean archivos en el repositorio y están pensados para sitios de marketing.
- Aprendizaje: de la habilidad solo aplican bordes iguales, espaciado consistente, texto directo y microinteracciones discretas; fotos, escenas y entradas animadas del hero no encajan en un formulario dentro de una aplicación.

## 2026-12-08 · Fase 8 · agente: frontend-dev
- Objetivo: que el campo de identidad de la consulta pública no sea específico de Panamá y acepte cédula o pasaporte (issue #85).
- Prompt/instrucción (resumen): decisión del director de aceptar cualquier documento de identidad; cambiar solo textos visibles y documentación, sin renombrar el campo `cedula`, la columna `cedula_hash` ni crear migraciones.
- Resultado: primera versión con la etiqueta "Cédula o pasaporte"; el director la reemplazó después por "ID de compra" y "Número de pasaporte" (ejemplo `PA1234567`), con 404 y mensajes de campo actualizados, y pidió un formulario enmarcado con texto más grande (panel con borde y divisor, etiquetas de 1,125 rem, entradas de 60 px). Pruebas con valores tipo pasaporte (`PA1234567`, `pa-123 4567`) en Node y Python, documentación actualizada y adenda en ADR-0009. La validación del servidor (`^[A-Z0-9]{4,20}$`) ya admitía pasaportes.
- Revisión humana: pendiente; no se verificó en un navegador real.
- Aprendizaje: conservar el nombre interno `cedula` evita una migración y una ruptura del contrato; el costo es un nombre menos preciso, documentado en la adenda.

## 2026-12-14 · Fase 8 · agente: backend-dev
- Objetivo: corregir la identidad del pasajero en el detalle de reclamo y de maleta del personal (issue #96), que mostraba "undefined" por leer `claimant_id`.
- Prompt/instrucción (resumen): opción B del director; guardar solo una forma enmascarada del pasaporte (últimos 4 caracteres) en `tickets.passport_masked`, mostrarla con el nombre y el código de compra, rellenarla desde el seed y documentarlo en una adenda de ADR-0009.
- Resultado: función `mask_cedula`, migración 0003, modelo, seed con rellenado idempotente y contador, campo `passenger_document` en `BagOut` y `ClaimOut`, cambios en `claim-detail.js` y `bag-detail.js` (este último leía también `owner_id`), pruebas y documentación. Tres commits locales (backend, frontend, documentación); sin push ni PR.
- Revisión humana: pendiente del code-reviewer y del director. No se verificó en un navegador real ni sobre PostgreSQL.
- Aprendizaje: `ticket_code` y `passenger_name` ya se exponían, por lo que el cambio de API se redujo a un campo. El detalle de maleta tenía el mismo defecto que el de reclamo; conviene buscar con `rg` otros usos de campos eliminados tras una migración de modelo.

## 2026-12-14 · Fase 8 · agente: backend-dev
- Objetivo: ampliar el seed con diez pasajeros ficticios de demostración, con 1 a 3 maletas al azar y varios reclamos, para que los portales parezcan una plataforma realista (issue #98).
- Prompt/instrucción (resumen): usar `random.Random` con semilla fija dentro de una función pura para que el plan sea determinista e idempotente, cubrir los seis estados de maleta y los tres tipos y cuatro estados de reclamo con al menos dos atrasados, respetar BR-03, BR-05, BR-06 y BR-07 y seguir rellenando `passport_masked`.
- Resultado: `app/seed.py` con tres vuelos nuevos, diez pasajeros con plantillas de maletas y la función `plan_random_bags`; el resultado es 10 vuelos, 21 tickets, 36 maletas, 104 eventos, 15 reclamos y 95 notificaciones. Pruebas nuevas de determinismo, rango de maletas, cobertura, reglas de negocio e idempotencia; documentación en README y CHANGELOG. Ruff, bandit y pytest (865 pruebas) en verde; el seed se ejecutó dos veces sobre SQLite temporal y la segunda no creó nada. Solo commits locales, sin push ni PR.
- Revisión humana: pendiente del code-reviewer y del director. No se ejecutó el seed sobre PostgreSQL.
- Aprendizaje: el generador solo decide cuántas de las tres plantillas de cada pasajero se incluyen, con una semilla fija; la semilla se eligió buscando un plan con 8 a 12 reclamos que cubra todos los estados y tipos. Cerca del 85 % de las semillas lo cumplen, pero no todas, así que las pruebas fijan este plan y una semilla nueva debe volver a comprobarse. La revisión corrigió una redacción anterior que prometía cobertura "sea cual sea el número de maletas".

## 2026-12-14 · Fase 8 · agente: backend-dev, frontend-dev y docs-writer
- Objetivo: agregar un flujo público "Perdí mi maleta" donde el pasajero se identifica con número de vuelo, pasaporte y fecha del vuelo (sin el ID de compra), ve cuántas maletas tiene registradas, elige un tipo de reclamo por maleta, lo crea y ve el registro de su caso (issue #99).
- Prompt/instrucción (resumen): segundo endpoint de consulta bajo `/tracking` con el mismo token y la misma respuesta, 404 uniforme y limitación BR-12 por IP y por vuelo con el limitador existente, decisión explícita de la zona horaria de la fecha, página `/lost-bag` con validación en un módulo puro, reutilizar el formulario de reclamo existente, pruebas, ADR-0010 y documentación.
- Resultado: `POST /tracking/lookup-by-flight` (hora de Panamá, UTC-5; menor `id` si hay varias coincidencias), espacio de claves `flight` en `LookupLimiter` con `LOOKUP_MAX_FAILURES_PER_FLIGHT`, página `/lost-bag`, botón en la portada, preselección de maleta y tipo en `claim-new.js`, paso opcional en la prueba de humo, `tests/test_flight_lookup.py` (CA-18 y CA-19), `tests/js/lost-bag.test.mjs` y pruebas estáticas de páginas; ADR-0010, `api.md`, criterios de aceptación, `ux-flows.md`, README y CHANGELOG. Verificado con un servidor local sobre SQLite temporal: consulta correcta, 404 idénticos y reclamo creado con el token. Tres commits locales (backend, frontend, documentación); sin push ni PR.
- Revisión humana: pendiente del code-reviewer y del director. No se verificó en un navegador real (no hay navegador automatizado), solo con llamadas HTTP, pruebas de Node y pruebas estáticas; tampoco sobre PostgreSQL.
- Aprendizaje: reutilizar el limitador para una clave compartida por muchos pasajeros obligó a cambiar una regla: el éxito de la consulta por código reinicia el contador, pero en la clave de vuelo permitiría que un pasajero con datos válidos borrara los fallos de quien prueba pasaportes ajenos, así que allí solo devuelve su plaza (hay una prueba que lo fija). El día del vuelo depende de la zona horaria y la interfaz usa la del navegador, por lo que se fijó la de Panamá y se documentó como límite conocido. El 404 se dejó con el cuerpo de la consulta por código (instrucción literal), aunque su texto menciona el ID de compra; la página muestra su propio mensaje.

## 2026-12-14 · Fase 8 · agente: frontend-dev, backend-dev y qa-engineer
- Objetivo: consolidar el portal público sin inicio de sesión y la identidad del pasajero en el panel del personal, y verificar los flujos con datos de demostración (PR #95 del issue #85, PR #97 del issue #96, PR #100 del issue #98, PR #101 del issue #99 y PR #103 del issue #102).
- Prompt/instrucción (resumen): el director ordenó por chat, en pasos sucesivos, el portal público con consulta por código de compra y pasaporte, el pasaporte enmascarado y el nombre del pasajero en el detalle del personal, diez pasajeros aleatorios en el seed, el flujo "Perdí mi maleta" y una guía de pruebas visuales con pasajeros y escenarios de demostración.
- Resultado: cinco PR fusionados en `develop` (#95, #97, #100, #101, #103) con sus pruebas, documentación y entradas de CHANGELOG; la guía `docs/pruebas-visuales.md`.
- Revisión humana: el director aprobó por órdenes en el chat y las aprobaciones y fusiones las ejecutó Claude con la cuenta del director, porque GitHub no permite aprobar el propio PR. No hubo revisión visual del director en un navegador real que conste en el repositorio.
- Aprendizaje: dividir el trabajo en un issue y un PR por cambio mantuvo cada fusión pequeña y revisable; la guía de pruebas visuales sirve para que una persona repita las verificaciones que las pruebas automatizadas no cubren.

## 2026-12-15 · Fase 8 · agente: devops
- Objetivo: publicar en `main` la versión con el portal público, "Perdí mi maleta", el pasaporte enmascarado y los datos de demostración, y desplegarla en Railway.
- Prompt/instrucción (resumen): el director ordenó por chat fusionar `develop` en `main` (PR #104) y desplegar la aplicación en Railway con una dirección pública.
- Resultado: PR #104 fusionado en `main`; aplicación desplegada en Railway y accesible en https://app-production-d145ea71.up.railway.app.
- Revisión humana: aprobación por orden en el chat; la fusión la ejecutó Claude con la cuenta del director. La configuración de Railway y su base de datos no están descritas en `docs/deployment.md`, que documenta el despliegue con Docker Compose.
- Aprendizaje: el despliegue en un servicio gestionado exige las mismas variables de entorno que Compose (`JWT_SECRET`, `ID_HASH_KEY`); los secretos se cargan en el servicio y no en el repositorio.

## 2026-12-15 · Fase 8 · agente: frontend-dev y backend-dev
- Objetivo: retirar la pantalla "Registrar maleta" del portal de administración, que enviaba un cuerpo desfasado y fallaba con error de validación (issue #105, PR #106), y publicar el cambio (PR #107).
- Prompt/instrucción (resumen): el director ordenó por chat eliminar la interfaz rota en lugar de repararla, conservando `POST /api/v1/bags` sin cambios, y luego fusionar `develop` en `main`.
- Resultado: se eliminan las rutas `/admin/bags/new` y `/staff/bags/new`, la plantilla, el script, las entradas de menú y el botón de la lista, con pruebas actualizadas y entrada en CHANGELOG; PR #106 fusionado en `develop` y PR #107 fusionado en `main`.
- Revisión humana: aprobación por orden en el chat; aprobaciones y fusiones ejecutadas por Claude con la cuenta del director.
- Aprendizaje: retirar una pantalla desfasada fue más seguro que repararla porque el RF-02 sigue cubierto por la API; la omisión se documentó para que no parezca una regresión.

## 2026-12-15 · Fase 8 · agente: docs-writer
- Objetivo: preparar el paquete de entrega: índice `ENTREGA.md` con direcciones de GitHub y rutas dentro del zip, entradas del registro de IA y versión 2.0.0 del CHANGELOG (issue #108).
- Prompt/instrucción (resumen): crear un índice por cada elemento de la sección 12 del PRD verificando que cada archivo exista, advertir que el repositorio es privado, convertir "Unreleased" en la versión 2.0.0 sin inventar contenido y exportar los diagramas a PNG solo si hay herramienta local.
- Resultado: `ENTREGA.md`, entradas nuevas en `docs/ai-log.md` y sección `[2.0.0] - 2026-12-15` en `CHANGELOG.md`. No se exportaron PNG: no hay CLI de draw.io instalada y no se instaló nada. No hay un `architecture.md` en `docs/specs/`; el índice lo declara y apunta a `docs/architecture/README.md`, los `.drawio` y los ADR.
- Revisión humana: pendiente del director. Las direcciones de GitHub no se abrieron una a una (el repositorio es privado); las rutas locales sí se comprobaron. La etiqueta `v2.0.0` no existe todavía.
- Aprendizaje: conviene comprobar la existencia de cada ruta antes de listarla; el PRD pide una spec `architecture` que el proyecto cubrió con un directorio y no con un archivo.
