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

# 2. Crear .env (no se versiona) con secretos distintos generados en el momento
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
| `JWT_EXPIRE_MINUTES` | No | Vigencia del token del personal en minutos (por defecto 60) |
| `TICKET_TOKEN_EXPIRE_MINUTES` | No | Vigencia del token de consulta del pasajero (por defecto 30) |
| `LOOKUP_MAX_FAILURES_PER_IP`, `LOOKUP_MAX_FAILURES_PER_TICKET` | No | Fallos de consulta que bloquean una IP o un código de compra (por defecto 10 y 5; BR-12) |
| `LOOKUP_MAX_FAILURES_PER_FLIGHT` | No | Fallos de la consulta por vuelo, pasaporte y fecha que bloquean un vuelo y fecha (por defecto 5; BR-12, ADR-0010) |
| `LOOKUP_WINDOW_SECONDS`, `LOOKUP_LOCKOUT_SECONDS` | No | Ventana de conteo y duración del bloqueo (por defecto 900 y 900) |
| `SMTP_FROM` | No | Remitente de las notificaciones |

`DATABASE_URL` y `SMTP_HOST` los construye `docker-compose.yml` para el servicio `app` (hosts `db` y `mailhog`).

Actualización a la versión 2.0.0 (ADR-0009, issue #82): antes de reconstruir la imagen, respalda la base con `docker compose exec db pg_dump -U bagtrack bagtrack > respaldo.sql` y agrega `ID_HASH_KEY` al `.env`. El arranque del contenedor aplica la migración `0002`, que **vacía** `notifications`, `claims`, `bag_events` y `bags`, elimina los usuarios `passenger` y conserva vuelos y personal; después hay que volver a cargar los datos con `docker compose exec app python -m app.seed`. Los tokens del personal emitidos antes de la actualización dejan de ser válidos (falta `typ`) y el personal debe iniciar sesión de nuevo. Si `docker compose` responde `set ID_HASH_KEY in .env`, falta la variable: genérala con `python3 -c 'import secrets; print(secrets.token_urlsafe(48))'` (distinta de `JWT_SECRET`). Cambiar `ID_HASH_KEY` después invalida los hashes de cédula guardados; `python -m app.seed` recalcula los de los tickets de demostración.

### Healthchecks

| Servicio | Comprobación | Estado observado |
|---|---|---|
| `db` | `pg_isready -U $POSTGRES_USER -d $POSTGRES_DB` cada 5 s | `healthy` |
| `app` | `HEALTHCHECK` de la imagen: `GET http://127.0.0.1:8000/health` cada 15 s (periodo de inicio de 30 s) | `healthy` |
| `mailhog` | Sin healthcheck; `app` solo espera a que haya arrancado | `Up` |

`app` no arranca hasta que `db` esté sano. El contenedor ejecuta `alembic upgrade head` antes de `uvicorn`; en el primer arranque el registro mostró `Running upgrade  -> 0001, initial schema` con `PostgresqlImpl`, y `alembic current` devolvió `0001 (head)`. El proceso corre como `uid=10001(bagtrack)`, sin privilegios.

### URLs

- Aplicación y API: `http://localhost:8001` (`/health`, `/docs`, API en `/api/v1`).
- Portal público: `http://localhost:8001/` (presentación), `/login` y `/register`. Portal de administración: `http://localhost:8001/admin` y `/admin/login` (ADR-0008). Las URLs anteriores `/staff/*` y `/supervisor/dashboard` redirigen con 308 a `/admin/*`. La prueba de humo usa solo la API y `/health`, de modo que no depende de estas rutas.
- Correos simulados (MailHog): `http://localhost:8025` (API: `/api/v2/messages`).
- PostgreSQL: `127.0.0.1:5432`, solo accesible desde el propio equipo.

## 3. Prueba de humo (`scripts/smoke_test.py`)

Usa únicamente la biblioteca estándar de Python. Requiere el seed cargado y recibe `--base-url` (por defecto `http://localhost:8001`), `--mailhog-url` (por defecto `http://localhost:8025`), `--skip-mailhog` y `--check-throttling`. Imprime `PASS`, `FAIL` o `SKIP` por paso y termina con código distinto de cero si algún paso falla. No hay cuentas de pasajero (ADR-0009): el flujo del pasajero usa el ticket de demostración `Q4K7MZ` (número de pasaporte `PA1234567`, con correo), cuyos datos son públicos y ficticios.

Pasos: salud; inicio de sesión del agente y del supervisor; consulta con código de compra y documento de identidad (200); un documento incorrecto y un código inexistente devuelven el mismo 404; maletas del ticket y ruta de `BT-900002`; los tokens del personal y de consulta no son intercambiables (401); el agente registra una maleta nueva por `ticket_code` y la lleva a `retrasado` (BR-03); el pasajero la ve con su ruta, presenta un reclamo con el token de consulta, el agente intenta resolverlo sin comentario (422, BR-07) y luego con comentario; el pasajero ve el reclamo resuelto con el comentario; la bandeja del personal tiene las dos notificaciones con `sent_at`; MailHog recibió los dos correos dirigidos a `ana.perez@example.com`; el supervisor consulta el panel y un agente recibe 403. Con `--check-throttling` se agrega la comprobación del 429.

Cada ejecución registra una maleta nueva con un código aleatorio, por lo que se puede repetir sin limpiar datos (BR-06 permite un reclamo abierto por maleta). Atención a BR-12: el paso del 404 uniforme provoca dos consultas fallidas desde la IP de quien ejecuta la prueba y el límite por defecto es 10 fallos por IP en 15 minutos. No la ejecutes más de cuatro veces en ese lapso: las siguientes recibirían 429 y fallarían con el mensaje `lookup locked` y el `Retry-After`; el bloqueo se levanta solo al terminar la ventana (o al reiniciar `app`, porque el contador vive en memoria). `--check-throttling` bloquea un código de compra aleatorio que no existe, nunca un ticket de demostración, pero suma cinco fallos más a la IP, por lo que debe ejecutarse solo y una vez.

### Salida real

Estado de la verificación: la salida siguiente es de una ejecución local en Windows (uvicorn en el puerto 8002, base SQLite temporal, un receptor SMTP mínimo en lugar de MailHog y `--skip-mailhog`). La ejecución contra la pila de Docker Compose con PostgreSQL y MailHog está pendiente y debe registrarse aquí cuando se despliegue la versión 2.0.0.

```text
PASS  GET /health (status ok)
PASS  login agent (agent1@example.com as agent)
PASS  login supervisor (supervisor@example.com as supervisor)
PASS  lookup with ticket code and ID document (Ana Pérez, 2 bags)
PASS  wrong ID document looks like an unknown ticket (wrong ID document and unknown ticket return the same 404 body)
PASS  tracking: bags and route of a bag (2 bags; BT-900002: PTY - Mostrador de registro > PTY - Carga en aeronave CM101)
PASS  token types are not interchangeable (401 in both directions)
PASS  agent registers a bag by ticket code and delays it (BT-336123 -> retrasado)
PASS  passenger sees the new bag and its route (BT-336123 is retrasado at MIA - Sala de llegadas)
PASS  passenger files a claim with the ticket token (claim #7 abierto)
PASS  agent resolves the claim with a comment (claim #7 resuelto (422 without a comment first))
PASS  passenger sees the claim status through tracking (claim #7 resuelto with the staff comment)
PASS  staff outbox has the claim notifications (2 claim notifications, both with sent_at)
SKIP  MailHog received the emails: --skip-mailhog
PASS  supervisor reads the dashboard (12 bags, 3 open claims, 2 overdue; agent gets 403)
SKIP  lookup throttling on a throwaway ticket (optional): use --check-throttling (adds 5 failures to this IP)

14/16 steps passed, 2 skipped, 0 failed.
```

Seed (SQLite, primera ejecución y repetición):

```text
Seed complete: 3 users, 6 flights, 10 tickets, 11 bags, 32 events, 6 claims, 32 notifications created (0 bags already present, 0 removed by --reset, 0 tickets re-hashed).
Seed complete: 0 users, 0 flights, 0 tickets, 0 bags, 0 events, 0 claims, 0 notifications created (11 bags already present, 0 removed by --reset, 0 tickets re-hashed).
```

El seed es idempotente. La ejecución en PostgreSQL de la versión 1.1.0 (14 maletas, `--reset` incluido) se registró en su momento; el seed de la versión 2.0.0 no se ha ejecutado aún sobre PostgreSQL.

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

- No se probó en un servidor remoto: faltan cortafuegos (`ufw`), TLS y proxy inverso; el puerto 8001 está publicado en todas las interfaces (ver README).
- Fuera del alcance de este issue: limitación de intentos de inicio de sesión (issue #59).
- Sin pruebas de carga ni de reinicio del anfitrión (`restart: unless-stopped` no se ejercitó con un reinicio real).
