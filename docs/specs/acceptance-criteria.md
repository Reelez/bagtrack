# Criterios de aceptación de BagTrack

Fuente: `docs/specs/PRD.md`, sección 9. Cada criterio debe implementarse como prueba automatizada y enlazarse al RF o BR que cubre (ejemplo: marca `@pytest.mark` o nombre de prueba con el identificador CA).

| ID | RF | BR | Rol |
|---|---|---|---|
| CA-01 | RF-05, RF-09 | BR-05, BR-09 | passenger |
| CA-02 | RF-05 | BR-05 | passenger |
| CA-03 | RF-03 | BR-02, BR-03 | agent |
| CA-04 | RF-04 | BR-04 | passenger |
| CA-05 | RF-10 | BR-08 | supervisor |
| CA-06 | RF-08 | BR-07 | agent |
| CA-07 | RF-03, RF-08, RF-09 | BR-09 | sistema |
| CA-08 | RF-02, RF-10 | BR-10 | passenger |
| CA-09 | RF-02 | BR-01 | agent |
| CA-10 | RF-05 | BR-06 | passenger |

## CA-01 Creación de reclamo sobre maleta retrasada

- **Dado** un pasajero con una maleta en estado `retrasado`
- **Cuando** crea un reclamo
- **Entonces** el reclamo queda en estado `abierto` y se crea una notificación.

Cubre: RF-05, RF-09, BR-05, BR-09.

## CA-02 Rechazo de reclamo sobre maleta no elegible

- **Dado** un pasajero con una maleta en estado `registrado`
- **Cuando** intenta crear un reclamo
- **Entonces** recibe error 422.

Cubre: RF-05, BR-05.

## CA-03 Transición de estado inválida

- **Dado** una maleta en estado `entregado`
- **Cuando** un agente intenta cambiarla a `en_transito`
- **Entonces** recibe error 409.

Cubre: RF-03, BR-02, BR-03.

## CA-04 Aislamiento de maletas entre pasajeros

- **Dado** un pasajero A y una maleta de un pasajero B
- **Cuando** el pasajero A consulta la maleta del pasajero B
- **Entonces** recibe error 404 o 403.

Cubre: RF-04, BR-04. Decisión de la Fase 2 (ADR-0002, supuesto aprobado por delegación del director): la respuesta es 404, para no revelar la existencia de la maleta.

## CA-05 Reclamo atrasado en el panel

- **Dado** un reclamo abierto hace más de 48 horas
- **Cuando** el supervisor abre el panel
- **Entonces** el reclamo aparece en "atrasados".

Cubre: RF-10, BR-08.

## CA-06 Resolución de reclamo sin comentario

- **Dado** un reclamo
- **Cuando** un agente lo marca `resuelto` sin comentario
- **Entonces** recibe error 422.

Cubre: RF-08, BR-07.

## CA-07 Una notificación por cambio de estado

- **Dado** una maleta o un reclamo existente
- **Cuando** se produce un cambio de estado
- **Entonces** se crea exactamente una notificación para el dueño.

Cubre: RF-03, RF-08, RF-09, BR-09.

## CA-08 Control de acceso por rol

- **Dado** un usuario con rol `passenger`
- **Cuando** intenta acceder a `/dashboard` o ejecutar `POST /bags`
- **Entonces** el acceso es denegado.

Cubre: RF-02, RF-10, BR-10. Decisión de la Fase 2 (ADR-0002, `docs/specs/api.md`, supuesto aprobado por delegación del director): el acceso denegado por rol responde 403 y la falta de autenticación responde 401.

## CA-09 Código de etiqueta inválido o repetido

- **Dado** un agente que registra una maleta
- **Cuando** el `tag_code` no cumple el formato `BT-` más 6 dígitos, o ya existe
- **Entonces** el registro es rechazado: error 422 por formato inválido y error 409 por código repetido.

Cubre: RF-02, BR-01.

## CA-10 Un solo reclamo abierto por maleta

- **Dado** una maleta con un reclamo en estado `abierto` o `en_revision`
- **Cuando** su dueño intenta crear otro reclamo sobre la misma maleta
- **Entonces** recibe error 409.

Cubre: RF-05, BR-06.

## Cobertura de BR sin criterio propio

BR-01 y BR-06 no tenían un CA dedicado en el PRD. En la Fase 2, el director delegó en el agente `architect` la aceptación de las propuestas, que quedan incorporadas el 2026-12-05 como CA-09 (BR-01, RF-02) y CA-10 (BR-06, RF-05), con los códigos de error fijados en `docs/specs/api.md`. Se trata de un supuesto aprobado por delegación, sujeto a la revisión del director.
