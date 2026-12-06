# ADR-0007: Almacenamiento de enumeraciones y restricciones en base de datos

- Estado: Aceptada (supuesto aprobado por delegación del director, 2026-12-05)
- Fecha: 2026-12-05
- Referencias: BR-01, BR-02, BR-06, BR-07, PRD sección 8, issue #16

## Contexto

El modelo tiene varias enumeraciones (rol, estado de maleta, tipo y estado de reclamo) y reglas que conviene reforzar también en la base (formato de `tag_code`, un solo reclamo abierto por maleta). Las pruebas usan SQLite y el resto de entornos PostgreSQL.

## Opciones consideradas

1. Tipos `ENUM` nativos de PostgreSQL.
   - Ventajas: valores validados por el motor.
   - Desventajas: Alembic requiere pasos especiales para modificarlos; no existen en SQLite.
2. `VARCHAR` con restricción `CHECK`.
   - Ventajas: portable entre PostgreSQL y SQLite; migraciones simples.
   - Desventajas: la lista de valores se repite en la restricción y en el código.

## Decisión

Se adopta la opción 2, con `Enum(..., native_enum=False)` de SQLAlchemy o `CheckConstraint` explícito. Los valores se declaran una sola vez en `app/models/enums.py`.

Además:

- `tag_code`: `UNIQUE` y `CHECK` de formato `BT-` más 6 dígitos (BR-01). Como SQLite y PostgreSQL difieren en expresiones regulares, la validación primaria está en el servicio y en el esquema Pydantic (`^BT-[0-9]{6}$`); la base refuerza con `CHECK (length(tag_code) = 9 AND substr(tag_code, 1, 3) = 'BT-')`, que es portable.
- Un reclamo abierto por maleta (BR-06): índice único parcial sobre `claims(bag_id)` con condición `status IN ('abierto', 'en_revision')`. SQLAlchemy lo expresa con `postgresql_where` y `sqlite_where`.
- Valor del tipo de reclamo `dañada`: se almacena y se expone en la API como **`danada`** (ASCII, sin eñe) para evitar problemas de codificación y de identificadores en JSON, enumeraciones de Python y filtros por URL. La interfaz muestra la etiqueta "dañada". Es un supuesto de diseño aprobado por delegación; el significado es idéntico al de BR-05. Los valores `retrasada` y `extraviada` no cambian.
- Las marcas de tiempo se almacenan como `TIMESTAMP WITH TIME ZONE` en UTC.

## Consecuencias

- Agregar un valor de enumeración exige una migración que reemplace el `CHECK`.
- Cualquier prueba o frontend debe usar `danada` como valor; las etiquetas visibles pueden mostrar la forma con eñe.
- El índice parcial garantiza BR-06 incluso ante concurrencia; el servicio traduce la violación a **409**.
