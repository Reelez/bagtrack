# Especificación de la API REST de BagTrack

Fuente: `docs/specs/PRD.md`, sección 8 (API), completada con ADR-0002, ADR-0004, ADR-0006, ADR-0007 y ADR-0009, y con `docs/specs/data-model.md`. Los nombres de campos, enumeraciones y estados coinciden con el modelo de datos.

Las decisiones marcadas como "supuesto (delegación)" fueron delegadas por el director al agente `architect` el 2026-12-05 y el 2026-12-06.

**Estado del documento (2026-12-06).** Describe el contrato **implementado de la versión 2.0.0** (cambio de alcance del director: sin cuentas de pasajero, consulta por código de compra y documento de identidad; ADR-0009), que `tests/test_openapi_contract.py` compara con el OpenAPI real. El personal (issue #82) y la consulta pública `/tracking/*` (issue #83) están en las secciones 1 a 9.

## 1. Convenciones generales

- Prefijo de la API: `/api/v1`. Formato: JSON (`Content-Type: application/json`), fechas en ISO 8601 UTC (`2026-12-05T14:30:00Z`).
- Autenticación: cabecera `Authorization: Bearer <access_token>` en todos los endpoints salvo `POST /auth/login`, `POST /tracking/lookup`, `POST /tracking/lookup-by-flight` y `GET /health`. El único inicio de sesión es el del personal (`agent`, `supervisor`); no hay registro ni cuentas de pasajero (ADR-0009).
- Tipos de token (ADR-0009): el token del personal lleva `typ = "staff"` y el de consulta del pasajero verificado `typ = "ticket"` (sección 3). Cada dependencia exige su tipo: un token del otro tipo, un token sin `typ` (emitido por la versión 1.1.0), vencido o mal firmado responde 401.
- Paginación en listados: parámetros `limit` (por defecto 50, mínimo 1, máximo 200) y `offset` (por defecto 0). La respuesta es un arreglo JSON.
- Documentación generada por FastAPI: `GET /openapi.json` y `GET /docs` (fuera del prefijo).
- Endpoint auxiliar fuera del PRD (supuesto, delegación): `GET /health` público, responde `200 {"status": "ok"}`; lo usará la prueba de humo del despliegue.
- Códigos de compra y documentos de identidad se normalizan igual en todo el sistema (sección 1.4).

### 1.1 Enumeraciones

| Nombre | Valores |
|---|---|
| `role` | `agent`, `supervisor` |
| `bag_status` | `registrado`, `en_transito`, `retrasado`, `llegado`, `entregado`, `extraviado` |
| `claim_type` | `retrasada`, `extraviada`, `danada` (forma ASCII de "dañada", ADR-0007) |
| `claim_status` | `abierto`, `en_revision`, `resuelto`, `rechazado` |

### 1.2 Códigos de error

| Código | Cuándo | Cuerpo |
|---|---|---|
| 401 | Sin token, token inválido, vencido, sin `typ` o de otro tipo (consulta en endpoints del personal y personal en `/tracking/*`), o credenciales incorrectas. Si el ticket o el usuario del `sub` ya no existe, también 401. Incluye `WWW-Authenticate: Bearer`. | `{"detail": "..."}` |
| 403 | Usuario del personal cuyo rol no permite el endpoint (por ejemplo `agent` en `GET /dashboard`, BR-10). | `{"detail": "..."}` |
| 404 | El recurso no existe, o existe pero no pertenece al ticket del token de consulta (BR-04). En `POST /tracking/lookup`, código inexistente o documento incorrecto, con un cuerpo único (BR-11); en `POST /tracking/lookup-by-flight`, vuelo inexistente, fecha que no corresponde o documento incorrecto, con el mismo cuerpo. | `{"detail": "..."}` |
| 409 | Conflicto de estado o de unicidad: transición inválida (BR-03, BR-07), reclamo abierto duplicado (BR-06), `tag_code` repetido (BR-01). | `{"detail": "..."}` |
| 422 | Entrada inválida o regla de negocio incumplida: validación de esquema, formato de `tag_code` (BR-01), de `ticket_code` o de `cedula`, maleta no elegible para reclamo (BR-05), comentario obligatorio ausente (BR-07). En `POST /tracking/lookup`, `POST /tracking/lookup-by-flight` y `POST /auth/login` el cuerpo omite `input` y `ctx` para no repetir la cédula ni la contraseña. | Validación de esquema: formato estándar de FastAPI (`detail` es una lista de errores); regla de negocio: `{"detail": "..."}` |

| 429 | Consulta bloqueada por exceso de intentos fallidos (BR-12), o limitador saturado de bloqueos vigentes (los códigos o clientes nuevos se rechazan hasta que venza el primero). Cabecera `Retry-After` en segundos. | `{"detail": "..."}` |

Orden de evaluación en cada petición: 401 (autenticación), 403 (rol), 422 de esquema, 404 (existencia y propiedad), 422 de regla de negocio, 409 (conflictos). En `POST /tracking/lookup` y `POST /tracking/lookup-by-flight`: 422 de esquema y de formato normalizado, 429 (bloqueo por IP o por código o vuelo), 404 o 200.

### 1.3 Esquemas

**UserOut** (solo personal): `id` (int), `name`, `email`, `role`, `created_at`.

**FlightOut**: `id`, `number`, `origin`, `destination`, `departure_at`.

**TicketOut**: `id`, `ticket_code`, `passenger_name`, `email` (o `null`), `flight` (FlightOut), `created_at`. Nunca incluye la cédula ni su hash.

**BagOut**: `id`, `tag_code`, `ticket_code`, `passenger_name`, `passenger_document` (pasaporte enmascarado con hasta los últimos 4 caracteres y siempre al menos la mitad oculta, por ejemplo `*****0003`, o `null` si aún no se rellenó; solo lectura y nunca el documento completo), `flight` (FlightOut, el del ticket), `description`, `weight_kg` (número o `null`), `status` (`bag_status`), `created_at`.

**BagEventOut**: `id`, `bag_id`, `status` (`bag_status`), `location`, `note` (o `null`), `created_by` (id de usuario del personal), `created_at`.

**ClaimOut**: `id`, `bag_id`, `bag_tag_code`, `ticket_code`, `passenger_name`, `passenger_document` (igual que en BagOut), `type` (`claim_type`), `description`, `status` (`claim_status`), `resolution_note` (o `null`), `created_at`, `resolved_at` (o `null`), `is_overdue` (bool; verdadero si el reclamo no es final y lleva más de 48 horas, BR-08).

**NotificationOut**: `id`, `ticket_code`, `recipient_email` (correo del ticket o `null`), `subject`, `body`, `related_bag_id` (o `null`), `related_claim_id` (o `null`), `created_at`, `sent_at` (o `null`: el ticket no tiene correo, el envío falló o está pendiente), `read_at` (o `null`; sin uso en la versión 2.0.0).

**TicketSummaryOut** (consulta pública): `ticket_code`, `passenger_name`, `flight` (FlightOut), `email_notifications` (bool: el ticket tiene correo registrado). Nunca incluye la cédula, su hash ni el correo.

**TrackedBagOut**: `id`, `tag_code`, `description`, `weight_kg` (o `null`), `status`, `current_location` (ubicación del último evento; `null` si la maleta no tiene eventos), `last_update_at` (fecha del último evento), `open_claim_id` (id del reclamo `abierto` o `en_revision`, o `null`).

**TrackedEventOut**: `status`, `location`, `note` (o `null`), `created_at`. Sin `created_by`.

**TrackedBagDetailOut**: los campos de TrackedBagOut más `flight` (FlightOut) y `events` (arreglo de TrackedEventOut en orden cronológico ascendente: la ruta de la maleta).

**LookupOut**: `access_token`, `token_type` (`bearer`), `expires_in` (1800), `ticket` (TicketSummaryOut), `bags` (arreglo de TrackedBagOut, orden `created_at` ascendente).

**TrackedClaimOut**: `id`, `bag_id`, `bag_tag_code`, `type`, `description`, `status`, `resolution_note` (o `null`), `created_at`, `resolved_at` (o `null`). Sin `is_overdue` (métrica interna).

### 1.4 Normalización de identificadores

- `ticket_code`: se aplica NFKC, se quitan espacios y guiones, se convierte a mayúsculas y se valida `^[A-HJ-NP-Z2-9]{6}$` (6 caracteres sin `0`, `O`, `1` ni `I`; ejemplo `Q4K7MZ`). Longitud máxima antes de normalizar: 20.
- `flight_number` (solo en la consulta por vuelo): se aplica NFKC, se quitan espacios y guiones, se convierte a mayúsculas y se valida `^[A-Z0-9]{2}[0-9]{1,4}$` (designador de aerolínea de 2 caracteres y de 1 a 4 dígitos; `cm 101` equivale a `CM101`). Longitud máxima antes de normalizar: 20.
- `flight_date` (solo en la consulta por vuelo): texto `YYYY-MM-DD` estricto (se rechazan marcas de tiempo y otros formatos). Es el día calendario de la salida del vuelo en hora de Panamá (UTC-5, sin horario de verano); las salidas se guardan en UTC, de modo que el día es el intervalo UTC `[00:00 -05:00, 24:00 -05:00)` (ADR-0010).
- `cedula` (nombre interno; la interfaz pide el número de pasaporte, pero acepta cualquier documento de identidad, cédula o pasaporte): se aplica NFKC, se quitan espacios y guiones, se convierte a mayúsculas y se valida `^[A-Z0-9]{4,20}$`. Ejemplo: `PA-123-4567`, `pa 123 4567` y `PA1234567` son equivalentes. Longitud máxima antes de normalizar: 40. El documento solo se usa en la consulta pública (sección 3); se guarda únicamente como HMAC-SHA256 con la clave `ID_HASH_KEY`.

## 2. Resumen de endpoints

Columna "Acceso": `público` (sin token), `ticket` (token de consulta del pasajero verificado) o los roles del personal permitidos.

| Método y ruta | RF | Acceso | Descripción |
|---|---|---|---|
| `POST /auth/login` | RF-01 | público | Inicio de sesión del personal |
| `POST /tracking/lookup` | RF-04 | público | Consulta con código de compra y documento de identidad |
| `POST /tracking/lookup-by-flight` | RF-04 | público | Consulta con número de vuelo, documento de identidad y fecha del vuelo |
| `GET /tracking/ticket` | RF-04 | ticket | Resumen del ticket verificado |
| `GET /tracking/bags` | RF-04 | ticket | Maletas del ticket |
| `GET /tracking/bags/{id}` | RF-04 | ticket | Detalle de maleta con su ruta |
| `POST /tracking/claims` | RF-05, RF-09 | ticket | Crear reclamo |
| `GET /tracking/claims` | RF-06 | ticket | Reclamos del ticket |
| `GET /tracking/claims/{id}` | RF-06 | ticket | Detalle de reclamo |
| `GET /tickets/{code}` | RF-02 | agent, supervisor | Ver un ticket por su código de compra |
| `GET /bags` | RF-04 | agent, supervisor | Listar maletas |
| `GET /bags/{id}` | RF-04 | agent, supervisor | Detalle de maleta |
| `POST /bags` | RF-02 | agent, supervisor | Registrar maleta por código de compra |
| `POST /bags/{id}/events` | RF-03, RF-09 | agent, supervisor | Cambiar estado de maleta |
| `GET /bags/{id}/events` | RF-04 | agent, supervisor | Historial de estados |
| `GET /claims` | RF-07 | agent, supervisor | Listar reclamos |
| `GET /claims/{id}` | RF-07 | agent, supervisor | Detalle de reclamo |
| `PATCH /claims/{id}/status` | RF-08, RF-09 | agent, supervisor | Cambiar estado de reclamo |
| `GET /notifications` | RF-09 | agent, supervisor | Bandeja de notificaciones enviadas |
| `GET /dashboard` | RF-10 | supervisor | Métricas |

Total: 19 endpoints más `GET /health`. RF-11 (seed) es un comando (`python -m app.seed`), no un endpoint. Para el PRD, `POST /bags` es de `agent`; se admite también `supervisor` porque hereda las capacidades del agente (ADR-0002, supuesto por delegación). La creación y el seguimiento de reclamos por el pasajero (RF-05, RF-06) y la consulta de maletas (RF-04) usan `/tracking/*` (sección 3); `POST /auth/register` y `POST /claims` se eliminaron.

## 3. Autenticación y consulta pública (RF-01, RF-04 a RF-06)

### 3.1 Tipos de token

| Tipo | Cómo se obtiene | Claims | Vigencia | Dónde se acepta |
|---|---|---|---|---|
| Personal | `POST /auth/login` | `sub` (id de usuario), `role`, `typ = "staff"`, `iat`, `exp` | 60 min (`JWT_EXPIRE_MINUTES`) | Endpoints del personal |
| Consulta | `POST /tracking/lookup` | `sub` (id de ticket), `typ = "ticket"`, `iat`, `exp` | 30 min (`TICKET_TOKEN_EXPIRE_MINUTES`) | Endpoints `/tracking/*` salvo `lookup` |

Ambos se envían como `Authorization: Bearer <token>` y se firman con HS256 y `JWT_SECRET`. Cada dependencia exige su `typ` y responde **401** con `WWW-Authenticate: Bearer` a un token del otro tipo, sin `typ`, vencido o mal firmado, o cuyo ticket o usuario ya no existe. El token de consulta no se puede revocar antes de expirar (ADR-0009).

### 3.2 Inicio de sesión del personal

### POST /auth/login

Inicio de sesión del personal. Solo existen usuarios `agent` y `supervisor`; los usuarios se crean con el seed.

Solicitud: `{ "email": "agente@example.com", "password": "Segura1234" }`

Respuesta 200:

```json
{
  "access_token": "<jwt>",
  "token_type": "bearer",
  "expires_in": 3600,
  "user": { "id": 1, "name": "Andrés Agente", "email": "agente@example.com", "role": "agent", "created_at": "2026-12-05T14:30:00Z" }
}
```

| Código | Condición |
|---|---|
| 200 | Credenciales correctas |
| 401 | Correo o contraseña incorrectos (mismo mensaje en ambos casos) |
| 422 | Cuerpo inválido |

El JWT lleva los claims `sub` (id de usuario), `role`, `typ = "staff"`, `iat` y `exp` (ADR-0002, ADR-0009), firmado con HS256 y `JWT_SECRET`.

### 3.3 Consulta pública por código de compra y documento de identidad

La consulta no tiene sesión: el pasajero escribe el código de compra de su ticket y su documento de identidad, cédula o pasaporte (BR-11) y recibe un token de consulta de 30 minutos limitado a ese ticket. Todas las rutas excepto `lookup` exigen ese token (BR-04).

### POST /tracking/lookup

Solicitud:

```json
{ "ticket_code": "q4k-7mz", "cedula": "PA-123-4567" }
```

Validación: ambos campos obligatorios, como texto; se normalizan y validan según la sección 1.4.

Respuesta 200 (`LookupOut`):

```json
{
  "access_token": "<jwt>",
  "token_type": "bearer",
  "expires_in": 1800,
  "ticket": {
    "ticket_code": "Q4K7MZ",
    "passenger_name": "Ana Pérez",
    "flight": { "id": 3, "number": "CM123", "origin": "PTY", "destination": "MIA", "departure_at": "2026-12-04T13:30:00Z" },
    "email_notifications": true
  },
  "bags": [
    { "id": 7, "tag_code": "BT-100234", "description": "Maleta negra mediana", "weight_kg": 18.5,
      "status": "retrasado", "current_location": "MIA - Banda 4",
      "last_update_at": "2026-12-05T16:20:00Z", "open_claim_id": null }
  ]
}
```

| Código | Condición |
|---|---|
| 200 | Código y documento corresponden al mismo ticket (BR-11, CA-11) |
| 404 | Código inexistente o documento incorrecto; cuerpo único `{"detail": "No encontramos una compra con ese ID de compra y ese número de pasaporte."}` (BR-11, CA-12) |
| 422 | Campos ausentes o con formato inválido tras normalizar |
| 400 | La solicitud no trae dirección de cliente (no ocurre detrás de uvicorn con TCP); no se cuenta ni comparte contador |
| 429 | Bloqueo por exceso de intentos fallidos, por cliente o por código, o limitador saturado de bloqueos vigentes; cabecera `Retry-After` (BR-12, CA-13) |

Limitación (BR-12, ADR-0009): cuentan solo las respuestas 404. El cliente es la IPv4 o el prefijo /64 de la IPv6 (una IPv6 mapeada cuenta como su IPv4). El intento reserva su plaza de fallo antes de verificar la cédula, de modo que las peticiones simultáneas no superan el límite; un éxito la devuelve. Por defecto, 10 fallos por cliente y 5 por código de compra normalizado (exista o no) en 15 minutos; al superarlos, 429 durante 15 minutos aunque los datos sean correctos. Un éxito reinicia el contador del código, no el de la IP. El HMAC de la cédula se calcula y se compara en tiempo constante también cuando el código no existe. Ni la cédula ni su hash se registran en logs ni se devuelven.

### POST /tracking/lookup-by-flight

Alternativa a `POST /tracking/lookup` para el pasajero que no tiene a mano el ID de compra (ADR-0010, CA-18, CA-19). Emite el mismo token de consulta (`typ = "ticket"`, 30 minutos) y la misma respuesta `LookupOut`, de modo que los endpoints `/tracking/*` y las páginas `/track` funcionan igual.

Solicitud:

```json
{ "flight_number": "cm 101", "cedula": "PA-123-4567", "flight_date": "2026-12-14" }
```

Validación: los tres campos son obligatorios y de tipo texto; se normalizan y validan según la sección 1.4. El cuerpo del 422 omite `input` y `ctx`.

Selección del ticket: el que cumple a la vez que el número del vuelo es igual, la fecha de salida del vuelo en hora de Panamá (UTC-5) es igual a `flight_date` y el HMAC del documento coincide. Si varios tickets cumplen (mismo vuelo, fecha y documento), se elige el de menor `id`.

| Código | Condición |
|---|---|
| 200 | Vuelo, fecha y documento corresponden a un ticket (CA-18); misma respuesta que `POST /tracking/lookup` |
| 404 | Vuelo inexistente, fecha que no corresponde o documento incorrecto; el mismo cuerpo único que `POST /tracking/lookup` (BR-11, CA-19) |
| 422 | Campos ausentes o con formato inválido (número de vuelo, fecha o documento) |
| 400 | La solicitud no trae dirección de cliente; no se cuenta |
| 429 | Bloqueo por exceso de fallos, por cliente o por vuelo y fecha; cabecera `Retry-After` (BR-12, CA-19) |

Limitación (BR-12): usa el mismo limitador que `POST /tracking/lookup` con un espacio de claves propio. Cuentan los 404 por cliente (el mismo contador de la consulta por código) y por clave de vuelo (número normalizado y fecha). Por defecto, 5 fallos por vuelo y fecha en 15 minutos (`LOOKUP_MAX_FAILURES_PER_FLIGHT`), con bloqueo de 15 minutos. La clave de vuelo la comparten todos los pasajeros del vuelo: un éxito solo devuelve su propia plaza y no reinicia el contador. Ni el documento, ni el número de vuelo, ni la fecha se registran en logs ni se devuelven; los fallos registran solo el cliente. El HMAC se calcula y se compara en tiempo constante en todos los caminos.

### GET /tracking/ticket

| Código | Condición |
|---|---|
| 200 | `TicketSummaryOut` del ticket del token |
| 401 | Sin token de consulta, vencido o de otro tipo (CA-14) |

### GET /tracking/bags

Sin parámetros (un ticket tiene pocas maletas). Orden: `created_at` ascendente.

| Código | Condición |
|---|---|
| 200 | Arreglo de `TrackedBagOut` (puede estar vacío) |
| 401 | Sin token de consulta, vencido o de otro tipo |

### GET /tracking/bags/{id}

| Código | Condición |
|---|---|
| 200 | `TrackedBagDetailOut` con la ruta (CA-17) |
| 401 | Sin token de consulta, vencido o de otro tipo |
| 404 | La maleta no existe o es de otro ticket (BR-04, CA-04) |

### POST /tracking/claims

Solicitud: `{ "bag_id": 7, "type": "retrasada", "description": "La maleta no llegó en mi vuelo." }`. Campos: `bag_id` obligatorio; `type` obligatorio (`claim_type`); `description` obligatorio, 1 a 1000 caracteres. El reclamo se crea con estado `abierto`, asociado al ticket del token, y se crea una notificación para el ticket (BR-09, CA-01).

Elegibilidad (BR-05): la maleta debe estar en `retrasado` o `extraviado`, o el tipo debe ser `danada` y la maleta estar en `llegado` o `entregado`. Solo puede existir un reclamo abierto (`abierto` o `en_revision`) por maleta (BR-06).

| Código | Condición |
|---|---|
| 201 | `TrackedClaimOut` con `status = abierto` (CA-01) |
| 401 | Sin token de consulta, vencido o de otro tipo |
| 404 | La maleta no existe o es de otro ticket (BR-04) |
| 409 | Ya existe un reclamo abierto sobre la maleta (BR-06, CA-10) |
| 422 | Maleta no elegible según BR-05 (CA-02); datos inválidos |

### GET /tracking/claims

Sin parámetros. Reclamos del ticket del token, `created_at` descendente.

| Código | Condición |
|---|---|
| 200 | Arreglo de `TrackedClaimOut` |
| 401 | Sin token de consulta, vencido o de otro tipo |

### GET /tracking/claims/{id}

| Código | Condición |
|---|---|
| 200 | `TrackedClaimOut` |
| 401 | Sin token de consulta, vencido o de otro tipo |
| 404 | No existe o es de otro ticket (CA-15) |

## 4. Tickets y maletas

### GET /tickets/{code}

Muestra nombre, vuelo y correo de un ticket para confirmarlo antes de registrar una maleta. `code` se normaliza según la sección 1.4 antes de buscar.

| Código | Condición |
|---|---|
| 200 | `TicketOut` |
| 401 | Sin token del personal, vencido o de otro tipo |
| 404 | No existe un ticket con ese código |
| 422 | Código con formato inválido tras normalizar |

### GET /bags

Parámetros opcionales: `status` (`bag_status`), `tag_code` (coincidencia exacta), `ticket_code` (normalizado, coincidencia exacta), `limit`, `offset`. Devuelve todas las maletas que cumplen los filtros (los dos roles del personal están permitidos, por lo que no hay 403). Orden: `created_at` descendente.

| Código | Condición |
|---|---|
| 200 | Arreglo de `BagOut` (puede estar vacío) |
| 401 | Sin token del personal, vencido o de otro tipo |
| 422 | Parámetro inválido |

### GET /bags/{id}

| Código | Condición |
|---|---|
| 200 | `BagOut` |
| 401 | Sin token del personal, vencido o de otro tipo |
| 404 | La maleta no existe |

### POST /bags

Solicitud:

```json
{
  "tag_code": "BT-123456",
  "ticket_code": "Q4K7MZ",
  "description": "Maleta negra mediana",
  "weight_kg": 18.5,
  "location": "Mostrador de registro"
}
```

Campos: `tag_code` obligatorio, `^BT-[0-9]{6}$` (BR-01); `ticket_code` obligatorio, se normaliza según la sección 1.4; `description` obligatorio, hasta 255 caracteres; `weight_kg` opcional, mayor que 0; `location` opcional, por defecto `Mostrador de registro`. Se eliminaron `owner_email`, `flight_number` y `departure_date`: el vuelo de la maleta es el del ticket (ADR-0009).

Crea la maleta con estado `registrado` y su primer evento en `bag_events`. No genera notificación (ADR-0004).

| Código | Condición |
|---|---|
| 201 | `BagOut` |
| 401 | Sin token del personal, vencido o de otro tipo, por ejemplo un token de consulta (CA-08) |
| 404 | No existe un ticket con ese código |
| 409 | `tag_code` ya existe (BR-01) |
| 422 | Formato de `tag_code` o de `ticket_code` inválido; datos inválidos |

### POST /bags/{id}/events

Cambia el estado de la maleta, inserta un evento en el historial y crea una notificación para el ticket de la maleta en la misma transacción (BR-09). Si el ticket tiene correo, se envía por SMTP después de confirmar la transacción; si no, la notificación se guarda con `sent_at` nulo.

Solicitud:

```json
{ "status": "en_transito", "location": "PTY - Terminal 1", "note": "Cargada en bodega" }
```

Campos: `status` obligatorio (`bag_status`); `location` obligatorio, 1 a 120 caracteres; `note` opcional, hasta 500 caracteres.

| Código | Condición |
|---|---|
| 201 | `BagEventOut` |
| 401 | Sin token del personal, vencido o de otro tipo |
| 404 | La maleta no existe |
| 409 | Transición no permitida por BR-03, incluida la repetición del mismo estado (CA-03) |
| 422 | Datos inválidos (por ejemplo, `status` fuera de la enumeración) |

### GET /bags/{id}/events

Historial en orden cronológico ascendente.

| Código | Condición |
|---|---|
| 200 | Arreglo de `BagEventOut` |
| 401 | Sin token del personal, vencido o de otro tipo |
| 404 | La maleta no existe |

## 5. Reclamos

La creación de reclamos es del pasajero verificado por su ticket (`POST /tracking/claims`, sección 3). El personal los consulta y cambia su estado.

### GET /claims

Parámetros opcionales: `status` (`claim_status`), `type` (`claim_type`), `limit`, `offset`. Devuelve todos los reclamos (RF-07). Orden: `created_at` descendente.

| Código | Condición |
|---|---|
| 200 | Arreglo de `ClaimOut` |
| 401 | Sin token del personal, vencido o de otro tipo |
| 422 | Parámetro inválido |

### GET /claims/{id}

| Código | Condición |
|---|---|
| 200 | `ClaimOut` |
| 401 | Sin token del personal, vencido o de otro tipo |
| 404 | El reclamo no existe |

### PATCH /claims/{id}/status

Solicitud:

```json
{ "status": "resuelto", "comment": "Maleta entregada en el domicilio del pasajero." }
```

Campos: `status` obligatorio (`claim_status`); `comment` opcional salvo para `resuelto` y `rechazado`, donde es obligatorio y no puede estar vacío (BR-07, CA-06); máximo 1000 caracteres. Transiciones permitidas (ADR-0006): `abierto` a `en_revision`, `resuelto` o `rechazado`; `en_revision` a `resuelto` o `rechazado`. El comentario se guarda en `resolution_note`; en estados finales se fija `resolved_at`. Crea una notificación para el ticket del reclamo en la misma transacción (BR-09).

| Código | Condición |
|---|---|
| 200 | `ClaimOut` actualizado |
| 401 | Sin token del personal, vencido o de otro tipo |
| 404 | El reclamo no existe |
| 409 | Transición no permitida (ADR-0006), incluido salir de un estado final |
| 422 | Falta `comment` para `resuelto` o `rechazado` (CA-06); datos inválidos |

## 6. Notificaciones

### GET /notifications

Bandeja de todas las notificaciones generadas, de la más reciente a la más antigua (ADR-0009). Parámetros: `ticket_code` (opcional, normalizado), `limit`, `offset`.

| Código | Condición |
|---|---|
| 200 | Arreglo de `NotificationOut` |
| 401 | Sin token del personal, vencido o de otro tipo |
| 422 | Parámetro inválido |

## 7. Panel

### GET /dashboard

Solo `supervisor`. Respuesta 200:

```json
{
  "generated_at": "2026-12-05T14:30:00Z",
  "bags_by_status": {
    "registrado": 3, "en_transito": 5, "retrasado": 2,
    "llegado": 4, "entregado": 10, "extraviado": 1
  },
  "claims_by_status": { "abierto": 2, "en_revision": 1, "resuelto": 4, "rechazado": 1 },
  "open_claims": 3,
  "overdue_claims": {
    "count": 1,
    "items": [
      { "id": 4, "bag_id": 7, "bag_tag_code": "BT-123456", "type": "retrasada",
        "status": "abierto", "created_at": "2026-12-02T09:00:00Z", "hours_open": 77 }
    ]
  }
}
```

Definiciones: `open_claims` es la cantidad de reclamos en `abierto` o `en_revision`; `overdue_claims` lista los reclamos no finales con más de 48 horas desde `created_at` (BR-08, CA-05). Todas las claves de estado aparecen siempre, con valor 0 si no hay registros.

| Código | Condición |
|---|---|
| 200 | Cuerpo descrito |
| 401 | Sin token del personal, vencido o de otro tipo (CA-08) |
| 403 | Rol `agent` (CA-08) |

## 8. Trazabilidad con criterios de aceptación

| CA | Endpoint | Resultado esperado |
|---|---|---|
| CA-01 | `POST /tracking/claims` | 201, reclamo `abierto`, una notificación del ticket en `GET /notifications?ticket_code=` |
| CA-02 | `POST /tracking/claims` | 422 con maleta en `registrado` |
| CA-03 | `POST /bags/{id}/events` | 409 de `entregado` a `en_transito` |
| CA-04 | `GET /tracking/bags/{id}` | 404 con el token del ticket A sobre la maleta del ticket B |
| CA-05 | `GET /dashboard` | Reclamo de más de 48 horas dentro de `overdue_claims.items` |
| CA-06 | `PATCH /claims/{id}/status` | 422 al marcar `resuelto` sin `comment` |
| CA-07 | `POST /bags/{id}/events`, `PATCH /claims/{id}/status`, `POST /tracking/claims` | Exactamente una notificación nueva por cambio, del ticket |
| CA-08 | `GET /dashboard`, `POST /bags` | 403 para `agent` en el panel; 401 con token de consulta |
| CA-09 | `POST /bags` | 422 por formato inválido de `tag_code`; 409 por `tag_code` repetido |
| CA-10 | `POST /tracking/claims` | 409 con un reclamo abierto previo sobre la misma maleta |
| CA-11 | `POST /tracking/lookup` | 200 con token, resumen, vuelo y maletas; datos con minúsculas, espacios y guiones |
| CA-12 | `POST /tracking/lookup` | 404 con cuerpo idéntico para código inexistente y documento incorrecto |
| CA-13 | `POST /tracking/lookup` | 429 con `Retry-After` tras el máximo de fallos, incluso con datos correctos |
| CA-14 | `GET /bags`, `GET /tracking/bags` | 401 con el token del otro tipo |
| CA-15 | `GET /tracking/claims`, `GET /tracking/claims/{id}` | Solo reclamos del ticket; 404 para el de otro ticket |
| CA-16 | `POST /auth/register` | 404: el endpoint no existe |
| CA-17 | `GET /tracking/bags/{id}` | Eventos en orden ascendente con ubicación y sin `created_by` |
| CA-18 | `POST /tracking/lookup-by-flight` | 200 con token y maletas; la fecha es el día de la salida en hora de Panamá |
| CA-19 | `POST /tracking/lookup-by-flight` | 404 uniforme, 422 por campo, 429 por cliente o por vuelo y fecha |

Matriz RF a endpoint: RF-01 (`POST /auth/login`, solo personal), RF-02 (`POST /bags`, `GET /tickets/{code}`), RF-03 (`POST /bags/{id}/events`), RF-04 (`POST /tracking/lookup`, `POST /tracking/lookup-by-flight`, `GET /tracking/ticket`, `GET /tracking/bags`, `GET /tracking/bags/{id}`; para el personal, `GET /bags`, `GET /bags/{id}`, `GET /bags/{id}/events`), RF-05 (`POST /tracking/claims`), RF-06 (`GET /tracking/claims`, `GET /tracking/claims/{id}`), RF-07 (`GET /claims`, `GET /claims/{id}`), RF-08 (`PATCH /claims/{id}/status`), RF-09 (efecto de los endpoints de cambio y `GET /notifications`), RF-10 (`GET /dashboard`), RF-11 (comando `python -m app.seed`).

## 9. Validación contra el OpenAPI de FastAPI

La validación se completa durante la implementación (Fases 3 a 5). Procedimiento acordado:

1. Exportar `app.openapi()` y comparar el conjunto de rutas, métodos, parámetros de consulta y códigos de respuesta con las secciones 3 a 7 de este documento. El acceso (`público`, `ticket` o roles del personal) se verifica por comportamiento: sin token 401, token del otro tipo 401, y 403 solo entre roles del personal.
2. Automatizarlo como una prueba de pytest que falle si una ruta documentada no existe o si aparece una ruta pública no documentada.
3. Cada endpoint declara en FastAPI los `responses` de error de este documento para que el OpenAPI los refleje.
4. Cualquier diferencia se corrige en el código o en este documento antes de aprobar el PR correspondiente.
