# ADR-0006: Transiciones de estado de maleta y de reclamo

- Estado: Aceptada (supuesto aprobado por delegación del director, 2026-12-05)
- Fecha: 2026-12-05
- Referencias: BR-02, BR-03, BR-06, BR-07, BR-08, CA-03, CA-06, issue #15

## Contexto

BR-03 define las transiciones de maleta. BR-07 define los estados de reclamo y que `resuelto` y `rechazado` son finales y exigen comentario, pero no detalla las transiciones intermedias. Se necesita una máquina de estados mínima y coherente para el reclamo.

## Opciones consideradas

Para el reclamo:

1. Flujo lineal estricto: `abierto -> en_revision -> resuelto | rechazado`.
   - Ventajas: auditable; cada reclamo pasa siempre por revisión.
   - Desventajas: obliga a un paso intermedio aun para casos triviales (por ejemplo, un duplicado evidente).
2. Flujo flexible: desde `abierto` se puede ir a `en_revision`, `resuelto` o `rechazado`; desde `en_revision` a `resuelto` o `rechazado`.
   - Ventajas: mínima, sin pasos forzados; coherente con BR-07.
   - Desventajas: permite cierres directos sin revisión previa.

## Decisión

Se adopta la opción 2.

### Maleta (BR-03, sin cambios)

| Estado actual | Destinos permitidos |
|---|---|
| `registrado` | `en_transito` |
| `en_transito` | `llegado`, `retrasado`, `extraviado` |
| `retrasado` | `llegado`, `extraviado` |
| `llegado` | `entregado` |
| `extraviado` | `llegado` |
| `entregado` | ninguno (final) |

Una transición no listada, incluida la repetición del mismo estado, se rechaza con **409**.

### Reclamo (BR-07, completado)

| Estado actual | Destinos permitidos |
|---|---|
| `abierto` | `en_revision`, `resuelto`, `rechazado` |
| `en_revision` | `resuelto`, `rechazado` |
| `resuelto` | ninguno (final) |
| `rechazado` | ninguno (final) |

Reglas asociadas:

- Una transición no listada, incluido el regreso a `abierto` y la repetición del mismo estado, se rechaza con **409**.
- `resuelto` y `rechazado` exigen un `comment` no vacío (tras `strip`); si falta, se responde **422** (CA-06). El comentario se guarda en `claims.resolution_note` y `resolved_at` recibe la fecha del cambio. Para `en_revision` el comentario es opcional.
- Se considera reclamo **abierto** (BR-06) todo reclamo en `abierto` o `en_revision`, es decir, no final. Solo puede existir uno por maleta.
- Un reclamo **atrasado** (BR-08) es un reclamo no final con `created_at` anterior a 48 horas respecto del momento de la consulta.
- La creación de un reclamo sobre una maleta que cumple BR-05 deja el reclamo en `abierto`.
- El estado de la maleta no cambia por el cambio de estado del reclamo: son máquinas independientes.
- Los eventos de maleta no se generan por cambios de estado del reclamo.

## Consecuencias

- Los servicios implementan ambas máquinas como diccionarios de transiciones permitidas, fáciles de probar con tablas de casos.
- Si el director prefiere el flujo lineal, el cambio es solo la tabla de transiciones del reclamo.
- Los criterios CA-03 y CA-06 se verifican con las reglas de esta decisión.
