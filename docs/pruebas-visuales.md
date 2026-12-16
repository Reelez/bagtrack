# Guía de pruebas visuales de BagTrack

Esta guía sirve para que cualquier persona pruebe la aplicación desplegada sin conocer el código. Cada escenario indica qué hacer, con qué datos y qué se debe ver. Todos los datos son ficticios y públicos.

## 1. Direcciones y accesos

| Qué | Dirección |
|---|---|
| Portal del pasajero (público) | https://app-production-d145ea71.up.railway.app/ |
| Perdí mi maleta (público) | https://app-production-d145ea71.up.railway.app/lost-bag |
| Administración | https://app-production-d145ea71.up.railway.app/admin/login |
| Diagrama de arquitectura | https://app-production-d145ea71.up.railway.app/static/diagrams/architecture.html (también en el botón "Arquitectura" del menú de administración) |
| Documentación de la API | https://app-production-d145ea71.up.railway.app/docs |

Cuentas del personal (contraseña de las tres: `Demo12345`):

| Rol | Correo | Entra a |
|---|---|---|
| Supervisor | `supervisor@example.com` | Panel con indicadores, maletas, reclamos y notificaciones |
| Agente | `agent1@example.com` o `agent2@example.com` | Maletas, reclamos y notificaciones |

El agente no puede abrir el panel del supervisor (`/admin/dashboard`): debe negarlo.

Por qué no llegan correos: en esta instalación no hay un servidor de correo simulado. Las notificaciones se guardan y el personal las ve en su bandeja ("Notificaciones"), pero no se envía ningún correo.

## 2. Datos de prueba

### Cómo identificar a un pasajero

Hay dos formas de entrar a la consulta pública:

1. **ID de compra + número de pasaporte** (portada `/`).
2. **Número de vuelo + número de pasaporte + fecha del vuelo** (botón "Perdí mi maleta").

La fecha del vuelo es el día de salida en hora de Panamá (UTC-5). La aplicación carga los vuelos con fechas relativas al momento en que se cargaron los datos, por lo que las fechas de la tabla pueden cambiar si se recargan. Para verlas siempre: entra con el ID de compra y mira el vuelo en la pantalla de resultados.

### Pasajeros de la primera carga

| ID de compra | Pasaporte | Pasajero | Vuelo y fecha | Maletas | Reclamos |
|---|---|---|---|---|---|
| `Q4K7MZ` | `PA1234567` | Ana Pérez | `CM101`, 2026-12-15 | `BT-900001` registrada, `BT-900002` en tránsito | Ninguno |
| `R5N8PA` | `PB2345678` | Luis Chen | `AV202`, 2026-12-10 | `BT-900003` retrasada | Retraso abierto (atrasado) |
| `S6T9QB` | `PC3456789` | Marta Gómez | `IB303`, 2026-12-09 | `BT-900004` retrasada | Retraso en revisión (atrasado) |
| `T7V2RC` | `PD4567890` | Carlos Ruiz | `AA404`, 2026-12-10 | `BT-900005` llegada, `BT-900006` entregada | Daño rechazado |
| `U8W3SD` | `PE5678901` | Diana Castillo | `DL505`, 2026-12-10 | `BT-900007` entregada | Daño resuelto |
| `V9X4TE` | `PF6789012` | Omar Vargas | `UA606`, 2026-12-11 | `BT-900008` extraviada | Extravío abierto |
| `W2Y5UF` | `PG7890123` | Elena Quintero | `CM101`, 2026-12-15 | `BT-900009` en tránsito | Ninguno |
| `X3Z6VG` | `PH8901234` | Pedro Samaniego | `AV202`, 2026-12-10 | `BT-900010` llegada | Ninguno |
| `Y4A7WH` | `PJ9012345` | Sofía Mendoza | `IB303`, 2026-12-09 | Ninguna | Ninguno |
| `Z5B8XJ` | `PK0123456` | Kevin Lee | `DL505`, 2026-12-10 | `BT-900011` llegada | Extravío resuelto |
| `MAL3TA` | `PM3000003` | Valeria Moreno | `CM707`, 2026-12-14 | `BT-910001` entregada, `BT-910002` llegada, `BT-910003` retrasada | Daño abierto |

### Pasajeros de la segunda carga (1 a 3 maletas al azar)

