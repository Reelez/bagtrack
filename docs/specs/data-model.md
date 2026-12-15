# Modelo de datos de BagTrack

Fuente: `docs/specs/PRD.md`, sección 8, completada con las decisiones de ADR-0004, ADR-0006 y ADR-0007, y modificada por el cambio de alcance del 2026-12-06 (ADR-0009): se eliminan las cuentas de pasajero y aparece la entidad `tickets`.

Estado: este documento describe el modelo de la **versión 2.0.0**, implementado por el issue #82 (migración `0002`). La sección 7 resume el modelo anterior de la versión 1.1.0 como referencia histórica.

Convenciones: nombres de tablas y columnas en inglés y `snake_case`; claves primarias `id` enteras autoincrementales; marcas de tiempo `TIMESTAMP WITH TIME ZONE` en UTC; claves foráneas con `ON DELETE RESTRICT` (el MVP no elimina datos); las enumeraciones se guardan como `VARCHAR` con `CHECK` (ADR-0007).

## 1. Diagrama entidad-relación

```mermaid
erDiagram
    flights ||--o{ tickets : "flight_id"
    tickets ||--o{ bags : "ticket_id"
    bags ||--o{ bag_events : "bag_id"
    users ||--o{ bag_events : "created_by"
    bags ||--o{ claims : "bag_id"
    tickets ||--o{ claims : "ticket_id"
    tickets ||--o{ notifications : "ticket_id"
    bags |o--o{ notifications : "related_bag_id"
    claims |o--o{ notifications : "related_claim_id"

    users {
        int id PK
        varchar name
        varchar email UK
        varchar password_hash
        varchar role "agent | supervisor"
        timestamptz created_at
    }
    flights {
        int id PK
        varchar number
        varchar origin
        varchar destination
        timestamptz departure_at
    }
    tickets {
        int id PK
        varchar ticket_code UK "6 caracteres, sin 0 O 1 I"
        varchar passenger_name
        char cedula_hash "HMAC-SHA256 hex"
        varchar passport_masked "hasta 4 ultimos caracteres"
        varchar email "nullable"
        int flight_id FK
        timestamptz created_at
    }
    bags {
        int id PK
        varchar tag_code UK "BT- + 6 digitos"
        int ticket_id FK
        varchar description
        numeric weight_kg "nullable"
        varchar status
        timestamptz created_at
    }
    bag_events {
        int id PK
        int bag_id FK
        varchar status
        varchar location
        varchar note "nullable"
        int created_by FK
        timestamptz created_at
    }
    claims {
        int id PK
        int bag_id FK
        int ticket_id FK
        varchar type "retrasada | extraviada | danada"
        text description
        varchar status
        text resolution_note "nullable"
        timestamptz created_at
        timestamptz resolved_at "nullable"
    }
    notifications {
        int id PK
        int ticket_id FK
        varchar subject
        text body
        int related_bag_id FK "nullable"
        int related_claim_id FK "nullable"
        timestamptz created_at
        timestamptz sent_at "nullable"
        timestamptz read_at "nullable"
    }
```

## 2. Enumeraciones

| Enumeración | Valores | Regla |
|---|---|---|
| `user_role` | `agent`, `supervisor` | PRD sección 3, modificada por ADR-0009 (se elimina `passenger`) |
| `bag_status` | `registrado`, `en_transito`, `retrasado`, `llegado`, `entregado`, `extraviado` | BR-02 |
| `claim_type` | `retrasada`, `extraviada`, `danada` | RF-05. `danada` es la forma ASCII de "dañada" (ADR-0007) |
| `claim_status` | `abierto`, `en_revision`, `resuelto`, `rechazado` | BR-07 |

Transiciones permitidas: ver ADR-0006 (maleta, BR-03; reclamo, BR-07 completado). Son reglas de servicio; la base solo valida los valores.

## 3. Tablas

### 3.1 `users`

Solo personal de la aerolínea. Los usuarios se crean con el seed; no hay registro público.

| Columna | Tipo | Nulo | Restricciones | Descripción |
|---|---|---|---|---|
| `id` | `INTEGER` | no | PK | Identificador |
| `name` | `VARCHAR(120)` | no | no vacío | Nombre completo |
| `email` | `VARCHAR(254)` | no | `UNIQUE` | Correo; se normaliza a minúsculas antes de guardar |
| `password_hash` | `VARCHAR(255)` | no | | Hash bcrypt; nunca texto plano |
| `role` | `VARCHAR(20)` | no | `CHECK (role IN ('agent', 'supervisor'))` | Rol |
| `created_at` | `TIMESTAMPTZ` | no | por defecto `now()` | Fecha de alta |

