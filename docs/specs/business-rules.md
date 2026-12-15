# Reglas de negocio de BagTrack

Fuente: `docs/specs/PRD.md`, sección 7, y su nota "Cambio de alcance 2026-12-06" (ADR-0009). Cualquier cambio requiere aprobación del director. Las reglas conservan su numeración; las modificadas por el cambio de alcance llevan una nota de cambio y el texto original sigue en el PRD.

Estado: reglas de la versión 2.0.0. El issue #82 aplica BR-09 y BR-10 (destinatario por ticket, sin cuentas de pasajero) y BR-04 y BR-05 en el servicio de reclamos por ticket; el issue #83 expone esas reglas en `/tracking/*` y aplica BR-11 y BR-12, que hasta entonces no están implementadas.

| ID | Regla | RF relacionados | CA que la verifican |
|---|---|---|---|
| BR-01 | El código de etiqueta tiene formato `BT-` seguido de 6 dígitos y es único. | RF-02 | CA-09 (ver nota 1) |
| BR-02 | Estados de maleta: `registrado`, `en_transito`, `retrasado`, `llegado`, `entregado`, `extraviado`. | RF-02, RF-03 | CA-03 |
| BR-03 | Transiciones válidas: `registrado→en_transito`; `en_transito→llegado\|retrasado\|extraviado`; `retrasado→llegado\|extraviado`; `llegado→entregado`; `extraviado→llegado`. `entregado` es final. Cualquier otra es rechazada con error 409. | RF-03 | CA-03 |
| BR-04 | Una consulta solo expone las maletas y los reclamos del ticket verificado; cualquier recurso de otro ticket responde como inexistente (404). El personal ve todos. **Cambio 2026-12-06:** antes, "un pasajero solo ve y reclama sus propias maletas". | RF-04, RF-05, RF-06 | CA-04, CA-15 |
| BR-05 | Solo se puede crear un reclamo si la maleta está en `retrasado` o `extraviado`, o si el tipo es `dañada` y la maleta está en `llegado` o `entregado`. El reclamo se presenta desde una consulta verificada del ticket de la maleta. **Cambio 2026-12-06:** se agrega la última oración. | RF-05 | CA-01, CA-02 |
| BR-06 | Solo puede haber un reclamo abierto por maleta. | RF-05 | CA-10 (ver nota 1) |
| BR-07 | Estados de reclamo: `abierto`, `en_revision`, `resuelto`, `rechazado`. `resuelto` y `rechazado` son finales y exigen comentario. | RF-08 | CA-06 |
| BR-08 | Un reclamo está **atrasado** si lleva más de 48 horas sin resolverse. | RF-10 | CA-05 |
| BR-09 | Cada cambio de estado de maleta o reclamo crea exactamente una notificación para el ticket de la maleta; se envía por correo si el ticket tiene correo y, si no, solo se guarda. **Cambio 2026-12-06:** antes, "para el dueño". | RF-09 | CA-01, CA-07 |
| BR-10 | Solo el personal autenticado (`agent` y `supervisor`) registra maletas y cambia estados; el pasajero verificado por su ticket solo crea y consulta reclamos de ese ticket. No existen cuentas de pasajero. **Cambio 2026-12-06:** antes, "solo `agent` y `supervisor` pueden cambiar estados; `passenger` solo crea reclamos". | RF-01, RF-03, RF-08 | CA-08, CA-14, CA-16 |
| BR-11 | Para consultar, el pasajero escribe el código de compra y su cédula; ambos se normalizan (sin espacios ni guiones, en mayúsculas) y la consulta solo procede si coinciden con el mismo ticket. Un código inexistente y una cédula incorrecta reciben la misma respuesta. **Nueva 2026-12-06** (ADR-0009). **Ampliada 2026-12-14** (ADR-0010): también puede identificarse con número de vuelo, pasaporte y fecha de salida (hora de Panamá); vuelo inexistente, fecha que no corresponde y pasaporte incorrecto reciben la misma respuesta. | RF-04 | CA-11, CA-12, CA-17, CA-18, CA-19 |
| BR-12 | La consulta pública limita los intentos fallidos por IP y por código de compra; al superar el límite, se bloquea temporalmente con error 429, incluso si los datos siguientes son correctos. **Nueva 2026-12-06** (ADR-0009). **Ampliada 2026-12-14** (ADR-0010): la consulta por vuelo cuenta los fallos por IP y por vuelo y fecha. | RF-04 | CA-13, CA-19 |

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

1. El PRD no define criterios de aceptación específicos para BR-01 y BR-06. En la Fase 2 se incorporaron CA-09 (BR-01) y CA-10 (BR-06) en `docs/specs/acceptance-criteria.md`, como supuesto aprobado por delegación del director.
2. BR-03 se aplica a los estados de maleta. Las transiciones de estado de reclamo se completaron en la Fase 2 en ADR-0006 (supuesto aprobado por delegación): `abierto` a `en_revision`, `resuelto` o `rechazado`; `en_revision` a `resuelto` o `rechazado`; `resuelto` y `rechazado` son finales. Las transiciones no permitidas responden 409.
3. Cambio de alcance del 2026-12-06: la eliminación de las cuentas de pasajero y la consulta por código de compra y cédula son decisión del director. La redacción de BR-04, BR-05, BR-09 y BR-10, las reglas nuevas BR-11 y BR-12, y sus parámetros (5 fallos por código y 10 por IP en 15 minutos, bloqueo de 15 minutos; ADR-0009) son supuestos por delegación, sujetos a la revisión del director.
