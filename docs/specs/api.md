# Especificación de la API REST de BagTrack

Fuente: `docs/specs/PRD.md`, sección 8 (API), completada con ADR-0002, ADR-0004, ADR-0006 y ADR-0007, y con `docs/specs/data-model.md`. Los nombres de campos, enumeraciones y estados coinciden con el modelo de datos.

Las decisiones marcadas como "supuesto (delegación)" fueron delegadas por el director al agente `architect` el 2026-12-05.

**Estado del documento (2026-12-06).** Las secciones 1 a 9 describen el contrato **implementado en la versión 1.1.0**, que `tests/test_openapi_contract.py` compara con el OpenAPI real. El contrato **aprobado para la versión 2.0.0** (cambio de alcance del director: sin cuentas de pasajero, consulta por código de compra y cédula; ADR-0009) está en la sección 10. Los issues #82 (personal) y #83 (consulta pública) trasladan la sección 10 a las secciones 1 a 8 en el mismo PR que cambia el código, y eliminan lo que reemplaza.

## 1. Convenciones generales

- Prefijo de la API: `/api/v1`. Formato: JSON (`Content-Type: application/json`), fechas en ISO 8601 UTC (`2026-12-05T14:30:00Z`).
- Autenticación: cabecera `Authorization: Bearer <access_token>` en todos los endpoints salvo `POST /auth/register` y `POST /auth/login`.
- Paginación en listados: parámetros `limit` (por defecto 50, mínimo 1, máximo 200) y `offset` (por defecto 0). La respuesta es un arreglo JSON.
- Documentación generada por FastAPI: `GET /openapi.json` y `GET /docs` (fuera del prefijo).
- Endpoint auxiliar fuera del PRD (supuesto, delegación): `GET /health` público, responde `200 {"status": "ok"}`; lo usará la prueba de humo del despliegue.

### 1.1 Enumeraciones

| Nombre | Valores |
|---|---|
| `role` | `passenger`, `agent`, `supervisor` |
| `bag_status` | `registrado`, `en_transito`, `retrasado`, `llegado`, `entregado`, `extraviado` |
| `claim_type` | `retrasada`, `extraviada`, `danada` (forma ASCII de "dañada", ADR-0007) |
| `claim_status` | `abierto`, `en_revision`, `resuelto`, `rechazado` |

### 1.2 Códigos de error

| Código | Cuándo | Cuerpo |
|---|---|---|
| 401 | Sin token, token inválido o expirado, credenciales incorrectas. Incluye `WWW-Authenticate: Bearer`. | `{"detail": "..."}` |
| 403 | Usuario autenticado cuyo rol no permite el endpoint (BR-10). Supuesto (delegación), ADR-0002. | `{"detail": "..."}` |
| 404 | El recurso no existe, o existe pero no pertenece al pasajero que lo consulta (BR-04). | `{"detail": "..."}` |
| 409 | Conflicto de estado o de unicidad: transición inválida (BR-03, BR-07), reclamo abierto duplicado (BR-06), `tag_code` o `email` repetidos. | `{"detail": "..."}` |
| 422 | Entrada inválida o regla de negocio incumplida: validación de esquema, formato de `tag_code` (BR-01), maleta no elegible para reclamo (BR-05), comentario obligatorio ausente (BR-07). | Validación de esquema: formato estándar de FastAPI (`detail` es una lista de errores); regla de negocio: `{"detail": "..."}` |

Orden de evaluación en cada petición: 401 (autenticación), 403 (rol), 422 de esquema, 404 (existencia y propiedad), 422 de regla de negocio, 409 (conflictos).

### 1.3 Esquemas

**UserOut**: `id` (int), `name`, `email`, `role`, `created_at`.

**FlightOut**: `id`, `number`, `origin`, `destination`, `departure_at`.

**BagOut**: `id`, `tag_code`, `owner_id`, `flight` (FlightOut), `description`, `weight_kg` (número o `null`), `status` (`bag_status`), `created_at`.

