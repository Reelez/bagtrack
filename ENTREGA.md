# Entrega del proyecto BagTrack

Índice de entrega para el profesor. Cada punto de la lista de entregables obligatorios (PRD, sección 12) indica la dirección en GitHub y la ruta relativa dentro del archivo zip.

- Repositorio: https://github.com/Reelez/bagtrack (privado; ver "Acceso al repositorio").
- Aplicación en línea: https://app-production-d145ea71.up.railway.app

## Qué es la aplicación

BagTrack es un sistema de seguimiento de equipaje de aerolínea. El pasajero consulta el estado y la ruta de sus maletas con su código de compra y su pasaporte (o con número de vuelo, pasaporte y fecha en "Perdí mi maleta") y presenta reclamos por retraso, extravío o daño. El personal (agente y supervisor) registra eventos, cambia estados, gestiona reclamos y consulta un panel; cada cambio genera una notificación por correo simulado. Stack: Python 3.12, FastAPI, SQLAlchemy, Alembic, PostgreSQL, frontend HTML y JavaScript servido por FastAPI, MailHog, pytest, ruff, bandit, GitHub Actions y Docker Compose.

## Cómo ejecutarla

El detalle completo está en `README.md`. Resumen:

```bash
# 1. Crear .env en la raíz con JWT_SECRET e ID_HASH_KEY distintos (mínimo 32 caracteres; ver .env.example)
python3 -c "import secrets; print(secrets.token_urlsafe(48))"   # ejecútalo dos veces

# 2. Levantar app, PostgreSQL y MailHog (aplica las migraciones al arrancar)
docker compose up -d

# 3. Cargar los datos simulados
docker compose exec app python -m app.seed

# 4. Pruebas (en un entorno con las dependencias instaladas)
pytest --cov=app --cov-report=term-missing
```

Con la aplicación en marcha: portal del pasajero en http://localhost:8001/, portal del personal en http://localhost:8001/admin y MailHog en http://localhost:8025.

## Credenciales de demostración

Datos ficticios y públicos, solo para desarrollo y pruebas (README, sección "Datos simulados").

| Rol | Correo | Contraseña |
|---|---|---|
| `supervisor` | `supervisor@example.com` | `Demo12345` |
| `agent` | `agent1@example.com`, `agent2@example.com` | `Demo12345` |

Pasajero de demostración para la consulta pública: código de compra `Q4K7MZ` y pasaporte `PA1234567`. Para "Perdí mi maleta": vuelo `CM707`, pasaporte `PM3000003` y la fecha del vuelo (ver README). Hay más escenarios en `docs/pruebas-visuales.md`.

## Acceso al repositorio

El repositorio es privado. Para revisarlo en GitHub, el director debe otorgar acceso a la cuenta del profesor (Settings, Collaborators). Mientras tanto, el archivo zip contiene el código y la documentación; el historial de ramas y commits viaja en la carpeta `.git` si se incluyó en el zip.

## Lista de entregables obligatorios (PRD, sección 12)

Las direcciones de GitHub usan la rama `main`, que contiene la versión entregada.

