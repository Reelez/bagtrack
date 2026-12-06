# Changelog

Todos los cambios relevantes de este proyecto se documentan en este archivo.
El formato sigue [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/).

## [Unreleased]

### Added

- Contenerización (Fase 7, issue #28): `Dockerfile` (`python:3.12-slim`, usuario sin privilegios, solo dependencias de ejecución, `HEALTHCHECK` sobre `/health`), `docker/entrypoint.sh` que aplica `alembic upgrade head` antes de iniciar uvicorn, `.dockerignore`, `.gitattributes` (finales de línea LF para scripts y archivos de Docker) y servicio `app` en `docker-compose.yml` con `JWT_SECRET` obligatorio, `DATABASE_URL` hacia el servicio `db` y `SMTP_HOST=mailhog`. Sección de despliegue en el README.

- Despliegue y prueba de humo (Fase 7, issue #29): `scripts/smoke_test.py` (biblioteca estándar; salud, inicio de sesión de los tres roles, maleta, reclamo, notificación, entrega en MailHog y panel), `docs/deployment.md` con el despliegue real en Ubuntu 24.04 bajo WSL, la salida de la prueba y los comandos de reinicio, e instrucciones de despliegue en el README.

### Fixed

- Primer despliegue real sobre PostgreSQL (issue #29): `POST /bags/{id}/events` y `PATCH /claims/{id}/status` devolvían 500 porque `SELECT ... FOR UPDATE` se aplicaba al lado anulable de un `LEFT OUTER JOIN`; los bloqueos de fila usan ahora `with_for_update(of=...)`, con prueba de regresión para el dialecto de PostgreSQL.

### Security

- Remediación de la revisión de código de la Fase 6 (issue #26): la configuración falla al arrancar si `JWT_SECRET` falta, es `change-me` o tiene menos de 32 caracteres y `JWT_ALGORITHM` queda fijado a `HS256` (I-2); se suben los mínimos de `python-jose` a 3.4 y se retiran `python-multipart` y `jinja2`, que no se usan (I-1, N-2); PostgreSQL y MailHog se publican solo en `127.0.0.1` (M-7).
- Riesgos aceptados registrados en ADR-0002: sin limitación de intentos de login (I-3) y enumeración de correos por el 409 del registro (N-4).

### Changed

- BR-01 se valida también en `bag_service.register_bag` con el mismo patrón que el esquema (M-2); `flight_number` se normaliza con `strip` y mayúsculas (M-5); un fallo al confirmar `sent_at` tras el envío SMTP se registra y ya no produce un 500 (M-3).

### Added

- Puerta de calidad de la Fase 6 (issues #27 y #24): prueba de contrato que compara el OpenAPI real con `docs/specs/api.md`, verificación automática de la trazabilidad CA-01 a CA-10, pruebas de rendimiento (mediana menor que 500 ms sobre datos de `app.seed`) e informe `docs/quality-report.md`.
- Mejoras futuras derivadas de la revisión (Fase 8): marcar notificaciones como leídas (#55), cabeceras de seguridad y CSP (#56), pruebas de concurrencia en PostgreSQL (#57), límite o paginación del panel (#58) y limitación de intentos de login (#59).

- Pipeline de integración continua (Fase 6, issue #25): `.github/workflows/ci.yml` con ruff, bandit, pytest con cobertura mínima del 80%, pruebas de ayudantes JavaScript con Node y prueba de humo de Alembic sobre SQLite; insignia de estado en el README.
- Panel del supervisor en la interfaz web (Fase 5, issue #22): tarjetas de reclamos abiertos y atrasados, total de maletas, distribuciones por estado y tabla de reclamos atrasados; acceso denegado para quien no es supervisor (RF-10, BR-08).
- Interfaz web del personal (Fase 5, issue #21): lista y registro de maletas, cambio de estado con ubicación y nota, lista de reclamos con filtros y cambio de estado con comentario; opciones restringidas según BR-03 y ADR-0006. Pruebas de contrato entre las enumeraciones del frontend y las del backend.
- Interfaz web del pasajero (Fase 5, issue #20): base común (`app/static/`, rutas de página en `app/routers/pages.py`, cliente de API, sesión en `sessionStorage`, hoja de estilos accesible), inicio de sesión, registro, mis maletas con historial, reclamo, mis reclamos y notificaciones.
- Datos simulados (RF-11): `python -m app.seed` idempotente con usuarios de los tres roles, vuelos, maletas en todos los estados, reclamos (incluidos atrasados) y notificaciones; opción `--reset`. Contraseña de demostración documentada en el README.
- Panel del supervisor (RF-10): `GET /dashboard` con totales por estado, reclamos abiertos y reclamos atrasados (BR-08); solo `supervisor`.
- Reclamos (Fase 4): `POST /claims`, `GET /claims` con filtros `status` y `type`, `GET /claims/{id}` y `PATCH /claims/{id}/status` con la máquina de estados de ADR-0006 (RF-05 a RF-08).
- Notificaciones (RF-09): `GET /notifications` y envío SMTP posterior al `commit`; un fallo del SMTP se registra y deja `sent_at` en `NULL` sin revertir el cambio.
- Estructura inicial del repositorio con ramas `main` y `develop`.
- `CLAUDE.md` con las reglas del proyecto.
- Nueve subagentes en `.claude/agents/` y skills `pr-checklist`, `conventional-commits` y `ai-log-entry`.
- Configuración del MCP de GitHub en `.mcp.json` sin token.
- Plantillas de Pull Request e issues.
- Carpetas `docs/`, `app/`, `tests/` y `migrations/`, `.env.example` y AI Development Log.
