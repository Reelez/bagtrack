# Reglas de negocio de BagTrack

Fuente: `docs/specs/PRD.md`, sección 7. Las reglas se transcriben tal como las define el PRD; cualquier cambio requiere aprobación del director.

| ID | Regla | RF relacionados | CA que la verifican |
|---|---|---|---|
| BR-01 | El código de etiqueta tiene formato `BT-` seguido de 6 dígitos y es único. | RF-02 | Pendiente de criterio propio (ver nota 1) |
| BR-02 | Estados de maleta: `registrado`, `en_transito`, `retrasado`, `llegado`, `entregado`, `extraviado`. | RF-02, RF-03 | CA-03 |
| BR-03 | Transiciones válidas: `registrado→en_transito`; `en_transito→llegado\|retrasado\|extraviado`; `retrasado→llegado\|extraviado`; `llegado→entregado`; `extraviado→llegado`. `entregado` es final. Cualquier otra es rechazada con error 409. | RF-03 | CA-03 |
| BR-04 | Un pasajero solo ve y reclama sus propias maletas. | RF-04, RF-05 | CA-04 |
| BR-05 | Solo se puede crear un reclamo si la maleta está en `retrasado` o `extraviado`, o si el tipo es `dañada` y la maleta está en `llegado` o `entregado`. | RF-05 | CA-01, CA-02 |
| BR-06 | Solo puede haber un reclamo abierto por maleta. | RF-05 | Pendiente de criterio propio (ver nota 1) |
| BR-07 | Estados de reclamo: `abierto`, `en_revision`, `resuelto`, `rechazado`. `resuelto` y `rechazado` son finales y exigen comentario. | RF-08 | CA-06 |
| BR-08 | Un reclamo está **atrasado** si lleva más de 48 horas sin resolverse. | RF-10 | CA-05 |
| BR-09 | Cada cambio de estado de maleta o reclamo crea exactamente una notificación para el dueño. | RF-09 | CA-01, CA-07 |
| BR-10 | Solo `agent` y `supervisor` pueden cambiar estados; `passenger` solo crea reclamos. | RF-03, RF-08 | CA-08 |

## Matriz de transiciones de maleta (BR-03)

| Estado actual | Estados destino permitidos |
|---|---|
| `registrado` | `en_transito` |
| `en_transito` | `llegado`, `retrasado`, `extraviado` |
| `retrasado` | `llegado`, `extraviado` |
| `llegado` | `entregado` |
| `extraviado` | `llegado` |
| `entregado` | ninguno (estado final) |

## Notas

1. El PRD no define criterios de aceptación específicos para BR-01 y BR-06. No se inventan CA nuevos en este documento; se propone que la fase de pruebas (qa-engineer) los cubra con pruebas unitarias y se registre la propuesta como CA adicionales con aprobación del director.
2. BR-03 se aplica a los estados de maleta. Las transiciones de estado de reclamo se limitan a lo que dicta BR-07: `resuelto` y `rechazado` son finales. El PRD no detalla transiciones intermedias de reclamo; queda como punto a confirmar por el arquitecto en la Fase 2.
