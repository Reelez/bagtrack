# Criterios de aceptación de BagTrack

Fuente: `docs/specs/PRD.md`, sección 9, y su nota "Cambio de alcance 2026-12-06" (ADR-0009). Cada criterio debe implementarse como prueba automatizada y enlazarse al RF o BR que cubre (nombre de prueba con el identificador CA).

Estado: criterios objetivo de la versión 2.0.0. CA-01, CA-02, CA-04, CA-07, CA-08 y CA-10 cambiaron de redacción y CA-11 a CA-17 son nuevos; sus pruebas se escriben en los issues #82, #83 y #87. La tabla de trazabilidad del final de este documento refleja las pruebas vigentes (ver la sección "Trazabilidad con pruebas automatizadas").

Notación: "pasajero verificado" es quien hizo una consulta exitosa con código de compra y documento de identidad (cédula o pasaporte) y usa el token de consulta resultante; "personal" es un usuario `agent` o `supervisor` con sesión iniciada.

| ID | RF | BR | Actor |
|---|---|---|---|
| CA-01 | RF-05, RF-09 | BR-05, BR-09 | pasajero verificado |
| CA-02 | RF-05 | BR-05 | pasajero verificado |
| CA-03 | RF-03 | BR-02, BR-03 | agent |
| CA-04 | RF-04 | BR-04 | pasajero verificado |
| CA-05 | RF-10 | BR-08 | supervisor |
| CA-06 | RF-08 | BR-07 | agent |
| CA-07 | RF-03, RF-08, RF-09 | BR-09 | sistema |
| CA-08 | RF-02, RF-10 | BR-10 | agent, pasajero verificado |
| CA-09 | RF-02 | BR-01 | agent |
| CA-10 | RF-05 | BR-06 | pasajero verificado |
| CA-11 | RF-04 | BR-11 | público |
| CA-12 | RF-04 | BR-11 | público |
| CA-13 | RF-04 | BR-12 | público |
| CA-14 | RF-01, RF-04 | BR-10 | pasajero verificado, personal |
| CA-15 | RF-05, RF-06 | BR-04 | pasajero verificado |
| CA-16 | RF-01 | BR-10 | público |
| CA-17 | RF-04 | BR-11 | pasajero verificado |
| CA-18 | RF-04, RF-05 | BR-11 | público |
| CA-19 | RF-04 | BR-11, BR-12 | público |

## CA-01 Creación de reclamo sobre maleta retrasada

- **Dado** un pasajero verificado cuyo ticket tiene una maleta en estado `retrasado`
- **Cuando** crea un reclamo con `POST /tracking/claims`
- **Entonces** el reclamo queda en estado `abierto`, asociado a ese ticket, y se crea exactamente una notificación para el ticket.

Cubre: RF-05, RF-09, BR-05, BR-09. **Cambio 2026-12-06:** antes, "un pasajero con una maleta" con sesión de cuenta.

## CA-02 Rechazo de reclamo sobre maleta no elegible

- **Dado** un pasajero verificado cuyo ticket tiene una maleta en estado `registrado`
- **Cuando** intenta crear un reclamo
- **Entonces** recibe error 422.

Cubre: RF-05, BR-05. **Cambio 2026-12-06:** el actor es el pasajero verificado.

## CA-03 Transición de estado inválida

- **Dado** una maleta en estado `entregado`
- **Cuando** un agente intenta cambiarla a `en_transito`
- **Entonces** recibe error 409.

Cubre: RF-03, BR-02, BR-03.

## CA-04 Aislamiento de maletas entre tickets

- **Dado** el token de consulta del ticket A y una maleta del ticket B
- **Cuando** se consulta `GET /tracking/bags/{id}` con el id de la maleta del ticket B
- **Entonces** recibe error 404, el mismo que para una maleta inexistente.

Cubre: RF-04, BR-04. **Cambio 2026-12-06:** antes, pasajero A y pasajero B con cuentas. La respuesta 404 se mantiene (ADR-0002) para no revelar la existencia del recurso.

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
- **Entonces** se crea exactamente una notificación para el ticket de la maleta; si el ticket tiene correo se envía un correo, y si no lo tiene la notificación queda guardada con `sent_at` nulo.

