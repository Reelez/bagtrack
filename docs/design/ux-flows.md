# Flujos de UX y wireframes de BagTrack

Fuente: `docs/specs/PRD.md` (secciones 2, 3, 6 y 7, y la nota "Cambio de alcance 2026-12-06"), `docs/specs/api.md` (sección 10) y `docs/specs/acceptance-criteria.md`. La interfaz se divide en un portal público y un portal de administración (ADR-0008). Desde el cambio de alcance del 2026-12-06 (ADR-0009) el portal público **no tiene inicio de sesión ni registro**: el pasajero consulta con el código de compra de su ticket y su documento de identidad (cédula o pasaporte). No define alcance nuevo fuera de esa decisión.

Estado: este documento describe la interfaz objetivo de la versión 2.0.0. Las secciones 1 a 6 y 10 a 12 cambiaron el 2026-12-06; las secciones 7 a 9 (panel, insignias, guía de estilo y diseño visual) no cambian. La implementación corresponde a los issues #85 (portal público, implementado) y #86 (administración); hasta que se cierre el #86, el portal de administración conserva las pantallas de la versión 1.1.0.

Objetivos medibles de diseño:

- Consulta de una maleta en menos de 1 minuto: un formulario de 2 campos en la portada; la respuesta muestra de inmediato cada maleta con su estado y su ubicación actual; un clic lleva a la ruta completa.
- Reclamo en menos de 3 minutos: desde la ruta de una maleta elegible, un formulario de 2 campos (tipo y descripción) y confirmación.

## 1. Restricciones técnicas

- HTML semántico, JavaScript sin dependencias (módulos ES nativos) y CSS sin paso de compilación. Sin frameworks.
- FastAPI sirve los archivos estáticos y las páginas HTML. El frontend consume la API bajo `/api/v1` en el mismo origen (no se requiere CORS).
- Sesión del personal: el token se guarda en `sessionStorage` (clave `bagtrack_token`) junto con el usuario (`bagtrack_user`). Dura 3600 s.
- Consulta del pasajero: el token de consulta se guarda en `sessionStorage` (clave `bagtrack_ticket_token`) junto con el resumen del ticket (`bagtrack_ticket`, JSON de `TicketSummaryOut`). Dura 1800 s. Se usa `sessionStorage` para que la consulta termine al cerrar la pestaña. El documento de identidad nunca se guarda en el navegador: solo viaja en el cuerpo de `POST /tracking/lookup`.
- Ambos tokens se envían como `Authorization: Bearer <token>`; `api.js` elige el token según el portal de la página (`data-portal`).
- Todo texto insertado desde la API se asigna con `textContent`, nunca con `innerHTML`, para evitar XSS.
- Idioma de la interfaz: español neutro. Los identificadores, rutas y nombres de archivo van en inglés.

## 2. Actores y mapa de pantallas

| Pantalla | Ruta de página | Actor | RF |
|---|---|---|---|
| Portada con formulario de consulta | `/` | público | RF-04 |
| Perdí mi maleta: identificación, maletas y reclamo | `/lost-bag` | público, luego pasajero verificado | RF-04, RF-05 |
| Resumen de la compra y sus maletas | `/track` | pasajero verificado | RF-04 |
| Ruta de la maleta | `/track/bag?id={id}` | pasajero verificado | RF-04 |
| Nuevo reclamo | `/track/claims/new?bag_id={id}` | pasajero verificado | RF-05 |
| Reclamos de la compra | `/track/claims` | pasajero verificado | RF-06 |
| Detalle de reclamo | `/track/claims/view?id={id}` | pasajero verificado | RF-06 |
| Entrada de administración | `/admin` | agent, supervisor | RF-01 |
| Inicio de sesión (administración) | `/admin/login` | agent, supervisor | RF-01 |
| Maletas (personal) | `/admin/bags` | agent, supervisor | RF-04 |
| Registrar maleta | `/admin/bags/new` | agent, supervisor | RF-02 |
| Detalle de maleta y cambio de estado | `/admin/bags/view?id={id}` | agent, supervisor | RF-03 |
| Reclamos (personal) | `/admin/claims` | agent, supervisor | RF-07 |
| Detalle de reclamo y cambio de estado | `/admin/claims/view?id={id}` | agent, supervisor | RF-08 |
| Panel del supervisor | `/admin/dashboard` | supervisor | RF-10 |
| Notificaciones enviadas | `/admin/notifications` | agent, supervisor | RF-09 |

"Pasajero verificado" es quien completó la consulta con código de compra y documento de identidad y tiene un token de consulta vigente. Se usa un identificador por parámetro de consulta (`?id=`) y no por segmento de ruta para que cada página sea un archivo HTML estático.

Pantallas eliminadas: `/login`, `/register`, `/notifications` y `/passenger/*`. Sus URLs responden 308 hacia `/` sin conservar la cadena de consulta (no hay equivalente uno a uno).

### 2.1 Acceso por portal

| Portal | Cómo se entra | Destino |
|---|---|---|
| Público | Formulario de la portada (`POST /tracking/lookup`) | `/track` |
| Público | Formulario de `/lost-bag` (`POST /tracking/lookup-by-flight`, ADR-0010) | `/lost-bag` (paso 2) |
| Administración, `agent` | `/admin/login` | `/admin/bags` |
| Administración, `supervisor` | `/admin/login` | `/admin/dashboard` |