| ID de compra | Pasaporte | Pasajero | Vuelo y fecha | Maletas | Reclamos |
|---|---|---|---|---|---|
| `K3W8RN` | `PN4501234` | Rogelio Batista | `AA404`, 2026-12-10 | `BT-920101` retrasada, `BT-920102` llegada | Retraso abierto (atrasado) |
| `M7P4TC` | `PR5502345` | Camila Vergara | `UA606`, 2026-12-11 | `BT-920201` extraviada, `BT-920202` retrasada | Extravío en revisión (atrasado) |
| `N2Q9VD` | `PS6603456` | Gabriel Arosemena | `CM810`, 2026-12-13 | `BT-920301` entregada, `BT-920302` llegada | Daño resuelto y daño abierto |
| `P8R3WF` | `PT7704567` | Isabel Cedeño | `DL505`, 2026-12-10 | `BT-920401` entregada | Daño rechazado |
| `R4S6XG` | `PU8805678` | Andrés Villalobos | `AV911`, 2026-12-12 | `BT-920501` llegada | Ninguno |
| `T9V2YH` | `PV9906789` | Mariela Tejada | `CM101`, 2026-12-15 | `BT-920601` y `BT-920602` registradas, `BT-920603` en tránsito | Ninguno |
| `V3W5ZK` | `PW1107890` | Javier Domínguez | `CM101`, 2026-12-15 | `BT-920701` y `BT-920703` en tránsito, `BT-920702` registrada | Ninguno |
| `W6X8AM` | `PX2208901` | Natalia Barrios | `CM120`, 2026-12-14 | `BT-920801` retrasada, `BT-920802` llegada | Retraso resuelto |
| `X2Y4BN` | `PY3309012` | Ricardo Salazar | `AV202`, 2026-12-10 | `BT-920901` llegada, `BT-920902` entregada, `BT-920903` retrasada | Extravío resuelto y retraso rechazado |
| `Y5Z7CP` | `PZ4410123` | Lucía Herrera | `IB303`, 2026-12-09 | `BT-921001` entregada, `BT-921002` llegada, `BT-921003` extraviada | Daño abierto (atrasado) |

La consulta ignora mayúsculas, espacios y guiones: `q4k 7mz` y `pa-123-4567` también funcionan.

## 3. Escenarios del pasajero

### E1. Consultar mis maletas con el ID de compra
1. Abre la portada. Escribe `Q4K7MZ` y `PA1234567` y pulsa consultar.
2. Debes ver el saludo a Ana Pérez, su vuelo `CM101` y dos maletas: una registrada y una en tránsito.
3. Abre `BT-900002`: debe mostrar la ruta con ubicaciones y una explicación del estado.
4. La maleta registrada o en tránsito no permite reclamar y debe explicar por qué.

### E2. Perdí mi maleta (flujo completo con reclamo de retraso)
1. En la portada pulsa "Perdí mi maleta".
2. Escribe vuelo `CM707`, pasaporte `PM3000003` y la fecha `2026-12-14`.
3. Debe decir que encontró 3 maletas a nombre de Valeria Moreno.
4. En `BT-910003` (retrasada) elige el tipo "Retrasada" y pulsa "Crear reclamo".
5. Completa la descripción (es obligatoria) y envía. Debes llegar al registro del reclamo con su número y el estado "Abierto".
6. Repite el reclamo sobre la misma maleta: no debe dejarte (solo un reclamo abierto por maleta).
7. `BT-910001` (entregada) no debe permitir un reclamo de retraso.

### E3. Reportar un daño
1. Con el mismo pasajero, en `BT-910002` (llegada) elige "Dañada" y crea el reclamo.
2. Debe quedar abierto y aparecer en "Tus reclamos".

### E4. Pasajero sin maletas
1. Consulta `Y4A7WH` con `PJ9012345`.
2. Debe mostrar un mensaje claro de que no hay maletas registradas, sin errores.

### E5. Pasajero con tres maletas en estados distintos
1. Consulta `Y5Z7CP` con `PZ4410123`.
2. Debe ver una maleta entregada, una llegada con reclamo de daño atrasado y una extraviada.

### E6. Ver el avance de un reclamo
1. Consulta `K3W8RN` con `PN4501234` y abre "Tus reclamos".
2. Debe verse el reclamo de retraso con su estado y la fecha de presentación.

## 4. Escenarios del personal

### E7. Agente atiende un reclamo
1. Entra a `/admin/login` con `agent1@example.com` y `Demo12345`.
2. En "Reclamos" abre el reclamo de Luis Chen (maleta `BT-900003`). Debe mostrar el pasajero, el código de compra y el pasaporte enmascarado (por ejemplo `*****5678`), nunca el pasaporte completo.
3. Cambia el estado a "Resuelto" sin escribir comentario: debe rechazarlo y pedir el comentario.
4. Vuelve a intentar con un comentario: debe guardarse.
5. En "Notificaciones" debe aparecer el aviso del cambio.