Cubre: RF-03, RF-08, RF-09, BR-09. **Cambio 2026-12-06:** el destinatario es el ticket y no el usuario dueño.

## CA-08 Control de acceso a funciones del personal

- **Dado** un agente con sesión iniciada, o un pasajero verificado con su token de consulta
- **Cuando** el agente abre `/dashboard`, o el pasajero verificado ejecuta `POST /bags` o abre `/dashboard`
- **Entonces** el agente recibe 403 y el pasajero verificado recibe 401.

Cubre: RF-02, RF-10, BR-10. **Cambio 2026-12-06:** antes, "un usuario con rol `passenger`" recibía 403. El token de consulta no es una credencial del personal, por eso la respuesta es 401 (ADR-0009).

## CA-09 Código de etiqueta inválido o repetido

- **Dado** un agente que registra una maleta
- **Cuando** el `tag_code` no cumple el formato `BT-` más 6 dígitos, o ya existe
- **Entonces** el registro es rechazado: error 422 por formato inválido y error 409 por código repetido.

Cubre: RF-02, BR-01.

## CA-10 Un solo reclamo abierto por maleta

- **Dado** una maleta con un reclamo en estado `abierto` o `en_revision`
- **Cuando** el pasajero verificado de su ticket intenta crear otro reclamo sobre la misma maleta
- **Entonces** recibe error 409.

Cubre: RF-05, BR-06. **Cambio 2026-12-06:** el actor es el pasajero verificado.

## CA-11 Consulta exitosa con código de compra y documento de identidad

- **Dado** un ticket con código `Q4K7MZ`, número de pasaporte `PA1234567` y dos maletas
- **Cuando** se envía `POST /tracking/lookup` con el código en minúsculas o con espacios o guiones (por ejemplo `q4k-7mz`) y el documento con o sin guiones o espacios
- **Entonces** responde 200 con un token de consulta (`token_type = bearer`, `expires_in = 1800`), el resumen del ticket (código, nombre del pasajero, vuelo con número, origen, destino y salida) y las dos maletas con su estado y ubicación actual; la respuesta no contiene el documento ni su hash.

Cubre: RF-04, BR-11. **Nuevo 2026-12-06.**

## CA-12 Falla uniforme de la consulta

- **Dado** un ticket existente
- **Cuando** se consulta con un código inexistente, o con el código correcto y un documento incorrecto
- **Entonces** ambos casos responden 404 con el mismo cuerpo exacto, sin indicar cuál dato falló.

Cubre: RF-04, BR-11. **Nuevo 2026-12-06.**

## CA-13 Limitación de intentos y bloqueo temporal

- **Dado** un código de compra que acumuló el máximo de consultas fallidas permitidas en la ventana (por defecto 5 en 15 minutos), exista o no el ticket, o una IP que acumuló el máximo por IP (por defecto 10)
- **Cuando** se vuelve a consultar con ese código o desde esa IP, incluso con datos correctos
- **Entonces** responde 429 con la cabecera `Retry-After`; al vencer el bloqueo (reloj inyectado en la prueba), una consulta correcta responde 200.

Cubre: RF-04, BR-12. **Nuevo 2026-12-06.**

## CA-14 Aislamiento entre token de consulta y token del personal

- **Dado** un token de consulta válido y un token válido de un agente
- **Cuando** el token de consulta se usa en un endpoint del personal (por ejemplo `GET /bags` o `PATCH /claims/{id}/status`) y el token del agente se usa en un endpoint de consulta (por ejemplo `GET /tracking/bags`)
- **Entonces** ambas peticiones responden 401.

Cubre: RF-01, RF-04, BR-10. **Nuevo 2026-12-06.**

## CA-15 Reclamo y seguimiento por ticket

- **Dado** un pasajero verificado que creó un reclamo sobre una maleta de su ticket
- **Cuando** consulta `GET /tracking/claims` y `GET /tracking/claims/{id}`, y luego intenta ver con su token un reclamo de otro ticket
- **Entonces** la lista contiene solo los reclamos de su ticket, el detalle muestra estado y respuesta del personal, y el reclamo ajeno responde 404.

