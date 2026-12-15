# ADR-0009: Consulta de equipaje por código de compra y cédula, sin cuentas de pasajero

- Estado: Propuesta (decisión de alcance del director; detalles de diseño por delegación, pendientes de revisión)
- Fecha: 2026-12-06
- Referencias: issue #81; issues de implementación #82 a #88; reemplaza parcialmente ADR-0002, ADR-0004 y ADR-0008; relacionado con los issues #55, #57 y #59

## Contexto

Hasta la versión 1.1.0 el pasajero necesitaba una cuenta (`POST /auth/register`, rol `passenger`) para ver sus maletas y presentar reclamos. El 2026-12-06 el director decidió en el chat un cambio de alcance:

1. El portal público no tiene inicio de sesión ni registro. Se eliminan el rol `passenger`, el autorregistro y el inicio de sesión de pasajeros. El único inicio de sesión es el del personal (`agent`, `supervisor`) en el portal de administración.
2. Para consultar su equipaje, el pasajero escribe el código de compra de su ticket y su cédula. Esa identidad está vinculada al vuelo comprado y el resultado muestra dónde está cada maleta: estado, vuelo (número, origen y destino, salida) y la ruta de lugares por los que pasó (los eventos de la maleta con su ubicación).
3. La experiencia debe ser sencilla y tolerante: mayúsculas, espacios y guiones no deben provocar errores, y los mensajes deben ser claros y en español.
4. Un pasajero verificado, sin cuenta, puede presentar y seguir reclamos sobre las maletas de ese ticket.

El PRD original excluye las reservas. Este ADR no introduce un sistema de reservas: el ticket es un dato simulado de solo lectura, cargado por el seed igual que los vuelos.

Las decisiones de este ADR marcadas como **(delegación)** las tomó el agente `architect` por delegación del director y quedan sujetas a su revisión.

## Opciones consideradas

1. **Consulta por código de compra y cédula, sin cuentas** (elegida por el director).
   - Ventajas: el pasajero no crea ni recuerda contraseñas; consulta con datos que ya tiene (correo de compra o pase de abordar y su documento); desaparecen el registro, la enumeración de correos (hallazgo N-4 de ADR-0002) y la gestión de cuentas de pasajero; el personal identifica cada caso por ticket y nombre (resuelve la brecha B4 de `ux-flows.md`).
   - Desventajas: la cédula es un dato de baja entropía y semipúblico, por lo que el factor de verificación es débil; exige protección contra abuso en un endpoint público; no hay bandeja de notificaciones para quien no tiene correo.
2. **Mantener cuentas opcionales** (consulta por ticket y, además, cuenta para quien la quiera).
   - Ventajas: conserva el código y las pruebas actuales; permite historial de notificaciones por usuario.
   - Desventajas: dos modelos de identidad para el mismo dato (dueño por usuario y por ticket), más superficie de ataque y más pruebas. **Rechazada por el director.**
3. **Enlace mágico por correo** (el pasajero recibe un enlace firmado al correo del ticket).
   - Ventajas: el factor de verificación es la posesión del correo, más fuerte que la cédula.
   - Desventajas: no sirve a pasajeros sin correo registrado; agrega una dependencia del correo para consultar, contraria al objetivo de consultar en menos de 1 minuto; se aparta de la instrucción del director. Rechazada.

## Decisión

### 1. Entidad `tickets` (delegación en sus detalles)

Una fila por compra simulada. Un ticket corresponde a un solo vuelo; las conexiones (varios tramos por compra) quedan fuera de alcance.

| Campo | Decisión |
|---|---|
| `ticket_code` | 6 caracteres del alfabeto `ABCDEFGHJKLMNPQRSTUVWXYZ23456789` (sin `0`, `O`, `1` ni `I`), por ejemplo `Q4K7MZ`. Se guarda normalizado y es `UNIQUE`. Se eligió el formato de un localizador de reserva porque es el código que el pasajero ya ve en su confirmación y su pase de abordar, es corto para escribir en el teléfono y el alfabeto evita confusiones entre caracteres parecidos (32 símbolos, unos 1 070 millones de combinaciones). |
| `passenger_name` | Nombre del pasajero tal como figura en la compra, hasta 120 caracteres. |
| `cedula_hash` | HMAC-SHA256 en hexadecimal (64 caracteres) de la cédula normalizada, con la clave de servidor `ID_HASH_KEY`. La cédula nunca se guarda en claro. Sin `UNIQUE`: una persona puede tener varias compras. |
| Pista de dígitos | No se guarda ninguna pista (por ejemplo, últimos dígitos): no aporta a la verificación y sería un dato personal adicional. |
| `email` | Opcional, normalizado a minúsculas. Si existe, recibe las notificaciones por correo. |
| `flight_id` | Vuelo de la compra (FK a `flights`). La maleta toma su vuelo del ticket. |

