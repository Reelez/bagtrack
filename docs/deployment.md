# Despliegue y prueba de humo (Fase 7, issue #29)

Este documento registra el despliegue real de BagTrack con Docker Compose y la prueba de humo ejecutada sobre él. Es reproducible con los comandos indicados.

## 1. Entorno de destino

| Aspecto | Valor |
|---|---|
| Destino | Ubuntu 24.04.4 LTS ejecutado en WSL 2 sobre Windows 11 (distribución `Ubuntu`), en la máquina del autor |
| Motor de contenedores | Docker Desktop 29.9.2 (daemon de Windows) |
| Fecha | 2026-12-05 |
| Rama desplegada | `feat/29-deployment-smoke-test` (basada en `develop`) |

Aclaración honesta: el proyecto no dispone de un servidor Ubuntu remoto. Se acordó usar el Ubuntu local bajo WSL como sustituto del servidor. Por tanto:

- Se verificó el flujo completo (clonado, `.env`, construcción de la imagen, arranque, migraciones, seed y prueba de humo) en un entorno Ubuntu real, pero no en un servidor accesible por red ni con un cortafuegos, DNS o TLS reales.
- La integración de Docker Desktop con la distribución Ubuntu no estaba activada (`docker` no existía dentro de WSL). Se usó el cliente `docker.exe` de Windows invocado desde WSL (`docker.exe compose ...`) sobre el clon ubicado en el disco de Ubuntu (`~/bagtrack`). En un servidor Ubuntu con Docker Engine se usa `docker compose` directamente; los comandos son los mismos.
- Los puertos se publicaron en el equipo anfitrión Windows, y se comprobó el acceso mediante `localhost` desde Windows y desde WSL.

## 2. Procedimiento

Prerrequisitos: Docker Engine con el plugin Compose v2, Git y Python 3 (solo para generar el secreto y ejecutar la prueba de humo).

```bash
# 1. Clonar el repositorio (rama develop)
git clone -b develop https://github.com/Reelez/bagtrack.git ~/bagtrack
cd ~/bagtrack

# 2. Crear .env (no se versiona) con un secreto JWT generado en el momento
cat > .env <<EOF
JWT_SECRET=$(python3 -c 'import secrets; print(secrets.token_urlsafe(48))')
ID_HASH_KEY=$(python3 -c 'import secrets; print(secrets.token_urlsafe(48))')
POSTGRES_USER=bagtrack
POSTGRES_PASSWORD=bagtrack
POSTGRES_DB=bagtrack
EOF
chmod 600 .env

# 3. Construir y levantar
docker compose build
docker compose up -d
docker compose ps                           # app y db deben aparecer como "healthy"

# 4. Cargar los datos simulados y ejecutar la prueba de humo
docker compose exec app python -m app.seed
python3 scripts/smoke_test.py
```

En el despliegue real el clon se obtuvo desde el repositorio local (`git clone -b develop /mnt/d/...`) y después se actualizó a la rama del issue con `git fetch` y `git checkout`.

### Variables de `.env`

No se registran valores secretos. Los valores de PostgreSQL mostrados son los predeterminados de desarrollo; cámbialos en un servidor real.

| Variable | Obligatoria | Uso |
|---|---|---|
| `JWT_SECRET` | Sí | Firma de tokens; al menos 32 caracteres, generado con `secrets.token_urlsafe(48)` |
| `ID_HASH_KEY` | Sí (desde la versión 2.0.0) | Clave del HMAC-SHA256 de la cédula de los tickets; al menos 32 caracteres, distinta de `JWT_SECRET`, generada con `secrets.token_urlsafe(48)`. Compose se detiene si falta |
| `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` | No | Credenciales y nombre de la base (por defecto `bagtrack`) |
| `JWT_EXPIRE_MINUTES` | No | Vigencia del token en minutos (por defecto 60) |
| `SMTP_FROM` | No | Remitente de las notificaciones |

`DATABASE_URL` y `SMTP_HOST` los construye `docker-compose.yml` para el servicio `app` (hosts `db` y `mailhog`).