Cubre: RF-05, RF-06, BR-04. **Nuevo 2026-12-06.**

## CA-16 No existen cuentas de pasajero

- **Dado** el sistema en la versión 2.0.0
- **Cuando** se llama a `POST /auth/register`, o se intenta guardar un usuario con rol `passenger`
- **Entonces** el endpoint no existe (404 o 405) y la base rechaza el rol por su restricción `CHECK`; `POST /auth/login` solo autentica a `agent` y `supervisor`.

Cubre: RF-01, BR-10. **Nuevo 2026-12-06.**

## CA-17 Ruta de la maleta

- **Dado** una maleta del ticket verificado con eventos en varias ubicaciones
- **Cuando** se consulta `GET /tracking/bags/{id}`
- **Entonces** la respuesta incluye el estado actual, el vuelo y los eventos en orden cronológico ascendente con estado, ubicación, nota y fecha, sin el identificador del personal que los registró.

Cubre: RF-04, BR-11. **Nuevo 2026-12-06.**

## CA-18 Consulta por número de vuelo, pasaporte y fecha

- **Dado** un pasajero con un ticket del vuelo `CM101`, que sale el 2026-12-14 a las 10:00 (hora de Panamá), pasaporte `PA1234567` y dos maletas, que no tiene a mano su ID de compra
- **Cuando** se envía `POST /tracking/lookup-by-flight` con el número de vuelo (`cm 101` o `CM101`), el pasaporte (con o sin guiones o espacios) y la fecha `2026-12-14`
- **Entonces** responde 200 con el mismo token de consulta y la misma estructura que `POST /tracking/lookup` (resumen del ticket, vuelo y las dos maletas con su estado y ubicación actual), y ese token sirve en `/tracking/bags` y `/tracking/claims`. La fecha es el día calendario de la salida en hora de Panamá (UTC-5): un vuelo que sale a las 23:59 del día 14 en Panamá se encuentra con la fecha del 14 y no con la del 15. Si varios tickets coinciden en vuelo, fecha y pasaporte, se elige el de menor identificador.