### E8. Agente actualiza una maleta
1. En "Maletas" abre `BT-900002` (en tránsito).
2. En "Nuevo estado" solo deben aparecer los estados permitidos desde el actual. Elige uno, escribe una ubicación y guarda.
3. En la sección "Historial" de la maleta debe aparecer el evento nuevo con la ubicación escrita.
4. Repetir el mismo estado debe rechazarse.

### E9. Registrar una maleta (no probar todavía)
El formulario "Registrar maleta" del menú del agente quedó desfasado respecto a la API (envía el correo del pasajero y la API espera el ID de compra), por lo que hoy falla con un error de validación. No forma parte de esta ronda de pruebas. Se retiró en el issue #105; el RF-02 queda disponible solo mediante la API.

### E10. Supervisor mira el panel
1. Entra con `supervisor@example.com` y `Demo12345`. Abre el panel.
2. Debe mostrar las maletas por estado, los reclamos abiertos y los reclamos atrasados (más de 48 horas sin resolver).
3. En la carga inicial los atrasados eran Luis Chen, Marta Gómez, Rogelio Batista, Camila Vergara y Lucía Herrera. Con el paso de las horas se suman otros reclamos abiertos que superan las 48 horas, por lo que el número crece.

### E11. Diagrama de arquitectura
1. En el menú de administración pulsa "Arquitectura". Debe abrirse una pestaña nueva con el diagrama interactivo.

## 5. Casos negativos

| Prueba | Qué hacer | Resultado esperado |
|---|---|---|
| Pasaporte equivocado | `Q4K7MZ` con `PA0000000` | Mensaje de que no se encontró la compra, igual que con un código inexistente |
| Código inexistente | `AAAAAA` con cualquier pasaporte | El mismo mensaje exacto que el anterior |
| Fecha equivocada | En "Perdí mi maleta": `CM707`, `PM3000003`, un día distinto | Mensaje de que no se encontró |
| Campos vacíos o mal escritos | Enviar el formulario vacío, un vuelo `C`, una fecha `14/12/2026` | Errores por campo, sin enviar nada al servidor |
| Demasiados intentos | Cinco consultas fallidas con el mismo código de compra | Bloqueo con cuenta regresiva de unos 15 minutos |
| Agente en el panel | Agente abre `/admin/dashboard` | Acceso negado |
| Sin sesión | Abrir `/admin/bags` sin iniciar sesión | Redirige a `/admin/login` |
| Cerrar consulta | "Terminar consulta" y volver atrás con el botón del navegador | Vuelve a la portada, no muestra datos |

Aviso: el bloqueo por intentos fallidos vive en memoria. Dura unos 15 minutos y también se borra cuando la aplicación se vuelve a desplegar. Hay un límite por IP (10 fallos), por código de compra (5) y por vuelo y fecha (5): no hagas pruebas negativas repetidas desde la misma conexión si después necesitas los casos felices.

## 6. Qué mirar con atención (visual)

- Contraste y tamaño del botón "Perdí mi maleta" en la portada.
- El selector de fecha en computador y en teléfono.
- Que ningún texto se corte o se salga de la pantalla a 360 px de ancho.
- Que los estados (colores y etiquetas) se entiendan sin leer el código.
- Que el pasaporte nunca aparezca completo en administración ni en la dirección del navegador.
- Que los mensajes de error digan qué corregir y no usen jerga técnica.
- Que se pueda recorrer todo con el teclado y que el foco sea visible.

## 7. Lista de verificación para el probador

| Escenario | Resultado | Observaciones |
|---|---|---|
| E1 Consulta con ID de compra | | |
| E2 Perdí mi maleta y reclamo | | |
| E3 Reporte de daño | | |
| E4 Pasajero sin maletas | | |
| E5 Tres maletas en estados distintos | | |
| E6 Avance de un reclamo | | |
| E7 Agente atiende un reclamo | | |
| E8 Agente actualiza una maleta | | |
| E9 Registrar una maleta (no probar) | n/a | Pendiente de corregir |
| E10 Panel del supervisor | | |
| E11 Diagrama de arquitectura | | |
| Casos negativos (sección 5) | | |

## 8. Cómo reiniciar los datos

Si los datos de prueba quedan muy modificados, quien administre el servidor puede volver a cargarlos con `python -m app.seed --reset`. Esto elimina las maletas del seed (con sus eventos, reclamos y notificaciones) y las vuelve a cargar con fechas nuevas, por lo que las fechas de vuelo de la sección 2 cambian. Los datos que no son del seed se conservan. No ejecutes esto con datos reales.