Normalización (misma función en el servidor y como ayuda en el cliente):

- Código de compra: quitar espacios y guiones, convertir a mayúsculas; luego validar `^[A-HJ-NP-Z2-9]{6}$`.
- Cédula: aplicar NFKC, quitar espacios y guiones, convertir a mayúsculas; luego validar `^[A-Z0-9]{4,20}$`. Así `PA-123-4567`, `pa 123 4567` y `PA1234567` son equivalentes. El mismo patrón admite un número de pasaporte, aunque el formulario solo nombra la cédula (pregunta abierta para el director).

### 2. Relaciones (delegación)

- `bags.owner_id` pasa a `bags.ticket_id` (FK a `tickets`). Se elimina `bags.flight_id`: el vuelo de la maleta es el del ticket y mantener las dos columnas permitiría incoherencias.
- `claims.claimant_id` pasa a `claims.ticket_id`. Es redundante con `bags.ticket_id`, pero conserva consultas e índices simples; el servicio garantiza que coincide con el ticket de la maleta.
- `notifications.user_id` pasa a `notifications.ticket_id`. El correo se envía a `tickets.email` si existe; si no, la notificación se guarda igual con `sent_at = NULL` (BR-09 se sigue cumpliendo: hay exactamente una notificación por cambio).
- `users` conserva solo `agent` y `supervisor`. `bag_events.created_by` sigue apuntando al personal.

### 3. Migración Alembic `0002` (delegación)

- `upgrade`: crea `tickets`; vacía `notifications`, `claims`, `bag_events` y `bags` y elimina los usuarios `passenger` (son datos simulados; el PRD solo exige datos de seed); reemplaza las columnas y llaves foráneas indicadas; elimina `bags.flight_id` y su índice; reemplaza el `CHECK` de `users.role` por `role IN ('agent', 'supervisor')`. Conserva `flights` y los usuarios del personal. Después se ejecuta `python -m app.seed`.
- `downgrade`: vacía las mismas tablas operativas, restaura columnas, llaves e índices de `0001`, restaura el `CHECK` con `passenger` y elimina `tickets`.
- Compatibilidad: los cambios de columnas y restricciones usan `op.batch_alter_table` para que funcionen en SQLite (que recrea la tabla) y en PostgreSQL. La migración es reversible en esquema, pero no conserva datos operativos en ninguna dirección; por eso el procedimiento de despliegue exige un respaldo (`pg_dump`) antes de actualizar, ya que el `entrypoint` de Docker aplica `alembic upgrade head` al arrancar.

### 4. API pública de consulta

- `POST /api/v1/tracking/lookup` con `{ticket_code, cedula}`, sin autenticación. En éxito devuelve un token de consulta, el resumen del ticket (código, nombre, vuelo, si recibe correo) y sus maletas con estado y ubicación actual.
- Token de consulta (delegación): JWT HS256 firmado con `JWT_SECRET`, con `typ="ticket"`, `sub` = id del ticket, `iat` y `exp` a 30 minutos (`TICKET_TOKEN_EXPIRE_MINUTES`). Los tokens del personal pasan a llevar `typ="staff"`. Cada dependencia exige su `typ`: un token de consulta en un endpoint del personal, o un token del personal en `/tracking/*`, responde **401**. Los tokens emitidos antes de esta versión (sin `typ`) dejan de ser válidos; el personal vuelve a iniciar sesión tras el despliegue. Se descartó una clave de firma distinta por tipo de token porque agrega configuración sin mejorar el aislamiento que ya da el `typ` verificado.
- Endpoints autorizados por el token de consulta: `GET /tracking/ticket` (resumen, para recargar la página; agregado por delegación), `GET /tracking/bags`, `GET /tracking/bags/{id}` (con la ruta de eventos), `POST /tracking/claims`, `GET /tracking/claims` y `GET /tracking/claims/{id}`. Un recurso de otro ticket responde 404 (BR-04).
- Errores de la consulta: un único **404** con el mismo cuerpo para "código inexistente" y "cédula incorrecta"; **429** con `Retry-After` por limitación; **422** por entrada mal formada. Se eligió 404 y no 401 porque no es una sesión vencida: así el manejo central de 401 del navegador (borrar la sesión y redirigir) no se activa en el formulario.