Cubre: RF-04, RF-05, BR-11. **Nuevo 2026-12-14** (ADR-0010, issue #99).

## CA-19 Falla uniforme y limitación de la consulta por vuelo

- **Dado** la consulta por número de vuelo, pasaporte y fecha
- **Cuando** el pasaporte es incorrecto, el vuelo no existe o la fecha no corresponde, o los campos tienen formato inválido, o se acumulan fallos
- **Entonces** los tres primeros casos responden 404 con el mismo cuerpo exacto que la consulta por ID de compra y sin indicar cuál dato falló; el formato inválido responde 422 con el campo señalado y sin repetir lo escrito; tras el máximo de fallos por cliente (por defecto 10) o por vuelo y fecha (por defecto 5) en la ventana, responde 429 con `Retry-After`, incluso con datos correctos. Un éxito no reinicia el contador del vuelo, que comparten todos sus pasajeros. El pasaporte, el número de vuelo y la fecha no se registran en logs ni se devuelven.

Cubre: RF-04, BR-11, BR-12. **Nuevo 2026-12-14** (ADR-0010, issue #99).

## Cobertura de BR sin criterio propio

BR-01 y BR-06 no tenían un CA dedicado en el PRD. En la Fase 2, el director delegó en el agente `architect` la aceptación de las propuestas, que quedan incorporadas el 2026-12-05 como CA-09 (BR-01, RF-02) y CA-10 (BR-06, RF-05), con los códigos de error fijados en `docs/specs/api.md`. Se trata de un supuesto aprobado por delegación, sujeto a la revisión del director.

Los criterios CA-11 a CA-17 y los cambios de redacción del 2026-12-06 son supuestos por delegación derivados de la decisión de alcance del director (ADR-0009), sujetos a su revisión.

## Plan de trazabilidad para la versión 2.0.0

`tests/test_ca_traceability.py` exige que la tabla del final de este documento contenga exactamente los criterios de `CA_IDS` y las pruebas que existen en el código. Estado:

- El issue #82 reemplazó las pruebas afectadas por el modelo de tickets (CA-01, CA-02, CA-04, CA-07, CA-08 y CA-10 dejan de usar cuentas de pasajero), agregó CA-16 y actualizó la tabla. `CA_IDS` es hoy CA-01 a CA-10 más CA-16.
- El issue #83 agrega las pruebas de `/tracking/*` y extiende `CA_IDS` a los criterios que cubre.
- El issue #87 completa `range(1, 18)` con las filas de CA-11 a CA-17 (`test_ca11_...` a `test_ca17_...`) si faltara alguna.

## Trazabilidad con pruebas automatizadas

Cada criterio tiene al menos una prueba cuyo nombre contiene su identificador (`test_caNN_...` o `test_ca_NN_...`). La prueba `tests/test_ca_traceability.py` verifica que esta tabla esté sincronizada con el código: cada CA vigente tiene pruebas, cada prueba listada existe y toda prueba con un identificador CA en su nombre figura aquí. Con los issues #82 y #83 la tabla cubre CA-01 a CA-17 con el modelo de tickets (CA-01, CA-02, CA-04 y CA-10 se verifican en el servicio y por `/tracking/*`; CA-08 con el token de consulta, que responde 401).

| CA | Pruebas |
|---|---|
| CA-01 | `tests/test_claims_create.py::test_ca01_ticket_claims_delayed_bag_and_gets_one_notification`, `tests/test_notifications_api.py::test_ca01_claim_creation_stores_one_notification_and_sends_one_email`, `tests/test_tracking_api.py::test_ca01_create_claim_returns_201_and_notifies_the_ticket_once` |
| CA-02 | `tests/test_claims_create.py::test_ca02_claim_on_registered_bag_is_rejected_with_422`, `tests/test_tracking_api.py::test_ca02_claim_on_registered_bag_is_422` |
| CA-03 | `tests/test_bag_events_api.py::test_ca03_transition_out_of_entregado_returns_409` |
| CA-04 | `tests/test_bags_read_api.py::test_ca04_ticket_cannot_see_another_tickets_bag`, `tests/test_tracking_api.py::test_ca04_ticket_cannot_see_the_bag_of_another_ticket`, `tests/test_tracking_api.py::test_ca04_list_only_contains_the_bags_of_the_ticket` |
| CA-05 | `tests/test_dashboard_api.py::test_ca_05_claim_open_over_48_hours_is_listed_as_overdue` |
| CA-06 | `tests/test_claims_status_api.py::test_ca06_final_status_without_comment_returns_422` |
| CA-07 | `tests/test_bag_events_api.py::test_ca07_exactly_one_notification_per_change`, `tests/test_claims_status_api.py::test_ca07_exactly_one_notification_per_change_for_the_ticket`, `tests/test_claims_status_api.py::test_ca07_rejected_changes_create_no_notification`, `tests/test_notifications_api.py::test_ca07_bag_status_change_notifies_ticket_once_and_emails_once`, `tests/test_notifications_api.py::test_ca07_claim_status_change_notifies_ticket_once_and_emails_once`, `tests/test_notifications_api.py::test_ca07_every_change_adds_exactly_one_notification_and_one_email`, `tests/test_notifications_api.py::test_ca07_ticket_without_email_stores_the_notification_and_sends_nothing` |
| CA-08 | `tests/test_bags_register.py::test_ca08_ticket_token_cannot_register_bag`, `tests/test_claims_status_api.py::test_ca08_ticket_token_cannot_change_claim_status`, `tests/test_dashboard_api.py::test_ca_08_ticket_token_gets_401`, `tests/test_dashboard_api.py::test_ca_08_non_supervisor_roles_get_403` |
| CA-09 | `tests/test_bags_register.py::test_ca09_invalid_tag_format_returns_422`, `tests/test_bags_register.py::test_ca09_duplicate_tag_code_returns_409` |
| CA-10 | `tests/test_claims_create.py::test_ca10_second_open_claim_on_same_bag_returns_409`, `tests/test_claims_create.py::test_ca10_claim_in_review_also_blocks_a_new_claim`, `tests/test_claims_create.py::test_ca10_concurrent_duplicate_is_caught_by_partial_unique_index`, `tests/test_tracking_api.py::test_ca10_second_open_claim_returns_409` |
| CA-11 | `tests/test_tracking_api.py::test_ca11_lookup_returns_token_summary_and_bags`, `tests/test_tracking_api.py::test_ca11_lookup_accepts_lowercase_spaces_and_hyphens`, `tests/test_tracking_api.py::test_ca11_lookup_of_a_ticket_without_bags_returns_empty_list` |
| CA-12 | `tests/test_tracking_api.py::test_ca12_unknown_code_and_wrong_cedula_give_identical_404` |
| CA-13 | `tests/test_tracking_api.py::test_ca13_ticket_code_is_locked_after_five_failures`, `tests/test_tracking_api.py::test_ca13_lock_expires_and_success_resets_the_ticket_counter`, `tests/test_tracking_api.py::test_ca13_ip_is_locked_after_ten_failures_on_different_codes`, `tests/test_tracking_api.py::test_ca13_unknown_codes_count_like_existing_ones`, `tests/test_tracking_api.py::test_ca13_retry_after_counts_down` |
| CA-14 | `tests/test_tracking_api.py::test_ca14_staff_token_gets_401_on_tracking_routes`, `tests/test_tracking_api.py::test_ca14_staff_token_cannot_create_tracking_claims`, `tests/test_tracking_api.py::test_ca14_ticket_token_gets_401_on_staff_routes` |
| CA-15 | `tests/test_tracking_api.py::test_ca15_claims_are_scoped_to_the_ticket_and_newest_first` |
| CA-16 | `tests/test_auth_api.py::test_ca16_register_endpoint_does_not_exist`, `tests/test_auth_api.py::test_ca16_database_rejects_the_passenger_role`, `tests/test_auth_api.py::test_ca16_login_authenticates_agent_and_supervisor` |
| CA-17 | `tests/test_tracking_api.py::test_ca17_bag_detail_shows_the_route_in_ascending_order` |
| CA-18 | `tests/test_flight_lookup.py::test_ca18_lookup_by_flight_returns_token_summary_and_bags`, `tests/test_flight_lookup.py::test_ca18_the_issued_token_works_on_the_tracking_endpoints`, `tests/test_flight_lookup.py::test_ca18_flight_number_and_passport_are_normalized`, `tests/test_flight_lookup.py::test_ca18_departure_date_is_a_calendar_day_in_panama_time`, `tests/test_flight_lookup.py::test_ca18_the_same_flight_number_on_another_day_is_another_flight`, `tests/test_flight_lookup.py::test_ca18_with_several_matches_the_lowest_ticket_id_wins`, `tests/test_flight_lookup.py::test_ca18_another_passenger_of_the_same_flight_is_not_confused` |
| CA-19 | `tests/test_flight_lookup.py::test_ca19_wrong_passport_unknown_flight_and_wrong_date_give_identical_404`, `tests/test_flight_lookup.py::test_ca19_malformed_fields_return_422_naming_the_field`, `tests/test_flight_lookup.py::test_ca19_422_does_not_echo_what_the_client_typed`, `tests/test_flight_lookup.py::test_ca19_missing_fields_return_422`, `tests/test_flight_lookup.py::test_ca19_ip_is_locked_after_ten_failures_on_different_flights`, `tests/test_flight_lookup.py::test_ca19_flight_is_locked_after_five_failures_even_with_correct_data`, `tests/test_flight_lookup.py::test_ca19_a_ticket_lock_does_not_block_the_flight_lookup_and_vice_versa`, `tests/test_flight_lookup.py::test_ca19_the_flight_counter_is_shared_across_clients`, `tests/test_flight_lookup.py::test_ca19_a_success_never_clears_the_failures_of_the_flight`, `tests/test_flight_lookup.py::test_ca19_a_success_refunds_the_client_slot`, `tests/test_flight_lookup.py::test_ca19_neither_the_passport_nor_the_flight_input_is_logged_or_returned` |
