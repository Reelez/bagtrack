---
name: pr-checklist
description: Lista de verificación antes de abrir o aprobar un Pull Request en BagTrack. Úsala cuando vayas a abrir un PR, revisarlo o declarar una tarea terminada.
---

# Lista de verificación de PR

Aplica la definición de terminado del PRD (sección 14). Marca cada punto antes de abrir el PR.

## Antes de abrir el PR

1. Existe un issue y el PR lo referencia con `Closes #<n>`.
2. La rama se llama `feat/<n>-nombre` y parte de `develop`; el PR apunta a `develop`.
3. Todos los commits siguen `tipo(alcance): descripción (#issue)` e incluyen el trailer `Authored-by`. Ver el skill `conventional-commits`.
4. Hay pruebas nuevas o actualizadas para el cambio.
5. `ruff check .`, `ruff format --check .` y `bandit -r app` pasan sin errores (cuando exista `app/`).
6. `pytest --cov=app` pasa y la cobertura de servicios de negocio es de al menos 80%.
7. No hay secretos, archivos `.env` ni credenciales en el diff.
8. La documentación afectada está actualizada (README, specs, ADR, `CHANGELOG.md`).
9. Hay una entrada en `docs/ai-log.md`. Ver el skill `ai-log-entry`.

## Antes de fusionar

1. CI en verde.
2. Revisión del agente `code-reviewer` publicada como comentario en el PR.
3. Aprobación del director.
4. Fusión con `gh pr merge --merge` hacia `develop`.