### 5. Protección contra abuso (obligatoria en esta versión; parámetros por delegación)

- Contadores de fallos (404) en ventana de 15 minutos: por IP del cliente (10 fallos) y por código de compra normalizado (5 fallos), **exista o no el ticket**, para no revelar existencia. Al superar el límite, bloqueo de 15 minutos con 429 y `Retry-After`. Todos los valores son configurables (`LOOKUP_MAX_FAILURES_PER_IP`, `LOOKUP_MAX_FAILURES_PER_TICKET`, `LOOKUP_WINDOW_SECONDS`, `LOOKUP_LOCKOUT_SECONDS`).
- El bloqueo se comprueba antes de verificar la cédula: durante el bloqueo, incluso los datos correctos reciben 429, de modo que no se puede seguir probando.
- Comprobación y conteo atómicos: el limitador reserva una plaza de fallo en ambas claves bajo el mismo cerrojo antes de verificar la cédula (`acquire`). Si la cédula es correcta, la plaza se devuelve y se reinicia el contador del código (`release_success`); si es incorrecta o el código no existe, la reserva queda como el fallo registrado. Sin esto, una ráfaga de peticiones simultáneas pasaba la comprobación antes de que ninguna registrara su fallo y superaba el límite (40 hilos con límite 5).
- Clave del cliente: la IPv4 tal cual; una IPv6 mapeada a IPv4 cuenta como su IPv4; cualquier otra IPv6 cuenta por su prefijo /64, porque un solo host controla un /64 completo y con la dirección completa podría rotarla para evitar el límite por cliente.
- Un éxito reinicia el contador del código de compra, pero no el de la IP, para que quien posee un ticket válido no pueda usarlo para "limpiar" su IP entre intentos sobre otros tickets.
- Los errores 422 de formato no cuentan como fallos: no consultan la base.
- Comparación en tiempo constante: se calcula siempre el HMAC de la cédula recibida y se compara con `hmac.compare_digest`, contra el hash guardado o contra un valor ficticio si el ticket no existe.
- Almacenamiento en memoria del proceso, con un reloj inyectable para pruebas, poda de entradas vencidas y un tope de claves (10 000). Al llegar al tope se descartan primero las entradas vencidas y luego las no bloqueadas más antiguas; un bloqueo vigente nunca se descarta. Si todas las entradas están bloqueadas, el limitador falla cerrado: los códigos o clientes nuevos reciben 429 con `Retry-After` hasta el primer vencimiento, sin tocar los bloqueos.
- Registro: nunca se escribe la cédula ni su hash en logs ni en respuestas; los fallos se registran con la IP y el código de compra enmascarado (dos primeros caracteres).
- Datos mínimos en las respuestas: no se devuelven la cédula, su hash, el correo completo ni los identificadores del personal (`created_by`).

### 6. Clave `ID_HASH_KEY` (delegación)

Nueva variable obligatoria, validada al arrancar igual que `JWT_SECRET`: no vacía, no un valor de ejemplo, al menos 32 caracteres y distinta de `JWT_SECRET`. Se usa solo para el HMAC de la cédula. Se eligió HMAC con clave de servidor en lugar de un hash lento con sal por fila (bcrypt o Argon2) porque el endpoint es público: un hash lento en cada intento agregaría cientos de milisegundos (contra el requisito de 500 ms) y amplificaría un ataque de denegación de servicio. Con HMAC, un volcado de la base sin la clave no permite recuperar cédulas.

### 7. API del personal

- `POST /bags` recibe `ticket_code` en lugar de `owner_email`, `flight_number` y `departure_date`; el vuelo sale del ticket.
- `GET /tickets/{code}` (solo personal) muestra nombre, vuelo y correo de un ticket para confirmar antes de registrar una maleta.
- `BagOut` y `ClaimOut` muestran `ticket_code` y `passenger_name` en lugar de `owner_id` y `claimant_id` (resuelve la brecha B4). `GET /bags` admite el filtro `ticket_code`.
- Se eliminan `POST /auth/register` y `POST /claims` del pasajero. `POST /auth/login` solo existe para el personal (no hay otro rol). Las lecturas de `/bags` y `/claims` pasan a ser solo del personal.
- `GET /notifications` (delegación, opción más simple y coherente): se mantiene, solo para el personal, como bandeja de notificaciones enviadas de todos los tickets, con filtro `ticket_code`. Antes devolvía las notificaciones del usuario autenticado, que para el personal siempre estaba vacía. Sirve para responder "¿se avisó al pasajero?" y conserva la pantalla `/admin/notifications` existente. Eliminarlo dejaría el RF-09 sin ninguna vista en la aplicación para pasajeros sin correo.