Actualización a la versión 2.0.0 (ADR-0009, issue #82): antes de reconstruir la imagen, respalda la base con `docker compose exec db pg_dump -U bagtrack bagtrack > respaldo.sql` y agrega `ID_HASH_KEY` al `.env`. El arranque del contenedor aplica la migración `0002`, que **vacía** `notifications`, `claims`, `bag_events` y `bags`, elimina los usuarios `passenger` y conserva vuelos y personal; después hay que volver a cargar los datos con `docker compose exec app python -m app.seed`. Los tokens del personal emitidos antes de la actualización dejan de ser válidos (falta `typ`) y el personal debe iniciar sesión de nuevo. `scripts/smoke_test.py` sigue usando cuentas de pasajero y se actualiza en el issue #84.

### Healthchecks

| Servicio | Comprobación | Estado observado |
|---|---|---|
| `db` | `pg_isready -U $POSTGRES_USER -d $POSTGRES_DB` cada 5 s | `healthy` |
| `app` | `HEALTHCHECK` de la imagen: `GET http://127.0.0.1:8000/health` cada 15 s (periodo de inicio de 30 s) | `healthy` |
| `mailhog` | Sin healthcheck; `app` solo espera a que haya arrancado | `Up` |

`app` no arranca hasta que `db` esté sano. El contenedor ejecuta `alembic upgrade head` antes de `uvicorn`; en el primer arranque el registro mostró `Running upgrade  -> 0001, initial schema` con `PostgresqlImpl`, y `alembic current` devolvió `0001 (head)`. El proceso corre como `uid=10001(bagtrack)`, sin privilegios.

### URLs

- Aplicación y API: `http://localhost:8000` (`/health`, `/docs`, API en `/api/v1`).
- Portal público: `http://localhost:8000/` (presentación), `/login` y `/register`. Portal de administración: `http://localhost:8000/admin` y `/admin/login` (ADR-0008). Las URLs anteriores `/staff/*` y `/supervisor/dashboard` redirigen con 308 a `/admin/*`. La prueba de humo usa solo la API y `/health`, de modo que no depende de estas rutas.
- Correos simulados (MailHog): `http://localhost:8025` (API: `/api/v2/messages`).
- PostgreSQL: `127.0.0.1:5432`, solo accesible desde el propio equipo.

## 3. Prueba de humo (`scripts/smoke_test.py`)

Usa únicamente la biblioteca estándar de Python. Requiere el seed cargado y recibe `--base-url` (por defecto `http://localhost:8000`) y `--mailhog-url` (por defecto `http://localhost:8025`). En cada ejecución el agente registra una maleta nueva con un código aleatorio para `ana@example.com` y la lleva a `retrasado` (BR-03), de modo que el reclamo cumple BR-05 y BR-06 sin depender del estado previo y la prueba se puede repetir. Imprime `PASS` o `FAIL` por paso y termina con código distinto de cero si algún paso falla.

Pasos: salud; inicio de sesión de pasajero, agente y supervisor (usuarios del seed); el agente registra y retrasa una maleta; el pasajero lista y consulta la maleta; el pasajero crea un reclamo `retrasada`; el agente lo resuelve con comentario; el pasajero ve las dos notificaciones con `sent_at`; MailHog recibió los dos correos dirigidos a `ana@example.com`; el supervisor consulta el panel.

### Salida real

Ejecución en Ubuntu (WSL) contra la pila desplegada, tras `docker compose exec app python -m app.seed`:

```text
PASS  GET /health (status ok)
PASS  login passenger (ana@example.com as passenger)
PASS  login agent (agent1@example.com as agent)
PASS  login supervisor (supervisor@example.com as supervisor)
PASS  agent registers a bag and delays it (BT-597796 -> retrasado)
PASS  passenger lists bags (7 bags)
PASS  passenger views the bag (BT-597796 is retrasado)
PASS  passenger creates a claim (claim #16 abierto)
PASS  agent resolves the claim with a comment (claim #16 resuelto)
PASS  passenger sees claim notifications (2 notifications, both with sent_at)
PASS  MailHog received the emails (2 messages to ana@example.com)
PASS  supervisor reads the dashboard (17 bags, 4 open claims, 2 overdue)

12/12 steps passed.
```

Seed sobre PostgreSQL (primera ejecución real, y repetición):

```text
Seed complete: 7 users, 6 flights, 14 bags, 39 events, 7 claims, 37 notifications created (0 bags already present, 0 removed by --reset).
Seed complete: 0 users, 0 flights, 0 bags, 0 events, 0 claims, 0 notifications created (14 bags already present, 0 removed by --reset).
```

El seed es idempotente en PostgreSQL. `--reset` también funcionó (14 maletas eliminadas y recargadas). El registro de `app` no contiene errores ni trazas tras las ejecuciones.

## 4. Hallazgo específico de PostgreSQL y corrección

La primera ejecución de la prueba de humo falló con HTTP 500 en `POST /bags/{id}/events` y `PATCH /claims/{id}/status`. Causa raíz: `SELECT ... FOR UPDATE` sobre `Bag` y `Claim`, cuyas relaciones `flight` y `bag` se cargan con `lazy="joined"`, genera un `LEFT OUTER JOIN`; PostgreSQL responde `FOR UPDATE cannot be applied to the nullable side of an outer join`. SQLite ignora `FOR UPDATE`, por lo que las 488 pruebas existentes no podían detectarlo. Corrección: `with_for_update(of=Bag)` y `with_for_update(of=Claim)` en `app/repositories`, con una prueba de regresión que compila la sentencia con el dialecto de PostgreSQL (`tests/test_postgres_row_locks.py`). No se encontraron otros fallos: las migraciones y el seed se ejecutaron sin errores.

## 5. Reinicio y operación

```bash
docker compose logs -f app                  # registros
docker compose exec app python -m app.seed --reset   # recarga el seed con fechas nuevas
docker compose down                         # detiene; conserva la base (volumen bagtrack_pgdata)
docker compose down -v                      # detiene y borra la base; después: up -d y seed
docker compose up -d --build                # reconstruye tras actualizar el código (git pull)
```

Para un reinicio completo: `docker compose down -v && docker compose up -d`, esperar a que `app` esté `healthy` y volver a ejecutar el seed y la prueba de humo. El seed usa una contraseña pública de demostración; no lo ejecutes en un entorno real.

## 6. Limitaciones y pendientes

- No se probó en un servidor remoto: faltan cortafuegos (`ufw`), TLS y proxy inverso; el puerto 8000 está publicado en todas las interfaces (ver README).
- Fuera del alcance de este issue: limitación de intentos de inicio de sesión (issue #59).
- Sin pruebas de carga ni de reinicio del anfitrión (`restart: unless-stopped` no se ejercitó con un reinicio real).
