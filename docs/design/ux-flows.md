# Flujos de UX y wireframes de BagTrack

Fuente: `docs/specs/PRD.md` (secciones 2, 3, 6 y 7), `docs/specs/api.md` y `docs/specs/acceptance-criteria.md`. Este documento guía los issues #20 (pasajero), #21 (agente) y #22 (supervisor). Desde el issue #70 la interfaz se divide en un portal público y un portal de administración (ADR-0008); las rutas de este documento ya reflejan esa división. No define alcance nuevo: cada pantalla corresponde a un RF del PRD.

Objetivos medibles de diseño:

- Consulta de una maleta en menos de 1 minuto: login, lista de maletas con su estado visible, detalle con historial. Máximo 3 interacciones tras el login.
- Reclamo en menos de 3 minutos: desde el detalle de una maleta elegible, un formulario de 2 campos (tipo y descripción) y confirmación.

## 1. Restricciones técnicas

- HTML semántico, JavaScript sin dependencias (módulos ES nativos) y un solo archivo CSS. Sin frameworks ni paso de compilación.
- FastAPI sirve los archivos estáticos y las páginas HTML. El frontend consume la API bajo `/api/v1` en el mismo origen (no se requiere CORS).
- Autenticación: el token JWT se guarda en `sessionStorage` (clave `bagtrack_token`) junto con el usuario (`bagtrack_user`, JSON de `UserOut`). Se envía como `Authorization: Bearer <token>`. Se elige `sessionStorage` y no `localStorage` para que la sesión termine al cerrar la pestaña; el token dura 3600 s (`expires_in`).
- Todo texto insertado desde la API se asigna con `textContent`, nunca con `innerHTML`, para evitar XSS.
- Idioma de la interfaz: español neutro. Los identificadores, rutas y nombres de archivo van en inglés.

## 2. Roles y mapa de pantallas

| Pantalla | Ruta de página | Rol | RF |
|---|---|---|---|
| Presentación | `/` | público | RF-01 |
| Inicio de sesión | `/login` | passenger (portal público) | RF-01 |
| Registro | `/register` | público (siempre crea pasajeros) | RF-01 |
| Mis maletas | `/passenger/bags` | passenger | RF-04 |
| Detalle de maleta e historial | `/passenger/bags/view?id={id}` | passenger | RF-04 |
| Nuevo reclamo | `/passenger/claims/new?bag_id={id}` | passenger | RF-05 |
| Mis reclamos | `/passenger/claims` | passenger | RF-06 |
| Detalle de reclamo | `/passenger/claims/view?id={id}` | passenger | RF-06 |
| Notificaciones (pasajero) | `/notifications` | passenger | RF-09 |
| Entrada de administración | `/admin` | agent, supervisor | RF-01 |
| Inicio de sesión (administración) | `/admin/login` | agent, supervisor | RF-01 |
| Maletas (personal) | `/admin/bags` | agent, supervisor | RF-04 |
| Registrar maleta | `/admin/bags/new` | agent, supervisor | RF-02 |
| Detalle de maleta y cambio de estado | `/admin/bags/view?id={id}` | agent, supervisor | RF-03 |
| Reclamos (personal) | `/admin/claims` | agent, supervisor | RF-07 |
| Detalle de reclamo y cambio de estado | `/admin/claims/view?id={id}` | agent, supervisor | RF-08 |
| Panel del supervisor | `/admin/dashboard` | supervisor | RF-10 |
| Notificaciones (personal) | `/admin/notifications` | agent, supervisor | RF-09 |

Se usa un identificador por parámetro de consulta (`?id=`) y no por segmento de ruta para que cada página sea un archivo HTML estático sin lógica de enrutamiento en el servidor.

### 2.1 Redirección posterior al login

| Rol | Portal | Destino |
|---|---|---|
| passenger | público (`/login`) | `/passenger/bags` |
| agent | administración (`/admin/login`) | `/admin/bags` |
| supervisor | administración (`/admin/login`) | `/admin/dashboard` |

Cada formulario acepta solo los roles de su portal. Si una cuenta de otro portal inicia sesión, no se guarda la sesión y se muestra "Esta cuenta no puede iniciar sesión en este portal." (en `/login`, sin enlace ni mención a la administración) o "Esta cuenta es de pasajero. Ingresa por el portal público." (en `/admin/login`, con enlace al inicio de sesión público). Ninguna página pública enlaza `/admin`. Los guardas de página redirigen al personal que abre una página pública a `/admin` y al pasajero que abre una página de administración a `/`; `/admin` y `/` enrutan según el rol de la sesión y sin sesión llevan a su inicio de sesión. Al cerrar sesión cada portal vuelve a su propio inicio de sesión. Es una separación de interfaz: la API sigue validando el rol en cada endpoint.

### 2.2 Flujo de navegación

```
                        +----------+      +-----------+
          (sin token)   |  /login  |<---->| /register |
        +-------------->+----------+      +-----------+
        |   (portal admin: /admin/login, mismo flujo, solo agent y supervisor)
        |                    | POST /auth/login
        |        +-----------+------------------------+
        |        |                   |                |
        |   passenger              agent          supervisor
        |        v                   v                v
        |  /passenger/bags      /admin/bags    /admin/dashboard
        |     |      |             |   |              |   (enlaces a /admin/*)
        |     |      v             |   +-> /admin/bags/new
        |     |  /passenger/       |   |
        |     |  claims            v   v
        |     |      |        /admin/bags/view?id   /admin/claims
        |     v      v                                   |
        | /passenger/bags/view?id --> /passenger/        v
        |     |        claims/new         claims/   /admin/claims/view?id
        |     +--------(si elegible)-----> view?id
        |
        +-- cualquier 401 en cualquier pantalla: limpiar sesión y volver al login de su portal
   /notifications (pasajero) y /admin/notifications (personal): accesibles desde el encabezado
```

## 3. Estructura común de pantalla

Todas las páginas autenticadas comparten un encabezado y una zona de mensajes.

```
+--------------------------------------------------------------+
| BagTrack        [Maletas] [Reclamos] [Notificaciones (3)]    |
|                                  Ana Pérez (Pasajero) [Salir]|
+--------------------------------------------------------------+
| <div role="status" aria-live="polite" id="message-area">     |
|   (mensajes de éxito o error de la acción actual)            |
+--------------------------------------------------------------+
| <main> contenido de la pantalla </main>                      |
+--------------------------------------------------------------+
```

