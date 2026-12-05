# Especificación de la API REST de BagTrack

Fuente: `docs/specs/PRD.md`, sección 8 (API), completada con ADR-0002, ADR-0004, ADR-0006 y ADR-0007, y con `docs/specs/data-model.md`. Los nombres de campos, enumeraciones y estados coinciden con el modelo de datos.

Las decisiones marcadas como "supuesto (delegación)" fueron delegadas por el director al agente `architect` el 2026-12-05.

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
