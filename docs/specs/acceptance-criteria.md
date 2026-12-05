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

Cubre: RF-04, BR-04.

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

Cubre: RF-02, RF-10, BR-10. El código de respuesta exacto (403) se fijará en `docs/specs/api.md` durante la Fase 2; el PRD solo exige que el acceso no sea posible.

## Cobertura de BR sin criterio propio

BR-01 y BR-06 no tienen un CA dedicado en el PRD. Se anotan como propuesta para la fase de pruebas, sujeta a aprobación del director:

- Propuesta CA-09: un código de etiqueta que no cumple `BT-` más 6 dígitos, o repetido, es rechazado (BR-01, RF-02).
- Propuesta CA-10: crear un segundo reclamo abierto sobre la misma maleta es rechazado (BR-06, RF-05).

Estas propuestas no forman parte del alcance aprobado hasta que el director las confirme.