- El enlace "Salir" borra `sessionStorage` y navega a `/login`. No hay endpoint de cierre de sesión (el token expira solo).
- La insignia de notificaciones muestra el conteo de elementos con `read_at = null` de la primera página de `GET /notifications?limit=50`.
- Un menú distinto por rol: pasajero (Mis maletas, Mis reclamos, Notificaciones); agente (Maletas, Reclamos, Registrar maleta, Notificaciones); supervisor (Panel, más lo del agente).

## 4. Estados comunes de cada pantalla

Cada pantalla que consulta datos maneja siempre estos estados, con un contenedor por estado y el atributo `hidden`:

| Estado | Presentación |
|---|---|
| Cargando | Texto "Cargando..." dentro de un `<p role="status">`; los botones de acción quedan deshabilitados. |
| Vacío | Mensaje explicativo y, si aplica, una acción (ejemplo: "No tienes maletas registradas."). |
| Error de red o 5xx | Mensaje "No se pudo conectar con el servidor. Intenta de nuevo." con botón "Reintentar". |
| 401 | Se elimina la sesión y se redirige a `/login?expired=1`; el login muestra "Tu sesión expiró. Inicia sesión de nuevo." |
| 403 | Mensaje "No tienes permiso para ver esta página." con enlace a la pantalla de inicio del rol. Además, cada página verifica el rol guardado antes de consultar y redirige si no corresponde. |
| 404 | Mensaje "No se encontró el recurso." con enlace de regreso a la lista. Para el pasajero, una maleta ajena también produce 404 (BR-04, CA-04) y se muestra el mismo mensaje. |
| 409 / 422 de una acción | Se muestra el `detail` junto al formulario (ver sección 5) sin perder lo que el usuario escribió. |

Regla de envío de formularios: al enviar se deshabilita el botón y se cambia su texto a "Enviando..." hasta recibir la respuesta, para evitar duplicados (un doble clic podría producir 409 por BR-06).

Los errores 422 de esquema traen `detail` como lista de objetos (`loc`, `msg`); se muestra el `msg` junto al campo cuyo último elemento de `loc` coincide con el nombre. Los errores con `detail` de texto se muestran en la zona de mensajes del formulario.

## 5. Pantallas del pasajero (issue #20)

### 5.1 Inicio de sesión (`/login`)

```
+----------------------------------------+
|              BagTrack                  |
|        Seguimiento de equipaje         |
|                                        |
|  Correo electrónico                    |
|  [____________________________]        |
|  Contraseña                            |
|  [____________________________]        |
|                                        |
|  [ Iniciar sesión ]                    |
|  ¿No tienes cuenta? Regístrate         |
+----------------------------------------+
```

- Acción: `POST /auth/login` con `{email, password}`. Éxito: guardar `access_token` y `user`, redirigir según la sección 2.1.
- 401: "Correo o contraseña incorrectos." (el servidor usa el mismo mensaje para ambos casos). 422: validación de campos.
- Validación en el cliente (antes de enviar): correo no vacío y con `@`; contraseña no vacía.
- Si ya hay sesión válida, redirigir directamente al destino del rol.

### 5.2 Registro (`/register`)

```
  Nombre completo         [______________________]
  Correo electrónico      [______________________]
  Contraseña (mínimo 8)   [______________________]
  [ Crear cuenta ]        ¿Ya tienes cuenta? Inicia sesión
```

- Acción: `POST /auth/register` con `{name, email, password}`. 201: redirigir a `/login?registered=1` con el aviso "Cuenta creada. Inicia sesión."
- Validaciones que coinciden con `api.md`: `name` de 1 a 120 caracteres; `email` con formato válido; `password` mínimo 8 caracteres y, por el límite de bcrypt, máximo 72 bytes.
- 409: "Ese correo ya está registrado." junto al campo de correo. 422: mensajes por campo.
- Solo se crean pasajeros; no hay selector de rol.

### 5.3 Mis maletas (`/passenger/bags`)

```
Mis maletas
Estado: [Todos v]                                  [ Buscar ]
+-------------+-----------+--------------------+---------------+
| Etiqueta    | Vuelo     | Descripción        | Estado        |
+-------------+-----------+--------------------+---------------+
| BT-100234   | CM123     | Maleta negra media | [Retrasado]   |
| BT-100250   | CM456     | Mochila azul       | [En tránsito] |
+-------------+-----------+--------------------+---------------+
Cada fila es un enlace a "Detalle de maleta".
```

- Endpoint: `GET /bags?status=&limit=50&offset=0`. El filtro de estado usa `bag_status`. Cada etiqueta es un enlace a `/passenger/bags/view?id={id}`.
- Campos de la tabla: `tag_code`, `flight.number` con `flight.origin` a `flight.destination`, `description`, `status`.
- Vacío: "No tienes maletas registradas. Si acabas de volar, el personal de la aerolínea registrará tu equipaje."
- Paginación: botones "Anterior" y "Siguiente" (`offset` +/- 50); "Siguiente" se deshabilita si la respuesta trae menos de `limit` elementos.

### 5.4 Detalle de maleta e historial (`/passenger/bags/view?id={id}`)

```
< Volver a mis maletas
Maleta BT-100234                          [Retrasado]
Vuelo CM123  PTY -> MIA   Salida: 04/12/2026 08:30
Descripción: Maleta negra mediana         Peso: 18,5 kg

Historial de estados (del más antiguo al más reciente)
 04/12 07:10  [Registrado]  Mostrador de registro
 04/12 08:45  [En tránsito] PTY - Terminal 1     Cargada en bodega
 05/12 11:20  [Retrasado]   MIA - Banda 4        No llegó en el vuelo

+--------------------------------------------------+
| Esta maleta está retrasada o extraviada.          |
| [ Presentar un reclamo ]                          |
+--------------------------------------------------+
```

- Endpoints: `GET /bags/{id}` y `GET /bags/{id}/events` en paralelo (`Promise.all`). El historial viene en orden ascendente; se muestra tal cual en una lista ordenada `<ol>`.
- Elegibilidad del botón (BR-05), calculada en el cliente solo como ayuda visual; la validación real es del servidor:
  - Se muestra "Presentar un reclamo" si `status` es `retrasado` o `extraviado`, o si es `llegado` o `entregado` (solo se podrá elegir el tipo "Dañada").
  - En otros estados, se muestra el texto "Aún no puedes presentar un reclamo: la maleta está en estado Registrado/En tránsito." Esto evita el error 422 de CA-02 en el caso normal.
