# BagTrack

[![CI](https://github.com/Reelez/bagtrack/actions/workflows/ci.yml/badge.svg)](https://github.com/Reelez/bagtrack/actions/workflows/ci.yml)

## Qué es

BagTrack es una aplicación web de seguimiento y reclamo de equipaje para una aerolínea. Cuando una maleta se retrasa o se pierde, el pasajero consulta su estado y presenta un reclamo en línea, el personal actualiza los estados y atiende los reclamos, y el supervisor ve en un solo panel los reclamos abiertos y los atrasados. Es el proyecto final individual de Tópicos Especiales II (1GS-241), UTP, y se desarrolló con agentes de IA (Claude Code) en todo el ciclo: requerimientos, arquitectura, código, pruebas, revisión, CI/CD, despliegue y documentación. Es un MVP con datos simulados, sin reservas, pagos ni integración con sistemas reales.

Pregunta guía del curso: ¿cómo utilizar IA con multiagentes para acelerar el ciclo completo de desarrollo de software sin sacrificar calidad? La respuesta documentada, con sus límites, está en `docs/ai-log.md` (sección "Retrospectiva").

## Estado

Versión 1.0.0 en la rama `develop` (ver `CHANGELOG.md`): las fases 0 a 7 del PRD están completas y la Fase 8 (cierre) es la documentación. Cifras verificadas el 2026-12-05:

| Aspecto | Valor |
|---|---|
| Pruebas automatizadas | 490, todas aprobadas |
| Cobertura de `app/` | 99,66 % (mínimo exigido: 80 %) |
| Calidad | `ruff` y `bandit` sin hallazgos |
| CI | GitHub Actions en verde sobre `develop` |
| Despliegue | Docker Compose en Ubuntu 24.04 bajo WSL 2; prueba de humo 12 de 12 pasos |
| Pull Requests integrados antes de la Fase 8 | 27, todos hacia `develop` |
| Issues | 36 (28 cerrados antes de la Fase 8) |

Limitaciones conocidas (detalle en `docs/closing-checklist.md`): no hay servidor Ubuntu remoto, TLS ni limitación de intentos de inicio de sesión; las pruebas usan SQLite y la concurrencia en PostgreSQL no tiene pruebas automatizadas (issue #57); la interfaz no se verificó con un navegador automatizado; los diagramas no tienen exportación `.png`.

## Funcionalidades por rol

| Rol | Qué puede hacer |
|---|---|
| Pasajero (sin cuenta) | No tiene cuenta ni inicio de sesión (ADR-0009): consulta sus maletas con el código de compra de su ticket y su cédula y, una vez verificado, presenta y sigue reclamos de ese ticket. La API pública es `/tracking/*` y la interfaz llega con los issues #85 y #86 |
| `agent` | Iniciar sesión en el portal de administración, ver un ticket por su código, registrar maletas con el código de compra, cambiar su estado con ubicación y nota, listar reclamos con filtros por estado y tipo y cambiarles el estado con comentario, y ver la bandeja de notificaciones |
| `supervisor` | Todo lo del agente, más el panel con totales por estado, reclamos abiertos y reclamos atrasados (más de 48 horas sin resolverse) |

Cada cambio de estado de una maleta o de un reclamo crea exactamente una notificación para el ticket de la maleta, guardada en la base de datos y enviada por SMTP a MailHog si el ticket tiene correo (si no, solo se guarda con `sent_at` nulo). Las reglas de negocio BR-01 a BR-12 y los criterios de aceptación CA-01 a CA-17 están en `docs/specs/`.

## Stack

| Capa | Tecnología |
|---|---|
| Lenguaje | Python 3.12 |
| Backend | FastAPI, SQLAlchemy 2.x, Alembic |
| Base de datos | PostgreSQL 16 (SQLite solo en pruebas) |
| Frontend | HTML y JavaScript sin frameworks, servido por FastAPI |
| Autenticación | JWT (HS256) con roles; contraseñas con bcrypt |
| Correo simulado | MailHog |
| Pruebas | pytest, pytest-cov, httpx; pruebas de ayudantes de JavaScript con Node (opcional) |
| Calidad | ruff, bandit |
| CI/CD y despliegue | GitHub Actions; Docker Compose |

## Instalación y ejecución local

Requiere Python 3.12. Las variables de entorno se definen en `.env` (copiar desde `.env.example`; `.env` está ignorado por Git; al menos `DATABASE_URL`, `JWT_SECRET` e `ID_HASH_KEY`). La aplicación no arranca si `JWT_SECRET` falta, es el valor de ejemplo `change-me` o tiene menos de 32 caracteres; el algoritmo es siempre HS256. `ID_HASH_KEY` es la clave del HMAC-SHA256 con el que se guarda la cédula de los tickets (la cédula nunca se guarda en claro; ADR-0009): también es obligatoria, de al menos 32 caracteres, distinta de `JWT_SECRET` y de los valores de ejemplo, y la aplicación no arranca si no cumple; cambiarla invalida los hashes guardados y exige volver a cargar los tickets (`python -m app.seed`). Genera un secreto con `python -c "import secrets; print(secrets.token_urlsafe(48))"`. El valor por defecto de `DATABASE_URL` apunta a PostgreSQL en `localhost`; para ejecutar sin contenedores puedes usar SQLite (`DATABASE_URL=sqlite:///./bagtrack.db`, como hace el CI para las migraciones).

```bash
python -m venv .venv
source .venv/bin/activate              # Windows: .venv/Scripts/activate
pip install -r requirements-dev.txt

alembic upgrade head                   # aplica las migraciones
python -m app.seed                     # carga los datos simulados (RF-11)
uvicorn app.main:app --reload          # http://localhost:8000 (GET /health, /docs)
```

Con la aplicación en marcha, abre http://localhost:8000/ (redirige a `/login`) e inicia sesión con un usuario de demostración (ver "Datos simulados").

## Ejecución con Docker Compose

`docker-compose.yml` levanta tres servicios: `app` (imagen construida con el `Dockerfile`), `db` (PostgreSQL 16) y `mailhog`. La imagen usa `python:3.12-slim`, instala solo `requirements.txt`, se ejecuta con un usuario sin privilegios (`bagtrack`) y declara un `HEALTHCHECK` sobre `GET /health`. Al iniciar, `docker/entrypoint.sh` ejecuta `alembic upgrade head` y después `uvicorn` en `0.0.0.0:8000`; si la migración falla, el contenedor termina con error y `restart: unless-stopped` lo reintenta. `app` espera a que `db` esté sano y a que `mailhog` haya arrancado.

```bash
# .env en la raíz con, como mínimo, JWT_SECRET e ID_HASH_KEY (no se versiona)
docker compose build                       # construye la imagen de la aplicación
docker compose up -d                       # levanta app, db y mailhog y aplica migraciones
docker compose ps                          # app y db deben aparecer como "healthy"
docker compose exec app python -m app.seed # carga los datos simulados
python3 scripts/smoke_test.py              # prueba de humo: PASS o FAIL por paso
docker compose logs -f app                 # registros de la aplicación
docker compose down                        # detiene (el volumen se conserva; -v lo borra)
```

URLs: aplicación y documentación de la API en http://localhost:8000 (`/health`, `/docs`) y correos simulados en http://localhost:8025. Para levantar solo los servicios de apoyo en desarrollo local: `docker compose up -d mailhog db`; con esa base, `DATABASE_URL=postgresql+psycopg://bagtrack:bagtrack@localhost:5432/bagtrack`.

`scripts/smoke_test.py` solo usa la biblioteca estándar y acepta `--base-url` y `--mailhog-url`. El despliegue se verificó en Ubuntu 24.04 bajo WSL 2, no en un servidor remoto; el procedimiento completo, la salida real y los comandos de reinicio están en `docs/deployment.md`.

### Variables de entorno

Compose lee el archivo `.env` de la raíz para interpolar estos valores. No se guardan secretos en el repositorio. Los valores por defecto de PostgreSQL y SMTP son solo para desarrollo local.

| Variable | Obligatoria | Defecto | Descripción |
|---|---|---|---|
| `JWT_SECRET` | Sí | ninguno | Secreto de firma de al menos 32 caracteres; `docker compose` se detiene con un mensaje claro si falta y la aplicación valida longitud y valores de ejemplo al arrancar |
| `ID_HASH_KEY` | Sí | ninguno | Clave de al menos 32 caracteres, distinta de `JWT_SECRET`, para el HMAC-SHA256 de la cédula de los tickets; `docker compose` se detiene con un mensaje claro si falta y la aplicación la valida al arrancar igual que `JWT_SECRET`. Genérala con `python -c "import secrets; print(secrets.token_urlsafe(48))"` |
| `JWT_EXPIRE_MINUTES` | No | `60` | Vigencia del token del personal |
| `TICKET_TOKEN_EXPIRE_MINUTES` | No | `30` | Vigencia del token de consulta del pasajero |
| `LOOKUP_MAX_FAILURES_PER_IP`, `LOOKUP_MAX_FAILURES_PER_TICKET` | No | `10`, `5` | Fallos de consulta que bloquean una IP o un código de compra (BR-12) |
| `LOOKUP_WINDOW_SECONDS`, `LOOKUP_LOCKOUT_SECONDS` | No | `900`, `900` | Ventana de conteo y duración del bloqueo; el contador vive en memoria de un proceso y se pierde al reiniciar |
| `DATABASE_URL` | Solo en ejecución local | Ver `app/core/config.py` | URL de la base; en Compose se construye con `POSTGRES_*` apuntando al host `db` |
| `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` | No | `bagtrack` | Credenciales del contenedor `db`; cámbialas fuera de desarrollo |
| `SMTP_HOST`, `SMTP_PORT` | No | `localhost`, `1025` | Servidor SMTP; en Compose son `mailhog` y `1025` y no se leen de `.env` |
| `SMTP_FROM` | No | `no-reply@bagtrack.local` | Remitente de las notificaciones |

ADR-0004 nombra las variables `MAIL_HOST` y `MAIL_PORT`; la configuración y el envío usan `SMTP_HOST` y `SMTP_PORT` (nombres de `app/core/config.py`). Si la contraseña de PostgreSQL contiene caracteres reservados de URL, debe codificarse como porcentaje o evitarse.

Exposición de puertos: `db` (5432) y `mailhog` (1025 y 8025) se publican solo en `127.0.0.1`. El servicio `app` publica el 8000 en `0.0.0.0` para que el servidor sea accesible desde la red; restringe el acceso con el cortafuegos del servidor (por ejemplo, `ufw`) o un proxy inverso con TLS. La aplicación no incluye TLS ni limitación de intentos de inicio de sesión (riesgo aceptado en ADR-0002; mejora futura en el issue #59).

## Pruebas y calidad

```bash
ruff check . && ruff format --check .  # lint y formato
bandit -r app                          # seguridad
pytest --cov=app --cov-report=term-missing   # 490 pruebas con cobertura
```

Las pruebas usan SQLite en memoria; no requieren PostgreSQL ni Docker. Si Node.js está instalado, `pytest` ejecuta además las pruebas de las funciones puras de JavaScript (`tests/js/helpers.test.mjs`); sin Node se omiten. Los criterios de aceptación CA-01 a CA-10 tienen pruebas con su identificador en el nombre y una prueba (`tests/test_ca_traceability.py`) verifica que la tabla de trazabilidad coincida con el código; otra (`tests/test_openapi_contract.py`) compara el OpenAPI real con `docs/specs/api.md`. Resultados medidos, rendimiento y límites en `docs/quality-report.md`.

### Integración continua

El workflow `.github/workflows/ci.yml` se ejecuta en cada `push` y en cada Pull Request hacia `develop` y `main`, con permisos mínimos (`contents: read`) y sin secretos del repositorio. En un único job (Python 3.12 con caché de `pip` y Node.js 20) ejecuta en orden:

1. `ruff check .` y `ruff format --check .`.
2. `bandit -r app`.
3. `pytest --cov=app --cov-report=term-missing --cov-fail-under=80`, que incluye las pruebas de JavaScript.
4. `alembic upgrade head` sobre SQLite como prueba de humo de las migraciones.

Los únicos valores de entorno son un `JWT_SECRET` y un `ID_HASH_KEY` ficticios, distintos entre sí y de 40 o más caracteres, válidos solo para CI. Para reproducir el pipeline en local, ejecuta los mismos comandos.

## Datos simulados (seed, RF-11)

`python -m app.seed` carga datos de demostración en la base configurada en `DATABASE_URL` (aplicar antes `alembic upgrade head`). Funciona en SQLite y en PostgreSQL.

```bash
python -m app.seed            # carga los datos; ejecutarlo de nuevo no duplica nada
python -m app.seed --reset    # elimina las maletas del seed (con eventos, reclamos y notificaciones) y las vuelve a cargar con fechas nuevas
```

Contenido: 3 usuarios del personal (1 `supervisor`, 2 `agent`), 6 vuelos, 10 tickets (uno por persona y vuelo, con la cédula guardada solo como HMAC; seed mínimo del issue #82, el conjunto de demostración completo es el issue #84) (el prefijo del número identifica a la aerolínea: CM, AV, IB, AA, DL, UA), 14 maletas en los seis estados con su historial de eventos, 7 reclamos en los cuatro estados (dos atrasados, con más de 48 horas sin resolverse) y las notificaciones correspondientes, marcadas como enviadas solo si el ticket tiene correo. Con `--reset` se conservan los usuarios y vuelos existentes y los datos que no pertenecen al seed.

Credenciales de demostración (solo para desarrollo y pruebas; la contraseña es pública, se guarda con hash bcrypt y no debe usarse en ningún entorno real; está definida en la constante `DEMO_PASSWORD` de `app/seed.py`):

| Rol | Correo | Contraseña |
|---|---|---|
| `supervisor` | `supervisor@example.com` | `Demo12345` |
| `agent` | `agent1@example.com`, `agent2@example.com` | `Demo12345` |

Tickets de demostración (códigos y cédulas públicos, solo para desarrollo): ver `TICKETS` en `app/seed.py`; por ejemplo `K7ANA2` con la cédula `8-100-0001`.

## Interfaz web

Aviso (ADR-0009): las pantallas del portal público de esta sección (inicio de sesión, registro, mis maletas y mis reclamos) corresponden a la versión 1.1.0 y llaman a endpoints que ya no existen (la API de reemplazo ya está en `/tracking/*`); el issue #85 las reemplaza por la consulta con código de compra y cédula. El portal de administración sigue funcionando salvo el formulario de registrar maleta y las columnas de dueño, que se actualizan en el issue #86.

La interfaz es HTML y JavaScript sin frameworks, servida por FastAPI (ADR-0005; diseño en `docs/design/ux-flows.md`). Son dos portales dentro de la misma aplicación (ADR-0008): el portal público para pasajeros y el portal de administración para agentes y supervisores. Cada uno tiene su propio inicio de sesión y su propia apariencia; el portal de administración usa el encabezado oscuro "BagTrack Administración" con la insignia del rol.

| Portal | Entrada | Rol | Pantalla de inicio | Usuario de demostración |
|---|---|---|---|---|
| Público | `/` (presentación) y `/login` | `passenger` | `/passenger/bags` | `ana@example.com` |
| Administración | `/admin` y `/admin/login` | `agent` | `/admin/bags` | `agent1@example.com` |
| Administración | `/admin` y `/admin/login` | `supervisor` | `/admin/dashboard` | `supervisor@example.com` |

La contraseña de demostración es la indicada en la sección de datos simulados. Cada formulario de inicio de sesión solo acepta los roles de su portal: si un agente o supervisor entra por `/login`, o un pasajero por `/admin/login`, la sesión se descarta de inmediato (no se guarda en `sessionStorage`) y se muestra un mensaje (en el portal público es neutro y no enlaza ni nombra la administración; en `/admin/login` enlaza al portal público). Las páginas de cada portal redirigen a quien tenga el rol del otro portal (el personal va a `/admin` y el pasajero a `/`), y al cerrar sesión cada portal vuelve a su propio inicio de sesión. `/admin` sin sesión lleva a `/admin/login`.

Límite honesto: esta separación es de interfaz. Los guardas de página se ejecutan en el navegador y cualquiera puede abrir un cascarón HTML; lo que protege los datos es la API, que valida el JWT y el rol en cada endpoint (ADR-0002). El contrato de la API no cambió.

- Portal público: presentación (`/`), inicio de sesión (`/login`), registro (`/register`), mis maletas con historial de estados (`/passenger/bags`), presentar un reclamo (`/passenger/claims/new?bag_id=<id>`), mis reclamos (`/passenger/claims`) y notificaciones (`/notifications`). El registro público crea siempre pasajeros.
- Portal de administración, personal (`agent` y `supervisor`): maletas con búsqueda por etiqueta exacta y estado (`/admin/bags`), registrar maleta (`/admin/bags/new`), detalle de maleta con cambio de estado, ubicación y nota (`/admin/bags/view?id=<id>`), reclamos con filtros por estado y tipo (`/admin/claims`), detalle de reclamo con cambio de estado y comentario (`/admin/claims/view?id=<id>`) y notificaciones (`/admin/notifications`). Los selectores solo ofrecen las transiciones permitidas; el servidor sigue validando.
- Supervisor (`/admin/dashboard`, RF-10): reclamos abiertos y atrasados, total de maletas, distribución de maletas y reclamos por estado y tabla de reclamos atrasados enlazada a su detalle. Un agente que abre la ruta recibe el mensaje de acceso denegado (403 de la API); un pasajero es redirigido a `/`.
- URLs anteriores: `/staff/*` y `/supervisor/dashboard` redirigen con 308 a su equivalente en `/admin/*`, conservando la cadena de consulta.

Notas técnicas:

- Los archivos estáticos están en `app/static/` (`/static/...`); las páginas HTML son cascarones sin datos, servidos por `app/routers/pages.py` y excluidos del esquema OpenAPI. Los datos llegan solo desde `/api/v1`.
- El token JWT se guarda en `sessionStorage` (la sesión termina al cerrar la pestaña); un 401 limpia la sesión y vuelve al login.
- Todo texto que viene de la API se inserta con `textContent`; una prueba impide patrones de inyección de HTML en los módulos JavaScript.
- No hay navegador automatizado en las pruebas: la verificación visual es manual y no se registró una revisión visual y de teclado completa.

## Endpoints disponibles

Prefijo `/api/v1`. Contrato completo en `docs/specs/api.md`; la documentación interactiva está en `/docs`.

| Endpoint | Descripción |
|---|---|
| `POST /tracking/lookup` | Público: verifica código de compra y cédula y devuelve un token de consulta de 30 minutos, el resumen del ticket y sus maletas; 404 uniforme y 429 con `Retry-After` tras demasiados fallos (RF-04) |
| `GET /tracking/ticket`, `GET /tracking/bags`, `GET /tracking/bags/{id}` | Con token de consulta: resumen, maletas del ticket y detalle con la ruta (RF-04) |
| `POST /tracking/claims`, `GET /tracking/claims`, `GET /tracking/claims/{id}` | Con token de consulta: crear y consultar reclamos del ticket (RF-05, RF-06) |
| `POST /auth/login` | Inicia sesión del personal (agent, supervisor) y devuelve un JWT con `typ = "staff"` (RF-01) |
| `GET /tickets/{code}` | Muestra un ticket por su código de compra (agent, supervisor; RF-02) |
| `POST /bags` | Registra una maleta por `ticket_code` (agent, supervisor; RF-02) |
| `POST /bags/{id}/events` | Cambia el estado de una maleta y notifica al ticket (agent, supervisor; RF-03) |
| `GET /bags` | Lista todas las maletas con filtros `status`, `tag_code`, `ticket_code` y paginación (agent, supervisor; RF-04) |
| `GET /bags/{id}` | Detalle de una maleta (agent, supervisor; RF-04) |
| `GET /bags/{id}/events` | Historial de estados en orden cronológico (RF-04) |
| `GET /claims` | Lista reclamos con filtros opcionales `status` y `type` y paginación (agent, supervisor; RF-07) |
| `GET /claims/{id}` | Detalle de un reclamo (agent, supervisor; RF-07) |
| `PATCH /claims/{id}/status` | Cambia el estado de un reclamo con comentario (obligatorio en `resuelto` y `rechazado`) y notifica al ticket (agent, supervisor; RF-08) |
| `GET /notifications` | Bandeja de notificaciones de todos los tickets, de la más reciente a la más antigua, con filtro `ticket_code` y paginación (agent, supervisor; RF-09) |
| `GET /dashboard` | Panel del supervisor: totales por estado, reclamos abiertos y atrasados; 403 para `agent` (RF-10) |

## Cómo trabajan los roles de agentes

El proyecto usa nueve subagentes de Claude Code definidos en `.claude/agents/`. El director (autor del proyecto) decide cuándo interviene cada uno y aprueba cada fase; en este proyecto delegó las aprobaciones y autorizó la ejecución continua de las fases 2 a 8 el 2026-12-05 (ver la retrospectiva en `docs/ai-log.md`).

| Agente | Fase del ciclo | Aportes en este repositorio |
|---|---|---|
| `product-analyst` | Descubrimiento y backlog | `docs/specs/` (outcome, reglas de negocio, criterios de aceptación) y los issues del backlog (PR #33) |
| `architect` | Arquitectura | Diagrama original, ADR-0001 a ADR-0007, modelo de datos y especificación de la API (PR #34, #35 y #36) |
| `ux-designer` | UX/UI | `docs/design/ux-flows.md` con pantallas y wireframes (PR #50) |
| `backend-dev` | Desarrollo | API, modelos, migraciones, reglas de negocio, notificaciones, panel y seed (PR #37 a #49) y remediación de la revisión (PR #60) |
| `frontend-dev` | Desarrollo | Pantallas de pasajero, personal y supervisor (PR #51, #52 y #53) |
| `qa-engineer` | Testing | Trazabilidad de criterios de aceptación, contrato OpenAPI, rendimiento e informe de calidad (PR #61) |
| `code-reviewer` | Code review | Revisión de código de la Fase 6, publicada como comentario del issue #26 |
| `devops` | Despliegue | Fase 0, MailHog (PR #42), CI (PR #54), Dockerfile y Compose (PR #62), despliegue y prueba de humo (PR #63) |
| `docs-writer` | Feedback y mejoras | README, CHANGELOG, AI Log, retrospectiva y presentación (Fase 8) |

Los tres skills de `.claude/skills/` (`pr-checklist`, `conventional-commits` y `ai-log-entry`) guían la lista de verificación de los PR, el formato de commits y las entradas del AI Log. `.mcp.json` configura el servidor MCP de GitHub sin ningún token; para usarlo, define la variable de entorno antes de iniciar Claude Code (`export GITHUB_PERSONAL_ACCESS_TOKEN="<tu token>"`) y nunca guardes el token en el repositorio. En la práctica, las operaciones de GitHub de este proyecto se ejecutaron con `git` y `gh`; el uso del servidor MCP no quedó verificado (ver `docs/specs/temas-aplicados.md`).

## Flujo de trabajo

1. Cada tarea tiene un issue, con etiquetas de fase, prioridad, tipo y agente.
2. Se crea una rama `feat/<n>-nombre` desde `develop`; nada se confirma directamente en `main` ni en `develop`.
3. Los commits siguen conventional commits con el issue: `tipo(alcance): descripción (#issue)`. Después de una línea en blanco llevan `Authored-by: agent:<rol>` o `Authored-by: human` y, si los hizo un agente, `Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>`.
4. Se abre un Pull Request hacia `develop` con la plantilla de `.github/pull_request_template.md`; el CI debe pasar.
5. Revisión del `code-reviewer` y aprobación del director; el PR se integra con `gh pr merge --merge`.
6. Cada intervención relevante se registra en `docs/ai-log.md`.

Los commits de agentes comparten el mismo nombre de autor de Git; el rol que redactó cada cambio se identifica por el trailer `Authored-by`.

## Estructura del repositorio

```
/
├── README.md, CHANGELOG.md, CLAUDE.md
├── Dockerfile, docker-compose.yml, docker/entrypoint.sh
├── .claude/agents/ y skills/         # nueve subagentes y tres skills
├── .github/                          # CI (workflows/ci.yml), plantillas de PR e issues
├── app/                              # core, models, repositories, services, routers, schemas, static, seed.py
├── migrations/                       # Alembic
├── tests/                            # pruebas unitarias, de integración, de contrato y de JavaScript (tests/js)
├── scripts/smoke_test.py             # prueba de humo del despliegue
├── TEMAS/                            # materiales de los laboratorios del curso
└── docs/
    ├── ai-log.md                     # AI Development Log y retrospectiva
    ├── closing-checklist.md          # entregables del profesor con evidencia y pendientes
    ├── deployment.md, quality-report.md, future-improvements.md
    ├── architecture/                 # diagramas original y final (.drawio) y vistas Mermaid
    ├── adr/                          # decisiones de arquitectura (ADR-0001 a ADR-0007)
    ├── design/ux-flows.md            # flujos y wireframes
    ├── presentation/                 # guion, láminas y preguntas de la presentación
    └── specs/                        # PRD, outcome, business-rules, acceptance-criteria, api, data-model, temas-aplicados
```

## Documentación

- `docs/specs/PRD.md`: requisitos del producto y plan por fases (fuente de verdad).
- `CLAUDE.md`: reglas del proyecto, stack y comandos para los agentes.
- `docs/specs/`: `outcome.md`, `business-rules.md`, `acceptance-criteria.md`, `api.md`, `data-model.md` y `temas-aplicados.md`.
- `docs/architecture/README.md`: arquitectura original y final con diagramas.
- `docs/adr/README.md`: índice de decisiones de arquitectura.
- `docs/quality-report.md`: resultados de calidad, cobertura y rendimiento.
- `docs/deployment.md`: despliegue en Ubuntu, prueba de humo y operación.
- `docs/ai-log.md`: registro de interacciones con IA y retrospectiva.
- `docs/closing-checklist.md`: entregables del profesor con su evidencia y lo que falta.
- `docs/future-improvements.md`: mejoras futuras documentadas como issues.
- `docs/presentation/`: guion, láminas y preguntas probables de la presentación.

## Mejoras futuras

Quedaron fuera del MVP y registradas como issues: marcar notificaciones como leídas (#55), cabeceras de seguridad y CSP (#56), pruebas de concurrencia en PostgreSQL (#57), límite del panel (#58) y limitación de intentos de inicio de sesión (#59). Las tres priorizadas (#55, #57 y #59), con su justificación, están en `docs/future-improvements.md`.