Índices: PK; `UNIQUE (email)`.

### 3.2 `flights`

| Columna | Tipo | Nulo | Restricciones | Descripción |
|---|---|---|---|---|
| `id` | `INTEGER` | no | PK | Identificador |
| `number` | `VARCHAR(10)` | no | | Número de vuelo (por ejemplo `CM123`) |
| `origin` | `VARCHAR(3)` | no | `CHECK (length(origin) = 3)` | Código IATA de origen |
| `destination` | `VARCHAR(3)` | no | `CHECK (length(destination) = 3)` | Código IATA de destino |
| `departure_at` | `TIMESTAMPTZ` | no | | Salida programada |

Índices: PK; `UNIQUE (number, departure_at)` (un vuelo por número y salida). Los vuelos se cargan con el seed; no hay endpoints de vuelos.

### 3.3 `tickets` (nueva, ADR-0009)

Compra simulada de un pasajero para un vuelo. Es un dato de solo lectura cargado por el seed: no es un sistema de reservas (las reservas siguen fuera de alcance del PRD). Un ticket corresponde a un solo vuelo.

| Columna | Tipo | Nulo | Restricciones | Descripción |
|---|---|---|---|---|
| `id` | `INTEGER` | no | PK | Identificador |
| `ticket_code` | `VARCHAR(6)` | no | `UNIQUE`; `CHECK (length(ticket_code) = 6)` | Código de compra normalizado (sin espacios ni guiones, en mayúsculas). El servicio y Pydantic validan `^[A-HJ-NP-Z2-9]{6}$` |
| `passenger_name` | `VARCHAR(120)` | no | no vacío | Nombre del pasajero en la compra |
| `cedula_hash` | `CHAR(64)` | no | `CHECK (length(cedula_hash) = 64)` | HMAC-SHA256 en hexadecimal de la cédula normalizada con la clave `ID_HASH_KEY`. La cédula nunca se guarda en claro |
| `passport_masked` | `VARCHAR(32)` | sí | ninguna | Documento normalizado con todos los caracteres como `*` salvo hasta los últimos 4, y nunca menos de la mitad oculta (por ejemplo `*****0003`; un documento de 5 caracteres deja 2 visibles), solo para mostrar al personal. `NULL` en filas anteriores a la migración 0003 hasta volver a ejecutar el seed |
| `email` | `VARCHAR(254)` | sí | | Correo para notificaciones, en minúsculas; sin correo, las notificaciones solo se guardan |
| `flight_id` | `INTEGER` | no | FK `flights.id` | Vuelo comprado |
| `created_at` | `TIMESTAMPTZ` | no | por defecto `now()` | Fecha de carga |

Índices: PK; `UNIQUE (ticket_code)` (consulta pública y búsqueda del personal); `INDEX (flight_id)`.

`cedula_hash` no es único (una persona puede tener varias compras) y no se indexa: la consulta busca por `ticket_code` y luego compara el hash en tiempo constante. Normalización de la cédula antes del HMAC: NFKC, quitar espacios y guiones, mayúsculas, y validar `^[A-Z0-9]{4,20}$`.

### 3.4 `bags`

| Columna | Tipo | Nulo | Restricciones | Descripción |
|---|---|---|---|---|
| `id` | `INTEGER` | no | PK | Identificador |
| `tag_code` | `VARCHAR(9)` | no | `UNIQUE`; `CHECK (length(tag_code) = 9 AND substr(tag_code, 1, 3) = 'BT-')` | BR-01: `BT-` más 6 dígitos. El servicio y Pydantic validan `^BT-[0-9]{6}$` (ADR-0007) |
| `ticket_id` | `INTEGER` | no | FK `tickets.id` | Compra a la que pertenece la maleta (reemplaza a `owner_id`) |
| `description` | `VARCHAR(255)` | no | no vacío | Descripción de la maleta |
| `weight_kg` | `NUMERIC(5,2)` | sí | `CHECK (weight_kg IS NULL OR weight_kg > 0)` | Peso |
| `status` | `VARCHAR(20)` | no | `CHECK` en `bag_status`; por defecto `registrado` | Estado actual (BR-02) |
| `created_at` | `TIMESTAMPTZ` | no | por defecto `now()` | Fecha de registro |

Índices: PK; `UNIQUE (tag_code)`; `INDEX (ticket_id)` (consulta pública, BR-04); `INDEX (status)` (panel RF-10).

El vuelo de la maleta es el de su ticket (`tickets.flight_id`); la columna `bags.flight_id` de la versión 1.1.0 se elimina para evitar incoherencias. `bags.status` es una copia desnormalizada del estado del último `bag_events`; ambos se actualizan en la misma transacción.