**BagEventOut**: `id`, `bag_id`, `status` (`bag_status`), `location`, `note` (o `null`), `created_by` (id de usuario), `created_at`.

**ClaimOut**: `id`, `bag_id`, `bag_tag_code`, `claimant_id`, `type` (`claim_type`), `description`, `status` (`claim_status`), `resolution_note` (o `null`), `created_at`, `resolved_at` (o `null`), `is_overdue` (bool; verdadero si el reclamo no es final y lleva más de 48 horas, BR-08).

**NotificationOut**: `id`, `user_id`, `subject`, `body`, `related_bag_id` (o `null`), `related_claim_id` (o `null`), `created_at`, `sent_at` (o `null`), `read_at` (o `null`).

## 2. Resumen de endpoints

| Método y ruta | RF | Roles permitidos | Descripción |
|---|---|---|---|
| `POST /auth/register` | RF-01 | público | Registrar pasajero |
| `POST /auth/login` | RF-01 | público | Iniciar sesión |
| `GET /bags` | RF-04 | passenger, agent, supervisor | Mis maletas (pasajero) o todas (personal) |
| `GET /bags/{id}` | RF-04 | passenger (propias), agent, supervisor | Detalle de maleta |
| `POST /bags` | RF-02 | agent, supervisor | Registrar maleta |
| `POST /bags/{id}/events` | RF-03, RF-09 | agent, supervisor | Cambiar estado de maleta |
| `GET /bags/{id}/events` | RF-04 | passenger (propias), agent, supervisor | Historial de estados |
| `POST /claims` | RF-05, RF-09 | passenger | Crear reclamo |
| `GET /claims` | RF-06, RF-07 | passenger (propios), agent, supervisor | Listar reclamos |
| `GET /claims/{id}` | RF-06 | passenger (propios), agent, supervisor | Detalle de reclamo |
| `PATCH /claims/{id}/status` | RF-08, RF-09 | agent, supervisor | Cambiar estado de reclamo |
| `GET /notifications` | RF-09 | todos (propias) | Mis notificaciones |
| `GET /dashboard` | RF-10 | supervisor | Métricas |

RF-11 (seed) es un comando (`python -m app.seed`), no un endpoint. Para el PRD, `POST /bags` es de `agent`; se admite también `supervisor` porque hereda las capacidades del agente (ADR-0002, supuesto por delegación).

## 3. Autenticación (RF-01)

### POST /auth/register

Crea un usuario con rol `passenger` (el rol no se acepta en el cuerpo; los roles de personal se crean con el seed).

Solicitud:

```json
{ "name": "Ana Pérez", "email": "ana@example.com", "password": "Segura1234" }
```

Validación: `name` 1 a 120 caracteres; `email` con formato válido; `password` mínimo 8 caracteres.

| Código | Condición |
|---|---|
| 201 | Usuario creado. Cuerpo: `UserOut` |
| 409 | El correo ya está registrado |
| 422 | Datos inválidos |

### POST /auth/login

Solicitud: `{ "email": "ana@example.com", "password": "Segura1234" }`

Respuesta 200:

```json
{
  "access_token": "<jwt>",
  "token_type": "bearer",
  "expires_in": 3600,
  "user": { "id": 1, "name": "Ana Pérez", "email": "ana@example.com", "role": "passenger", "created_at": "2026-12-05T14:30:00Z" }
}
```

| Código | Condición |
|---|---|
| 200 | Credenciales correctas |
| 401 | Correo o contraseña incorrectos (mismo mensaje en ambos casos) |
| 422 | Cuerpo inválido |

El JWT lleva los claims `sub` (id de usuario), `role`, `iat` y `exp` (ADR-0002).

## 4. Maletas

### GET /bags

Parámetros opcionales: `status` (`bag_status`), `tag_code` (coincidencia exacta), `limit`, `offset`. El pasajero recibe solo sus maletas (BR-04); `agent` y `supervisor` reciben todas. Orden: `created_at` descendente.