- Si ya hay un reclamo abierto sobre la maleta (BR-06), el botón se reemplaza por un enlace "Ver mi reclamo". Se detecta con `GET /claims?limit=200` filtrando por `bag_id` y estado `abierto` o `en_revision` (ver brecha B1 de la sección 10).
- 404: mensaje de la sección 4.

### 5.5 Nuevo reclamo (`/passenger/claims/new?bag_id={id}`)

```
Presentar reclamo
Maleta: BT-100234 (Retrasado)

Tipo de reclamo
 ( ) Maleta retrasada
 ( ) Maleta extraviada
 ( ) Maleta dañada
Descripción (obligatoria, máximo 1000 caracteres)
[                                              ]
[                                              ]   0/1000
[ Enviar reclamo ]   [ Cancelar ]
```

- Carga: `GET /bags/{bag_id}` para mostrar la etiqueta y el estado.
- Envío: `POST /claims` con `{bag_id, type, description}`; `type` usa los valores `retrasada`, `extraviada` o `danada`.
- Opciones según el estado de la maleta (ayuda visual; el servidor decide): `retrasado` ofrece "retrasada"; `extraviado` ofrece "extraviada"; `llegado` y `entregado` ofrecen solo "dañada". Esto reduce errores y mantiene el flujo por debajo de 3 minutos.
- Validaciones: tipo obligatorio; descripción obligatoria, 1 a 1000 caracteres (contador visible).
- 201: redirigir a `/passenger/claims/view?id={id}` con "Reclamo presentado. Recibirás una notificación cuando cambie su estado."
- 409: "Ya existe un reclamo abierto sobre esta maleta." con enlace al reclamo. 422 con `detail` de texto: se muestra el mensaje (maleta no elegible, BR-05). 404: mensaje de la sección 4.

### 5.6 Mis reclamos (`/passenger/claims`)

```
Mis reclamos
Estado: [Todos v]   Tipo: [Todos v]
+----+-----------+------------+----------------+--------------+
| N° | Maleta    | Tipo       | Estado         | Presentado   |
+----+-----------+------------+----------------+--------------+
| 12 | BT-100234 | Retrasada  | [En revisión]  | 05/12/2026   |
| 9  | BT-099871 | Dañada     | [Resuelto]     | 28/11/2026   |
+----+-----------+------------+----------------+--------------+
```

- Endpoint: `GET /claims?status=&type=&limit=50&offset=0`. Cada número enlaza a `/passenger/claims/view?id={id}`.
- Vacío: "No has presentado reclamos."
- Los reclamos con `is_overdue = true` no se destacan al pasajero (es una métrica interna del supervisor).

### 5.7 Detalle de reclamo (`/passenger/claims/view?id={id}`)

```
< Volver a mis reclamos
Reclamo N° 12                               [En revisión]
Maleta: BT-100234    Tipo: Retrasada
Presentado: 05/12/2026 11:45
Descripción: La maleta no llegó en mi vuelo.
Respuesta del personal: (aparece al resolver o rechazar)
```

- Endpoint: `GET /claims/{id}`. Se muestran `resolution_note` y `resolved_at` si existen. No hay historial de cambios del reclamo en la API (brecha B3).

### 5.8 Notificaciones (`/notifications`, todos los roles)

```
Notificaciones
+--------------------------------------------------------+
| * Tu maleta BT-100234 cambió de estado        05/12 11:20|
|   Estado actual: Retrasado. [Ver maleta]                 |
+--------------------------------------------------------+
|   Tu reclamo N° 12 pasó a En revisión          05/12 12:00|
+--------------------------------------------------------+
```

- Endpoint: `GET /notifications?limit=50&offset=0`. Muestra `subject`, `body`, `created_at`. El punto inicial marca las no leídas (`read_at = null`); además lleva texto accesible "No leída".
- Enlace contextual: si `related_bag_id` existe, "Ver maleta" lleva al detalle de la maleta de su rol; si `related_claim_id` existe, "Ver reclamo".
- Vacío: "No tienes notificaciones."
- La API no ofrece marcar como leída (brecha B2): la pantalla es de solo lectura en este MVP y las no leídas permanecen marcadas.

## 6. Pantallas del agente (issue #21)

El supervisor usa las mismas pantallas (herencia de capacidades, ADR-0002).

### 6.1 Maletas (`/admin/bags`)

```
Maletas                                       [ Registrar maleta ]
Etiqueta exacta: [BT-______]  Estado: [Todos v]  [ Buscar ]
+-------------+--------+------------------+--------------+
| Etiqueta    | Vuelo  | Descripción      | Estado       |
+-------------+--------+------------------+--------------+
| BT-100234   | CM123  | Maleta negra     | [Retrasado]  |
+-------------+--------+------------------+--------------+
```

- Endpoint: `GET /bags?tag_code=&status=&limit=50&offset=0`. La búsqueda por etiqueta es de coincidencia exacta. Validación en cliente del filtro: si se escribe, debe cumplir `^BT-[0-9]{6}$`.
- Cada fila enlaza a `/admin/bags/view?id={id}`. Vacío: "No hay maletas con esos filtros."
- La API no devuelve el nombre del dueño (solo `owner_id`); la tabla no lo muestra (brecha B4).

### 6.2 Registrar maleta (`/admin/bags/new`)

```
Registrar maleta
Código de etiqueta *      [BT-______]    Formato BT- y 6 dígitos
Correo del pasajero *     [______________________]
Número de vuelo *         [CM____]
Fecha de salida           [AAAA-MM-DD]   Solo si hay varios vuelos con ese número
Descripción *             [______________________]   máx. 255
Peso (kg)                 [____]
Ubicación inicial         [Mostrador de registro]
[ Registrar maleta ]  [ Cancelar ]
```

