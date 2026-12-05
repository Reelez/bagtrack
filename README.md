# BagTrack

[![CI](https://github.com/Reelez/bagtrack/actions/workflows/ci.yml/badge.svg)](https://github.com/Reelez/bagtrack/actions/workflows/ci.yml)

Aplicación web de seguimiento y reclamo de equipaje para una aerolínea, desarrollada con agentes de IA en todo el ciclo de desarrollo. Proyecto final de Tópicos Especiales II (1GS-241), UTP. MVP con datos simulados.

## Estado

El backend (API `/api/v1`, notificaciones, panel y datos simulados) está implementado. Fase 5 en curso: interfaz web (ver `docs/specs/PRD.md`, sección 11); pasajero, personal y panel del supervisor implementados (pendiente de revisión).

## Documentación

- `docs/specs/PRD.md`: requisitos del producto y plan por fases.
- `CLAUDE.md`: reglas del proyecto, stack y comandos para los agentes.
- `docs/ai-log.md`: registro de interacciones con IA.

## Cómo trabajan los roles de agentes

El proyecto usa nueve subagentes de Claude Code definidos en `.claude/agents/`: `product-analyst`, `architect`, `ux-designer`, `backend-dev`, `frontend-dev`, `qa-engineer`, `code-reviewer`, `devops` y `docs-writer`. El director decide cuándo interviene cada uno y aprueba cada fase.

Flujo de trabajo: issue, rama `feat/<n>-nombre` desde `develop`, Pull Request hacia `develop`, revisión del `code-reviewer` y aprobación del director. Los commits siguen conventional commits e indican su autoría con `Authored-by: human` o `Authored-by: agent:<rol>`. Los skills `pr-checklist`, `conventional-commits` y `ai-log-entry` están en `.claude/skills/`.

## MCP de GitHub

`.mcp.json` configura el servidor MCP de GitHub sin ningún token. Antes de iniciar Claude Code, define la variable de entorno con un token personal con permisos `repo`:

```bash
export GITHUB_PERSONAL_ACCESS_TOKEN="<tu token>"
```

Nunca guardes el token en el repositorio. La variable aparece vacía en `.env.example` solo como referencia.

## Instalación, ejecución y pruebas

Requiere Python 3.12. Las variables de entorno se definen en `.env` (copiar desde `.env.example`; al menos `DATABASE_URL` y `JWT_SECRET`). La aplicación no arranca si `JWT_SECRET` falta, es el valor de ejemplo `change-me` o tiene menos de 32 caracteres; el algoritmo es siempre HS256. Genera un secreto con `python -c "import secrets; print(secrets.token_urlsafe(48))"`.

```bash
python -m venv .venv
source .venv/bin/activate              # Windows: .venv/Scripts/activate
pip install -r requirements-dev.txt

alembic upgrade head                   # aplica las migraciones
uvicorn app.main:app --reload          # API en http://localhost:8000 (GET /health)

ruff check . && ruff format --check .  # calidad
bandit -r app                          # seguridad
pytest --cov=app --cov-report=term-missing
```

Las pruebas usan SQLite en memoria; no requieren PostgreSQL. El despliegue completo con Docker Compose (servicio `app` y Dockerfile) se documentará en la Fase 7.

## Integración continua (CI)

El workflow `.github/workflows/ci.yml` se ejecuta en cada `push` y en cada Pull Request hacia `develop` y `main`, con permisos mínimos (`contents: read`) y sin secretos del repositorio. Usa Python 3.12 con caché de `pip` y, en un único job, ejecuta en orden:

1. `ruff check .` y `ruff format --check .`.
2. `bandit -r app`.
3. `pytest --cov=app --cov-report=term-missing --cov-fail-under=80`: falla si la cobertura baja del 80%. Node.js 20 está instalado para que pytest ejecute también las pruebas de los ayudantes de JavaScript (`tests/js`), que fuera de CI se omiten si Node no está disponible.
4. `alembic upgrade head` sobre SQLite como prueba de humo de las migraciones.

Las pruebas usan SQLite en memoria; el único valor de entorno definido es un `JWT_SECRET` ficticio de 40 o más caracteres, válido solo para CI. Para reproducir el pipeline en local, ejecuta los mismos comandos de la sección anterior.

## Correo simulado (MailHog) y PostgreSQL local

`docker-compose.yml` define dos servicios de apoyo para desarrollo local (decisión en `docs/adr/ADR-0004-mailhog-simulated-email.md`):

| Servicio | Puertos | Uso |
|---|---|---|
| `mailhog` | 1025 (SMTP), 8025 (interfaz web), solo en `127.0.0.1` | Recibe los correos de notificación sin enviarlos a nadie |
| `db` | 5432, solo en `127.0.0.1` | PostgreSQL 16 con volumen `bagtrack_pgdata` y healthcheck (`pg_isready`) |

```bash
docker compose up -d mailhog db   # levanta los servicios
docker compose ps                 # db debe aparecer como "healthy"
docker compose down               # detiene (el volumen se conserva; usar -v para borrarlo)
```

Variables de entorno (valores por defecto aptos solo para desarrollo local; definirlas en `.env`, que no se versiona, y reflejarlas en `.env.example`):

| Variable | Defecto | Descripción |
|---|---|---|
| `SMTP_HOST` | `localhost` | Host SMTP; dentro de Compose será `mailhog` |
| `SMTP_PORT` | `1025` | Puerto SMTP de MailHog |
| `SMTP_FROM` | `no-reply@bagtrack.local` | Remitente de las notificaciones |
| `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` | `bagtrack` | Credenciales del contenedor `db`; cambiar fuera de desarrollo |

Con la base local, `DATABASE_URL=postgresql+psycopg://bagtrack:bagtrack@localhost:5432/bagtrack`.

### Verificación manual del correo

El envío desde la aplicación se implementa en el issue #12 (RF-09). Mientras tanto, se puede comprobar que MailHog recibe correo:

1. `docker compose up -d mailhog`.
2. Enviar un mensaje de prueba por SMTP:

   ```bash
   python - <<'EOF'
   import smtplib
   from email.message import EmailMessage

   msg = EmailMessage()
   msg["From"], msg["To"], msg["Subject"] = "no-reply@bagtrack.local", "pasajero@example.test", "Prueba"
   msg.set_content("Correo de prueba")
   with smtplib.SMTP("localhost", 1025, timeout=2) as smtp:
       smtp.send_message(msg)
   EOF
   ```

3. Abrir http://localhost:8025 y confirmar que el mensaje aparece en la bandeja.

Nota: ADR-0004 nombra las variables `MAIL_HOST` y `MAIL_PORT`; la configuración y el envío de notificaciones usan `SMTP_HOST` y `SMTP_PORT` (nombres de `app/core/config.py`).

## Datos simulados (seed, RF-11)

`python -m app.seed` carga datos de demostración en la base configurada en `DATABASE_URL` (aplicar antes `alembic upgrade head`). Funciona en SQLite y en PostgreSQL.

```bash
python -m app.seed            # carga los datos; ejecutarlo de nuevo no duplica nada
python -m app.seed --reset    # elimina las maletas del seed (con eventos, reclamos y notificaciones) y las vuelve a cargar con fechas nuevas
```

Contenido: 7 usuarios (1 `supervisor`, 2 `agent`, 4 `passenger`), 6 vuelos (el prefijo del número identifica a la aerolínea: CM, AV, IB, AA, DL, UA), 14 maletas en los seis estados con su historial de eventos, 7 reclamos en los cuatro estados (dos atrasados, con más de 48 horas sin resolverse) y las notificaciones correspondientes, ya marcadas como enviadas. Los usuarios se identifican por correo y las maletas por `tag_code`; lo que ya existe se omite.

Credenciales de demostración (solo para desarrollo y pruebas; la contraseña es pública, se guarda con hash bcrypt y no debe usarse en ningún entorno real):

| Rol | Correo | Contraseña |
|---|---|---|
| `supervisor` | `supervisor@example.com` | `Demo12345` |
| `agent` | `agent1@example.com`, `agent2@example.com` | `Demo12345` |
| `passenger` | `ana@example.com`, `luis@example.com`, `marta@example.com`, `carlos@example.com` | `Demo12345` |

El valor está definido en la constante `DEMO_PASSWORD` de `app/seed.py`. Con `--reset` se conservan los usuarios y vuelos existentes y los datos que no pertenecen al seed.

## Interfaz web

La interfaz es HTML y JavaScript sin frameworks, servida por FastAPI (ADR-0005; diseño en `docs/design/ux-flows.md`). Con la aplicación en marcha (`uvicorn app.main:app --reload`) y los datos del seed cargados, abre http://localhost:8000/ (redirige a `/login`) e inicia sesión con uno de los usuarios de demostración. Cada rol llega a su pantalla de inicio:

| Rol | Pantalla de inicio | Usuario de demostración |
|---|---|---|
| `passenger` | `/passenger/bags` | `ana@example.com` |
| `agent` | `/staff/bags` | `agent1@example.com` |
| `supervisor` | `/supervisor/dashboard` | `supervisor@example.com` |

Pantallas del pasajero: inicio de sesión (`/login`), registro (`/register`), mis maletas con historial de estados (`/passenger/bags`), presentar un reclamo (`/passenger/claims/new?bag_id=<id>`), mis reclamos (`/passenger/claims`) y notificaciones (`/notifications`). El registro público crea siempre pasajeros.

Pantallas del personal (`agent` y `supervisor`): maletas con búsqueda por etiqueta exacta y estado (`/staff/bags`), registrar maleta (`/staff/bags/new`), detalle de maleta con cambio de estado, ubicación y nota (`/staff/bags/view?id=<id>`), reclamos con filtros por estado y tipo (`/staff/claims`) y detalle de reclamo con cambio de estado y comentario (`/staff/claims/view?id=<id>`). Los selectores solo ofrecen las transiciones permitidas; el servidor sigue validando.

Panel del supervisor (`/supervisor/dashboard`, RF-10): reclamos abiertos y atrasados, total de maletas, distribución de maletas y reclamos por estado, y tabla de reclamos atrasados enlazada a su detalle; el botón "Actualizar" vuelve a consultar `GET /dashboard`. Un agente que abre la ruta recibe el mensaje de acceso denegado (403 de la API); un pasajero es redirigido a su inicio.

Contraseña de todos los usuarios de demostración: `Demo12345` (ver la sección de datos simulados). No hay navegador automatizado en las pruebas: la verificación visual es manual.

Notas técnicas:

- Los archivos estáticos están en `app/static/` (`/static/...`); las páginas HTML son cascarones sin datos, servidos por `app/routers/pages.py` y excluidos del esquema OpenAPI. Los datos llegan solo desde `/api/v1`.
- El token JWT se guarda en `sessionStorage` (la sesión termina al cerrar la pestaña); un 401 limpia la sesión y vuelve al login.
- Todo texto que viene de la API se inserta con `textContent`; una prueba impide patrones de inyección de HTML en los módulos JavaScript.
- Node.js es opcional: si está instalado, `pytest` ejecuta además las pruebas de las funciones puras de JavaScript (`tests/js/helpers.test.mjs`).

## Endpoints disponibles

Prefijo `/api/v1`. Contrato completo en `docs/specs/api.md`; la documentación interactiva está en `/docs`.

| Endpoint | Descripción |
|---|---|
| `POST /auth/register` | Registra un pasajero (RF-01) |
| `POST /auth/login` | Inicia sesión y devuelve un JWT (RF-01) |
| `POST /bags` | Registra una maleta (agent, supervisor; RF-02) |
| `POST /bags/{id}/events` | Cambia el estado de una maleta y notifica al dueño (agent, supervisor; RF-03) |
| `GET /bags` | Lista maletas: las propias (passenger) o todas (agent, supervisor), con filtros y paginación (RF-04) |
| `GET /bags/{id}` | Detalle de una maleta; 404 si es de otro pasajero (RF-04) |
| `GET /bags/{id}/events` | Historial de estados en orden cronológico (RF-04) |
| `POST /claims` | Crea un reclamo sobre una maleta propia y notifica al pasajero (passenger; RF-05) |
| `GET /claims` | Lista reclamos: los propios (passenger) o todos (agent, supervisor), con filtros opcionales `status` y `type` combinables y paginación (RF-06, RF-07) |
| `GET /claims/{id}` | Detalle de un reclamo; 404 si es de otro pasajero (RF-06) |
| `PATCH /claims/{id}/status` | Cambia el estado de un reclamo con comentario (obligatorio en `resuelto` y `rechazado`) y notifica al pasajero (agent, supervisor; RF-08) |
| `GET /notifications` | Notificaciones del usuario autenticado, de la más reciente a la más antigua, con paginación (todos los roles; RF-09) |
| `GET /dashboard` | Panel del supervisor: totales de maletas y reclamos por estado, reclamos abiertos y reclamos atrasados (más de 48 horas sin resolverse); 403 para `passenger` y `agent` (supervisor; RF-10) |
