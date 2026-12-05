# BagTrack

Aplicación web de seguimiento y reclamo de equipaje para una aerolínea, desarrollada con agentes de IA en todo el ciclo de desarrollo. Proyecto final de Tópicos Especiales II (1GS-241), UTP. MVP con datos simulados.

## Estado

Fases 0 a 2 completadas (preparación, descubrimiento y arquitectura). Fase 3 en curso: base técnica del backend (FastAPI, modelos SQLAlchemy y migraciones Alembic). Autenticación y maletas (RF-01 a RF-04) están implementadas; reclamos, notificaciones y panel llegan en los issues siguientes (ver `docs/specs/PRD.md`, sección 11).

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

Requiere Python 3.12. Las variables de entorno se definen en `.env` (copiar desde `.env.example`; al menos `DATABASE_URL` y `JWT_SECRET`).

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

Las pruebas usan SQLite en memoria; no requieren PostgreSQL. El despliegue con Docker Compose se documentará en las fases de infraestructura.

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
