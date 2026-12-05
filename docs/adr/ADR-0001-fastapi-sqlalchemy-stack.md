# ADR-0001: Stack backend con FastAPI, SQLAlchemy, Alembic y PostgreSQL

- Estado: Aceptada
- Fecha: 2026-12-05
- Referencias: PRD sección 5, RNF de rendimiento (API por debajo de 500 ms)

## Contexto

El PRD fija Python 3.12, FastAPI, SQLAlchemy, Alembic y PostgreSQL, con SQLite permitido solo en pruebas. Es un proyecto individual con plazo corto, por lo que importa generar documentación OpenAPI automática y facilitar las pruebas.

## Opciones consideradas

1. FastAPI + SQLAlchemy 2.x + Alembic + PostgreSQL (stack del PRD).
   - Ventajas: OpenAPI automático para validar `docs/specs/api.md`; validación con Pydantic; inyección de dependencias útil para JWT y sesiones de prueba; migraciones versionadas.
   - Desventajas: más piezas que un micro-framework; hay que cuidar las diferencias entre PostgreSQL y SQLite en pruebas.
2. Django + Django REST Framework.
   - Ventajas: ORM, migraciones y panel de administración incluidos.
   - Desventajas: se aparta del stack definido en el PRD y del enfoque de capas explícitas.

## Decisión

Se adopta la opción 1. Se usa SQLAlchemy 2.x con sesiones síncronas (suficiente para el volumen del MVP y más simple de probar). Las pruebas usan SQLite en memoria y el resto de entornos usan PostgreSQL. Todo cambio de esquema se hace con migraciones Alembic; no se usa `create_all` fuera de las pruebas.

## Consecuencias

- El OpenAPI generado por FastAPI sirve como contrato verificable contra `docs/specs/api.md`.
- Las construcciones del modelo deben ser compatibles con ambos motores (por ejemplo, restricciones `CHECK` y el índice único parcial, ver ADR-0007).
- Las pruebas de integración usan `httpx` con una base SQLite aislada por prueba.
