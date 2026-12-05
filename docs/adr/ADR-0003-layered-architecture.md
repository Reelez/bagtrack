# ADR-0003: Arquitectura en capas con reglas de negocio en servicios

- Estado: Aceptada
- Fecha: 2026-12-05
- Referencias: BR-01 a BR-10, RNF de cobertura del 80% en servicios

## Contexto

El PRD exige cobertura mínima del 80% en servicios de negocio, lo que presupone que las reglas viven en una capa de servicios aislable. Las reglas BR-01 a BR-10 deben poder probarse sin levantar HTTP.

## Opciones consideradas

1. Capas: routers, servicios, repositorios, modelos y núcleo.
   - Ventajas: reglas probables de forma unitaria; routers delgados; cambios de persistencia localizados.
   - Desventajas: más archivos y algo de código repetitivo para un MVP.
2. Lógica directa en los routers con acceso a la sesión de SQLAlchemy.
   - Ventajas: menos código inicial.
   - Desventajas: reglas dispersas, difíciles de probar y de reutilizar (por ejemplo, el seed y las notificaciones).

## Decisión

Se adopta la opción 1 con estas reglas:

- **Routers** (`app/routers/`): validación Pydantic, dependencias de autenticación y rol, llamada al servicio y traducción de excepciones de dominio a HTTP.
- **Servicios** (`app/services/`): única ubicación de las reglas BR-01 a BR-10, de las máquinas de estado (ADR-0006) y de la creación de notificaciones. Lanzan excepciones de dominio (`NotFoundError`, `ConflictError`, `BusinessRuleError`, `PermissionDeniedError`).
- **Repositorios** (`app/repositories/`): consultas SQLAlchemy sin reglas de negocio.
- **Modelos y esquemas** (`app/models/`, `app/schemas/`): ORM y contratos Pydantic separados.
- **Núcleo** (`app/core/`): configuración, seguridad y sesión.

Mapeo de excepciones: `NotFoundError` -> 404, `ConflictError` -> 409, `BusinessRuleError` -> 422, `PermissionDeniedError` -> 403.

## Consecuencias

- Las pruebas unitarias de servicios cubren las reglas; las de integración cubren los CA extremo a extremo.
- Los routers no abren transacciones por su cuenta: el servicio define el límite transaccional (una operación de negocio, un `commit`).
- El seed (RF-11) reutiliza los servicios para que los datos simulados cumplan las reglas.