## Consecuencias

- Cambio incompatible: la versión resultante será 2.0.0. La migración vacía los datos operativos y hay que volver a cargar el seed.
- Cambian `docs/specs/data-model.md`, `api.md`, `business-rules.md`, `acceptance-criteria.md`, `docs/design/ux-flows.md` y se agrega una nota de cambio de alcance al PRD. ADR-0002 (roles y registro), ADR-0004 (destinatario de las notificaciones) y ADR-0008 (inicio de sesión del portal público) quedan reemplazados en esas partes.
- `docs/specs/api.md` conserva en sus secciones 2 a 8 el contrato implementado de la versión 1.1.0, porque `tests/test_openapi_contract.py` lo compara con el OpenAPI real; el contrato aprobado está en su sección 10 y los issues #82 y #83 lo trasladan a las secciones principales en el mismo PR que cambia el código. Lo mismo ocurre con la tabla de trazabilidad de `acceptance-criteria.md`, que el issue #87 extiende a CA-17.
- El issue #55 (marcar notificaciones como leídas) pierde su lector principal, y el issue #59 (limitar intentos de inicio de sesión) puede reutilizar el limitador de la consulta. Se revisan en el issue #88.
- Entre los PR de #82 y #83, `develop` no permite crear reclamos; deben integrarse seguidos y sin publicar una versión intermedia.

## Análisis de seguridad

| Amenaza | Mitigación | Riesgo residual |
|---|---|---|
| Adivinar la cédula de un código de compra conocido | 5 fallos por código cada 15 minutos y bloqueo de 15 minutos: unas 480 pruebas por día por código | La cédula tiene baja entropía y suele conocerse en el entorno cercano del pasajero; quien tenga el código y la cédula ve las maletas. Es inherente a la decisión. |
| Barrido de códigos de compra desde una IP | 10 fallos por IP cada 15 minutos | Un atacante con muchas IP evita el límite por IP; el límite por código sigue aplicando. |
| Enumeración de tickets | 404 uniforme, contadores también para códigos inexistentes, comparación en tiempo constante | Diferencias de tiempo por la consulta a la base son menores que la variación de red; no se eliminan del todo. |
| Bloqueo malicioso de un pasajero (denegación de servicio dirigida) | Bloqueo corto (15 minutos) y códigos no publicados | Quien conozca un código puede bloquear su consulta repetidamente; el personal sigue viendo el caso. |
| Robo del token de consulta | Vida de 30 minutos, alcance limitado a un ticket, `sessionStorage`, escape de contenido dinámico | No hay revocación antes de expirar (igual que en ADR-0002). |
| Confusión de tokens entre portales | `typ` obligatorio y verificado en cada dependencia; 401 cruzado | Ninguno conocido si ambas dependencias validan `typ`. |
| Filtración de la base | Cédula solo como HMAC con clave fuera de la base | Si se filtran la base y `ID_HASH_KEY` juntas, las cédulas se recuperan por fuerza bruta en poco tiempo, porque su espacio es pequeño. |
| Inundar el limitador para borrar un bloqueo | Los bloqueos vigentes nunca se descartan al llegar al tope de claves; se descartan primero las entradas vencidas y las no bloqueadas | Con todas las entradas bloqueadas (unas 5 000 IP o códigos bloqueados a la vez) los clientes nuevos reciben 429 hasta que venza el primer bloqueo: se prefiere negar el servicio a permitir intentos sin límite. |
| Datos personales en logs | No se registran cédulas ni hashes; código enmascarado | Los logs de acceso del servidor web registran la URL, pero la cédula viaja en el cuerpo, no en la URL. Los fallos de envío de correo registran solo el id de la notificación y el tipo de excepción, nunca la dirección ni el traceback de `smtplib`. |

## Límites conocidos