| Código | Condición |
|---|---|
| 200 | Arreglo de `BagOut` (puede estar vacío) |
| 401 | Sin autenticación |
| 422 | Parámetro inválido |

### GET /bags/{id}

| Código | Condición |
|---|---|
| 200 | `BagOut` |
| 401 | Sin autenticación |
| 404 | No existe, o es de otro pasajero (CA-04) |

### POST /bags

Solicitud:

```json
{
  "tag_code": "BT-123456",
  "owner_email": "ana@example.com",
  "flight_number": "CM123",
  "departure_date": "2026-12-04",
  "description": "Maleta negra mediana",
  "weight_kg": 18.5,
  "location": "Mostrador de registro"
}
```

Campos: `tag_code` obligatorio, `^BT-[0-9]{6}$` (BR-01); `owner_email` obligatorio, debe corresponder a un usuario con rol `passenger`; `flight_number` obligatorio; `departure_date` opcional (`AAAA-MM-DD`), solo necesario si hay varios vuelos con el mismo número; `description` obligatorio, hasta 255 caracteres; `weight_kg` opcional, mayor que 0; `location` opcional, por defecto `Mostrador de registro`.

Se resuelven `owner_email` y `flight_number` en el servicio porque el PRD no define endpoints de usuarios ni de vuelos (supuesto, delegación). Crea la maleta con estado `registrado` y su primer evento en `bag_events`. No genera notificación (ADR-0004).

| Código | Condición |
|---|---|
| 201 | `BagOut` |
| 401 | Sin autenticación |
| 403 | Rol `passenger` (CA-08) |
| 404 | No existe el vuelo, o no existe usuario con ese `owner_email` |
| 409 | `tag_code` ya existe (BR-01); vuelo ambiguo sin `departure_date` |
| 422 | Formato de `tag_code` inválido (BR-01); el dueño no es `passenger`; datos inválidos |

### POST /bags/{id}/events

Cambia el estado de la maleta, inserta un evento en el historial y crea una notificación para el dueño en la misma transacción (BR-09).

Solicitud:

```json
{ "status": "en_transito", "location": "PTY - Terminal 1", "note": "Cargada en bodega" }
```

Campos: `status` obligatorio (`bag_status`); `location` obligatorio, 1 a 120 caracteres; `note` opcional, hasta 500 caracteres.

| Código | Condición |
|---|---|
| 201 | `BagEventOut` |
| 401 | Sin autenticación |
| 403 | Rol `passenger` (BR-10) |
| 404 | La maleta no existe |
| 409 | Transición no permitida por BR-03, incluida la repetición del mismo estado (CA-03) |
| 422 | Datos inválidos (por ejemplo, `status` fuera de la enumeración) |

### GET /bags/{id}/events

Historial en orden cronológico ascendente.

| Código | Condición |
|---|---|
| 200 | Arreglo de `BagEventOut` |
| 401 | Sin autenticación |
| 404 | La maleta no existe, o es de otro pasajero |

## 5. Reclamos

### POST /claims

Solicitud:

```json
{ "bag_id": 7, "type": "retrasada", "description": "La maleta no llegó en mi vuelo." }
```

Campos: `bag_id` obligatorio; `type` obligatorio (`claim_type`); `description` obligatorio, 1 a 1000 caracteres. El reclamo se crea con estado `abierto`, `claimant_id` es el usuario autenticado y se crea una notificación (CA-01, ADR-0004).

Elegibilidad (BR-05): la maleta debe estar en `retrasado` o `extraviado`, o el tipo debe ser `danada` y la maleta estar en `llegado` o `entregado`. Solo puede existir un reclamo abierto (`abierto` o `en_revision`) por maleta (BR-06).

| Código | Condición |
|---|---|
| 201 | `ClaimOut` con `status = abierto` (CA-01) |
| 401 | Sin autenticación |
| 403 | Rol distinto de `passenger` (BR-10) |
| 404 | La maleta no existe o no es del pasajero (BR-04) |
| 409 | Ya existe un reclamo abierto sobre la maleta (BR-06, CA-10) |
| 422 | Maleta no elegible según BR-05 (CA-02); datos inválidos |

