# Modelo de datos de BagTrack

Fuente: `docs/specs/PRD.md`, sección 8, completada con las decisiones de ADR-0004, ADR-0006 y ADR-0007. Las migraciones Alembic de la Fase 3 deben reflejar este documento.

Convenciones: nombres de tablas y columnas en inglés y `snake_case`; claves primarias `id` enteras autoincrementales; marcas de tiempo `TIMESTAMP WITH TIME ZONE` en UTC; claves foráneas con `ON DELETE RESTRICT` (el MVP no elimina datos); las enumeraciones se guardan como `VARCHAR` con `CHECK` (ADR-0007).

## 1. Diagrama entidad-relación

```mermaid
erDiagram
    users ||--o{ bags : "owner_id"
    flights ||--o{ bags : "flight_id"
    bags ||--o{ bag_events : "bag_id"
    users ||--o{ bag_events : "created_by"
    bags ||--o{ claims : "bag_id"
    users ||--o{ claims : "claimant_id"
    users ||--o{ notifications : "user_id"
    bags |o--o{ notifications : "related_bag_id"
    claims |o--o{ notifications : "related_claim_id"

    users {
        int id PK
        varchar name
        varchar email UK
        varchar password_hash
        varchar role "passenger | agent | supervisor"
        timestamptz created_at
    }
    flights {
        int id PK
        varchar number
        varchar origin
        varchar destination
        timestamptz departure_at
    }
    bags {
        int id PK
        varchar tag_code UK "BT- + 6 digitos"
        int owner_id FK
        int flight_id FK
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
        int claimant_id FK
        varchar type "retrasada | extraviada | danada"
        text description
        varchar status
        text resolution_note "nullable"
        timestamptz created_at
        timestamptz resolved_at "nullable"
    }
    notifications {
        int id PK
        int user_id FK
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
| `user_role` | `passenger`, `agent`, `supervisor` | PRD sección 3 |
| `bag_status` | `registrado`, `en_transito`, `retrasado`, `llegado`, `entregado`, `extraviado` | BR-02 |
| `claim_type` | `retrasada`, `extraviada`, `danada` | RF-05. `danada` es la forma ASCII de "dañada" (ADR-0007) |
| `claim_status` | `abierto`, `en_revision`, `resuelto`, `rechazado` | BR-07 |

Transiciones permitidas: ver ADR-0006 (maleta, BR-03; reclamo, BR-07 completado). Son reglas de servicio; la base solo valida los valores.

## 3. Tablas

### 3.1 `users`

| Columna | Tipo | Nulo | Restricciones | Descripción |
|---|---|---|---|---|
| `id` | `INTEGER` | no | PK | Identificador |
| `name` | `VARCHAR(120)` | no | no vacío | Nombre completo |
| `email` | `VARCHAR(254)` | no | `UNIQUE` | Correo; se normaliza a minúsculas antes de guardar |
| `password_hash` | `VARCHAR(255)` | no | | Hash bcrypt; nunca texto plano |
| `role` | `VARCHAR(20)` | no | `CHECK` en `user_role` | Rol |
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

Índices: PK; `UNIQUE (number, departure_at)` (un vuelo por número y salida). Los vuelos se cargan con el seed; el PRD no define endpoints para vuelos.

### 3.3 `bags`

| Columna | Tipo | Nulo | Restricciones | Descripción |
|---|---|---|---|---|
| `id` | `INTEGER` | no | PK | Identificador |
| `tag_code` | `VARCHAR(9)` | no | `UNIQUE`; `CHECK (length(tag_code) = 9 AND substr(tag_code, 1, 3) = 'BT-')` | BR-01: `BT-` más 6 dígitos. El servicio y Pydantic validan `^BT-[0-9]{6}$` (ADR-0007) |
| `owner_id` | `INTEGER` | no | FK `users.id` | Dueño (rol `passenger`, validado en el servicio) |
| `flight_id` | `INTEGER` | no | FK `flights.id` | Vuelo |
| `description` | `VARCHAR(255)` | no | no vacío | Descripción de la maleta |
| `weight_kg` | `NUMERIC(5,2)` | sí | `CHECK (weight_kg IS NULL OR weight_kg > 0)` | Peso |
| `status` | `VARCHAR(20)` | no | `CHECK` en `bag_status`; por defecto `registrado` | Estado actual (BR-02) |
| `created_at` | `TIMESTAMPTZ` | no | por defecto `now()` | Fecha de registro |

Índices: PK; `UNIQUE (tag_code)`; `INDEX (owner_id)` (RF-04, BR-04); `INDEX (flight_id)`; `INDEX (status)` (panel RF-10).

`bags.status` es una copia desnormalizada del estado del último `bag_events`; ambos se actualizan en la misma transacción.

### 3.4 `bag_events`

Historial de estados de la maleta (RF-03, RF-04). Solo se insertan filas; no se actualizan ni se borran.

| Columna | Tipo | Nulo | Restricciones | Descripción |
|---|---|---|---|---|
| `id` | `INTEGER` | no | PK | Identificador |
| `bag_id` | `INTEGER` | no | FK `bags.id` | Maleta |
| `status` | `VARCHAR(20)` | no | `CHECK` en `bag_status` | Estado al que pasó la maleta |
| `location` | `VARCHAR(120)` | no | no vacío | Ubicación |
| `note` | `VARCHAR(500)` | sí | | Nota opcional |
| `created_by` | `INTEGER` | no | FK `users.id` | Agente o supervisor que registró el evento |
| `created_at` | `TIMESTAMPTZ` | no | por defecto `now()` | Momento del evento |

Índices: PK; `INDEX (bag_id, created_at)` (historial ordenado).

El registro de una maleta (`POST /bags`) inserta el primer evento con estado `registrado`.

### 3.5 `claims`

| Columna | Tipo | Nulo | Restricciones | Descripción |
|---|---|---|---|---|
| `id` | `INTEGER` | no | PK | Identificador |
| `bag_id` | `INTEGER` | no | FK `bags.id` | Maleta reclamada |
| `claimant_id` | `INTEGER` | no | FK `users.id` | Pasajero que reclama (igual al dueño de la maleta, BR-04) |
| `type` | `VARCHAR(20)` | no | `CHECK` en `claim_type` | Tipo de reclamo |
| `description` | `TEXT` | no | no vacío | Descripción del pasajero (máximo 1000 caracteres, validado en la API) |
| `status` | `VARCHAR(20)` | no | `CHECK` en `claim_status`; por defecto `abierto` | Estado (BR-07) |
| `resolution_note` | `TEXT` | sí | | Último comentario del personal; obligatorio al pasar a `resuelto` o `rechazado` (validado en el servicio) |
| `created_at` | `TIMESTAMPTZ` | no | por defecto `now()` | Fecha de creación; base del cálculo de atraso (BR-08) |
| `resolved_at` | `TIMESTAMPTZ` | sí | `CHECK ((status IN ('resuelto','rechazado')) = (resolved_at IS NOT NULL))` | Fecha de cierre |

Índices: PK; `INDEX (claimant_id)`; `INDEX (status, type)` (filtros RF-07); `INDEX (status, created_at)` (reclamos atrasados); **índice único parcial** `UNIQUE (bag_id) WHERE status IN ('abierto','en_revision')` (BR-06).

Un reclamo está atrasado (BR-08) cuando `status IN ('abierto','en_revision')` y `created_at < now() - interval '48 hours'`. Se calcula en la consulta; no se almacena.

### 3.6 `notifications`

| Columna | Tipo | Nulo | Restricciones | Descripción |
|---|---|---|---|---|
| `id` | `INTEGER` | no | PK | Identificador |
| `user_id` | `INTEGER` | no | FK `users.id` | Destinatario (BR-09) |
| `subject` | `VARCHAR(200)` | no | | Asunto |
| `body` | `TEXT` | no | | Cuerpo |
| `related_bag_id` | `INTEGER` | sí | FK `bags.id` | Maleta relacionada |
| `related_claim_id` | `INTEGER` | sí | FK `claims.id` | Reclamo relacionado |
| `created_at` | `TIMESTAMPTZ` | no | por defecto `now()` | Fecha de creación (columna agregada respecto del PRD; ver sección 5) |
| `sent_at` | `TIMESTAMPTZ` | sí | | Envío SMTP exitoso; `NULL` si falló o está pendiente (ADR-0004) |
| `read_at` | `TIMESTAMPTZ` | sí | | Lectura por el usuario (sin endpoint en el MVP) |

Restricción: `CHECK (related_bag_id IS NOT NULL OR related_claim_id IS NOT NULL)`. Las notificaciones de reclamo llenan ambos campos.

Índices: PK; `INDEX (user_id, created_at)` (`GET /notifications`); `INDEX (related_bag_id)`; `INDEX (related_claim_id)` (verificación de BR-09: exactamente una notificación por cambio).

## 4. Trazabilidad con reglas de negocio

| Regla | Dónde se refleja |
|---|---|
| BR-01 | `bags.tag_code` `UNIQUE` y `CHECK` de formato; validación completa en servicio |
| BR-02 | `CHECK` de `bags.status` y `bag_events.status` |
| BR-03 | Servicio (ADR-0006); `bag_events` conserva el historial |
| BR-04 | `bags.owner_id` e índice; verificación en servicio |
| BR-05 | Servicio; usa `bags.status` y `claims.type` |
| BR-06 | Índice único parcial sobre `claims(bag_id)` |
| BR-07 | `CHECK` de `claims.status` y de `resolved_at`; comentario obligatorio en servicio |
| BR-08 | Consulta sobre `claims.created_at` y `claims.status` |
| BR-09 | `notifications` creada en la misma transacción que el cambio (ADR-0004) |
| BR-10 | Fuera de la base: autorización por rol (ADR-0002) |

## 5. Diferencias respecto del PRD (supuestos aprobados por delegación del director)

1. `notifications.created_at` se agrega: el PRD solo tiene `sent_at` y `read_at`, y `sent_at` puede ser `NULL`; se necesita una fecha estable para ordenar y listar.
2. Se concreta `claims.type = danada` en lugar de `dañada` (ADR-0007).
3. Se agregan restricciones `CHECK`, índices y el índice único parcial que el PRD no menciona, sin cambiar columnas ni relaciones del PRD.
4. `flights` incorpora la restricción `UNIQUE (number, departure_at)`.

## 6. Fuera de alcance del MVP

Historial de cambios de estado del reclamo (solo se conserva el estado actual y el último comentario), reenvío de notificaciones fallidas y endpoint para marcar notificaciones como leídas. Pueden registrarse como issues futuros.