- Envío: `POST /bags` con `tag_code`, `owner_email`, `flight_number`, `departure_date`, `description`, `weight_kg`, `location`. Los campos opcionales vacíos no se envían.
- Validaciones (api.md): `tag_code` con `^BT-[0-9]{6}$`; `owner_email` con formato de correo; `flight_number` no vacío; `departure_date` formato `AAAA-MM-DD` (campo `type="date"`); `description` obligatoria, hasta 255 caracteres; `weight_kg` mayor que 0; `location` hasta 120 caracteres (límite de `bag_events.location`).
- 201: redirigir a `/admin/bags/view?id={id}` con "Maleta registrada."
- Errores: 409 "El código de etiqueta ya existe" o "Vuelo ambiguo: indica la fecha de salida" (se muestra el `detail` y se enfoca el campo correspondiente); 404 "No existe el vuelo o el pasajero indicado" (`detail`); 422 por formato o porque el dueño no es pasajero; 403 se trata según la sección 4.

### 6.3 Detalle de maleta y cambio de estado (`/admin/bags/view?id={id}`)

```
< Volver a maletas
Maleta BT-100234                         [Retrasado]
Vuelo CM123  PTY -> MIA      Dueño (id): 7
Descripción: Maleta negra mediana

Actualizar estado
Nuevo estado *  [Llegado v]   (solo estados permitidos)
Ubicación *     [______________________]  máx. 120
Nota            [______________________]  máx. 500
[ Registrar cambio ]

Historial
 04/12 07:10  [Registrado]  Mostrador de registro
 05/12 11:20  [Retrasado]   MIA - Banda 4
```

- Carga: `GET /bags/{id}` y `GET /bags/{id}/events`.
- Envío: `POST /bags/{id}/events` con `{status, location, note}`. 201: se añade el evento al historial, se actualiza la insignia y se muestra "Estado actualizado. Se notificó al pasajero."
- El selector solo ofrece transiciones válidas de BR-03 (ayuda; el servidor valida):

| Estado actual | Estados ofrecidos |
|---|---|
| registrado | en_transito |
| en_transito | llegado, retrasado, extraviado |
| retrasado | llegado, extraviado |
| llegado | entregado |
| extraviado | llegado |
| entregado | ninguno: el formulario se reemplaza por "Estado final: no admite cambios." |

- Validaciones: estado obligatorio; ubicación obligatoria, 1 a 120 caracteres; nota hasta 500 caracteres (contador).
- 409: "Transición no permitida" con el `detail` y recarga del detalle (otro agente pudo cambiar el estado antes). 422: mensajes por campo. 404: mensaje de la sección 4.

### 6.4 Reclamos (`/admin/claims`)

```
Reclamos
Estado: [Todos v]  Tipo: [Todos v]  [ Filtrar ]
+----+-----------+------------+----------------+--------------+-----------+
| N° | Maleta    | Tipo       | Estado         | Presentado   | Atrasado  |
+----+-----------+------------+----------------+--------------+-----------+
| 4  | BT-123456 | Retrasada  | [Abierto]      | 02/12/2026   | Sí (!)    |
| 12 | BT-100234 | Retrasada  | [En revisión]  | 05/12/2026   | No        |
+----+-----------+------------+----------------+--------------+-----------+
```

- Endpoint: `GET /claims?status=&type=&limit=50&offset=0` (RF-07). Cada número enlaza a `/admin/claims/view?id={id}`.
- La columna "Atrasado" usa `is_overdue`: texto "Sí" con un icono de texto "(!)" y el color de advertencia; nunca solo color (ver sección 9).
- Vacío: "No hay reclamos con esos filtros."

### 6.5 Detalle de reclamo y cambio de estado (`/admin/claims/view?id={id}`)

```
< Volver a reclamos
Reclamo N° 4                      [Abierto]  Atrasado (!)
Maleta: BT-123456   Tipo: Retrasada   Presentado: 02/12/2026 09:00
Descripción: La maleta no llegó en mi vuelo.

Cambiar estado
Nuevo estado *  ( ) En revisión  ( ) Resuelto  ( ) Rechazado
Comentario (obligatorio para Resuelto y Rechazado)  máx. 1000
[                                              ]
[ Guardar cambio ]
```

- Carga: `GET /claims/{id}`. Envío: `PATCH /claims/{id}/status` con `{status, comment}`. 200: se actualiza la vista con "Estado actualizado. Se notificó al pasajero."
- Transiciones ofrecidas (ADR-0006): `abierto` ofrece en_revision, resuelto y rechazado; `en_revision` ofrece resuelto y rechazado; `resuelto` y `rechazado` no ofrecen nada y el formulario se reemplaza por "Reclamo cerrado" más la nota de resolución.
- Validaciones: el comentario es obligatorio y no puede ser solo espacios si el estado es Resuelto o Rechazado (BR-07, CA-06); se valida en el cliente al enviar y se marca el campo con `aria-invalid="true"` y `aria-describedby` al mensaje. Máximo 1000 caracteres.
- 422 de comentario: "Indica un comentario para cerrar el reclamo." 409: "Transición no permitida"; se recarga el detalle. 404: sección 4.
- Enlace "Ver maleta" a `/admin/bags/view?id={bag_id}`.

## 7. Pantalla del supervisor (issue #22)

### 7.1 Panel (`/admin/dashboard`)

```
Panel de supervisión              Actualizado: 05/12/2026 14:30 [ Actualizar ]

+----------------+  +----------------+  +--------------------+
| Reclamos       |  | Reclamos       |  | Total de maletas   |
| abiertos       |  | atrasados      |  |                    |
|      3         |  |      1 (!)     |  |        25          |
+----------------+  +----------------+  +--------------------+

Maletas por estado                 Reclamos por estado
 Registrado     3                   Abierto       2
 En tránsito    5                   En revisión   1
 Retrasado      2                   Resuelto      4
 Llegado        4                   Rechazado     1
 Entregado     10
 Extraviado     1

Reclamos atrasados (más de 48 horas sin resolver)
+----+-----------+------------+------------+--------------+
| N° | Maleta    | Tipo       | Estado     | Horas abierto|
+----+-----------+------------+------------+--------------+
| 4  | BT-123456 | Retrasada  | [Abierto]  | 77           |
+----+-----------+------------+------------+--------------+
Enlaces: [Ver todos los reclamos]  [Ver maletas]
```