### GET /claims

Parámetros opcionales: `status` (`claim_status`), `type` (`claim_type`), `limit`, `offset`. El pasajero recibe solo sus reclamos; `agent` y `supervisor` reciben todos (RF-07). Orden: `created_at` descendente.

| Código | Condición |
|---|---|
| 200 | Arreglo de `ClaimOut` |
| 401 | Sin autenticación |
| 422 | Parámetro inválido |

### GET /claims/{id}

| Código | Condición |
|---|---|
| 200 | `ClaimOut` |
| 401 | Sin autenticación |
| 404 | No existe, o es de otro pasajero |

### PATCH /claims/{id}/status

Solicitud:

```json
{ "status": "resuelto", "comment": "Maleta entregada en el domicilio del pasajero." }
```

Campos: `status` obligatorio (`claim_status`); `comment` opcional salvo para `resuelto` y `rechazado`, donde es obligatorio y no puede estar vacío (BR-07, CA-06); máximo 1000 caracteres. Transiciones permitidas (ADR-0006): `abierto` a `en_revision`, `resuelto` o `rechazado`; `en_revision` a `resuelto` o `rechazado`. El comentario se guarda en `resolution_note`; en estados finales se fija `resolved_at`. Crea una notificación para el solicitante en la misma transacción (BR-09).

| Código | Condición |
|---|---|
| 200 | `ClaimOut` actualizado |
| 401 | Sin autenticación |
| 403 | Rol `passenger` (BR-10) |
| 404 | El reclamo no existe |
| 409 | Transición no permitida (ADR-0006), incluido salir de un estado final |
| 422 | Falta `comment` para `resuelto` o `rechazado` (CA-06); datos inválidos |

## 6. Notificaciones

### GET /notifications

Devuelve las notificaciones del usuario autenticado, de la más reciente a la más antigua. Parámetros: `limit`, `offset`.

| Código | Condición |
|---|---|
| 200 | Arreglo de `NotificationOut` |
| 401 | Sin autenticación |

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
| 401 | Sin autenticación |
| 403 | Rol `passenger` o `agent` (CA-08) |

## 8. Trazabilidad con criterios de aceptación

| CA | Endpoint | Resultado esperado |
|---|---|---|
| CA-01 | `POST /claims` | 201, reclamo `abierto`, una notificación en `GET /notifications` |
| CA-02 | `POST /claims` | 422 con maleta en `registrado` |
| CA-03 | `POST /bags/{id}/events` | 409 de `entregado` a `en_transito` |
| CA-04 | `GET /bags/{id}`, `GET /bags/{id}/events` | 404 para el pasajero A sobre la maleta del pasajero B |
| CA-05 | `GET /dashboard` | Reclamo de más de 48 horas dentro de `overdue_claims.items` |
| CA-06 | `PATCH /claims/{id}/status` | 422 al marcar `resuelto` sin `comment` |
| CA-07 | `POST /bags/{id}/events`, `PATCH /claims/{id}/status`, `POST /claims` | Exactamente una notificación nueva por cambio |
| CA-08 | `POST /bags`, `GET /dashboard` | 403 para `passenger` |
| CA-09 | `POST /bags` | 422 por formato inválido de `tag_code`; 409 por `tag_code` repetido |
| CA-10 | `POST /claims` | 409 con un reclamo abierto previo sobre la misma maleta |

Matriz RF a endpoint: RF-01 (`/auth/*`), RF-02 (`POST /bags`), RF-03 (`POST /bags/{id}/events`), RF-04 (`GET /bags`, `GET /bags/{id}`, `GET /bags/{id}/events`), RF-05 (`POST /claims`), RF-06 (`GET /claims`, `GET /claims/{id}`), RF-07 (`GET /claims` con filtros), RF-08 (`PATCH /claims/{id}/status`), RF-09 (efecto de los endpoints de cambio y `GET /notifications`), RF-10 (`GET /dashboard`), RF-11 (comando `python -m app.seed`).