El inicio de sesión de administración solo existe para el personal; ya no hay cuentas de otro tipo, por lo que desaparece el mensaje de "cuenta de pasajero". Ninguna página pública enlaza ni menciona `/admin`. Las páginas `/track*` sin token de consulta redirigen a `/`; las páginas `/admin/*` sin sesión del personal redirigen a `/admin/login`. Es una separación de interfaz: la API valida el tipo de token y el rol en cada endpoint (ADR-0009).

### 2.2 Flujo de navegación

```
 PORTAL PÚBLICO (sin cuenta)
 +-------------------------------+   POST /tracking/lookup   +--------------------+
 | /  portada + formulario       |-------------------------->| /track             |
 |    código de compra + documento |<--- 404 / 429 / 422 ------|  vuelo y maletas   |
 +-------------------------------+   (mensaje en el form)    +--------------------+
        ^                                                       |           |
        | "Terminar consulta" o 401 (consulta vencida)          v           v
        +-------------------------------------------- /track/bag?id   /track/claims
                                                          |  (ruta)          |
                                                          v (si elegible)    v
                                              /track/claims/new?bag_id -> /track/claims/view?id

 FLUJO "PERDÍ MI MALETA" (ADR-0010, sección 5.9)
 +-----------+  "Perdí mi maleta"  +------------------------+  POST /tracking/lookup-by-flight
 | /         |-------------------->| /lost-bag  paso 1      |---------------------------------+
 +-----------+                     | vuelo + pasaporte+fecha|<-- 404 / 429 / 422 (en el form) -+
                                   +------------------------+                                  |
                                   | /lost-bag  paso 2      |<---------- 200 token -----------+
                                   | N maletas, tipo y      |
                                   | "Crear reclamo"        |--> /track/claims/new?bag_id&type&from
                                   +------------------------+         --> /track/claims/view?id

 PORTAL DE ADMINISTRACIÓN (sin cambios de navegación)
   /admin/login -> agent: /admin/bags | supervisor: /admin/dashboard -> /admin/* ;
   /admin/notifications desde el encabezado; cualquier 401 vuelve a /admin/login
```

## 3. Estructura común de pantalla

Portal público, páginas `/track*`:

```
+--------------------------------------------------------------+
| BagTrack        [Mi equipaje] [Mis reclamos]                 |
|                  Compra Q4K7MZ · Ana Pérez [Terminar consulta]|
+--------------------------------------------------------------+
| <div role="status" aria-live="polite" id="message-area">     |
+--------------------------------------------------------------+
| <main> contenido de la pantalla </main>                      |
+--------------------------------------------------------------+
```

- "Terminar consulta" borra `bagtrack_ticket_token` y `bagtrack_ticket` y navega a `/` con el aviso "Consulta terminada. Tus datos ya no están en este navegador."
- La portada (`/`) no muestra el menú; si hay una consulta vigente, muestra el aviso "Tienes una consulta abierta de la compra Q4K7MZ." con los botones "Ver mi equipaje" y "Terminar consulta".

Portal de administración: encabezado sin cambios (nombre, rol y "Salir"); menú del agente (Maletas, Reclamos, Registrar maleta, Notificaciones enviadas) y del supervisor (Panel, más lo del agente). La insignia de conteo de notificaciones no leídas se elimina: la bandeja del personal no tiene estado de lectura.

## 4. Estados comunes de cada pantalla

Cada pantalla que consulta datos maneja siempre estos estados, con un contenedor por estado y el atributo `hidden`:

| Estado | Presentación |
|---|---|
| Cargando | Esqueleto de carga dentro de un contenedor con `role="status"`; los botones de acción quedan deshabilitados. |
| Vacío | Mensaje explicativo y, si aplica, una acción (ver cada pantalla). |
| Error de red o 5xx | "No se pudo conectar con el servidor. Intenta de nuevo." con botón "Reintentar". |
| 401 en `/track*` | Se borra la consulta y se redirige a `/?expired=1`; la portada muestra "Tu consulta expiró. Por seguridad se cierra a los 30 minutos: vuelve a ingresar tus datos." (redacción ajustada en el issue #85 a petición del director) |
| 401 en `/admin/*` | Se borra la sesión y se redirige a `/admin/login?expired=1`: "Tu sesión expiró. Inicia sesión de nuevo." |
| 403 (solo administración) | "No tienes permiso para ver esta página." con enlace a la pantalla de inicio del rol. |
| 404 | "No encontramos lo que buscas." con enlace de regreso. En el portal público, una maleta o un reclamo de otra compra también produce 404 (BR-04, CA-04) y se muestra el mismo mensaje. |
| 409 / 422 de una acción | Se muestra el `detail` junto al formulario sin perder lo que el usuario escribió. |

Regla de envío de formularios: al enviar se deshabilita el botón y su texto cambia a "Enviando..." (o "Consultando..." en la portada) hasta recibir la respuesta, para evitar duplicados.

Los errores 422 de esquema traen `detail` como lista de objetos (`loc`, `msg`); se muestra un mensaje en español junto al campo cuyo último elemento de `loc` coincide con el nombre. Los errores con `detail` de texto se muestran en la zona de mensajes del formulario.

## 5. Portal público: consulta por código de compra y documento de identidad (issue #85)

Principios: sin cuenta ni contraseña; solo dos datos que el pasajero ya tiene; entrada tolerante (mayúsculas, espacios y guiones no importan); mensajes que dicen qué hacer, no qué falló internamente; ningún dato de otra compra.

### 5.1 Portada con formulario de consulta (`/`)

```
+--------------------------------------------------------------+
|  BagTrack                                                    |
|                                                              |
|  ¿Dónde está mi maleta?                                      |
|  Consulta el estado y la ruta de tu equipaje.                |
|  No necesitas crear una cuenta.                              |
|                                                              |
|  Consulta tu equipaje                                        |
|  Escribe tu ID de compra y tu número de pasaporte.           |
|  Tarda menos de un minuto.                                   |
|  +--------------------------------------------------------+  |
|  |  ID de compra *                                        |  |
|  |  [ Q4K7MZ______________ ]                              |  |
|  |  6 letras y números, por ejemplo Q4K7MZ. Está en el    |  |
|  |  correo de confirmación de tu compra y en tu pase de   |  |
|  |  abordar.                                              |  |
|  |                                                        |  |
|  |  Número de pasaporte *                                 |  |
|  |  [ PA1234567___________ ]                              |  |
|  |  Escríbelo como prefieras: con o sin guiones o         |  |
|  |  espacios.                                             |  |
|  |  ------------------------------------------------------|  |
|  |  [ Consultar mi equipaje ]                             |  |
|  +--------------------------------------------------------+  |
|                                                              |
|  Usamos estos datos solo para encontrar tu compra.           |
+--------------------------------------------------------------+
  Debajo continúan los tres pasos, las etapas y la banda de cierre de la portada actual.
```

- Campos: `ticket_code` (`type="text"`, `autocomplete="off"`, `autocapitalize="characters"`, `spellcheck="false"`, `maxlength="20"`) y `cedula` (`type="text"`, `autocomplete="off"`, `spellcheck="false"`, `maxlength="40"`). El código se muestra en mayúsculas mientras se escribe.
- Normalización en el cliente, igual que en el servidor (que es quien decide): quitar espacios y guiones y pasar a mayúsculas.
- Validación en el cliente antes de enviar:
  - ID de compra vacío: "Escribe el ID de compra."
  - ID de compra que no queda en 6 caracteres: "El ID de compra tiene 6 letras y números, por ejemplo Q4K7MZ."
  - ID de compra con `O`, `0`, `I` o `1`: "El ID de compra no usa la letra O ni el número 0, ni la letra I ni el número 1. Revisa esos caracteres."
  - Pasaporte vacío: "Escribe tu número de pasaporte."
  - Número de pasaporte con caracteres que no sean letras, números, espacios o guiones, o con menos de 4 o más de 20 caracteres tras normalizar: "Revisa tu número de pasaporte. Debe tener entre 4 y 20 letras o números." La interfaz pide el número de pasaporte, pero el servidor acepta cualquier documento de identidad de 4 a 20 letras o números (también una cédula); `cedula` es solo el nombre interno del campo (ADR-0009).
- Envío: `POST /tracking/lookup` con `{ticket_code, cedula}` normalizados. 200: guardar `access_token` y `ticket` en `sessionStorage`, borrar el campo del documento y navegar a `/track`.
- Respuestas de error (mensaje en la zona del formulario, con `role="alert"`, sin perder el código escrito; el documento sí se borra tras un 404 para no dejarla visible):

| Código | Mensaje |
|---|---|
| 404 | "No encontramos una compra con ese ID de compra y ese número de pasaporte. Revisa los datos e inténtalo de nuevo." (el mismo mensaje en ambos casos, BR-11) |
| 429 | "Hiciste varios intentos seguidos. Por seguridad, espera {n} minutos e inténtalo de nuevo." (`n` = `Retry-After` redondeado hacia arriba en minutos; el botón queda deshabilitado hasta entonces y un texto "Podrás intentarlo de nuevo en 14:32." cuenta hacia atrás sin anunciarse a cada segundo; al llegar a cero se habilita el botón) |
| 422 | Mensaje del campo correspondiente, como en la validación del cliente |
| Red o 5xx | Mensaje de la sección 4 con "Reintentar" |

- Con `?expired=1` se muestra el aviso de consulta cerrada de la sección 4; con `?ended=1`, el de consulta terminada de la sección 3. Tras mostrarlo, la dirección vuelve a `/` sin parámetros.

### 5.2 Resumen de la compra (`/track`)

```
Tu equipaje
+--------------------------------------------------------------+
| Compra Q4K7MZ · Ana Pérez                                    |
| Vuelo CM123   PTY -> MIA   Salida: 04/12/2026 08:30          |
| Te avisaremos por correo cuando cambie el estado.            |
+--------------------------------------------------------------+

+------------------------------+  +------------------------------+
| [BT-100234]     [Retrasado]  |  | [BT-100250]   [En tránsito]  |
| Maleta negra mediana         |  | Mochila azul                 |
| Última ubicación:            |  | Última ubicación:            |
|   MIA - Banda 4              |  |   PTY - Terminal 1           |
| Actualizado: 05/12 11:20     |  | Actualizado: 04/12 08:45     |
| [ Ver ruta ]                 |  | [ Ver ruta ]                 |
| Reclamo abierto N° 12 >      |  |                              |
+------------------------------+  +------------------------------+
```

- Carga: `GET /tracking/ticket` y `GET /tracking/bags` en paralelo (los datos del momento de la consulta pueden haber cambiado).
- Línea de aviso según `email_notifications`: verdadero, "Te avisaremos por correo cuando cambie el estado."; falso, "Tu compra no tiene un correo registrado. Vuelve a consultar aquí cuando quieras."
- Cada tarjeta muestra `tag_code` como ficha de etiqueta, la insignia de estado, `description`, `current_location`, `last_update_at` y el enlace "Ver ruta" a `/track/bag?id={id}`. Si `open_claim_id` no es nulo, enlace "Reclamo abierto N° {id}" a `/track/claims/view?id={id}`.
- Vacío: "Tu compra todavía no tiene maletas registradas. Si ya entregaste tu equipaje en el mostrador, vuelve a consultar en unos minutos."
- Nota al pie: "Por seguridad, esta consulta se cierra sola a los 30 minutos."

### 5.3 Ruta de la maleta (`/track/bag?id={id}`)

```
< Volver a mi equipaje
Maleta [BT-100234]                               [Retrasado]
Vuelo CM123  PTY -> MIA   Salida: 04/12/2026 08:30
Descripción: Maleta negra mediana          Peso: 18,5 kg

Ruta de tu maleta
  o  Mostrador de registro           [Registrado]   04/12 07:10
  |
  o  PTY - Terminal 1                [En tránsito]  04/12 08:45
  |  Cargada en bodega
  |
  @  MIA - Banda 4                   [Retrasado]    05/12 11:20
     No llegó en el vuelo            Ubicación actual

+--------------------------------------------------+
| Tu maleta está retrasada.                         |
| [ Presentar un reclamo ]                          |
+--------------------------------------------------+
```

- Carga: `GET /tracking/bags/{id}`. Los eventos llegan en orden ascendente y se muestran en una lista ordenada `<ol>` con la línea de ruta del diseño visual (9.6): cada parada muestra la ubicación como texto principal, la insignia de estado, la fecha y la nota si existe. La última parada se marca con el texto "Ubicación actual" (no solo con color).
- Caja de reclamo (BR-05, ayuda visual; el servidor decide):
  - `retrasado` o `extraviado`: "Tu maleta está retrasada." o "Tu maleta está extraviada." con el botón "Presentar un reclamo".
  - `llegado` o `entregado`: "¿Tu maleta llegó dañada?" con el botón "Reportar daño" (solo tipo "Dañada").
  - `registrado` o `en_transito`: "Si tu maleta se retrasa o se pierde, podrás presentar un reclamo desde aquí."
  - Si `open_claim_id` no es nulo, el botón se reemplaza por "Ver mi reclamo N° {id}" (BR-06), sin pedir la lista de reclamos.
- 404: mensaje de la sección 4 con enlace a `/track`.

### 5.4 Nuevo reclamo (`/track/claims/new?bag_id={id}`)

```
Presentar reclamo
Maleta [BT-100234] (Retrasado)

Tipo de reclamo *
 ( ) Maleta retrasada
 ( ) Maleta extraviada
 ( ) Maleta dañada
Cuéntanos qué pasó * (máximo 1000 caracteres)
[                                              ]
[                                              ]   0/1000
[ Enviar reclamo ]   [ Cancelar ]
```

- Carga: `GET /tracking/bags/{bag_id}` para mostrar la etiqueta y el estado. Opciones según el estado (ayuda visual): `retrasado` ofrece "retrasada"; `extraviado` ofrece "extraviada"; `llegado` y `entregado` ofrecen solo "dañada". Si solo hay una opción, queda seleccionada.
- Envío: `POST /tracking/claims` con `{bag_id, type, description}`; `type` usa `retrasada`, `extraviada` o `danada`.
- Validaciones: tipo obligatorio ("Elige el tipo de reclamo."); descripción obligatoria, 1 a 1000 caracteres ("Cuéntanos brevemente qué pasó."), con contador visible.
- 201: navegar a `/track/claims/view?id={id}` con "Recibimos tu reclamo N° {id}." más "Te avisaremos por correo cuando cambie su estado." o, sin correo, "Consulta aquí su estado cuando quieras con tu ID de compra y tu número de pasaporte."
- 409: "Ya tienes un reclamo abierto para esta maleta." con enlace al reclamo. 422 con `detail` de texto: "Por ahora no se puede presentar este tipo de reclamo para esta maleta." 404 y 401: sección 4.

### 5.5 Reclamos de la compra (`/track/claims`)

```
Mis reclamos
+----+-------------+------------+----------------+--------------+
| N° | Maleta      | Tipo       | Estado         | Presentado   |
+----+-------------+------------+----------------+--------------+
| 12 | BT-100234   | Retrasada  | [En revisión]  | 05/12/2026   |
+----+-------------+------------+----------------+--------------+
```

- Endpoint: `GET /tracking/claims`. Cada número enlaza a `/track/claims/view?id={id}`. Sin filtros ni paginación (una compra tiene pocos reclamos).
- Vacío: "No has presentado reclamos para esta compra."

### 5.6 Detalle de reclamo (`/track/claims/view?id={id}`)

```
< Volver a mis reclamos
Reclamo N° 12                               [En revisión]
Maleta [BT-100234]    Tipo: Retrasada
Presentado: 05/12/2026 11:45
Lo que nos contaste: La maleta no llegó en mi vuelo.
Respuesta de la aerolínea: (aparece al resolver o rechazar)
[ Ver la ruta de la maleta ]
```

- Endpoint: `GET /tracking/claims/{id}`. Se muestran `resolution_note` y `resolved_at` si existen. Mientras el reclamo está abierto: "Estamos revisando tu caso."
- 404 (incluido el reclamo de otra compra, CA-15): sección 4.

### 5.7 Fin y vencimiento de la consulta

- "Terminar consulta" (sección 3) borra los datos de la consulta del navegador.
- El token dura 30 minutos y no se renueva: al vencer, la siguiente petición responde 401 y se aplica la sección 4. El pasajero vuelve a consultar con sus dos datos.
- Cerrar la pestaña también termina la consulta (`sessionStorage`).

### 5.8 Implementación del issue #85

Desviaciones respecto de los bocetos anteriores, todas de presentación o de refuerzo:

- La portada usa un encabezado de héroe más corto y la ficha de consulta (`.lookup-card`, una etiqueta de equipaje con su orificio) se superpone a su borde inferior para que el formulario sea el foco. El eyebrow dice "Sin cuenta ni contraseña" y los tres pasos son "Ingresa tus datos", "Mira dónde va tu equipaje" y "Reclama si hace falta".
- El formulario declara `method="post" action="/"`: si el script no se ejecutara, el navegador no pondría el documento en la URL (la ruta `/` solo admite GET y responde 405).
- Los campos de la portada usan los identificadores `ticket-code` y `cedula` (nombres `ticket_code` y `cedula`); `inputmode="text"` porque el documento puede llevar letras (`PA1234567`).
- El código se muestra en mayúsculas con CSS; la normalización real ocurre al enviar.
- En el resumen, la tarjeta de cada maleta agrega la explicación del estado en lenguaje sencillo (`BAG_STATUS_HELP` en `labels.js`). En la ruta, la última parada lleva la marca "Ubicación actual" además del estilo.
- El detalle de reclamo muestra un progreso de dos pasos construido con `created_at`, el estado y `resolved_at`, porque la API no guarda un historial de reclamos (brecha B3).
- El encabezado de `/track*` enlaza la marca a `/`; no se enlaza ninguna pantalla de administración.

### 5.9 Perdí mi maleta (`/lost-bag`, issue #99, ADR-0010)

Flujo público alternativo para quien no tiene el ID de compra. Se entra con el botón secundario "Perdí mi maleta" de la portada (en el encabezado de la portada, antes de la ficha de consulta) o directamente por la URL. No hay inicio de sesión ni cuenta; el resultado es el mismo token de consulta de la sección 5.1.

**Paso 1: identificación.** Título "Perdí mi maleta" y enlace "Volver al inicio". Formulario con tres campos obligatorios, cada uno con etiqueta visible, ayuda asociada con `aria-describedby` y error por campo:

| Campo | Id | Ayuda | Validación en el navegador |
|---|---|---|---|
| Número de vuelo * | `flight-number` | "Está en tu pase de abordar y en el correo de confirmación. Lleva 2 letras y de 1 a 4 números." Vista previa "Se leerá como CM101" | Mayúsculas, sin espacios ni guiones; `^[A-Z0-9]{2}[0-9]{1,4}$` |
| Número de pasaporte * | `passport` | "Escríbelo como prefieras: con o sin guiones o espacios." | Igual que la portada: 4 a 20 letras o números |
| Fecha del vuelo * | `flight-date` (`type="date"`) | "El día de la salida, en hora de Panamá, tal como figura en tu pase de abordar." | Día calendario real, año entre 2000 y 2100 |

El botón "Buscar mis maletas" se desactiva mientras se envía ("Buscando..."). Los errores siguen el mismo patrón que la portada: 422 y validación local marcan el campo; el 404 es uniforme ("No encontramos una compra con ese número de vuelo, ese número de pasaporte y esa fecha. Revisa los datos e inténtalo de nuevo.", sin indicar cuál dato falló y sin conservar el pasaporte); el 429 muestra el mensaje de espera, desactiva el botón y cuenta regresiva a partir de `Retry-After`. El formulario declara `method="post" action="/lost-bag"`: sin script, el navegador no pondría el pasaporte en la URL y la ruta responde 405. El pasaporte se borra del campo al enviar y no se guarda; se guardan solo el token y el resumen, en las claves de `sessionStorage` de la sección 5.7.

**Paso 2: maletas y reclamo.** Misma página (el formulario se oculta y el foco pasa al título). Contenido:

1. Título "Encontramos N maleta(s) registrada(s) a tu nombre" ("Encontramos 1 maleta registrada a tu nombre"; con cero, "No encontramos maletas registradas a tu nombre en este vuelo" y una indicación para volver a consultar o acudir al personal).
2. Tarjeta del vuelo: saludo con el nombre, vuelo, ruta y salida.
3. Una tarjeta por maleta (`li.bag-card`): etiqueta, insignia de estado, descripción, explicación del estado y última ubicación, y debajo la acción de reclamo según `claimEligibility` (ayuda visual; decide el servidor, BR-05 y BR-06):
   - Maleta que admite reclamo: selector "Tipo de reclamo" con Retrasada, Extraviada y Dañada (los que BR-05 no permite para ese estado salen deshabilitados con "no disponible para esta maleta" y el permitido viene seleccionado) y el botón "Crear reclamo".
   - Maleta que no admite reclamo (registrada o en tránsito): botón "Crear reclamo" con `aria-disabled="true"` y el motivo asociado con `aria-describedby`.
   - Maleta con reclamo abierto: "Ya tienes un reclamo abierto para esta maleta." y el enlace "Ver mi reclamo" al detalle (BR-06).
   - En todos los casos, "Ver ruta" lleva a `/track/bag?id=`.
4. Enlaces "Ver mis reclamos" y "Ver mi compra", y el aviso de que la consulta se cierra a los 30 minutos.

"Crear reclamo" abre el formulario existente `/track/claims/new?bag_id={id}&type={tipo}&from=lost-bag`: la maleta y el tipo llegan preseleccionados (solo viajan identificadores y un tipo; el servidor valida de nuevo) y "Cancelar" vuelve a `/lost-bag`. Al guardar, en lugar de la confirmación en la misma página, el pasajero llega a `/track/claims/view?id={id}` con el aviso "Recibimos tu reclamo. Tu número de reclamo es N° {id}.": el registro de su caso, con estado y respuesta del personal (sección 5.6). Un 409 o 422 del servidor se muestra como en la sección 5.4.

**Terminar consulta.** El encabezado de `/lost-bag` muestra la compra y "Terminar consulta" mientras hay una consulta abierta (borra los datos y vuelve a `/`). Si la pestaña ya tiene una consulta abierta, `/lost-bag` entra directo al paso 2. Un 401 por token vencido vuelve a `/` con el aviso de la sección 5.7.

**Accesibilidad y diseño.** Misma guía de la sección 9: encabezado único, etiquetas visibles, errores en `role="alert"`, foco al primer campo inválido, objetivos de 44 px, columnas que se adaptan al ancho (tarjetas en cuadrícula) y sin emojis.

## 6. Pantallas del agente (issue #86)

El supervisor usa las mismas pantallas (herencia de capacidades, ADR-0002). Desde el 2026-12-06 todas las pantallas identifican cada caso por compra y nombre del pasajero, nunca por identificadores numéricos de usuario (resuelve la brecha B4).

### 6.1 Maletas (`/admin/bags`)

```
Maletas                                             [ Registrar maleta ]
Etiqueta: [BT-______]  Compra: [______]  Estado: [Todos v]  [ Buscar ]
+-------------+--------+-------------+--------+------------------+--------------+
| Etiqueta    | Compra | Pasajero    | Vuelo  | Descripción      | Estado       |
+-------------+--------+-------------+--------+------------------+--------------+
| BT-100234   | Q4K7MZ | Ana Pérez   | CM123  | Maleta negra     | [Retrasado]  |
+-------------+--------+-------------+--------+------------------+--------------+
```

- Endpoint: `GET /bags?tag_code=&ticket_code=&status=&limit=50&offset=0`. Búsquedas de coincidencia exacta; el código de compra se normaliza en el cliente como en 5.1. Validación del filtro de etiqueta: `^BT-[0-9]{6}$`.
- Cada fila enlaza a `/admin/bags/view?id={id}`. Vacío: "No hay maletas con esos filtros."

### 6.2 Registrar maleta (`/admin/bags/new`)

```
Registrar maleta
Código de etiqueta *      [BT-______]    Formato BT- y 6 dígitos
Código de compra *        [______]  [ Verificar ]
                          Ana Pérez · CM123 PTY -> MIA · 04/12/2026 08:30
Descripción *             [______________________]   máx. 255
Peso (kg)                 [____]
Ubicación inicial         [Mostrador de registro]
[ Registrar maleta ]  [ Cancelar ]
```

- "Verificar" llama a `GET /tickets/{code}` y muestra nombre del pasajero y vuelo para que el agente confirme con el pasajero en el mostrador. Al salir del campo se verifica automáticamente. 404: "No existe una compra con ese código."
- Envío: `POST /bags` con `tag_code`, `ticket_code`, `description`, `weight_kg` y `location`. Los campos opcionales vacíos no se envían. Desaparecen el correo del pasajero, el número de vuelo y la fecha de salida: el vuelo es el de la compra.
- Validaciones: `tag_code` con `^BT-[0-9]{6}$`; código de compra normalizado de 6 caracteres; `description` obligatoria, hasta 255 caracteres; `weight_kg` mayor que 0; `location` hasta 120 caracteres.
- 201: navegar a `/admin/bags/view?id={id}` con "Maleta registrada."
- Errores: 409 "El código de etiqueta ya existe."; 404 "No existe una compra con ese código."; 422 por formato; 403 según la sección 4.

### 6.3 Detalle de maleta y cambio de estado (`/admin/bags/view?id={id}`)

```
< Volver a maletas
Maleta BT-100234                         [Retrasado]
Compra Q4K7MZ · Ana Pérez   Vuelo CM123  PTY -> MIA
Descripción: Maleta negra mediana

Actualizar estado
Nuevo estado *  [Llegado v]   (solo estados permitidos)
Ubicación *     [______________________]  máx. 120
Nota            [______________________]  máx. 500   Visible para el pasajero
[ Registrar cambio ]

Historial
 04/12 07:10  [Registrado]  Mostrador de registro
 05/12 11:20  [Retrasado]   MIA - Banda 4
```

- Carga: `GET /bags/{id}` y `GET /bags/{id}/events`.
- Envío: `POST /bags/{id}/events` con `{status, location, note}`. 201: se añade el evento, se actualiza la insignia y se muestra "Estado actualizado. Se generó la notificación para la compra."
- La ubicación y la nota se muestran al pasajero en la ruta de su maleta (5.3); la ayuda junto a "Nota" lo indica para evitar comentarios internos.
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
- 409: "Transición no permitida" con el `detail` y recarga del detalle. 422: mensajes por campo. 404: sección 4.

### 6.4 Reclamos (`/admin/claims`)

```
Reclamos
Estado: [Todos v]  Tipo: [Todos v]  [ Filtrar ]
+----+-----------+--------+-------------+------------+---------------+------------+----------+
| N° | Maleta    | Compra | Pasajero    | Tipo       | Estado        | Presentado | Atrasado |
+----+-----------+--------+-------------+------------+---------------+------------+----------+
| 4  | BT-123456 | M8P3RT | Luis Gómez  | Retrasada  | [Abierto]     | 02/12/2026 | Sí (!)   |
+----+-----------+--------+-------------+------------+---------------+------------+----------+
```

- Endpoint: `GET /claims?status=&type=&limit=50&offset=0` (RF-07). Cada número enlaza a `/admin/claims/view?id={id}`.
- La columna "Atrasado" usa `is_overdue`: texto "Sí" con "(!)" y el color de advertencia; nunca solo color.
- Vacío: "No hay reclamos con esos filtros."

### 6.5 Detalle de reclamo y cambio de estado (`/admin/claims/view?id={id}`)

```
< Volver a reclamos
Reclamo N° 4                      [Abierto]  Atrasado (!)
Maleta: BT-123456   Compra M8P3RT · Luis Gómez
Tipo: Retrasada   Presentado: 02/12/2026 09:00
Descripción: La maleta no llegó en mi vuelo.

Cambiar estado
Nuevo estado *  ( ) En revisión  ( ) Resuelto  ( ) Rechazado
Comentario (obligatorio para Resuelto y Rechazado; lo verá el pasajero)  máx. 1000
[                                              ]
[ Guardar cambio ]
```

- Carga: `GET /claims/{id}`. Envío: `PATCH /claims/{id}/status` con `{status, comment}`. 200: "Estado actualizado. Se generó la notificación para la compra."
- Transiciones ofrecidas (ADR-0006): `abierto` ofrece en_revision, resuelto y rechazado; `en_revision` ofrece resuelto y rechazado; `resuelto` y `rechazado` no ofrecen nada y el formulario se reemplaza por "Reclamo cerrado" más la nota de resolución.
- Validaciones: comentario obligatorio y no solo espacios para Resuelto o Rechazado (BR-07, CA-06), con `aria-invalid="true"` y `aria-describedby`. Máximo 1000 caracteres.
- 422 de comentario: "Indica un comentario para cerrar el reclamo." 409: "Transición no permitida"; se recarga el detalle. 404: sección 4.
- Enlace "Ver maleta" a `/admin/bags/view?id={bag_id}`.

### 6.6 Notificaciones enviadas (`/admin/notifications`)

```
Notificaciones enviadas
Compra: [______]  [ Filtrar ]
+------------------+--------+-------------------------------------+----------------+
| Fecha            | Compra | Asunto                              | Correo         |
+------------------+--------+-------------------------------------+----------------+
| 05/12/2026 11:20 | Q4K7MZ | Actualización de tu maleta BT-100234 | Enviado        |
| 05/12/2026 11:45 | M8P3RT | Reclamo registrado para la maleta... | Sin correo     |
+------------------+--------+-------------------------------------+----------------+
```

- Endpoint: `GET /notifications?ticket_code=&limit=50&offset=0`. Columna "Correo": "Enviado" si `sent_at` existe; "Sin correo" si `recipient_email` es nulo; "No enviado" en otro caso (falla de SMTP). Siempre texto, no solo color.
- Vacío: "No hay notificaciones con esos filtros."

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
| `admin-banner.svg`, `admin-aside.svg` | Banner de título y lado ilustrado del acceso de administración (`auth-scene.svg` se eliminó con las pantallas de cuenta) |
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

Estado tras el cambio de alcance del 2026-12-06 (contrato de `api.md` sección 10):

| ID | Necesidad de la interfaz | Situación en la versión 2.0.0 |
|---|---|---|
| B1 | Saber si una maleta ya tiene un reclamo abierto (BR-06) | Resuelta para el pasajero: `TrackedBagOut.open_claim_id`. El personal sigue usando el 409 o el detalle. |
| B2 | Marcar notificaciones como leídas (`read_at`) | Sin lector con cuenta: el pasajero no tiene bandeja y la del personal no tiene estado de lectura. El issue #55 se revisa en el issue #88. |
| B3 | Historial de cambios de un reclamo | Sin cambios: solo el estado actual y la nota de resolución. |
| B4 | Nombre del pasajero para el personal | Resuelta: `BagOut` y `ClaimOut` traen `ticket_code` y `passenger_name`; `GET /tickets/{code}` muestra el ticket. |
| B5 | Estado actual de la maleta dentro de la lista de reclamos | Sin cambios: el detalle enlaza a la maleta. |
| B6 | Total de elementos en listados del personal | Sin cambios: "Anterior" y "Siguiente" según el tamaño de la página. |
| B7 | Datos de la sesión al recargar | Pasajero: `GET /tracking/ticket`. Personal: sin cambios (usuario guardado en `sessionStorage`). |
| B8 | Servir el frontend | Resuelta en la versión 1.0.0 (`app/routers/pages.py`). |

## 11. Estructura de archivos

Cada pantalla es un archivo HTML estático con un módulo JavaScript pequeño. No hay plantillas ni paso de compilación. Cambios de la versión 2.0.0: se agregan `js/track/` y `pages/track/`; se eliminan `login.js`, `register.js`, `notifications.js`, `js/passenger/`, `pages/login.html`, `pages/register.html`, `pages/notifications.html` y `pages/passenger/`; `js/admin/notifications.js` atiende la bandeja del personal.

```
app/static/
├── css/
│   ├── styles.css            # base compartida
│   └── admin.css             # capa de tema de administración
├── img/                      # ilustraciones SVG propias (9.6)
├── js/
│   ├── api.js                # fetch con base /api/v1; token según data-portal; 401 central
│   ├── auth.js               # sesión del personal y consulta del pasajero (guardar, leer, borrar)
│   ├── ui.js                 # estados, mensajes, errores por campo, foco
│   ├── labels.js             # etiquetas, insignias y fechas
│   ├── layout.js             # encabezado y menú por portal
│   ├── normalize.js          # normalización del código de compra y del documento de identidad (5.1)
│   ├── messages.js           # mensajes de error de la consulta y del reclamo, cuenta regresiva del 429
│   ├── home.js               # portada: formulario de consulta (5.1)
│   ├── track/
│   │   ├── page.js           # guarda de página, encabezado y "Terminar consulta"
│   │   ├── summary.js        # resumen de la compra (5.2)
│   │   ├── bag.js            # ruta de la maleta (5.3)
│   │   ├── claim-new.js      # nuevo reclamo (5.4)
│   │   ├── claims.js         # reclamos de la compra (5.5)
│   │   └── claim-detail.js   # detalle de reclamo (5.6)
│   └── admin/
│       ├── index.js          # entrada /admin: enruta por rol
│       ├── login.js          # inicio de sesión del personal
│       ├── bags.js           # lista (6.1)
│       ├── bag-new.js        # registro por código de compra (6.2)
│       ├── bag-detail.js     # detalle y cambio de estado (6.3)
│       ├── claims.js         # lista (6.4)
│       ├── claim-detail.js   # detalle y cambio de estado (6.5)
│       ├── notifications.js  # notificaciones enviadas (6.6)
│       └── dashboard.js      # panel (7.1)
└── pages/
    ├── index.html            # portada con formulario de consulta
    ├── track/
    │   ├── index.html
    │   ├── bag.html
    │   ├── claim-new.html
    │   ├── claims.html
    │   └── claim-detail.html
    └── admin/
        ├── index.html
        ├── login.html
        ├── dashboard.html
        ├── bags.html
        ├── bag-new.html
        ├── bag-detail.html
        ├── claims.html
        ├── claim-detail.html
        └── notifications.html
```

Cada página declara su portal con `<body data-portal="public">` o `<body data-portal="admin">` e incluye un único `<script type="module">`.

### 11.1 Rutas del servidor

Las rutas de página no usan el prefijo `/api/v1`, quedan fuera del esquema OpenAPI y se sirven con `Cache-Control: no-store`.

| Ruta de página | Archivo |
|---|---|
| `GET /` | `pages/index.html` (portada con formulario de consulta) |
| `GET /lost-bag` | `pages/lost-bag.html` (flujo "Perdí mi maleta", ADR-0010) |
| `GET /track` | `pages/track/index.html` |
| `GET /track/bag` | `pages/track/bag.html` |
| `GET /track/claims/new` | `pages/track/claim-new.html` |
| `GET /track/claims` | `pages/track/claims.html` |
| `GET /track/claims/view` | `pages/track/claim-detail.html` |
| `GET /admin` | `pages/admin/index.html` (enruta según el rol) |
| `GET /admin/login` | `pages/admin/login.html` |
| `GET /admin/notifications` | `pages/admin/notifications.html` |
| `GET /admin/bags` | `pages/admin/bags.html` |
| `GET /admin/bags/new` | `pages/admin/bag-new.html` |
| `GET /admin/bags/view` | `pages/admin/bag-detail.html` |
| `GET /admin/claims` | `pages/admin/claims.html` |
| `GET /admin/claims/view` | `pages/admin/claim-detail.html` |
| `GET /admin/dashboard` | `pages/admin/dashboard.html` |

Redirecciones 308:

| Ruta anterior | Destino | Cadena de consulta |
|---|---|---|
| `/login`, `/register`, `/notifications` | `/` | no se conserva |
| `/passenger/bags`, `/passenger/bags/view`, `/passenger/claims`, `/passenger/claims/new`, `/passenger/claims/view` | `/` | no se conserva (los identificadores antiguos no sirven sin una consulta) |
| `/staff/bags`, `/staff/bags/new`, `/staff/bags/view`, `/staff/claims`, `/staff/claims/view`, `/supervisor/dashboard` | equivalente `/admin/...` | se conserva (sin cambios respecto de la versión 1.1.0) |

Las páginas HTML no contienen datos (solo el cascarón); por eso pueden servirse sin autenticación. La autorización real es de la API.

### 11.2 Reparto entre issues

| Issue | Alcance |
|---|---|
| #20, #21, #22, #70 | Versiones 1.0.0 y 1.1.0 (histórico): pantallas del pasajero con cuenta, del agente y del supervisor, y división en dos portales. |
| #85 | Portal público de la versión 2.0.0 (secciones 1 a 5 y 11): portada con consulta, `/track*`, eliminación de las pantallas de cuenta y redirecciones. |
| #86 | Administración de la versión 2.0.0 (sección 6): compra y pasajero en listas y detalles, registro por código de compra, notificaciones enviadas. |

## 12. Trazabilidad con los objetivos

| Objetivo | Cómo se cumple |
|---|---|
| Consulta en menos de 1 minuto | Dos campos en la portada, entrada tolerante y respuesta con estado y última ubicación de cada maleta; un clic lleva a la ruta completa. |
| Reclamo en menos de 3 minutos | La ruta de la maleta ofrece el botón cuando es elegible; el formulario tiene 2 campos con opciones filtradas por estado. |
| Panel único del supervisor | Sin cambios: totales, reclamos abiertos y tabla de atrasados enlazada a su detalle. |
| Sin cuentas de pasajero | No hay inicio de sesión ni registro públicos; las URLs antiguas redirigen a la portada. |
| Control de acceso | La consulta solo muestra datos del ticket verificado (BR-04); el token de consulta no sirve en la administración ni el del personal en la consulta (CA-14); la autorización real es de la API. |