- Endpoint: `GET /dashboard` (solo supervisor). Todas las claves de estado vienen siempre, con 0 si no hay datos.
- Tarjetas: `open_claims`, `overdue_claims.count`, y el total de maletas calculado en el cliente como la suma de `bags_by_status`.
- Las dos distribuciones se muestran como tablas simples (`<table>` con `<caption>`), sin gráficos, para ser accesibles y no requerir bibliotecas. Opcional: una barra horizontal hecha con un `<progress>` o un `<div>` con ancho proporcional y el número escrito al lado.
- La tabla de atrasados enlaza cada número a `/admin/claims/view?id={id}`. Vacío: "No hay reclamos atrasados." (con la tarjeta en estado neutro).
- Estados: cargando, error con "Reintentar", 401 a login, 403 si el rol no es supervisor (un agente que abra la ruta ve el mensaje de la sección 4).
- Actualización manual con el botón "Actualizar". Sin sondeo automático en el MVP, para mantener el código simple.

## 8. Insignias de estado

Cada estado se muestra con texto en español, una clase CSS y un símbolo de texto; el color nunca es el único indicador. Todas las combinaciones de color superan una relación de contraste de 4,5:1 (texto sobre fondo).

### 8.1 Maleta (`bag_status`)

| Valor API | Texto | Clase | Fondo / texto |
|---|---|---|---|
| `registrado` | Registrado | `badge-neutral` | `#E5E7EB` / `#1F2937` |
| `en_transito` | En tránsito | `badge-info` | `#DBEAFE` / `#1E3A8A` |
| `retrasado` | Retrasado | `badge-warning` | `#FEF3C7` / `#78350F` |
| `llegado` | Llegado | `badge-success` | `#D1FAE5` / `#064E3B` |
| `entregado` | Entregado | `badge-done` | `#E0E7FF` / `#312E81` |
| `extraviado` | Extraviado | `badge-danger` | `#FEE2E2` / `#7F1D1D` |

### 8.2 Reclamo (`claim_status`)

| Valor API | Texto | Clase |
|---|---|---|
| `abierto` | Abierto | `badge-warning` |
| `en_revision` | En revisión | `badge-info` |
| `resuelto` | Resuelto | `badge-success` |
| `rechazado` | Rechazado | `badge-danger` |

### 8.3 Tipo de reclamo (`claim_type`)

| Valor API | Texto |
|---|---|
| `retrasada` | Retrasada |
| `extraviada` | Extraviada |
| `danada` | Dañada |

Implementación sugerida: un único diccionario en `labels.js` que asigne cada valor API a `{label, cssClass}`, de modo que ninguna pantalla repita textos. Marcado: `<span class="badge badge-warning">Retrasado</span>`. El indicador de atrasado es un texto "Atrasado" con la clase `badge-danger`.

Formato de fechas: se convierten desde ISO 8601 UTC a la zona horaria local del navegador con `Intl.DateTimeFormat('es-PA', ...)`, por ejemplo `05/12/2026 11:20`.

## 9. Guía de estilo accesible

### 9.1 HTML semántico

- Una sola etiqueta `<h1>` por página; el resto de la jerarquía de encabezados sin saltos.
- Estructura: `<header>` con `<nav aria-label="Principal">`, `<main id="main">`, y un enlace "Saltar al contenido" (`<a href="#main" class="skip-link">`) como primer elemento.
- Tablas con `<caption>`, `<th scope="col">` y datos en `<td>`. Listados de historial con `<ol>`.
- Navegación con `<a>`; acciones con `<button type="button">` o `<button type="submit">`. No usar `div` clicables.
- `<html lang="es">` y `<meta name="viewport" content="width=device-width, initial-scale=1">`.

### 9.2 Formularios

- Cada control tiene un `<label for="...">` visible; los campos obligatorios llevan "*" en la etiqueta y el atributo `required`.
- Tipos de entrada adecuados: `type="email"`, `type="password"` con `autocomplete`, `type="date"`, `type="number"` con `min` y `step`.
- Los errores se muestran en un elemento con `id` referido por `aria-describedby` del control y se marca `aria-invalid="true"`. Tras un envío fallido, el foco va al primer campo inválido.
- Se usa `<fieldset>` y `<legend>` para grupos de opciones (tipo de reclamo, nuevo estado).
- La zona de mensajes global es `role="status"` (éxito) o `role="alert"` (error) para que los lectores de pantalla los anuncien.
- Se agrega `novalidate` al formulario y se valida con JavaScript para mostrar mensajes en español; las mismas reglas se declaran con atributos HTML (`required`, `maxlength`, `pattern`) como respaldo.

### 9.3 Contraste y color

- Texto normal: contraste mínimo 4,5:1; texto grande y componentes de interfaz: 3:1 (WCAG 2.1 AA).
- Paleta base: fondo `#FFFFFF`, texto `#111827`, texto secundario `#4B5563`, enlaces `#1D4ED8` subrayados, botón primario fondo `#1D4ED8` con texto `#FFFFFF`, borde de entrada `#6B7280`, error `#B91C1C` sobre blanco.
- El color nunca es el único medio de comunicar un estado: siempre va acompañado de texto (insignias) o símbolo "(!)" (atrasado).

### 9.4 Teclado y foco

- Todo es operable con Tab, Shift+Tab, Enter y Espacio. Orden de foco igual al orden visual.
- Foco visible: `:focus-visible { outline: 3px solid #1D4ED8; outline-offset: 2px; }`. Prohibido `outline: none` sin reemplazo.
- Al navegar dentro de una misma página tras una acción (por ejemplo, una confirmación), el foco se mueve al mensaje de estado.
- Tamaño de objetivo táctil mínimo de 44 por 44 píxeles en botones y enlaces de acción.

### 9.5 Diseño responsivo y tipografía

- Una columna con ancho máximo de 960 px; en pantallas menores de 640 px, las tablas se envuelven en `<div class="table-wrap">` con `overflow-x: auto`.
- Fuente del sistema (`system-ui, sans-serif`), tamaño base 16 px, interlineado 1,5. Sin fuentes externas; las imágenes son ilustraciones SVG propias y decorativas (ver 9.6).
- Animaciones solo de `transform` y `opacity` (entradas, esqueleto de carga, bucles decorativos de la portada); todo se desactiva con `prefers-reduced-motion: reduce` (ver 9.6).

### 9.6 Diseño visual