## 9. Validación contra el OpenAPI de FastAPI

La validación se completa durante la implementación (Fases 3 a 5). Procedimiento acordado:

1. Exportar `app.openapi()` y comparar el conjunto de rutas, métodos, parámetros de consulta y códigos de respuesta con las secciones 3 a 7 de este documento.
2. Automatizarlo como una prueba de pytest que falle si una ruta documentada no existe o si aparece una ruta pública no documentada.
3. Cada endpoint declara en FastAPI los `responses` de error de este documento para que el OpenAPI los refleje.
4. Cualquier diferencia se corrige en el código o en este documento antes de aprobar el PR correspondiente.

## 10. Contrato aprobado para la versión 2.0.0 (ADR-0009, pendiente de implementación)

Decisión de alcance del director del 2026-12-06: no hay cuentas de pasajero; el pasajero consulta con el código de compra de su ticket y su cédula. Los detalles de esta sección son supuestos por delegación (ADR-0009). Cuando los issues #82 y #83 la trasladen a las secciones principales, los encabezados de endpoint volverán al nivel `###` que lee la prueba de contrato.

### 10.1 Autenticación y tipos de token

| Tipo | Cómo se obtiene | Claims | Vigencia | Dónde se acepta |
|---|---|---|---|---|
| Personal | `POST /auth/login` | `sub` (id de usuario), `role`, `typ = "staff"`, `iat`, `exp` | 60 min (`JWT_EXPIRE_MINUTES`) | Endpoints del personal |
| Consulta | `POST /tracking/lookup` | `sub` (id de ticket), `typ = "ticket"`, `iat`, `exp` | 30 min (`TICKET_TOKEN_EXPIRE_MINUTES`) | Endpoints `/tracking/*` salvo `lookup` |

Ambos se envían como `Authorization: Bearer <token>` y se firman con HS256 y `JWT_SECRET`. Cada dependencia exige su `typ`: un token del otro tipo, un token sin `typ` (emitido por la versión 1.1.0), uno vencido o mal firmado responden **401** con `WWW-Authenticate: Bearer`. Si el ticket o el usuario del `sub` ya no existe, también 401.

Cambios en la tabla de códigos de error (sección 1.2):

| Código | Cambio |
|---|---|
| 401 | Incluye el token de otro tipo (consulta en endpoints del personal y personal en `/tracking/*`). |
| 403 | Solo entre roles del personal (por ejemplo, `agent` en `GET /dashboard`). |
| 404 | Recurso inexistente o de otro ticket (BR-04). En `POST /tracking/lookup`, código inexistente o cédula incorrecta, con un cuerpo único (BR-11). |
| 429 | Nuevo. Consulta bloqueada por exceso de intentos fallidos (BR-12). Cabecera `Retry-After` en segundos. Cuerpo `{"detail": "..."}`. |

Orden de evaluación de `POST /tracking/lookup`: 422 de esquema y de formato normalizado, 429 (bloqueo por IP o por código), 404 o 200. En el resto de endpoints se mantiene el orden de la sección 1.2.

### 10.2 Enumeraciones y normalización

- `role`: `agent`, `supervisor` (se elimina `passenger`). `bag_status`, `claim_type` y `claim_status` no cambian.
- `ticket_code`: se quitan espacios y guiones, se convierte a mayúsculas y se valida `^[A-HJ-NP-Z2-9]{6}$` (6 caracteres sin `0`, `O`, `1` ni `I`; ejemplo `Q4K7MZ`).
- `cedula`: se aplica NFKC, se quitan espacios y guiones, se convierte a mayúsculas y se valida `^[A-Z0-9]{4,20}$`. Ejemplo: `8-123-4567`, `8 123 4567` y `81234567` son equivalentes.

### 10.3 Esquemas