- El limitador vive en memoria de un solo proceso: se reinicia con el contenedor y no se comparte entre réplicas o trabajadores. Es válido para el despliegue actual (un contenedor, un proceso de uvicorn); con más réplicas habría que usar un almacén compartido (por ejemplo, Redis), fuera del stack del PRD.
- El cliente se deriva de `request.client.host` (IPv4 o prefijo /64). Si se coloca un proxy inverso delante, todas las peticiones compartirían su IP y habría que configurar `--proxy-headers` con `forwarded-allow-ips` restringido al proxy.
- La normalización que quita guiones puede hacer coincidir dos cédulas panameñas distintas (por ejemplo, `8-12-3456` y `8-123-456`). Solo importa si ambas personas conocen el mismo código de compra, por lo que se acepta.
- No hay rotación de `ID_HASH_KEY`: cambiarla invalida todos los hashes, que solo se pueden regenerar volviendo a cargar los tickets.
- Un ticket tiene un solo vuelo; las conexiones y los tickets de varios pasajeros quedan fuera de alcance.
- Sin cuenta, el pasajero sin correo no tiene bandeja de notificaciones: ve el estado actual cada vez que consulta.

## Riesgos aceptados

- Una petición sin `request.client` (por ejemplo, un servidor ASGI sobre un socket Unix) se rechaza con 400 y no se cuenta: no hay una cubeta compartida "unknown" que un atacante pueda llenar para bloquear a todos esos clientes, ni una vía para eludir el límite. El despliegue actual usa TCP, donde el cliente siempre existe; si un proxy inverso o un socket Unix cambian eso, hay que configurar las cabeceras del proxy (ver límites conocidos).
- Con el limitador saturado de bloqueos vigentes, los clientes legítimos nuevos reciben 429 hasta el primer vencimiento. Se acepta frente a la alternativa de descartar bloqueos activos; el tope se puede subir sin cambiar el diseño.
- Bajo una inundación, el tope descarta contadores no bloqueados (en lotes del 1 % del tope), de modo que un atacante con miles de claves puede reiniciar el conteo parcial de otro código; un código ya bloqueado no se ve afectado.

## Adenda (2026-12-08): el documento de identidad acepta cédula o pasaporte

Decisión del director durante el issue #85: el campo de identidad de la consulta pública no es específico de Panamá. Existen pasajeros extranjeros, por lo que el portal pide el "Número de pasaporte" (junto con el "ID de compra") y la documentación lo describe como documento de identidad: el servidor acepta cualquier documento, cédula o pasaporte. La validación no cambia: tras quitar espacios y guiones y pasar a mayúsculas, el valor debe cumplir `^[A-Z0-9]{4,20}$`, de modo que `PA1234567` y `pa-123 4567` son equivalentes. Solo cambian los textos visibles para el usuario y los mensajes del 404 uniforme ("No encontramos una compra con ese ID de compra y ese número de pasaporte.") y del 422.

El nombre interno `cedula` (campo de la API, columna `cedula_hash`, identificadores de Python y JavaScript) se conserva por compatibilidad. Compromiso: el nombre es menos preciso que `id_document`, pero renombrarlo exigiría una migración y rompería el contrato de la API implementado, sin ningún valor para el usuario. Se descartó el cambio de nombre.

## Adenda (2026-12-14): pasaporte enmascarado para el personal

Decisión del director en el issue #96 (opción B). El detalle de reclamo del personal mostraba "undefined" porque leía `claimant_id`, que dejó de existir con este ADR, y el personal no tenía forma de identificar al pasajero más allá de su nombre. Como el documento solo se guarda como HMAC (`cedula_hash`), no se puede recuperar. Se guarda además `tickets.passport_masked` (`VARCHAR(32)`, nullable): el documento normalizado con todos los caracteres reemplazados por `*` salvo hasta los últimos 4, y siempre con al menos la mitad oculta (`PM3000003` se guarda como `*****0003`; un documento de 5 caracteres deja 2 visibles, uno de 7 deja 3; un valor de 4 caracteres o menos se enmascara por completo como `****`).

Por qué: el personal necesita contrastar el pasaporte con el que presenta la persona en el mostrador, y los últimos 4 caracteres bastan para distinguir a dos pasajeros con el mismo nombre sin reconstruir el documento. Se descartó guardar el documento completo (cifrado o no) porque reintroduce el riesgo que motivó el HMAC. Con el valor enmascarado, una filtración de la base no revela el documento y el HMAC sigue siendo la única base de la verificación pública.

Alcance: el valor enmascarado se muestra solo al personal autenticado, como `passenger_document` (puede ser `null`) junto con `ticket_code` y `passenger_name` en los detalles de maleta y de reclamo. La consulta pública no lo expone. Nunca se devuelve ni se registra el documento completo. La migración 0003 no puede rellenar las filas existentes (un hash no es reversible): quedan en `NULL` hasta volver a ejecutar `python -m app.seed`, que rellena los tickets de demostración de forma idempotente.
