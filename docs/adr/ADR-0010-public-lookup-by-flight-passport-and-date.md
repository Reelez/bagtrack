# ADR-0010: Consulta pública por número de vuelo, pasaporte y fecha

- Estado: Propuesta (alcance decidido por el director en el issue #99; detalles de diseño por delegación, pendientes de revisión)
- Fecha: 2026-12-14
- Referencias: issue #99; amplía ADR-0009 (consulta por ID de compra y pasaporte); BR-11, BR-12; CA-18, CA-19

## Contexto

ADR-0009 identifica al pasajero con el ID de compra de su ticket y su documento de identidad. Quien perdió una maleta no siempre tiene a mano ese código: no encuentra el correo de confirmación o solo conserva el pase de abordar. El director pidió un flujo público "Perdí mi maleta" que funcione como una pequeña plataforma de reclamos: el pasajero se identifica con datos que sí tiene (número de vuelo, pasaporte y fecha del vuelo), la plataforma le dice cuántas maletas hay registradas a su nombre, él elige un tipo de reclamo por maleta, lo crea y ve el registro de su caso.

Este ADR no cambia el modelo de datos ni agrega cuentas: es una segunda forma de obtener el mismo token de consulta.

## Opciones consideradas

1. **Segundo endpoint de consulta, `POST /tracking/lookup-by-flight`, con el mismo token y la misma respuesta** (elegida).
   - Ventajas: las páginas `/track*` y los endpoints de reclamos funcionan sin cambios; el limitador, la normalización y el 404 uniforme se reutilizan; la consulta por ID de compra queda intacta.
   - Desventajas: un segundo punto de entrada público que proteger, con una clave de identidad más débil que el ID de compra (ver análisis de seguridad).
2. **Reemplazar el ID de compra por vuelo, pasaporte y fecha.** Rechazada: rompe el contrato implementado (ADR-0009) y empeora la protección, porque el ID de compra es el dato con más entropía.
3. **Aceptar solo vuelo y pasaporte, sin fecha.** Rechazada: un mismo vuelo sale cada día; sin fecha habría que elegir entre varios vuelos y la ambigüedad crece. La fecha, además, reduce el espacio de búsqueda de quien adivina.
4. **Identificar al pasajero por nombre.** Rechazada: el nombre no está normalizado, es público en el entorno del pasajero y no se guarda como dato verificable (solo el HMAC del documento).

## Decisión

### 1. Endpoint

`POST /api/v1/tracking/lookup-by-flight`, público, con `{flight_number, cedula, flight_date}`. En éxito devuelve exactamente `LookupOut` de `POST /tracking/lookup` (token de consulta `typ = "ticket"` de 30 minutos, resumen del ticket y maletas con estado y ubicación); por eso `/track`, `/tracking/claims` y el resto funcionan con ese token. El campo se sigue llamando `cedula` por compatibilidad (adenda de ADR-0009); la interfaz pide el "Número de pasaporte".

- `flight_number`: NFKC, sin espacios ni guiones, en mayúsculas; debe cumplir `^[A-Z0-9]{2}[0-9]{1,4}$` (`cm 101` equivale a `CM101`).
- `cedula`: la misma normalización y validación que en ADR-0009.
- `flight_date`: texto `YYYY-MM-DD` estricto; se rechazan marcas de tiempo y otros formatos.

### 2. Zona horaria de la fecha del vuelo

La fecha es el día calendario de la salida del vuelo **en hora de Panamá (UTC-5, sin horario de verano)**. Las salidas se guardan en UTC (`flights.departure_at`) y el servidor busca los vuelos con `departure_at` en `[00:00 -05:00, 24:00 -05:00)` de ese día, es decir, en un intervalo UTC de 24 horas que empieza a las 05:00.

Por qué: la interfaz muestra las fechas con `Intl.DateTimeFormat("es-PA")` sin fijar `timeZone`, de modo que cada navegador las presenta en su zona local; el servidor no conoce esa zona. Se fijó Panamá porque el proyecto y su aerolínea simulada son panameños, es la zona del `es-PA` que usa la interfaz y de un pasajero que escribe la fecha de su pase de abordar en el origen más frecuente (PTY). Se implementa con un desplazamiento fijo de -5 horas (`LOOKUP_TIMEZONE` en `app/core/tickets.py`) porque Panamá no cambia de hora y así no depende de la base de datos de zonas horarias del sistema. Consecuencia: un pasajero cuyo navegador esté en otra zona verá en `/track` una hora de salida distinta de la que tiene que escribir, y una salida cercana a la medianoche puede caer en otro día; la ayuda del formulario lo indica ("el día de la salida, en hora de Panamá"). Se descartó pedir la zona o enviar la del navegador: agrega un dato más al cuerpo y complica la verificación sin mejorar el caso de uso.

### 3. Selección del ticket y coincidencias múltiples

Coincide el ticket cuyo vuelo tiene ese número y esa fecha de salida y cuyo `cedula_hash` es igual al HMAC del documento. Si varios tickets coinciden (mismo vuelo, fecha y documento: por ejemplo, dos compras de la misma persona en el mismo vuelo), se elige de forma determinista el de **menor `id`**. Con el token de ese ticket el pasajero solo ve las maletas de esa compra; la otra se consulta con su ID de compra. Se acepta por simplicidad: no hay una pantalla para elegir entre compras.

### 4. Respuesta uniforme y tiempos

Pasaporte incorrecto, vuelo inexistente y fecha que no corresponde responden **el mismo 404 y el mismo cuerpo** que `POST /tracking/lookup` (BR-11, CA-19); la interfaz muestra su propio mensaje para este flujo. El HMAC del documento se calcula siempre, antes de consultar; la base se consulta con una sola sentencia con la misma forma en todos los caminos (vuelo, intervalo de fecha y hash) y el resultado se compara con `hmac.compare_digest` contra el hash guardado o contra un valor ficticio. Quedan diferencias menores de tiempo por la consulta; son menores que la variación de la red (mismo límite que ADR-0009).

### 5. Limitación de intentos (BR-12)

Se reutiliza `LookupLimiter` sin bifurcarlo, con un espacio de claves nuevo, `"flight"`, cuya clave es `NÚMERO|FECHA` normalizados (no puede chocar con un código de compra, que no contiene `|`).

- Cuentan los 404 por cliente (el mismo contador por IP o prefijo /64 que la consulta por ID de compra, de modo que no se duplica el presupuesto de intentos de un cliente) y por clave de vuelo. Por defecto, 5 fallos por clave de vuelo en 15 minutos, con bloqueo de 15 minutos (`LOOKUP_MAX_FAILURES_PER_FLIGHT`, configurable); 429 con `Retry-After`, incluso con datos correctos.
- La clave de vuelo la comparten todos los pasajeros del vuelo y fecha. Por eso un éxito **no** reinicia ese contador (en la consulta por código sí lo hace): solo devuelve su propia plaza. Sin esta diferencia, un pasajero con datos válidos podría "limpiar" los fallos de quien prueba pasaportes ajenos del mismo vuelo.
- Los contadores de código de compra y de vuelo son independientes: un vuelo bloqueado no impide consultar con el ID de compra, que es la salida de quien queda bloqueado.
- Nunca se registran en logs ni se devuelven el pasaporte, el número de vuelo ni la fecha; un fallo registra solo la IP del cliente. Los datos viajan en el cuerpo, nunca en la URL, y el 422 omite `input` y `ctx`.

### 6. Interfaz

- La portada tiene un botón secundario visible "Perdí mi maleta" hacia la página pública `/lost-bag`.
- `/lost-bag`, paso 1: formulario con número de vuelo, número de pasaporte y fecha del vuelo (entrada de fecha), con validación en el navegador (módulo puro `lost-bag-rules.js`) y los mismos patrones de errores y cuenta regresiva del 429 que la portada. El pasaporte se borra del campo al enviar y no se guarda; el token y el resumen se guardan en las mismas claves de `sessionStorage` que la consulta por ID de compra.
- Paso 2, en la misma página: "Encontramos N maleta(s) registradas a tu nombre", el vuelo y una tarjeta por maleta con etiqueta, estado, última ubicación y un selector del tipo de reclamo (Retrasada, Extraviada, Dañada; solo se habilitan los que BR-05 permite para el estado de la maleta). Si la maleta no admite reclamo se muestra el motivo y la acción queda deshabilitada; si ya tiene un reclamo abierto, el enlace "Ver mi reclamo" lleva al detalle (BR-06). Con una consulta ya abierta en la pestaña, `/lost-bag` entra directo al paso 2.
- "Crear reclamo" reutiliza el formulario existente `/track/claims/new` con la maleta y el tipo preseleccionados (`?bag_id=&type=&from=lost-bag`: solo identificadores y un tipo, ningún dato personal) y, al guardar, termina en la vista existente `/track/claims/view?id=`, donde el pasajero ve el registro de su caso. "Terminar consulta" está en el encabezado, como en las demás páginas.

## Consecuencias

- Una ruta de API, una página y un módulo JavaScript nuevos; sin migración. La consulta por ID de compra no cambia.
- `docs/specs/api.md`, `acceptance-criteria.md` (CA-18 y CA-19), `docs/design/ux-flows.md` y el README se actualizan. Variable nueva `LOOKUP_MAX_FAILURES_PER_FLIGHT`.
- El limitador gana un espacio de claves y un contador por vuelo con política de éxito distinta; las pruebas existentes del limitador no cambian.

## Análisis de seguridad

| Amenaza | Mitigación | Riesgo residual |
|---|---|---|
| Adivinar el pasaporte de un pasajero cuyo vuelo y fecha se conocen. El vuelo y la fecha no son secretos (están en pases de abordar y tableros públicos), y el atacante prueba contra todos los pasajeros del vuelo a la vez, no contra uno | 5 fallos por vuelo y fecha cada 15 minutos con bloqueo de 15 minutos, sea cual sea la IP: unas 480 pruebas por día por vuelo; 10 fallos por IP; un éxito no reinicia el contador del vuelo | La identidad es más débil que con el ID de compra (un dato semipúblico más una fecha pública). Quien conozca el pasaporte, el vuelo y la fecha de otra persona ve sus maletas y puede presentar reclamos; es inherente al requisito, igual que con la cédula en ADR-0009. La protección real es el límite por vuelo |
| Enumeración de vuelos, fechas o pasajeros | 404 uniforme (mismo cuerpo que la consulta por código) para vuelo inexistente, fecha incorrecta y pasaporte incorrecto; los contadores cuentan también los vuelos que no existen; comparación en tiempo constante; el pasaporte nunca se devuelve ni se registra | Diferencias de tiempo por la consulta a la base, menores que la variación de la red |
| Bloqueo malicioso de un vuelo: con 5 intentos fallidos cada 15 minutos alguien bloquea la consulta por vuelo de todos sus pasajeros | Bloqueo corto y temporal; el contador por ID de compra es independiente, de modo que el pasajero con su código no queda bloqueado; el personal sigue viendo el caso | Denegación de servicio dirigida del flujo "Perdí mi maleta" para un vuelo y fecha con un solo cliente de bajo costo. Se acepta frente a la alternativa de no limitar por vuelo; el límite es configurable (`LOOKUP_MAX_FAILURES_PER_FLIGHT`) y un límite por vuelo mayor reduce el daño a costa de más intentos de adivinación. Cada IPv6 /64 distinta cuenta como un cliente, así que un atacante con rotación de direcciones puede bloquear varios vuelos a bajo costo |
| Evasión del límite por IP rotando direcciones | El contador por vuelo no depende de la IP; IPv6 cuenta por /64 | Un atacante con muchas IP evita solo el límite por IP |
| Agotar el limitador con claves de vuelo inventadas | Tope de claves y política de ADR-0009: los bloqueos vigentes nunca se descartan; con el limitador saturado se rechazan las claves nuevas | Con todas las entradas bloqueadas, los clientes nuevos reciben 429 hasta el primer vencimiento |
| Datos personales en logs o URL | Los fallos registran solo la IP; los datos van en el cuerpo POST; el 422 omite lo escrito; el formulario usa `method="post"` y la ruta `/lost-bag` rechaza POST con 405 si el script no se ejecutara | Los logs de acceso registran la URL, que no contiene datos |
| Confusión del día por la zona horaria | Zona fija documentada y visible en la ayuda del formulario | Un pasajero en otra zona puede equivocar el día de una salida cercana a la medianoche y recibir el 404 uniforme; cuenta como un fallo |

## Límites conocidos

- La fecha usa la hora de Panamá (UTC-5) y no la del navegador.
- Con varias compras de la misma persona en el mismo vuelo y fecha se obtiene la de menor `id`.
- El limitador sigue en memoria de un solo proceso (límites de ADR-0009).
- Los datos de demostración del seed fijan la salida de cada vuelo en relación con el momento de la carga, por lo que la fecha de un vuelo de demostración depende de cuándo se cargó el seed (README, "Probar el flujo «Perdí mi maleta»").
