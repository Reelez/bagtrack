# Changelog

Todos los cambios relevantes de este proyecto se documentan en este archivo.
El formato sigue [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) y el proyecto usa [versionado semántico](https://semver.org/lang/es/).

## [Unreleased]

## [2.0.0] - 2026-12-15

### Removed (issue #105)

- Se retira la pantalla "Registrar maleta" del portal de administración (`/admin/bags/new`, su alias `/staff/bags/new`, `bag-new.html`, `bag-new.js`, las entradas de menú del agente y del supervisor y el botón de la lista de maletas), que enviaba un cuerpo desfasado y fallaba con error de validación. El RF-02 sigue disponible únicamente mediante `POST /api/v1/bags`, sin cambios. Ambas rutas responden 404.

### Added (issue #99)

- Flujo público "Perdí mi maleta" (ADR-0010). Endpoint `POST /api/v1/tracking/lookup-by-flight`: identifica al pasajero con número de vuelo (`cm 101` equivale a `CM101`), pasaporte y fecha del vuelo, sin el ID de compra, y devuelve el mismo token de consulta y la misma respuesta que `POST /tracking/lookup`. La fecha es el día de salida en hora de Panamá (UTC-5); con varias coincidencias se elige el ticket de menor `id`. Pasaporte incorrecto, vuelo inexistente y fecha que no corresponde reciben el mismo 404 que la consulta por código (BR-11); los fallos se cuentan por IP y por vuelo y fecha con el limitador existente (nuevo espacio de claves `flight`, `LOOKUP_MAX_FAILURES_PER_FLIGHT`, 5 por defecto; BR-12), un éxito no reinicia el contador del vuelo, y el pasaporte, el vuelo y la fecha no se registran ni se devuelven. Criterios CA-18 y CA-19.
- Página `/lost-bag` y botón "Perdí mi maleta" en la portada. Paso 1: formulario con número de vuelo, pasaporte y fecha, validado en el navegador (módulo puro `lost-bag-rules.js` con pruebas de Node) y con la cuenta regresiva del 429. Paso 2: "Encontramos N maletas registradas a tu nombre", una tarjeta por maleta con estado y ubicación, selector del tipo de reclamo (Retrasada, Extraviada, Dañada; solo los que permite BR-05) y "Crear reclamo", o el motivo si no se puede (BR-06: enlace "Ver mi reclamo" si ya hay uno abierto). El reclamo reutiliza `/track/claims/new` con la maleta y el tipo preseleccionados y termina en `/track/claims/view`.
- La prueba de humo (`scripts/smoke_test.py`) incorpora el paso de la consulta por vuelo, pasaporte y fecha. README: cómo probar el flujo con el pasajero de demostración `MAL3TA` (`CM707`, `PM3000003`) y la regla de la fecha.

### Added (issue #98)

- El seed incorpora diez pasajeros ficticios de demostración (códigos de compra `K3W8RN` a `Y5Z7CP`, pasaportes `PN4501234` a `PZ4410123`), tres vuelos nuevos (`CM810`, `AV911`, `CM120`) y un número de maletas de 1 a 3 por pasajero, obtenido con `random.Random` y una semilla fija para que el plan sea siempre el mismo. Hay 22 maletas nuevas (etiquetas `BT-92xxxx`) en los seis estados y 9 reclamos de los tres tipos y los cuatro estados, tres de ellos atrasados, respetando BR-03, BR-05, BR-06 y BR-07; todos los tickets conservan el pasaporte enmascarado. El seed pasa a 10 vuelos, 21 tickets, 36 maletas, 104 eventos, 15 reclamos y 95 notificaciones; sigue siendo idempotente y es solo para demostración. Ver README, "Datos simulados".

### Fixed (issue #96)

- El detalle de reclamo del personal mostraba "Pasajero (id): undefined" porque leía `claimant_id`, inexistente desde ADR-0009; el detalle de maleta leía `owner_id` con el mismo problema. Ambos muestran ahora el nombre del pasajero, el código de compra y el pasaporte enmascarado (guion largo si no hay valor).

### Added (issue #96)

- Columna `tickets.passport_masked` (migración 0003): el pasaporte con hasta 4 caracteres finales visibles (menos en documentos cortos: siempre queda oculta al menos la mitad), para identificar al pasajero en el panel del personal. El documento completo sigue guardado solo como HMAC. Las filas existentes quedan en `NULL` hasta volver a ejecutar `python -m app.seed`, que ahora también rellena el valor de forma idempotente e informa cuántos pasaportes enmascaró.
- Campo de solo lectura `passenger_document` en `BagOut` y `ClaimOut` (rutas del personal). La consulta pública no cambia. Adenda en ADR-0009.

### Added (issue #85)

- Portal público sin inicio de sesión (ADR-0009): la portada `/` trae el formulario de consulta con código de compra y cédula, entrada tolerante (mayúsculas, espacios y guiones se normalizan también en el cliente), texto de ayuda con ejemplo, errores por campo, 404 uniforme, 429 con minutos de espera y cuenta regresiva a partir de `Retry-After`, y aviso de consulta vencida o terminada. Páginas nuevas: `/track` (saludo, vuelo y maletas con estado y ubicación), `/track/bag?id=` (ruta con explicación del estado y acceso al reclamo según BR-05 y BR-06), `/track/claims/new?bag_id=`, `/track/claims` y `/track/claims/view?id=`.
- Sesión de consulta en `sessionStorage` (`bagtrack_ticket_token` y `bagtrack_ticket`); la cédula nunca se guarda ni viaja en la URL. `api.js` elige el token según `data-portal` y un 401 vuelve a la portada. "Terminar consulta" borra la sesión.
- Módulos puros `normalize.js` y `messages.js` con pruebas de Node (`tests/js/lookup.test.mjs`) y pruebas de páginas para las rutas, las redirecciones y las reglas estáticas.

- Ticket de demostración completo `MAL3TA` (pasaporte `PM3000003`, vuelo CM707 PTY a MAD): tres maletas en tres fases (`BT-910001` entregada, `BT-910002` llegada en la banda y `BT-910003` retrasada) con rutas completas y sin reclamos, para probar el flujo de reclamo en vivo. El seed pasa a 7 vuelos, 11 tickets, 14 maletas y 39 notificaciones; sigue idempotente. Ver README, "Datos simulados".
- Acción de reclamo por maleta en `/track` y `/track/bag?id=`: habilitada solo si la maleta admite reclamo (BR-05, BR-06), deshabilitada con el motivo ("Disponible cuando la maleta se reporte como retrasada o extraviada, o si llega dañada") en caso contrario, y con enlace al reclamo abierto. Nuevo módulo `track/claim-action.js` y regla `claimEligibility` en `rules.js`.
- Formulario de reclamo guiado: maleta preseleccionada, descripción de cada tipo, descripción obligatoria con contador, estado de envío y pantalla de confirmación con el número de reclamo. La página `/track` lista el estado de los reclamos del ticket.
- Diagrama de arquitectura interactivo generado con Archify (`app/static/diagrams/architecture.html`) y botón "Arquitectura" en el menú del portal de administración, que lo abre en una pestaña nueva.

### Changed (issue #85)

- Datos de demostración: los diez tickets del seed usan solo números de pasaporte ficticios sin guiones ni espacios (`PA1234567` a `PK0123456`; el ticket `Q4K7MZ` usa `PA1234567`) en lugar de cédulas; se actualizaron pruebas, prueba de humo, README y documentación. La normalización no cambió y el campo de la API sigue llamándose `cedula` (renombrarlo queda fuera de alcance). Para actualizar una base ya cargada se vuelve a ejecutar `python -m app.seed`.

- Formulario de consulta enmarcado: los dos campos y el botón van en un panel con borde, fondo claro y un divisor antes del botón; etiquetas de 1,125 rem en seminegrita, texto de entrada de 1,3125 rem en monoespaciada, campos de 60 px, ayudas de 0,9375 rem y botón más grande. Mismo comportamiento, vista previa, estados y reglas de seguridad.
- El campo de identidad de la consulta pública acepta cualquier documento de identidad (cédula o pasaporte) para no excluir a pasajeros extranjeros: la interfaz pide "ID de compra" y "Número de pasaporte" (ejemplo `PA1234567`), con mensajes de validación y 404 uniforme actualizados, y el servidor sigue aceptando cualquier documento de 4 a 20 letras o números, cédulas incluidas (adenda en ADR-0009). La validación y el contrato de la API no cambian; `cedula` y `cedula_hash` se conservan como nombres internos.
- Rediseño del formulario de consulta de la portada: tarjeta con jerarquía clara, iconos SVG de boleto y cédula dentro de los campos, entradas de 56 px, vista previa de la normalización del código ("Se leerá como Q4K7MZ"), botón con estado de carga y aviso de privacidad con candado. Sin cambios en rutas ni en el contrato de la API.
- El formulario de consulta pasa a ser un mini formulario compacto (`.mini-form`, 26 rem) con los mismos tokens de radio, sombra y escala tipográfica del resto del portal: sin degradado, campos de 48 px, texto de ayuda de 13 px y botón de 48 px. Mismos ids, validación y estados.
- Las URLs `/login`, `/register`, `/notifications` y `/passenger/*` ya no son pantallas: responden 308 a `/` sin cadena de consulta. Se eliminan sus páginas, módulos y la ilustración `auth-scene.svg`.
- `auth.js`, `layout.js` y `login.js` quedan solo para el personal (`login.js` pasa a `js/admin/login.js` y `notifications.js` a `js/admin/notifications.js`); el formulario de `/admin/login` ya no enlaza al portal público.
- Pendiente para el issue #86: `admin/bag-new.js` sigue enviando el cuerpo de la versión 1.1.0 a `POST /bags`, y el contador de notificaciones sin leer del encabezado usa `read_at`, que ya no se asigna.

### Added

- Diseño de la consulta de equipaje por código de compra y cédula sin cuentas de pasajero (issue #81): ADR-0009, contrato aprobado de la versión 2.0.0 en `docs/specs/api.md` (sección 10), modelo de datos con `tickets`, reglas BR-11 y BR-12, criterios CA-11 a CA-17, flujos del portal público en `docs/design/ux-flows.md` y nota de cambio de alcance en el PRD. Solo documentación; la implementación sigue en los issues #82 a #88.

### Fixed (issue #93)

- Revisión del código de la consulta pública (#83): el limitador comprueba y cuenta en un solo paso atómico (reserva una plaza de fallo antes de verificar la cédula y la devuelve en un éxito), de modo que una ráfaga simultánea ya no supera el límite; al llegar al tope de claves nunca se descarta un bloqueo vigente y, si todas las entradas están bloqueadas, los códigos o clientes nuevos reciben 429; los clientes IPv6 se cuentan por prefijo /64 (IPv6 mapeada como su IPv4); una petición sin dirección de cliente se rechaza con 400; los fallos de envío de correo ya no registran la dirección del destinatario; el 422 de `POST /auth/login` no repite la contraseña. ADR-0009 y `docs/specs/api.md` actualizados.

### Added (issue #84)

- Seed `python -m app.seed` para el modelo de consulta por ticket (ADR-0009): 3 usuarios del personal, 6 vuelos, 10 tickets de demostración con códigos fijos y cédulas ficticias guardadas solo como HMAC con `ID_HASH_KEY` (6 con correo y 4 sin él), 11 maletas en los seis estados con rutas de eventos con ubicación, 6 reclamos en los cuatro estados (dos con más de 48 horas) y 32 notificaciones. Imprime los tickets de demostración; vuelve a calcular el hash de un ticket de demostración cuando cambia `ID_HASH_KEY`; sigue siendo idempotente y admite `--reset`. La tabla de tickets de demostración, marcados como datos públicos y ficticios, está en el README.
- `scripts/smoke_test.py` reescrito para los flujos sin cuentas de pasajero: consulta con código y cédula, 404 uniforme, ruta de una maleta, registro por `ticket_code`, reclamo con el token de consulta, resolución por el agente con comentario, correos en MailHog y panel; opciones `--skip-mailhog` y `--check-throttling` (bloquea un código aleatorio, nunca un ticket de demostración).
- `docker-compose.yml` pasa al servicio `app` las variables opcionales de consulta (`TICKET_TOKEN_EXPIRE_MINUTES`, `LOOKUP_*`) y el mensaje de `ID_HASH_KEY` indica longitud y diferencia con `JWT_SECRET`.

### Changed (issue #84)

- README y `docs/deployment.md`: generación de `JWT_SECRET` e `ID_HASH_KEY`, variables de consulta, aviso de que la migración `0002` borra los datos operativos (copia de seguridad con `pg_dump` antes de actualizar, nuevo seed y nuevo inicio de sesión del personal) y nueva descripción y salida local de la prueba de humo. La ejecución contra Docker Compose con PostgreSQL y MailHog queda pendiente.

### Added (issue #83)

- API pública de consulta `/tracking/*` (ADR-0009): `POST /tracking/lookup` (código de compra y cédula) devuelve un token de consulta `typ = "ticket"` de 30 minutos, el resumen del ticket y sus maletas; `GET /tracking/ticket`, `GET /tracking/bags`, `GET /tracking/bags/{id}` (con la ruta de eventos, sin identidad del personal), `POST /tracking/claims`, `GET /tracking/claims` y `GET /tracking/claims/{id}`. Todo se limita al ticket del token (BR-04) y aplican BR-05, BR-06, BR-07, BR-09 y BR-10.
- Respuesta 404 uniforme para código inexistente y cédula incorrecta, con el HMAC siempre calculado y comparado con `hmac.compare_digest`. Limitación de intentos fallidos (BR-12): 10 por IP y 5 por código en 15 minutos, bloqueo de 15 minutos con 429 y `Retry-After`; contador en memoria por proceso, con reloj inyectable y memoria acotada. Los errores 422 de la consulta no repiten la cédula y los registros enmascaran el código.
- Variables opcionales `TICKET_TOKEN_EXPIRE_MINUTES`, `LOOKUP_MAX_FAILURES_PER_IP`, `LOOKUP_MAX_FAILURES_PER_TICKET`, `LOOKUP_WINDOW_SECONDS` y `LOOKUP_LOCKOUT_SECONDS`.

### Changed (issue #83)

- `docs/specs/api.md` incorpora la consulta pública a las secciones principales (19 endpoints) y `tests/test_openapi_contract.py` verifica el acceso `ticket`. La trazabilidad cubre CA-01 a CA-17.

### Added (issue #82)

- Entidad `tickets` (código de compra de 6 caracteres, nombre, cédula guardada solo como HMAC-SHA256, correo opcional y vuelo) y migración Alembic `0002`, reversible en esquema y compatible con SQLite y PostgreSQL. El `upgrade` vacía `notifications`, `claims`, `bag_events` y `bags`, elimina los usuarios `passenger` y conserva vuelos y personal; respalda la base antes de actualizar y vuelve a cargar el seed.
- Variable obligatoria `ID_HASH_KEY` (al menos 32 caracteres, distinta de `JWT_SECRET` y de los valores de ejemplo, validada al arrancar); agregada a `docker-compose.yml`, al CI y al README. Utilidades `normalize_ticket_code`, `normalize_cedula` y `hash_cedula` en `app/core/tickets.py`.
- `GET /tickets/{code}` (personal) y filtro `ticket_code` en `GET /bags` y `GET /notifications`.

### Changed (issue #82)

- Cambio incompatible hacia la versión 2.0.0: `bags.owner_id` pasa a `bags.ticket_id` (y se elimina `bags.flight_id`: el vuelo es el del ticket), `claims.claimant_id` a `claims.ticket_id` y `notifications.user_id` a `notifications.ticket_id`. `POST /bags` recibe `ticket_code`; `BagOut` y `ClaimOut` muestran `ticket_code` y `passenger_name`; `GET /notifications` es la bandeja del personal con todos los tickets. Las notificaciones se envían por correo solo si el ticket tiene correo; si no, se guardan con `sent_at` nulo.
- Los tokens del personal llevan `typ = "staff"` y todos los endpoints del personal rechazan con 401 cualquier otro tipo o un token sin `typ` (el personal debe iniciar sesión de nuevo tras el despliegue). Las lecturas de `/bags` y `/claims` son solo del personal.
- `docs/specs/api.md` pasa a describir el contrato 2.0.0 del personal en las secciones 1 a 9; la consulta pública sigue en la sección 10 hasta el issue #83. Seed mínimo con tickets (el conjunto de demostración completo es el issue #84).

### Removed (issue #82)

- `POST /auth/register`, el rol `passenger` (también en el `CHECK` de `users.role`) y `POST /claims` del pasajero. Entre este cambio y el issue #83 `develop` no tiene forma de crear reclamos: ambos PR deben integrarse seguidos y sin publicar una versión intermedia.

## [1.1.0] - 2026-12-06

### Added

- Portal público y portal de administración dentro de la misma aplicación (issue #70, ADR-0008): `/` con presentación, `/admin` como entrada del personal, `/admin/login`, `/admin/dashboard`, `/admin/bags`, `/admin/bags/new`, `/admin/bags/view`, `/admin/claims`, `/admin/claims/view` y `/admin/notifications`; tema `app/static/css/admin.css` (encabezado oscuro, otro color de acento, marca "BagTrack Administración" e insignia del rol); cada inicio de sesión rechaza los roles del otro portal sin guardar la sesión; guardas de página y cierre de sesión por portal. La separación es de interfaz: la API sigue validando el rol en cada endpoint. OpenAPI y `docs/specs/api.md` no cambian.

### Changed

- Diseño visual v2 de ambos portales (issue #76): paleta más viva de cielo de crepúsculo, ámbar de amanecer y verde azulado, degradados, lavados de color y sombras en capas; ilustraciones vectoriales SVG propias y nítidas en cualquier resolución en `app/static/img/` (portada a la hora dorada, cinta de equipaje, lado ilustrado de acceso, banner de administración, estados vacíos, iconos y favicon, unos 25 KB en total); animaciones solo de `transform` y `opacity` (entrada escalonada, avión y nubes, historial que se traza, insignias que laten, esqueleto de carga, cifras del panel que cuentan), todas desactivadas con `prefers-reduced-motion`; portada con propuesta de valor, acceso con ilustración lateral, alertas con icono, tablas más legibles y fichas KPI de color. Solo presentación: sin cambios de API, rutas ni comportamiento; contraste AA documentado en `docs/design/ux-flows.md` y sin desbordamiento a 390 px.
- Pulido visual de los portales público y de administración con la skill `interface-design` (issue #72): sistema único de tokens CSS con nombres del dominio (`apron`, `paper`, `route`, `signal`, `tag-*`), etiqueta de equipaje como elemento distintivo, historial como línea de ruta, panel de reclamos atrasados como punto focal del panel del supervisor, insignias de estado, tablas densas, formularios en tarjetas y estados de carga, vacío y error. Solo presentación: sin cambios de API, rutas ni comportamiento; contraste AA, foco visible y sin desbordamiento horizontal a 390 px.
- Los módulos y páginas del personal pasan de `staff` y `supervisor` a `admin`; las URLs `/staff/*` y `/supervisor/dashboard` responden 308 hacia `/admin/*` conservando la cadena de consulta. `/` deja de redirigir a `/login` y muestra la presentación pública (con sesión redirige según el rol). Las notificaciones del personal viven en `/admin/notifications`.
- Los enlaces de las tablas y de las notificaciones tienen un objetivo táctil mínimo de 24 por 24 píxeles CSS (hallazgo de QA del issue #67).

### Fixed
- El portal público ya no expone la URL del portal de administración: se elimina el enlace de la portada y el rechazo de una cuenta de personal en `/login` usa un mensaje neutro sin enlace; los archivos locales de skills quedan en `.gitignore` (#74).

- Hallazgos de la pasada de QA en navegador (issue #67): `Cache-Control: no-store` en las páginas y en `/api/v1/*` con revalidación de sesión en `pageshow` (B1); textos de notificaciones con etiquetas legibles en español en lugar de valores internos (C1); el panel del supervisor oculta el botón Actualizar cuando la API responde 403 (C3).

Las mejoras futuras están registradas como issues (#55 a #59) y descritas en `docs/future-improvements.md`.

## [1.0.0] - 2026-12-05

Primera versión completa del MVP, integrada en `develop`. La fusión a `main` y la etiqueta `v1.0.0` quedan a decisión del director: al cierre de esta entrada, `main` solo contiene el andamiaje inicial. Las referencias son a los issues y Pull Requests de `Reelez/bagtrack`.

### Added

- Fase 0, preparación (issue #1, PR #2): estructura del repositorio con ramas `main` y `develop`, `CLAUDE.md`, nueve subagentes en `.claude/agents/`, skills `pr-checklist`, `conventional-commits` y `ai-log-entry`, configuración del MCP de GitHub en `.mcp.json` sin token, plantillas de PR e issues, carpetas `docs/`, `app/`, `tests/` y `migrations/`, `.env.example` y AI Development Log.
- Fase 1, descubrimiento y backlog (issue #3, PR #33): `outcome.md`, `business-rules.md`, `acceptance-criteria.md` y `temas-aplicados.md` en `docs/specs/`, y 29 issues de backlog (#4 a #32) etiquetados por fase, prioridad, tipo y agente.
- Fase 2, arquitectura y datos: diagrama original `architecture.drawio` y ADR-0001 a ADR-0007 (issue #15, PR #34), `data-model.md` con diagrama ER en Mermaid (issue #16, PR #35) y `api.md` con CA-09 y CA-10 (issue #17, PR #36).
- Fase 3, núcleo backend: estructura en capas, modelos SQLAlchemy, migración inicial de Alembic y utilidades de bcrypt y JWT (issue #18, PR #37); registro e inicio de sesión con JWT y control de acceso por rol (issue #4, PR #38, RF-01); registro de maletas con código `BT-` y seis dígitos (issue #5, PR #39, RF-02); cambio de estado de maleta con historial y máquina de estados BR-03 (issue #6, PR #40, RF-03); consulta de maletas e historial por el pasajero (issue #7, PR #41, RF-04).
- Fase 4, reclamos y notificaciones: servicio MailHog y ajustes SMTP (issue #19, PR #42); creación de reclamos (issue #8, PR #43, RF-05), consulta por el pasajero (issue #9, PR #44, RF-06), listado con filtros por estado y tipo (issue #10, PR #45, RF-07) y cambio de estado con comentario (issue #11, PR #46, RF-08); notificaciones guardadas y enviadas por SMTP después del `commit`, con `GET /notifications` (issue #12, PR #47, RF-09).
- Fase 5, panel, datos simulados e interfaz: panel del supervisor `GET /dashboard` con totales, reclamos abiertos y atrasados (issue #13, PR #48, RF-10); `python -m app.seed` idempotente con opción `--reset` (issue #14, PR #49, RF-11); flujos y wireframes en `docs/design/ux-flows.md` (issue #23, PR #50); interfaz del pasajero y base común de `app/static/` (issue #20, PR #51); interfaz del personal (issue #21, PR #52); pantalla del panel del supervisor (issue #22, PR #53).
- Fase 6, calidad y CI/CD: pipeline de GitHub Actions con ruff, bandit, pytest con cobertura mínima del 80%, pruebas de ayudantes de JavaScript con Node y migración en SQLite, e insignia en el README (issue #25, PR #54); revisión de código del `code-reviewer` publicada en el issue #26; puerta de calidad con prueba de contrato OpenAPI contra `api.md`, trazabilidad automática CA-01 a CA-10, pruebas de rendimiento (mediana menor que 500 ms) e informe `docs/quality-report.md` (issues #27 y #24, PR #61).
- Fase 7, despliegue: `Dockerfile` (`python:3.12-slim`, usuario sin privilegios, solo dependencias de ejecución, `HEALTHCHECK` sobre `/health`), `docker/entrypoint.sh` que aplica `alembic upgrade head` antes de iniciar uvicorn, `.dockerignore`, `.gitattributes` y servicio `app` en `docker-compose.yml` con `JWT_SECRET` obligatorio (issue #28, PR #62); `scripts/smoke_test.py` con la biblioteca estándar (12 pasos), `docs/deployment.md` con el despliegue real en Ubuntu 24.04 bajo WSL 2 y su salida, e instrucciones en el README (issue #29, PR #63).
- Fase 8, cierre: README final, este historial, AI Development Log completo con retrospectiva, diagrama de arquitectura final `architecture-final.drawio` con su vista Mermaid, `docs/closing-checklist.md` y actualización de `docs/specs/temas-aplicados.md` (issue #30); guion, láminas y preguntas de la presentación en `docs/presentation/` (issue #31); `docs/future-improvements.md` con las mejoras priorizadas (issue #32) y mejoras futuras derivadas de la revisión: marcar notificaciones como leídas (#55), cabeceras de seguridad y CSP (#56), pruebas de concurrencia en PostgreSQL (#57), límite del panel (#58) y limitación de intentos de login (#59).

### Changed

- Remediación de la revisión de código (issue #26, PR #60): BR-01 se valida también en `bag_service.register_bag` con el mismo patrón que el esquema (M-2); `flight_number` se normaliza con `strip` y mayúsculas (M-5); un fallo al confirmar `sent_at` tras el envío SMTP se registra y ya no produce un 500 (M-3).
- `docs/architecture/README.md` incluye ahora la arquitectura final junto con la original; el README se reescribió con la guía completa de instalación, ejecución, pruebas, roles de agentes y estructura (issue #30).

### Fixed

- Primer despliegue real sobre PostgreSQL (issue #29, PR #63): `POST /bags/{id}/events` y `PATCH /claims/{id}/status` devolvían 500 porque `SELECT ... FOR UPDATE` se aplicaba al lado anulable de un `LEFT OUTER JOIN`; los bloqueos de fila usan ahora `with_for_update(of=...)`, con prueba de regresión para el dialecto de PostgreSQL. SQLite ignora `FOR UPDATE`, por lo que ninguna de las 488 pruebas anteriores podía detectarlo.

### Security

- La configuración falla al arrancar si `JWT_SECRET` falta, es `change-me` o tiene menos de 32 caracteres y `JWT_ALGORITHM` queda fijado a `HS256` (I-2); se suben los mínimos de `python-jose` a 3.4 y se retiran `python-multipart` y `jinja2`, que no se usan (I-1, N-2); PostgreSQL y MailHog se publican solo en `127.0.0.1` (M-7). Referencia: issue #26, PR #60.
- Riesgos aceptados registrados en ADR-0002: sin limitación de intentos de login (I-3, mejora futura #59) y enumeración de correos por el 409 del registro (N-4).
- Contraseñas con hash bcrypt, nunca en texto plano; bandit sin hallazgos sobre `app/`.

### Notas de versión

- Verificación al 2026-12-05: 490 pruebas aprobadas, cobertura de `app/` del 99,66 %, ruff y bandit sin hallazgos, CI en verde y prueba de humo 12 de 12.
- Limitaciones: despliegue verificado en Ubuntu bajo WSL 2 y no en un servidor remoto, sin TLS; las pruebas usan SQLite y la concurrencia en PostgreSQL no está cubierta (#57); sin verificación en navegador automatizado; los diagramas no tienen exportación `.png`. Detalle en `docs/closing-checklist.md`.
