# CLAUDE.md: reglas del proyecto BagTrack

Fuente de verdad: `docs/specs/PRD.md`. Léelo completo antes de actuar. Este archivo es un resumen operativo.

## 1. Reglas de trabajo (PRD sección 0)

Eres el equipo de desarrollo; el usuario es el director y aprueba cada fase.

1. Trabaja por fases (PRD sección 11). Al terminar una fase, resume lo hecho y espera aprobación. No avances sin ella.
2. Nada va directo a `main` ni a `develop`. Cada tarea tiene un issue, una rama `feat/<n>-nombre` creada desde `develop` y un Pull Request hacia `develop`.
3. Commits identificables (ver sección 5).
4. Escribe pruebas junto con el código. Un PR sin pruebas no está terminado.
5. Registra cada interacción relevante en `docs/ai-log.md`.
6. No inventes alcance. Si algo no está en el PRD, pregunta o abre un issue futuro.
7. Nunca incluyas secretos en el repo. Usa `.env` (ignorado) y `.env.example`.
8. Ante una decisión ambigua, propón 2 opciones con ventajas y desventajas y espera respuesta.

## 2. Stack (PRD sección 5)

| Capa | Tecnología |
|---|---|
| Lenguaje | Python 3.12 |
| Backend | FastAPI + SQLAlchemy + Alembic |
| Base de datos | PostgreSQL (SQLite solo en pruebas) |
| Frontend | HTML + JavaScript simple servido por FastAPI (Jinja2 o estático), sin frameworks pesados |
| Autenticación | JWT (`python-jose` o `pyjwt`), contraseñas con `passlib[bcrypt]` |
| Correo simulado | MailHog (SMTP en contenedor) |
| Pruebas | pytest, pytest-cov, httpx |
| Calidad | ruff (lint y formato), bandit |
| CI/CD | GitHub Actions |
| Despliegue | Docker Compose en servidor Ubuntu |

## 3. Estructura del repositorio (PRD sección 12)

```
/
├── README.md
├── CHANGELOG.md
├── CLAUDE.md
├── .claude/agents/ y skills/
├── app/                  # código
├── tests/                # pruebas unitarias e integración
├── migrations/           # Alembic
├── docs/
│   ├── ai-log.md         # AI Development Log
│   ├── architecture/     # diagramas (.drawio + .png)
│   ├── specs/            # PRD, outcome, business-rules, api, acceptance-criteria, data-model
│   └── adr/
├── .github/workflows/ci.yml
└── docker-compose.yml
```

## 4. Comandos útiles

Estos comandos se activan a medida que las fases siguientes crean el código. En la Fase 0 todavía no existe `app/`.

```bash
ruff check .                      # lint
ruff format .                     # formato
bandit -r app                     # seguridad
pytest --cov=app --cov-report=term-missing   # pruebas con cobertura (mínimo 80% en servicios)
alembic revision --autogenerate -m "message" # nueva migración
alembic upgrade head              # aplicar migraciones
docker compose up -d              # levantar app, PostgreSQL y MailHog
python -m app.seed                # cargar datos simulados (RF-11; el módulo se crea en Fase 5)
```

## 5. Formato de commits

Conventional commits con referencia al issue: `tipo(alcance): descripción (#issue)`. Tipos: `feat`, `fix`, `docs`, `test`, `refactor`, `chore`, `ci`.

Después de una línea en blanco, trailers:

```
Authored-by: agent:<rol>      # o: Authored-by: human
Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>   # solo en commits hechos por agentes
```

Roles válidos: `product-analyst`, `architect`, `ux-designer`, `backend-dev`, `frontend-dev`, `qa-engineer`, `code-reviewer`, `devops`, `docs-writer`.

La regla del trailer `Co-Authored-By` aplica a este repositorio y fue aprobada explícitamente por el director.

## 6. Definición de terminado (PRD sección 14)

Una tarea está terminada cuando tiene:

- issue y PR enlazados;
- pruebas pasando en CI;
- revisión del `code-reviewer` y del director;
- documentación actualizada;
- entrada en `docs/ai-log.md`.

Requisitos no funcionales: cobertura mínima del 80% en servicios de negocio, ruff y bandit sin errores, API por debajo de 500 ms con datos simulados, contraseñas nunca en texto plano.

## 7. Contrato de idioma

- Código, identificadores, nombres de ramas, mensajes de commit y títulos de PR/issue: inglés.
- Documentación y cuerpos de agentes y skills: español profesional neutro (el curso y el PRD están en español).
- Sin emojis, sin voseo ni regionalismos en ningún artefacto.

## 8. Subagentes, skills y MCP

- Subagentes en `.claude/agents/`: product-analyst, architect, ux-designer, backend-dev, frontend-dev, qa-engineer, code-reviewer, devops, docs-writer. El director decide cuándo interviene cada uno.
- Skills en `.claude/skills/`: `pr-checklist`, `conventional-commits`, `ai-log-entry`.
- MCP de GitHub configurado en `.mcp.json` sin token. Para usarlo, define la variable de entorno antes de iniciar Claude Code:

```bash
export GITHUB_PERSONAL_ACCESS_TOKEN="<tu token con permisos repo>"   # Git Bash / Linux / macOS
$env:GITHUB_PERSONAL_ACCESS_TOKEN = "<tu token con permisos repo>"   # PowerShell
```

Nunca guardes el token en el repositorio.