**FlightOut**: sin cambios (`id`, `number`, `origin`, `destination`, `departure_at`).

**TicketSummaryOut** (consulta pública): `ticket_code`, `passenger_name`, `flight` (FlightOut), `email_notifications` (bool: el ticket tiene correo registrado). Nunca incluye la cédula, su hash ni el correo.

**TicketOut** (personal): `id`, `ticket_code`, `passenger_name`, `email` (o `null`), `flight` (FlightOut), `created_at`. Nunca incluye la cédula ni su hash.

**TrackedBagOut**: `id`, `tag_code`, `description`, `weight_kg` (o `null`), `status`, `current_location` (ubicación del último evento), `last_update_at` (fecha del último evento), `open_claim_id` (id del reclamo `abierto` o `en_revision`, o `null`; resuelve la brecha B1 para el pasajero).

**TrackedEventOut**: `status`, `location`, `note` (o `null`), `created_at`. Sin `created_by`.

**TrackedBagDetailOut**: los campos de TrackedBagOut más `flight` (FlightOut) y `events` (arreglo de TrackedEventOut en orden cronológico ascendente: la ruta de la maleta).

**LookupOut**: `access_token`, `token_type` (`bearer`), `expires_in` (1800), `ticket` (TicketSummaryOut), `bags` (arreglo de TrackedBagOut, orden `created_at` ascendente).

**TrackedClaimOut**: `id`, `bag_id`, `bag_tag_code`, `type`, `description`, `status`, `resolution_note` (o `null`), `created_at`, `resolved_at` (o `null`). Sin `is_overdue` (métrica interna).

**BagOut** (personal): `id`, `tag_code`, `ticket_code`, `passenger_name`, `flight` (FlightOut, del ticket), `description`, `weight_kg`, `status`, `created_at`. Se elimina `owner_id`.

**BagEventOut** (personal): sin cambios.

**ClaimOut** (personal): `id`, `bag_id`, `bag_tag_code`, `ticket_code`, `passenger_name`, `type`, `description`, `status`, `resolution_note`, `created_at`, `resolved_at`, `is_overdue`. Se elimina `claimant_id`.

**NotificationOut** (personal): `id`, `ticket_code`, `recipient_email` (correo del ticket o `null`), `subject`, `body`, `related_bag_id`, `related_claim_id`, `created_at`, `sent_at` (o `null`: sin correo, fallo o pendiente), `read_at`. Se elimina `user_id`.

Se elimina **UserOut** de las respuestas públicas; `POST /auth/login` devuelve `user` con `id`, `name`, `email`, `role` y `created_at`, solo del personal.

### 10.4 Resumen de endpoints

Columna "Acceso": `público` (sin token), `ticket` (token de consulta) o los roles del personal.

| Método y ruta | RF | Acceso | Descripción |
|---|---|---|---|
| `POST /auth/login` | RF-01 | público | Inicio de sesión del personal |
| `POST /tracking/lookup` | RF-04 | público | Consulta con código de compra y cédula |
| `GET /tracking/ticket` | RF-04 | ticket | Resumen del ticket verificado |
| `GET /tracking/bags` | RF-04 | ticket | Maletas del ticket |
| `GET /tracking/bags/{id}` | RF-04 | ticket | Detalle de maleta con su ruta |
| `POST /tracking/claims` | RF-05, RF-09 | ticket | Crear reclamo |
| `GET /tracking/claims` | RF-06 | ticket | Reclamos del ticket |
| `GET /tracking/claims/{id}` | RF-06 | ticket | Detalle de reclamo |
| `GET /tickets/{code}` | RF-02 | agent, supervisor | Ver un ticket por su código |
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

Endpoints eliminados: `POST /auth/register` y `POST /claims` (ahora `POST /tracking/claims`). Las lecturas `GET /bags`, `GET /bags/{id}`, `GET /bags/{id}/events`, `GET /claims` y `GET /claims/{id}` dejan de aceptar pasajeros. Total: 19 endpoints más `GET /health`.