### 3.5 `bag_events`

Historial de estados de la maleta y ruta de lugares por los que pasó (RF-03, RF-04). Solo se insertan filas; no se actualizan ni se borran.

| Columna | Tipo | Nulo | Restricciones | Descripción |
|---|---|---|---|---|
| `id` | `INTEGER` | no | PK | Identificador |
| `bag_id` | `INTEGER` | no | FK `bags.id` | Maleta |
| `status` | `VARCHAR(20)` | no | `CHECK` en `bag_status` | Estado al que pasó la maleta |
| `location` | `VARCHAR(120)` | no | no vacío | Ubicación (punto de la ruta que ve el pasajero) |
| `note` | `VARCHAR(500)` | sí | | Nota opcional |
| `created_by` | `INTEGER` | no | FK `users.id` | Agente o supervisor que registró el evento (no se expone en la consulta pública) |
| `created_at` | `TIMESTAMPTZ` | no | por defecto `now()` | Momento del evento |

Índices: PK; `INDEX (bag_id, created_at)` (historial ordenado).

El registro de una maleta (`POST /bags`) inserta el primer evento con estado `registrado`.

### 3.6 `claims`

| Columna | Tipo | Nulo | Restricciones | Descripción |
|---|---|---|---|---|
| `id` | `INTEGER` | no | PK | Identificador |
| `bag_id` | `INTEGER` | no | FK `bags.id` | Maleta reclamada |
| `ticket_id` | `INTEGER` | no | FK `tickets.id` | Ticket verificado que presentó el reclamo (reemplaza a `claimant_id`); igual a `bags.ticket_id`, garantizado por el servicio (BR-04) |
| `type` | `VARCHAR(20)` | no | `CHECK` en `claim_type` | Tipo de reclamo |
| `description` | `TEXT` | no | no vacío | Descripción del pasajero (máximo 1000 caracteres, validado en la API) |
| `status` | `VARCHAR(20)` | no | `CHECK` en `claim_status`; por defecto `abierto` | Estado (BR-07) |
| `resolution_note` | `TEXT` | sí | | Último comentario del personal; obligatorio al pasar a `resuelto` o `rechazado` (validado en el servicio) |
| `created_at` | `TIMESTAMPTZ` | no | por defecto `now()` | Fecha de creación; base del cálculo de atraso (BR-08) |
| `resolved_at` | `TIMESTAMPTZ` | sí | `CHECK ((status IN ('resuelto','rechazado')) = (resolved_at IS NOT NULL))` | Fecha de cierre |

Índices: PK; `INDEX (ticket_id)` (reclamos de un ticket); `INDEX (status, type)` (filtros RF-07); `INDEX (status, created_at)` (reclamos atrasados); **índice único parcial** `UNIQUE (bag_id) WHERE status IN ('abierto','en_revision')` (BR-06).

Un reclamo está atrasado (BR-08) cuando `status IN ('abierto','en_revision')` y `created_at < now() - interval '48 hours'`. Se calcula en la consulta; no se almacena.

### 3.7 `notifications`

| Columna | Tipo | Nulo | Restricciones | Descripción |
|---|---|---|---|---|
| `id` | `INTEGER` | no | PK | Identificador |
| `ticket_id` | `INTEGER` | no | FK `tickets.id` | Destinatario: el ticket de la maleta (BR-09; reemplaza a `user_id`) |
| `subject` | `VARCHAR(200)` | no | | Asunto |
| `body` | `TEXT` | no | | Cuerpo |
| `related_bag_id` | `INTEGER` | sí | FK `bags.id` | Maleta relacionada |
| `related_claim_id` | `INTEGER` | sí | FK `claims.id` | Reclamo relacionado |
| `created_at` | `TIMESTAMPTZ` | no | por defecto `now()` | Fecha de creación (columna agregada respecto del PRD; ver sección 5) |
| `sent_at` | `TIMESTAMPTZ` | sí | | Envío SMTP exitoso a `tickets.email`; `NULL` si el ticket no tiene correo, si falló o si está pendiente (ADR-0004, ADR-0009) |
| `read_at` | `TIMESTAMPTZ` | sí | | Sin uso en la versión 2.0.0 (no hay lector con cuenta); se conserva para no alterar el PRD |

Restricción: `CHECK (related_bag_id IS NOT NULL OR related_claim_id IS NOT NULL)`. Las notificaciones de reclamo llenan ambos campos.