Resultado del proceso de la skill `interface-design` (issues #72 y #76). Es solo presentación: no cambia la API, las rutas ni el comportamiento. La versión 2 (#76) responde a la petición del director de una interfaz más viva: más color, imágenes nítidas y animaciones.

**Intención.** El pasajero es una persona preocupada, con el teléfono en la mano, que quiere saber dónde está su maleta y presentar un reclamo; la interfaz debe sentirse clara, cercana y tranquila. El agente trabaja en el mostrador con tareas repetidas; necesita tablas densas y rápidas de leer. El supervisor necesita ver de un vistazo cuántos reclamos están atrasados. Dominio explorado: carrusel de equipaje, etiqueta de maleta, plataforma, pista, manifiesto, ruta del vuelo, código IATA, hora dorada en la plataforma. Mundo de color: azul de crepúsculo, ámbar de amanecer, verde azulado de señalización, asfalto, papel crema de la etiqueta y rojo de señal.

**Elemento distintivo.** La etiqueta de equipaje en papel: la marca lleva su orificio, cada código `BT-000000` se muestra como una ficha con borde perforado (`.tag-code`), el historial se dibuja como una línea de ruta que se traza sola y termina en un punto de destino que pulsa, y la portada muestra una etiqueta que se balancea sobre la escena.

**Paleta.** Una sola hoja (`styles.css`) y una capa de tema (`admin.css`) con los mismos nombres y distintos valores. Nombres del dominio: `--apron` (fondo), `--paper` (tarjeta), `--ink`, `--ink-soft`, `--ink-faint` (tres niveles de texto), `--route` y `--route-bright` (color de acción), `--dusk` (cielo de crepúsculo `#0B1F4D`), `--sunrise` y `--sunrise-bright` (ámbar `#F59E0B` y `#FBBF24`), `--teal` (`#0F766E`), `--signal` (atrasado o error), `--cleared` (éxito), `--tag-*` (etiqueta), `--tarmac` y `--runway` (administración). Fondo con degradado de cielo en la parte superior de cada página, tarjetas con franja de color y lavados suaves (azul, verde azulado, ámbar), cabecera con filete degradado azul, verde azulado y ámbar, botones con degradado y sombra de color, profundidad por sombras en capas (anillo más dos capas, y una sombra mayor al elevar). Base de 4 px, radios de 8, 10 y 14 px, escala tipográfica de razón 1,25.

| Portal | Identidad |
|---|---|
| Público | Claro y cálido: cielo azul claro que se funde con el fondo `#F3F6FA`, tarjetas blancas con franja superior azul, verde azulado o ámbar, acción azul `#1D4ED8`, portada de crepúsculo con botón de amanecer `#FBBF24`. |
| Administración | Denso y operativo con más vida: fondo `#EDF1F5` con lavado verde azulado, cabecera de asfalto `#0F172A` con línea central de pista ámbar, título de página sobre banner oscuro con radar y pista, tablas con cabecera de asfalto y filete ámbar, fichas KPI tintadas (ámbar y verde azulado), acción verde azulado `#0F766E`. |

**Conjunto de imágenes.** Ilustraciones vectoriales SVG propias en `app/static/img/` (independientes de la resolución: nítidas en pantallas 4K y retina), sin URL externas, CDN, fotos ni recursos de terceros. Cada archivo pesa menos de 6 KB y el conjunto completo unos 25 KB. Las imágenes decorativas llevan `alt=""` y `aria-hidden="true"`; la cinta de equipaje de la portada tiene texto alternativo.

| Archivo | Uso |
|---|---|
| `hero-scene.svg`, `hero-plane.svg`, `hero-clouds.svg` | Portada: terminal y avión a la hora dorada, carro de equipaje, avión y nubes como capas animables |
| `conveyor.svg` | Cinta de equipaje con maletas, banda final de la portada |
| `auth-scene.svg` | Lado ilustrado de iniciar sesión y crear cuenta |
| `admin-banner.svg`, `admin-aside.svg` | Banner de título y lado ilustrado del acceso de administración |
| `empty-bags.svg`, `empty-claims.svg`, `empty-notifications.svg` | Estados vacíos |
| `icon-bag.svg`, `icon-route.svg`, `icon-claim.svg` | Iconos de los tres pasos de la portada |
| `icon-check.svg`, `icon-alert.svg` | Iconos de mensajes y errores de campo (máscara CSS con el color del texto) |
| `favicon.svg` | Icono de la pestaña |

**Inventario de animaciones.** Solo `transform` y `opacity`; `will-change` únicamente en nubes y avión.

| Animación | Dónde |
|---|---|
| Entrada escalonada (subida suave, 55 ms entre elementos) | Títulos, tarjetas, filas de tablas, notificaciones, pasos de la portada |
| Avión que cruza, nubes a la deriva, etiqueta que se balancea, punto del eyebrow que late | Portada |
| Maleta que recorre la línea de estados | Portada, sección de etapas |
| Línea de historial que se traza y punto de destino con anillo que pulsa | Detalle de maleta |
| Punto que late en estados Abierto, Retrasado, Extraviado y "Atrasado (!)" | Insignias de estado |
| Punto que late junto a "Reclamos atrasados" | Panel del supervisor |
| Cifras que cuentan de 0 al valor (JavaScript sin `innerHTML`, 650 ms) | Panel del supervisor |
| Barrido de brillo sobre bloques de carga (esqueleto) | Sustituye al indicador giratorio |
| Elevación y sombra al pasar el cursor, pulsación con escala 0,97, transición de color y de anillo de foco | Botones, tarjetas, filas, entradas |
| Mensajes y errores de campo que entran con una breve caída | Alertas con icono |

**Política de movimiento reducido.** Al final de `styles.css`, `@media (prefers-reduced-motion: reduce)` desactiva todas las transiciones y animaciones (`animation: none`, `transition: none`), incluidas las del avión, las nubes y el esqueleto; los elementos quedan en su estado final visible. El conteo de cifras comprueba `matchMedia` y escribe el valor final de inmediato. Ningún contenido depende del movimiento.

**Jerarquía.** En el panel del supervisor el punto focal es el panel de reclamos atrasados: cifra grande en rojo, franja de aviso y las filas debajo; las fichas KPI y las distribuciones por estado bajan de nivel. En las listas, las filas atrasadas se marcan con borde rojo y fondo suave además del texto "Sí (!)". En los detalles, el estado actual acompaña al código de la maleta. La portada tiene un único foco (título y botón de amanecer sobre el cielo), seguido de tres pasos, las etapas y una banda de cierre.

**Estados.** Carga con esqueleto, vacío con ilustración y borde discontinuo, error, sin permiso y no encontrado con borde y lavado rojos, campo inválido con borde, fondo, icono y texto de error, mensajes con icono y franja lateral. En móvil, la ilustración de acceso pasa a una banda bajo el formulario.

**Contraste medido** (fórmula WCAG 2.1; texto 4,5:1, componentes 3:1). El texto sobre degradados e ilustraciones se calculó sobre el peor color posible bajo el velo de la portada (opacidad mínima de 0,84 junto al texto en escritorio y 0,75 en anchos medios; blanco, crema o coral).

| Par | Relación |
|---|---|
| Texto `#0F1A2B` sobre fondo público `#F3F6FA` / banda de título `#E3EFFF` | 16,11 / 15,01 |
| Secundario `#364559` / terciario `#526176` sobre `#D6E6FF` (degradado de cielo) | 7,72 / 4,99 |
| Enlace `#1D4ED8` sobre `#D6E6FF` | 5,30 |
| Enlace `#0F766E` sobre lavado de administración `#E0EEED` | 4,59 |
| Portada: `#E6ECFA` / eyebrow `#FDE68A` sobre velo 0,84 en el peor caso | 9,34 / 8,88 |
| Portada en anchos medios: `#E6ECFA` / `#FDE68A` sobre velo 0,75 en el peor caso | 6,08 / 5,78 |
| Botón de amanecer `#1C1305` sobre `#FCD34D` / `#FBBF24` | 12,72 / 10,99 |
| Botón fantasma blanco sobre velo (peor caso) | 10,58 |
| Botón blanco sobre `#2563EB` / `#1D4ED8` / `#1E3A8A` | 5,17 / 6,70 / 10,36 |
| Botón de administración blanco sobre `#0F766E` / `#115E59` | 5,47 / 7,58 |
| Lado ilustrado: blanco / `#E6ECFA` / `#FCD34D` sobre velo 0,88 | 12,65 / 10,69 / 8,77 |
| Lado ilustrado de administración: blanco / `#FBBF24` | 13,60 / 8,15 |
| Banda de cierre: `#E6ECFA` sobre `#1E3A8A` / `#0F766E` | 8,75 / 4,62 |
| Banner de administración `#F8FAFC` sobre `#10303A` / `#0F172A` / con ámbar al 45 % | 13,33 / 17,06 / 4,79 |
| Cabecera de tabla `#1E3A8A` sobre `#E1EBFF`; `#E2E8F0` sobre `#1E293B` | 8,65 / 11,87 |
| Ficha KPI ámbar `#5C2A07` sobre `#FFF4DD` / `#FFE7B5` | 10,75 / 9,70 |
| Ficha KPI verde azulado `#064E45` sobre `#E6F6F3` / `#C4ECE6` | 8,63 / 7,55 |
| Numeral de los pasos `#526176` sobre `#EAF0FF` | 5,53 |
| Borde de control `#627086` sobre `#F7F9FC` | 4,76 |
| Enlace de cabecera `#CBD5E1` sobre asfalto `#0F172A` / `#0F4F4B` | 12,02 / 6,31 |
| Insignias: neutral / info / advertencia / éxito / hecho / peligro | 12,22 / 8,49 / 8,15 / 8,57 / 9,27 / 8,20 |
| Etiqueta `#3A2E0B` sobre papel `#FBF3DC` | 12,03 |
| Error `#B91C1C` sobre blanco / sobre `#FEF2F2` | 6,47 / 5,91 |

Foco visible de 3 px en todos los controles (ámbar sobre la cabecera oscura) más un halo suave en las entradas, objetivos de al menos 24 por 24 px (44 px en botones y navegación), sin desbordamiento horizontal de la página a 390 px en las 18 pantallas (comprobado en el navegador con un iframe de 390 px; las tablas conservan `.table-wrap`), sin emojis ni recursos externos.

## 10. Brechas detectadas en la API (`api.md`)

La pantalla funciona con la API actual usando las soluciones indicadas. Se proponen como issues futuros; no se modifica el backend en este issue.

| ID | Necesidad de la interfaz | Situación actual | Solución provisional |
|---|---|---|---|
| B1 | Saber si una maleta ya tiene un reclamo abierto (BR-06) sin pedir todos los reclamos; filtro `bag_id` en `GET /claims` | `GET /claims` solo filtra por `status` y `type` | Para el pasajero, `GET /claims?limit=200` y filtrar por `bag_id` en el cliente. Alternativa: intentar el `POST` y manejar el 409. |
| B2 | Marcar notificaciones como leídas (`read_at`) | No existe endpoint de escritura sobre notificaciones | Pantalla de solo lectura; la insignia cuenta las que traen `read_at = null`. |
| B3 | Historial de cambios de un reclamo | `ClaimOut` solo tiene el estado actual y `resolution_note` | Se muestra solo el estado actual y la nota de resolución. |
| B4 | Nombre y correo del dueño de la maleta, y nombre del reclamante, para el personal | `BagOut` y `ClaimOut` solo traen `owner_id` y `claimant_id`; no existe `GET /users` | El personal ve la etiqueta y el identificador; el correo se conoce al registrar. |
| B5 | Estado actual de la maleta dentro de la lista de reclamos | `ClaimOut` solo trae `bag_tag_code` | El detalle del reclamo enlaza a la maleta; se consulta `GET /bags/{id}` solo en el detalle si se necesita. |
| B6 | Total de elementos en listados para paginar | La respuesta es un arreglo sin total | Se pagina con "Anterior" y "Siguiente" según el tamaño de la página recibida. |
| B7 | Datos de sesión del usuario actual al recargar | No hay `GET /auth/me` | El usuario devuelto por el login se guarda en `sessionStorage`. |
| B8 | Servir el frontend | `app/main.py` no monta archivos estáticos ni rutas de página | Tarea del `frontend-dev` en #20 (ver sección 11); no cambia el contrato de la API. |

## 11. Estructura de archivos propuesta

Cada pantalla es un archivo HTML estático con un módulo JavaScript pequeño. No hay plantillas Jinja2 ni paso de compilación.

```
app/static/
├── css/
│   ├── styles.css            # base compartida: variables, layout, tablas, formularios, insignias
│   └── admin.css             # capa de tema del portal de administración (body[data-portal="admin"])
├── js/
│   ├── api.js                # fetch con base /api/v1, cabecera Bearer, manejo central de 401 y errores
│   ├── auth.js               # guardar/leer/borrar sesión, requireRole(role), redirección por rol
│   ├── ui.js                 # estados (cargando, vacío, error), mensajes, errores por campo, foco
│   ├── labels.js             # etiquetas y clases de insignias, formato de fechas
│   ├── layout.js             # pinta el encabezado y el menú según el rol
│   ├── home.js               # presentación pública: redirige si hay sesión
│   ├── login.js              # compartido por /login y /admin/login (según data-portal)
│   ├── register.js
│   ├── notifications.js
│   ├── passenger/
│   │   ├── bags.js           # lista (5.3)
│   │   ├── bag-detail.js     # detalle e historial (5.4)
│   │   ├── claim-new.js      # nuevo reclamo (5.5)
│   │   ├── claims.js         # lista de reclamos (5.6)
│   │   └── claim-detail.js   # detalle de reclamo (5.7)
│   ├── admin/
│   │   ├── index.js          # entrada /admin: enruta por rol
│   │   ├── bags.js           # lista (6.1)
│   │   ├── bag-new.js        # registro (6.2)
│   │   ├── bag-detail.js     # detalle y cambio de estado (6.3)
│   │   ├── claims.js         # lista (6.4)
│   │   ├── claim-detail.js   # detalle y cambio de estado (6.5)
│   │   └── dashboard.js      # panel (7.1)
└── pages/
    ├── index.html            # presentación pública
    ├── login.html
    ├── register.html
    ├── notifications.html
    ├── passenger/
    │   ├── bags.html
    │   ├── bag-detail.html
    │   ├── claim-new.html
    │   ├── claims.html
    │   └── claim-detail.html
    └── admin/
        ├── index.html        # entrada /admin
        ├── login.html
        ├── dashboard.html
        ├── bags.html
        ├── bag-new.html
        ├── bag-detail.html
        ├── claims.html
        ├── claim-detail.html
        └── notifications.html
```

Cada página HTML declara su portal con `<body data-portal="public">` o `<body data-portal="admin">`, incluye `<link rel="stylesheet" href="/static/css/styles.css">` (en las páginas de administración, además, `admin.css` con el tema) y un único `<script type="module" src="/static/js/...">`. Los módulos comunes (`api.js`, `auth.js`, `ui.js`, `labels.js`, `layout.js`) se importan con `import`.

### 11.1 Rutas del servidor

El servidor monta `app/static` en `/static` (`StaticFiles`) y expone las rutas de página con `FileResponse` (sin lógica de negocio; la autorización real sigue siendo de la API). Las rutas de página no usan el prefijo `/api/v1`.

| Ruta de página | Archivo |
|---|---|
| `GET /` | `pages/index.html` (presentación; con sesión redirige según el rol) |
| `GET /login` | `pages/login.html` |
| `GET /register` | `pages/register.html` |
| `GET /notifications` | `pages/notifications.html` |
| `GET /passenger/bags` | `pages/passenger/bags.html` |
| `GET /passenger/bags/view` | `pages/passenger/bag-detail.html` |
| `GET /passenger/claims/new` | `pages/passenger/claim-new.html` |
| `GET /passenger/claims` | `pages/passenger/claims.html` |
| `GET /passenger/claims/view` | `pages/passenger/claim-detail.html` |
| `GET /admin` | `pages/admin/index.html` (enruta según el rol) |
| `GET /admin/login` | `pages/admin/login.html` |
| `GET /admin/notifications` | `pages/admin/notifications.html` |
| `GET /admin/bags` | `pages/admin/bags.html` |
| `GET /admin/bags/new` | `pages/admin/bag-new.html` |
| `GET /admin/bags/view` | `pages/admin/bag-detail.html` |
| `GET /admin/claims` | `pages/admin/claims.html` |
| `GET /admin/claims/view` | `pages/admin/claim-detail.html` |
| `GET /admin/dashboard` | `pages/admin/dashboard.html` |

Las rutas anteriores `/staff/bags`, `/staff/bags/new`, `/staff/bags/view`, `/staff/claims`, `/staff/claims/view` y `/supervisor/dashboard` responden 308 hacia su equivalente `/admin/...` y conservan la cadena de consulta. Todas las páginas y redirecciones se sirven con `Cache-Control: no-store`.

Las páginas HTML no contienen datos sensibles (solo el cascarón); por eso pueden servirse sin autenticación. Cada módulo llama a `requireRole(...)` al cargar. Se recomienda un router propio (`app/routers/pages.py`) excluido del esquema OpenAPI (`include_in_schema=False`) para no romper la prueba de comparación de rutas documentadas de `api.md` sección 9.

### 11.2 Reparto entre issues

| Issue | Alcance |
|---|---|
| #20 | Base común (`styles.css`, módulos comunes, montaje de estáticos y `pages.py`), login, registro, notificaciones y pantallas del pasajero (5.1 a 5.8). |
| #21 | Pantallas del agente (6.1 a 6.5). |
| #22 | Panel del supervisor (7.1). |
| #70 | División en portal público y portal de administración (ADR-0008): rutas `/admin/*`, tema `admin.css`, inicios de sesión por portal y guardas. |

El módulo `api.js` expone una función única, por ejemplo `apiRequest(method, path, body)`, que agrega la cabecera `Authorization`, convierte las respuestas en `{status, data}` o lanza un error con `status` y `detail`, y ante un 401 borra la sesión y redirige al login de su portal con `?expired=1`.

## 12. Trazabilidad con los objetivos

| Objetivo | Cómo se cumple |
|---|---|
| Consulta en menos de 1 minuto | Tras el login, la lista de maletas muestra etiqueta y estado; un clic lleva al historial. |
| Reclamo en menos de 3 minutos | El detalle de maleta ofrece el botón cuando es elegible; el formulario tiene 2 campos con opciones filtradas por estado. |
| Panel único del supervisor | Una pantalla con totales, reclamos abiertos y tabla de atrasados enlazada a su detalle. |
| Control de acceso por rol | Cada página verifica el rol antes de consultar y trata 401 y 403 de forma uniforme; la autorización real es de la API (BR-04, BR-10). |