### 10.5 Consulta pública

#### POST /tracking/lookup

Solicitud:

```json
{ "ticket_code": "q4k-7mz", "cedula": "8-123-4567" }
```

Validación: ambos campos obligatorios, como texto; se normalizan y validan según 10.2. Longitud máxima antes de normalizar: 20 para `ticket_code` y 40 para `cedula`.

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
| 200 | Código y cédula corresponden al mismo ticket (BR-11, CA-11) |
| 404 | Código inexistente o cédula incorrecta; cuerpo único `{"detail": "No encontramos una compra con ese código y esa cédula."}` (BR-11, CA-12) |
| 422 | Campos ausentes o con formato inválido tras normalizar |
| 429 | Bloqueo por exceso de intentos fallidos, por IP o por código; cabecera `Retry-After` (BR-12, CA-13) |

Limitación (BR-12, ADR-0009): cuentan solo las respuestas 404. Por defecto, 10 fallos por IP y 5 por código de compra normalizado (exista o no) en 15 minutos; al superarlos, 429 durante 15 minutos aunque los datos sean correctos. Un éxito reinicia el contador del código, no el de la IP. El HMAC de la cédula se calcula y se compara en tiempo constante también cuando el código no existe. Ni la cédula ni su hash se registran en logs ni se devuelven.

#### GET /tracking/ticket

| Código | Condición |
|---|---|
| 200 | `TicketSummaryOut` del ticket del token |
| 401 | Sin token de consulta, vencido o de otro tipo (CA-14) |

#### GET /tracking/bags

Sin parámetros (un ticket tiene pocas maletas). Orden: `created_at` ascendente.

| Código | Condición |
|---|---|
| 200 | Arreglo de `TrackedBagOut` (puede estar vacío) |
| 401 | Sin token de consulta, vencido o de otro tipo |

#### GET /tracking/bags/{id}

| Código | Condición |
|---|---|
| 200 | `TrackedBagDetailOut` con la ruta (CA-17) |
| 401 | Sin token de consulta, vencido o de otro tipo |
| 404 | La maleta no existe o es de otro ticket (BR-04, CA-04) |

#### POST /tracking/claims

Solicitud: `{ "bag_id": 7, "type": "retrasada", "description": "La maleta no llegó en mi vuelo." }`. Mismas validaciones y reglas que el antiguo `POST /claims` (BR-05, BR-06). El reclamo queda asociado al ticket del token y se crea una notificación para el ticket (BR-09).

| Código | Condición |
|---|---|
| 201 | `TrackedClaimOut` con `status = abierto` (CA-01) |
| 401 | Sin token de consulta, vencido o de otro tipo |
| 404 | La maleta no existe o es de otro ticket (BR-04) |
| 409 | Ya existe un reclamo abierto sobre la maleta (BR-06, CA-10) |
| 422 | Maleta no elegible según BR-05 (CA-02); datos inválidos |

#### GET /tracking/claims

Sin parámetros. Reclamos del ticket del token, `created_at` descendente.

| Código | Condición |
|---|---|
| 200 | Arreglo de `TrackedClaimOut` |
| 401 | Sin token de consulta, vencido o de otro tipo |

#### GET /tracking/claims/{id}

| Código | Condición |
|---|---|
| 200 | `TrackedClaimOut` |
| 401 | Sin token de consulta, vencido o de otro tipo |
| 404 | No existe o es de otro ticket (CA-15) |

### 10.6 Personal

#### POST /auth/login

Igual que en la sección 3, salvo que solo existen usuarios `agent` y `supervisor` y el token lleva `typ = "staff"`. Códigos: 200, 401 (mensaje uniforme), 422.

#### GET /tickets/{code}

`code` se normaliza como en 10.2 antes de buscar.

| Código | Condición |
|---|---|
| 200 | `TicketOut` |
| 401 | Sin token del personal, vencido o de otro tipo |
| 404 | No existe un ticket con ese código |
| 422 | Código con formato inválido tras normalizar |