| Entregable | GitHub | Ruta en el zip |
|---|---|---|
| Repositorio Git con uso de ramas | [Ramas](https://github.com/Reelez/bagtrack/branches) | `.git/` (historial y ramas locales) |
| Issues | [Issues](https://github.com/Reelez/bagtrack/issues?q=is%3Aissue) | No aplica (viven en GitHub) |
| Commits identificables (humano / agente) | [Commits en main](https://github.com/Reelez/bagtrack/commits/main) | `.git/`; formato y trailers `Authored-by` y `Co-Authored-By` en `CLAUDE.md` (sección 5) |
| PRs (humano y/o agente) | [Pull requests](https://github.com/Reelez/bagtrack/pulls?q=is%3Apr) | No aplica (viven en GitHub); plantilla en `.github/` |
| Pruebas automatizadas y unitarias | [Pruebas](https://github.com/Reelez/bagtrack/tree/main/tests) y [ejecuciones de CI](https://github.com/Reelez/bagtrack/actions) | `tests/`, `.github/workflows/ci.yml`; informe en `docs/quality-report.md` |
| Historial de cambios | [CHANGELOG.md](https://github.com/Reelez/bagtrack/blob/main/CHANGELOG.md) | `CHANGELOG.md` |
| Modelo de datos | [data-model.md](https://github.com/Reelez/bagtrack/blob/main/docs/specs/data-model.md) | `docs/specs/data-model.md`; migraciones en `migrations/versions/` |
| Diagrama de arquitectura final | [architecture-final.drawio](https://github.com/Reelez/bagtrack/blob/main/docs/architecture/architecture-final.drawio) y [README de arquitectura](https://github.com/Reelez/bagtrack/blob/main/docs/architecture/README.md) | `docs/architecture/architecture-final.drawio` y `docs/architecture/README.md` |
| README | [README.md](https://github.com/Reelez/bagtrack/blob/main/README.md) | `README.md` |
| AI Development Log | [ai-log.md](https://github.com/Reelez/bagtrack/blob/main/docs/ai-log.md) | `docs/ai-log.md` |

### Specs (`docs/specs/`)

| Spec | GitHub | Ruta en el zip |
|---|---|---|
| PRD | [PRD.md](https://github.com/Reelez/bagtrack/blob/main/docs/specs/PRD.md) | `docs/specs/PRD.md` |
| outcome | [outcome.md](https://github.com/Reelez/bagtrack/blob/main/docs/specs/outcome.md) | `docs/specs/outcome.md` |
| architecture | No hay un archivo `architecture.md` en `docs/specs/`. La arquitectura se documenta en [docs/architecture/README.md](https://github.com/Reelez/bagtrack/blob/main/docs/architecture/README.md), en los diagramas [architecture.drawio](https://github.com/Reelez/bagtrack/blob/main/docs/architecture/architecture.drawio) (original) y [architecture-final.drawio](https://github.com/Reelez/bagtrack/blob/main/docs/architecture/architecture-final.drawio) (final) y en las [decisiones de arquitectura (ADR)](https://github.com/Reelez/bagtrack/tree/main/docs/adr) | `docs/architecture/README.md`, `docs/architecture/architecture.drawio`, `docs/architecture/architecture-final.drawio`, `docs/adr/` |
| business-rules | [business-rules.md](https://github.com/Reelez/bagtrack/blob/main/docs/specs/business-rules.md) | `docs/specs/business-rules.md` |
| api | [api.md](https://github.com/Reelez/bagtrack/blob/main/docs/specs/api.md) | `docs/specs/api.md` |
| acceptance-criteria | [acceptance-criteria.md](https://github.com/Reelez/bagtrack/blob/main/docs/specs/acceptance-criteria.md) | `docs/specs/acceptance-criteria.md` |
| data-model | [data-model.md](https://github.com/Reelez/bagtrack/blob/main/docs/specs/data-model.md) | `docs/specs/data-model.md` |
| ai-log | [ai-log.md](https://github.com/Reelez/bagtrack/blob/main/docs/ai-log.md) (no está en `docs/specs/`; vive en `docs/`) | `docs/ai-log.md` |

## Notas

- Los diagramas de arquitectura están en formato `.drawio`. No se exportaron a PNG porque no hay una herramienta de draw.io disponible en el entorno de preparación; se pueden abrir en https://app.diagrams.net. Hay además un diagrama interactivo en `app/static/diagrams/architecture.html`, accesible desde el botón "Arquitectura" del portal de administración.
- Otros documentos de apoyo: `docs/deployment.md` (despliegue), `docs/quality-report.md` (calidad), `docs/pruebas-visuales.md` (guía de pruebas visuales), `docs/specs/temas-aplicados.md` (temas del curso aplicados), `docs/presentation/` (láminas, guion y preguntas) y `docs/future-improvements.md`.
- Etiquetas de versión existentes: `v1.0.0` y `v1.1.0`. El cambio de versión 2.0.0 está registrado en `CHANGELOG.md`.