Índices: PK; `INDEX (ticket_id, created_at)` (bandeja del personal filtrada por ticket); `INDEX (related_bag_id)`; `INDEX (related_claim_id)` (verificación de BR-09: exactamente una notificación por cambio).

## 4. Trazabilidad con reglas de negocio

| Regla | Dónde se refleja |
|---|---|
| BR-01 | `bags.tag_code` `UNIQUE` y `CHECK` de formato; validación completa en servicio |
| BR-02 | `CHECK` de `bags.status` y `bag_events.status` |
| BR-03 | Servicio (ADR-0006); `bag_events` conserva el historial |
| BR-04 | `bags.ticket_id` y `claims.ticket_id` con índices; verificación en servicio contra el `sub` del token de consulta |
| BR-05 | Servicio; usa `bags.status` y `claims.type` |
| BR-06 | Índice único parcial sobre `claims(bag_id)` |
| BR-07 | `CHECK` de `claims.status` y de `resolved_at`; comentario obligatorio en servicio |
| BR-08 | Consulta sobre `claims.created_at` y `claims.status` |
| BR-09 | `notifications.ticket_id`, creada en la misma transacción que el cambio (ADR-0004) |
| BR-10 | Fuera de la base: autorización por tipo de token y rol (ADR-0002, ADR-0009); `CHECK` de `users.role` |
| BR-11 | `tickets.ticket_code` `UNIQUE` y `tickets.cedula_hash` (HMAC); verificación en servicio |
| BR-12 | Fuera de la base: limitador en memoria del proceso (ADR-0009) |

## 5. Diferencias respecto del PRD (supuestos aprobados por delegación del director)

1. `notifications.created_at` se agrega: el PRD solo tiene `sent_at` y `read_at`, y `sent_at` puede ser `NULL`; se necesita una fecha estable para ordenar y listar.
2. Se concreta `claims.type = danada` en lugar de `dañada` (ADR-0007).
3. Se agregan restricciones `CHECK`, índices y el índice único parcial que el PRD no menciona.
4. `flights` incorpora la restricción `UNIQUE (number, departure_at)`.
5. Cambio de alcance del 2026-12-06 (decisión del director; detalles por delegación, ADR-0009): nueva tabla `tickets`; `bags.owner_id`, `claims.claimant_id` y `notifications.user_id` pasan a `ticket_id`; se elimina `bags.flight_id`; `users.role` ya no admite `passenger`.

## 6. Migración `0002` (issue #82, implementada)

| Paso | `upgrade` | `downgrade` |
|---|---|---|
| 1 | Crear `tickets` con sus índices | Vaciar `notifications`, `claims`, `bag_events` y `bags` |
| 2 | Vaciar `notifications`, `claims`, `bag_events` y `bags`; eliminar usuarios `passenger` | Restaurar `bags.owner_id` y `bags.flight_id`, `claims.claimant_id` y `notifications.user_id` con sus llaves e índices de `0001` |
| 3 | Reemplazar `bags.owner_id` por `bags.ticket_id`, eliminar `bags.flight_id` e `ix_bags_flight_id`; `claims.claimant_id` por `claims.ticket_id`; `notifications.user_id` por `notifications.ticket_id`, con llaves e índices nuevos | Restaurar el `CHECK` de `users.role` con `passenger` |
| 4 | Reemplazar el `CHECK` de `users.role` por `role IN ('agent', 'supervisor')` | Eliminar `tickets` |

Todos los cambios de columnas y restricciones usan `op.batch_alter_table` para que funcionen en SQLite y en PostgreSQL. Las tablas se vacían antes de cambiar las columnas `NOT NULL`, por lo que no hace falta un valor por defecto. La migración es reversible en esquema pero no conserva datos operativos: se respalda la base (`pg_dump`) antes de actualizar y se vuelve a cargar el seed después.

## 7. Modelo anterior de la versión 1.1.0 (referencia histórica)

`users.role` admite `passenger`; `bags` tiene `owner_id` (FK `users`, con `INDEX (owner_id)`) y `flight_id` (FK `flights`, con `INDEX (flight_id)`); `claims` tiene `claimant_id` (FK `users`, con `INDEX (claimant_id)`); `notifications` tiene `user_id` (FK `users`, con `INDEX (user_id, created_at)`). No existe `tickets`. El resto de columnas, restricciones e índices es igual al descrito arriba.

## 8. Fuera de alcance

Historial de cambios de estado del reclamo (solo se conserva el estado actual y el último comentario), reenvío de notificaciones fallidas, marcado de notificaciones como leídas, reservas o compras reales, tickets con varios tramos o varios pasajeros, y rotación de `ID_HASH_KEY`.