#### POST /bags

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

Se eliminan `owner_email`, `flight_number` y `departure_date`: el vuelo es el del ticket. `ticket_code` se normaliza como en 10.2. El resto de campos y efectos no cambia (primer evento `registrado`, sin notificación).

| Código | Condición |
|---|---|
| 201 | `BagOut` |
| 401 | Sin token del personal, vencido o de otro tipo (CA-08) |
| 404 | No existe un ticket con ese código |
| 409 | `tag_code` ya existe (BR-01) |
| 422 | Formato de `tag_code` o de `ticket_code` inválido; datos inválidos |

#### GET /bags

Parámetros opcionales: `status` (`bag_status`), `tag_code` (coincidencia exacta), `ticket_code` (normalizado, coincidencia exacta), `limit`, `offset`. Devuelve todas las maletas que cumplen los filtros. Códigos: 200, 401 y 422 (los dos roles del personal están permitidos, por lo que no hay 403).

#### GET /notifications

Parámetros opcionales: `ticket_code`, `limit`, `offset`. Bandeja de todas las notificaciones generadas, de la más reciente a la más antigua.

| Código | Condición |
|---|---|
| 200 | Arreglo de `NotificationOut` |
| 401 | Sin token del personal, vencido o de otro tipo |
| 422 | Parámetro inválido |

Los demás endpoints del personal (`GET /bags/{id}`, `POST /bags/{id}/events`, `GET /bags/{id}/events`, `GET /claims`, `GET /claims/{id}`, `PATCH /claims/{id}/status`, `GET /dashboard`) conservan su contrato de las secciones 4, 5 y 7, con estos cambios: el código 403 por rol `passenger` desaparece; un token de consulta recibe 401; `BagOut` y `ClaimOut` usan los esquemas de 10.3; `GET /claims` pierde la lista "propios" del pasajero; la notificación de cada cambio se dirige al ticket (BR-09).

### 10.7 Trazabilidad con criterios de aceptación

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
| CA-12 | `POST /tracking/lookup` | 404 con cuerpo idéntico para código inexistente y cédula incorrecta |
| CA-13 | `POST /tracking/lookup` | 429 con `Retry-After` tras el máximo de fallos, incluso con datos correctos |
| CA-14 | `GET /bags`, `GET /tracking/bags` | 401 con el token del otro tipo |
| CA-15 | `GET /tracking/claims`, `GET /tracking/claims/{id}` | Solo reclamos del ticket; 404 para el de otro ticket |
| CA-16 | `POST /auth/register` | 404: el endpoint no existe |
| CA-17 | `GET /tracking/bags/{id}` | Eventos en orden ascendente con ubicación y sin `created_by` |

Matriz RF a endpoint: RF-01 (`POST /auth/login`, solo personal), RF-02 (`POST /bags`, `GET /tickets/{code}`), RF-03 (`POST /bags/{id}/events`), RF-04 (`POST /tracking/lookup`, `GET /tracking/ticket`, `GET /tracking/bags`, `GET /tracking/bags/{id}`; para el personal, `GET /bags`, `GET /bags/{id}`, `GET /bags/{id}/events`), RF-05 (`POST /tracking/claims`), RF-06 (`GET /tracking/claims`, `GET /tracking/claims/{id}`), RF-07 (`GET /claims`, `GET /claims/{id}`), RF-08 (`PATCH /claims/{id}/status`), RF-09 (efecto de los cambios y `GET /notifications`), RF-10 (`GET /dashboard`), RF-11 (`python -m app.seed`).

### 10.8 Adaptación de la prueba de contrato

`tests/test_openapi_contract.py` debe adaptarse cuando la sección 10 pase a las secciones principales (issues #82, #83 y #87): `ROLES` sin `passenger`; un valor de acceso `ticket` cuya verificación sea "sin token 401, token del personal 401, token de consulta permitido"; `POST /tracking/lookup` como público; el total esperado de endpoints pasa de 13 a 19.
