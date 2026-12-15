# BagTrack

[![CI](https://github.com/Reelez/bagtrack/actions/workflows/ci.yml/badge.svg)](https://github.com/Reelez/bagtrack/actions/workflows/ci.yml)

## Qué es

BagTrack es una aplicación web de seguimiento y reclamo de equipaje para una aerolínea. Cuando una maleta se retrasa o se pierde, el pasajero consulta su estado y presenta un reclamo en línea, el personal actualiza los estados y atiende los reclamos, y el supervisor ve en un solo panel los reclamos abiertos y los atrasados. Es el proyecto final individual de Tópicos Especiales II (1GS-241), UTP, y se desarrolló con agentes de IA (Claude Code) en todo el ciclo: requerimientos, arquitectura, código, pruebas, revisión, CI/CD, despliegue y documentación. Es un MVP con datos simulados, sin reservas, pagos ni integración con sistemas reales.

Pregunta guía del curso: ¿cómo utilizar IA con multiagentes para acelerar el ciclo completo de desarrollo de software sin sacrificar calidad? La respuesta documentada, con sus límites, está en `docs/ai-log.md` (sección "Retrospectiva").

## Estado

Versión 1.0.0 en la rama `develop` (ver `CHANGELOG.md`): las fases 0 a 7 del PRD están completas y la Fase 8 (cierre) es la documentación. Cifras verificadas el 2026-12-05:

| Aspecto | Valor |
|---|---|
| Pruebas automatizadas | 490, todas aprobadas |
| Cobertura de `app/` | 99,66 % (mínimo exigido: 80 %) |
| Calidad | `ruff` y `bandit` sin hallazgos |
| CI | GitHub Actions en verde sobre `develop` |
| Despliegue | Docker Compose en Ubuntu 24.04 bajo WSL 2; prueba de humo 12 de 12 pasos |
| Pull Requests integrados antes de la Fase 8 | 27, todos hacia `develop` |
| Issues | 36 (28 cerrados antes de la Fase 8) |

Limitaciones conocidas (detalle en `docs/closing-checklist.md`): no hay servidor Ubuntu remoto, TLS ni limitación de intentos de inicio de sesión; las pruebas usan SQLite y la concurrencia en PostgreSQL no tiene pruebas automatizadas (issue #57); la interfaz no se verificó con un navegador automatizado; los diagramas no tienen exportación `.png`.

## Funcionalidades por rol

| Rol | Qué puede hacer |
|---|---|
| Pasajero (sin cuenta) | No tiene cuenta ni inicio de sesión (ADR-0009): consulta sus maletas con el código de compra de su ticket y su documento de identidad (cédula o pasaporte) o, sin el código, con el número de vuelo, su pasaporte y la fecha del vuelo ("Perdí mi maleta", ADR-0010) y, una vez verificado, presenta y sigue reclamos de ese ticket. La API pública es `/tracking/*` y la interfaz llega con los issues #85 y #86 |
| `agent` | Iniciar sesión en el portal de administración, ver un ticket por su código, registrar maletas con el código de compra, cambiar su estado con ubicación y nota, listar reclamos con filtros por estado y tipo y cambiarles el estado con comentario, y ver la bandeja de notificaciones |
| `supervisor` | Todo lo del agente, más el panel con totales por estado, reclamos abiertos y reclamos atrasados (más de 48 horas sin resolverse) |

Cada cambio de estado de una maleta o de un reclamo crea exactamente una notificación para el ticket de la maleta, guardada en la base de datos y enviada por SMTP a MailHog si el ticket tiene correo (si no, solo se guarda con `sent_at` nulo). Las reglas de negocio BR-01 a BR-12 y los criterios de aceptación CA-01 a CA-19 están en `docs/specs/`.

## Stack

| Capa | Tecnología |
|---|---|
| Lenguaje | Python 3.12 |
| Backend | FastAPI, SQLAlchemy 2.x, Alembic |
| Base de datos | PostgreSQL 16 (SQLite solo en pruebas) |
| Frontend | HTML y JavaScript sin frameworks, servido por FastAPI |
| Autenticación | JWT (HS256) con roles; contraseñas con bcrypt |
| Correo simulado | MailHog |
| Pruebas | pytest, pytest-cov, httpx; pruebas de ayudantes de JavaScript con Node (opcional) |
| Calidad | ruff, bandit |
| CI/CD y despliegue | GitHub Actions; Docker Compose |

## Instalación y ejecución local

Requiere Python 3.12. Las variables de entorno se definen en `.env` (copiar desde `.env.example`; `.env` está ignorado por Git; al menos `DATABASE_URL`, `JWT_SECRET` e `ID_HASH_KEY`). La aplicación no arranca si `JWT_SECRET` falta, es el valor de ejemplo `change-me` o tiene menos de 32 caracteres; el algoritmo es siempre HS256. `ID_HASH_KEY` es la clave del HMAC-SHA256 con el que se guarda la cédula de los tickets (la cédula nunca se guarda en claro; ADR-0009): también es obligatoria, de al menos 32 caracteres, distinta de `JWT_SECRET` y de los valores de ejemplo, y la aplicación no arranca si no cumple; cambiarla invalida los hashes guardados y exige volver a cargar los tickets (`python -m app.seed`). Genera un secreto con `python -c "import secrets; print(secrets.token_urlsafe(48))"`. El valor por defecto de `DATABASE_URL` apunta a PostgreSQL en `localhost`; para ejecutar sin contenedores puedes usar SQLite (`DATABASE_URL=sqlite:///./bagtrack.db`, como hace el CI para las migraciones).

```bash
python -m venv .venv
source .venv/bin/activate              # Windows: .venv/Scripts/activate
pip install -r requirements-dev.txt

alembic upgrade head                   # aplica las migraciones
python -m app.seed                     # carga los datos simulados (RF-11)
uvicorn app.main:app --reload --port 8001   # http://localhost:8001 (GET /health, /docs)
```

Con la aplicación en marcha, abre http://localhost:8001/ y consulta con un ticket de demostración (por ejemplo `Q4K7MZ` y el número de pasaporte `PA1234567`; ver "Datos simulados"). El personal entra por `/admin`. Para el flujo "Perdí mi maleta" (`/lost-bag`), ver "Probar el flujo «Perdí mi maleta»" en "Datos simulados".

## Ejecución con Docker Compose

`docker-compose.yml` levanta tres servicios: `app` (imagen construida con el `Dockerfile`), `db` (PostgreSQL 16) y `mailhog`. La imagen usa `python:3.12-slim`, instala solo `requirements.txt`, se ejecuta con un usuario sin privilegios (`bagtrack`) y declara un `HEALTHCHECK` sobre `GET /health`. Al iniciar, `docker/entrypoint.sh` ejecuta `alembic upgrade head` y después `uvicorn` en `0.0.0.0:8000`; si la migración falla, el contenedor termina con error y `restart: unless-stopped` lo reintenta. `app` espera a que `db` esté sano y a que `mailhog` haya arrancado.

```bash
# .env en la raíz con, como mínimo, JWT_SECRET e ID_HASH_KEY (no se versiona)
python3 -c "import secrets; print(secrets.token_urlsafe(48))"  # ejecútalo dos veces: un valor para JWT_SECRET y otro, distinto, para ID_HASH_KEY
docker compose build                       # construye la imagen de la aplicación
docker compose up -d                       # levanta app, db y mailhog y aplica migraciones
docker compose ps                          # app y db deben aparecer como "healthy"
docker compose exec app python -m app.seed # carga los datos simulados
python3 scripts/smoke_test.py              # prueba de humo: PASS, FAIL o SKIP por paso
docker compose logs -f app                 # registros de la aplicación
docker compose down                        # detiene (el volumen se conserva; -v lo borra)
```

URLs: aplicación y documentación de la API en http://localhost:8001 (`/health`, `/docs`) y correos simulados en http://localhost:8025. Para levantar solo los servicios de apoyo en desarrollo local: `docker compose up -d mailhog db`; con esa base, `DATABASE_URL=postgresql+psycopg://bagtrack:bagtrack@localhost:5432/bagtrack`.

`scripts/smoke_test.py` solo usa la biblioteca estándar y acepta `--base-url`, `--mailhog-url`, `--skip-mailhog` (omite la comprobación de MailHog en ejecuciones locales sin él) y `--check-throttling` (bloquea un código de compra aleatorio, nunca uno de demostración, para comprobar el 429; suma cinco fallos al contador de la IP, por lo que debe ejecutarse solo). Recorre el flujo completo con los datos del seed: consulta con el ticket `Q4K7MZ` y su documento de identidad, 404 uniforme con un documento incorrecto, ruta de una maleta, registro de una maleta nueva por código de compra, reclamo con el token de consulta, resolución por el agente, correos en MailHog y panel del supervisor. Cada ejecución provoca dos consultas fallidas desde tu IP (BR-12): no la repitas más de cuatro veces en 15 minutos o la consulta de los tickets de demostración queda bloqueada para esa IP durante la ventana de bloqueo. El despliegue se verificó en Ubuntu 24.04 bajo WSL 2, no en un servidor remoto; el procedimiento completo, la salida real y los comandos de reinicio están en `docs/deployment.md`.

Actualización desde la versión 1.x (cambio incompatible, ADR-0009): haz una copia de seguridad antes de actualizar una base existente (`docker compose exec db pg_dump -U bagtrack bagtrack > respaldo.sql`) y agrega `ID_HASH_KEY` al `.env`, porque `docker compose` se detiene sin ella. La migración `0002` se aplica sola al arrancar y **borra** todas las maletas, eventos, reclamos y notificaciones, además de los usuarios `passenger`; conserva vuelos y personal. Después ejecuta `docker compose exec app python -m app.seed` para cargar los tickets de demostración. Los tokens emitidos antes de la actualización dejan de ser válidos: el personal debe iniciar sesión de nuevo.

### Variables de entorno

Compose lee el archivo `.env` de la raíz para interpolar estos valores. No se guardan secretos en el repositorio. Los valores por defecto de PostgreSQL y SMTP son solo para desarrollo local.

| Variable | Obligatoria | Defecto | Descripción |
|---|---|---|---|
| `JWT_SECRET` | Sí | ninguno | Secreto de firma de al menos 32 caracteres; `docker compose` se detiene con un mensaje claro si falta y la aplicación valida longitud y valores de ejemplo al arrancar |
| `ID_HASH_KEY` | Sí | ninguno | Clave de al menos 32 caracteres, distinta de `JWT_SECRET`, para el HMAC-SHA256 de la cédula de los tickets; `docker compose` se detiene con un mensaje claro si falta y la aplicación la valida al arrancar igual que `JWT_SECRET`. Genera cada clave por separado con `python -c "import secrets; print(secrets.token_urlsafe(48))"`. Si la cambias, los hashes guardados dejan de coincidir: `python -m app.seed` vuelve a calcular los de los tickets de demostración y los tickets reales deben volver a cargarse |
| `JWT_EXPIRE_MINUTES` | No | `60` | Vigencia del token del personal |
| `TICKET_TOKEN_EXPIRE_MINUTES` | No | `30` | Vigencia del token de consulta del pasajero |
| `LOOKUP_MAX_FAILURES_PER_IP`, `LOOKUP_MAX_FAILURES_PER_TICKET` | No | `10`, `5` | Fallos de consulta que bloquean una IP o un código de compra (BR-12) |
| `LOOKUP_MAX_FAILURES_PER_FLIGHT` | No | `5` | Fallos de la consulta por número de vuelo, pasaporte y fecha que bloquean un vuelo y fecha (BR-12, ADR-0010) |
| `LOOKUP_WINDOW_SECONDS`, `LOOKUP_LOCKOUT_SECONDS` | No | `900`, `900` | Ventana de conteo y duración del bloqueo; el contador vive en memoria de un proceso y se pierde al reiniciar |
| `DATABASE_URL` | Solo en ejecución local | Ver `app/core/config.py` | URL de la base; en Compose se construye con `POSTGRES_*` apuntando al host `db` |
| `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` | No | `bagtrack` | Credenciales del contenedor `db`; cámbialas fuera de desarrollo |
| `SMTP_HOST`, `SMTP_PORT` | No | `localhost`, `1025` | Servidor SMTP; en Compose son `mailhog` y `1025` y no se leen de `.env` |
| `SMTP_FROM` | No | `no-reply@bagtrack.local` | Remitente de las notificaciones |

ADR-0004 nombra las variables `MAIL_HOST` y `MAIL_PORT`; la configuración y el envío usan `SMTP_HOST` y `SMTP_PORT` (nombres de `app/core/config.py`). Si la contraseña de PostgreSQL contiene caracteres reservados de URL, debe codificarse como porcentaje o evitarse.

Exposición de puertos: `db` (5432) y `mailhog` (1025 y 8025) se publican solo en `127.0.0.1`. El servicio `app` publica el 8001 en `0.0.0.0` (el contenedor escucha en el 8000) para que el servidor sea accesible desde la red; restringe el acceso con el cortafuegos del servidor (por ejemplo, `ufw`) o un proxy inverso con TLS. La aplicación no incluye TLS ni limitación de intentos de inicio de sesión (riesgo aceptado en ADR-0002; mejora futura en el issue #59).

## Pruebas y calidad

```bash
ruff check . && ruff format --check .  # lint y formato
bandit -r app                          # seguridad
pytest --cov=app --cov-report=term-missing   # 490 pruebas con cobertura
```

Las pruebas usan SQLite en memoria; no requieren PostgreSQL ni Docker. Si Node.js está instalado, `pytest` ejecuta además las pruebas de las funciones puras de JavaScript (`tests/js/helpers.test.mjs`); sin Node se omiten. Los criterios de aceptación CA-01 a CA-10 tienen pruebas con su identificador en el nombre y una prueba (`tests/test_ca_traceability.py`) verifica que la tabla de trazabilidad coincida con el código; otra (`tests/test_openapi_contract.py`) compara el OpenAPI real con `docs/specs/api.md`. Resultados medidos, rendimiento y límites en `docs/quality-report.md`.

### Integración continua

El workflow `.github/workflows/ci.yml` se ejecuta en cada `push` y en cada Pull Request hacia `develop` y `main`, con permisos mínimos (`contents: read`) y sin secretos del repositorio. En un único job (Python 3.12 con caché de `pip` y Node.js 20) ejecuta en orden:

1. `ruff check .` y `ruff format --check .`.
2. `bandit -r app`.
3. `pytest --cov=app --cov-report=term-missing --cov-fail-under=80`, que incluye las pruebas de JavaScript.
4. `alembic upgrade head` sobre SQLite como prueba de humo de las migraciones.

Los únicos valores de entorno son un `JWT_SECRET` y un `ID_HASH_KEY` ficticios, distintos entre sí y de 40 o más caracteres, válidos solo para CI. Para reproducir el pipeline en local, ejecuta los mismos comandos.

## Datos simulados (seed, RF-11)

`python -m app.seed` carga datos de demostración en la base configurada en `DATABASE_URL` (aplicar antes `alembic upgrade head`). Funciona en SQLite y en PostgreSQL.

```bash
python -m app.seed            # carga los datos; ejecutarlo de nuevo no duplica nada
python -m app.seed --reset    # elimina las maletas del seed (con eventos, reclamos y notificaciones) y las vuelve a cargar con fechas nuevas
```

Contenido: 3 usuarios del personal (1 `supervisor`, 2 `agent`), 10 vuelos (el prefijo del número identifica a la aerolínea: CM, AV, IB, AA, DL, UA), 21 tickets de demostración (13 con correo y 8 sin él; la cédula se guarda solo como HMAC-SHA256 con `ID_HASH_KEY`), 36 maletas en los seis estados vinculadas a los tickets, con eventos que tienen ubicación y forman una ruta (mostrador de registro, carga en la aeronave, sala de llegadas, banda o entrega), 15 reclamos de los tres tipos y los cuatro estados (cinco atrasados, con más de 48 horas sin resolverse) y 95 notificaciones, marcadas como enviadas solo si el ticket tiene correo (el seed no envía SMTP). El comando imprime al final los códigos y las cédulas de demostración. Con `--reset` se conservan los usuarios, vuelos y tickets existentes y los datos que no pertenecen al seed.

Las rutas respetan BR-03: un mismo estado no se repite, de modo que el control de seguridad y la carga en la aeronave se reflejan en la ubicación y la nota del evento `en_transito`.

Credenciales de demostración (solo para desarrollo y pruebas; la contraseña es pública, se guarda con hash bcrypt y no debe usarse en ningún entorno real; está definida en la constante `DEMO_PASSWORD` de `app/seed.py`):

| Rol | Correo | Contraseña |
|---|---|---|
| `supervisor` | `supervisor@example.com` | `Demo12345` |
| `agent` | `agent1@example.com`, `agent2@example.com` | `Demo12345` |

Tickets de demostración. SON DATOS PÚBLICOS Y FICTICIOS, solo para desarrollo y pruebas: los códigos y los documentos de identidad están en este archivo y en `TICKETS` de `app/seed.py`, no pertenecen a ninguna persona y no deben usarse con datos reales. La consulta normaliza mayúsculas, espacios y guiones (`q4k 7mz` y `pa 123 4567` también sirven).

| Código de compra | Número de pasaporte | Pasajero | Qué verás |
|---|---|---|---|
| `Q4K7MZ` | `PA1234567` | Ana Pérez | Vuelo CM101 que sale en cuatro horas: `BT-900001` registrada y `BT-900002` cargada en la aeronave (en tránsito). Con correo; es el ticket de la prueba de humo |
| `R5N8PA` | `PB2345678` | Luis Chen | `BT-900003` retrasada con un reclamo abierto de 72 horas (atrasado). Con correo |
| `S6T9QB` | `PC3456789` | Marta Gómez | `BT-900004` retrasada con un reclamo en revisión de 60 horas (atrasado). Sin correo |
| `T7V2RC` | `PD4567890` | Carlos Ruiz | `BT-900005` llegada y `BT-900006` entregada con un reclamo por daño rechazado. Con correo |
| `U8W3SD` | `PE5678901` | Diana Castillo | `BT-900007` entregada con un reclamo por daño resuelto. Sin correo |
| `V9X4TE` | `PF6789012` | Omar Vargas | `BT-900008` extraviada con un reclamo abierto reciente (5 horas). Con correo |
| `W2Y5UF` | `PG7890123` | Elena Quintero | `BT-900009` en tránsito, sin reclamos. Sin correo |
| `X3Z6VG` | `PH8901234` | Pedro Samaniego | `BT-900010` llegada a la sala de llegadas, sin reclamos. Con correo |
| `Y4A7WH` | `PJ9012345` | Sofía Mendoza | Sin maletas registradas. Sin correo |
| `Z5B8XJ` | `PK0123456` | Kevin Lee | `BT-900011` extraviada y recuperada (llegada), con un reclamo resuelto. Con correo |
| `MAL3TA` | `PM3000003` | Valeria Moreno | Ticket de demostración completo, sin reclamos, con tres maletas del vuelo CM707 (PTY a MAD) en tres fases, cada una con su ruta completa: `BT-910001` entregada (registro, carga, llegada a la banda y entrega), `BT-910002` llegada y disponible en la banda (se puede reportar un daño) y `BT-910003` retrasada (se puede presentar un reclamo). Con correo |

Pasajeros adicionales de demostración (issue #98). Son diez pasajeros ficticios cuyo número de maletas, de 1 a 3, sale de `random.Random` con una semilla fija (`RANDOM_PLAN_SEED` en `app/seed.py`): el plan es siempre el mismo, por lo que el seed sigue siendo idempotente y las pruebas son estables. Las etiquetas usan el rango `BT-92xxxx`. Cada pasajero se identifica con el número de vuelo, su pasaporte y la fecha del vuelo; la salida de cada vuelo es relativa al momento en que se carga el seed (por ejemplo, "100 h antes" es unos cuatro días antes de la carga). Los vuelos `CM810`, `AV911` y `CM120` son nuevos; el resto ya existía. Datos solo para demostración: no los uses fuera de un entorno de desarrollo o de demostración.

| Código de compra | Pasaporte | Pasajero | Vuelo y fecha | Maletas | Reclamos |
|---|---|---|---|---|---|
| `K3W8RN` | `PN4501234` | Rogelio Batista | `AA404`, 100 h antes | 2: `BT-920101` retrasada, `BT-920102` llegada | `BT-920101`: retraso abierto de 88 h (atrasado) |
| `M7P4TC` | `PR5502345` | Camila Vergara | `UA606`, 90 h antes | 2: `BT-920201` extraviada, `BT-920202` retrasada | `BT-920201`: extravío en revisión de 76 h (atrasado). Sin correo |
| `N2Q9VD` | `PS6603456` | Gabriel Arosemena | `CM810`, 30 h antes | 2: `BT-920301` entregada, `BT-920302` llegada | `BT-920301`: daño resuelto; `BT-920302`: daño abierto reciente |
| `P8R3WF` | `PT7704567` | Isabel Cedeño | `DL505`, 100 h antes | 1: `BT-920401` entregada | `BT-920401`: daño rechazado |
| `R4S6XG` | `PU8805678` | Andrés Villalobos | `AV911`, 52 h antes | 1: `BT-920501` llegada | Ninguno. Sin correo |
| `T9V2YH` | `PV9906789` | Mariela Tejada | `CM101`, sale en 4 h | 3: `BT-920601` y `BT-920602` registradas, `BT-920603` en tránsito | Ninguno |
| `V3W5ZK` | `PW1107890` | Javier Domínguez | `CM101`, sale en 4 h | 3: `BT-920701` y `BT-920703` en tránsito, `BT-920702` registrada | Ninguno. Sin correo |
| `W6X8AM` | `PX2208901` | Natalia Barrios | `CM120`, 8 h antes | 2: `BT-920801` retrasada, `BT-920802` llegada | `BT-920801`: retraso resuelto |
| `X2Y4BN` | `PY3309012` | Ricardo Salazar | `AV202`, 110 h antes | 3: `BT-920901` extraviada y recuperada (llegada), `BT-920902` entregada, `BT-920903` retrasada | `BT-920901`: extravío resuelto; `BT-920903`: retraso rechazado. Sin correo |
| `Y5Z7CP` | `PZ4410123` | Lucía Herrera | `IB303`, 118 h antes | 3: `BT-921001` entregada, `BT-921002` llegada, `BT-921003` extraviada | `BT-921002`: daño abierto de 110 h (atrasado) |

Los pasajeros adicionales suman 22 maletas y 9 reclamos. Los reclamos respetan BR-05 (el tipo encaja con el estado de la maleta al crearse), BR-06 (como máximo un reclamo abierto por maleta) y BR-07 (los reclamos resueltos o rechazados llevan comentario del personal). El comando imprime al final el código, el pasaporte, el vuelo y el número de maletas de cada ticket.

Un documento incorrecto y un código inexistente devuelven exactamente la misma respuesta 404 (BR-11), y tras demasiados fallos desde una misma IP o sobre un mismo código la consulta responde 429 durante 15 minutos (BR-12).

### Probar el flujo «Perdí mi maleta» (`/lost-bag`, ADR-0010)

Este flujo identifica al pasajero con número de vuelo, pasaporte y fecha del vuelo, sin el ID de compra. Con el servidor en marcha y el seed cargado:

1. Abre http://localhost:8001/ y pulsa "Perdí mi maleta" (o entra directamente a `/lost-bag`).
2. Escribe el pasajero de demostración Valeria Moreno: número de vuelo `CM707` (también sirve `cm 707`), número de pasaporte `PM3000003` (también `pm-3000003`) y la fecha del vuelo según la regla de abajo.
3. La plataforma responde "Encontramos 3 maletas registradas a tu nombre": `BT-910001` entregada, `BT-910002` llegada y `BT-910003` retrasada. En la maleta retrasada elige "Retrasada" y pulsa "Crear reclamo"; escribe una descripción y envía. Terminas en el detalle del reclamo (`/track/claims/view`), con su número y estado. En la maleta llegada o entregada solo se ofrece "Dañada". Con "Terminar consulta" cierras la consulta.

Regla de la fecha. La fecha es el día de salida del vuelo en hora de Panamá (UTC-5), no la hora de tu navegador. El seed fija la salida de `CM707` 14 horas antes del momento en que se carga (redondeada a la hora, en UTC), de modo que la fecha depende de cuándo cargaste el seed. Ejemplo real: con el seed cargado el 2026-12-15 a las 04:17 UTC, la salida quedó el 2026-12-14 a las 14:00 UTC, es decir, las 09:00 en Panamá, y la fecha que se escribe es `2026-12-14`. Si no estás seguro, consulta primero con el ID de compra `MAL3TA` y el pasaporte `PM3000003` en la portada y lee "Salida" en `/track`; usa el día que aparece allí si tu navegador está en hora de Panamá, o réstale cinco horas a la hora UTC si no. Un vuelo de demostración que sale en el futuro, como `CM101` (pasajeros `Q4K7MZ`, `W2Y5UF`, `T9V2YH` y `V3W5ZK`), se busca con el día de su salida en Panamá. Los pasajeros que comparten vuelo y fecha se distinguen por su pasaporte.

Con datos incorrectos (pasaporte, vuelo o fecha) la respuesta es el mismo 404, y tras 5 fallos sobre el mismo vuelo y fecha, o 10 desde la misma IP, la consulta se bloquea 15 minutos (429). El bloqueo por vuelo no impide consultar con el ID de compra.

## Interfaz web

Aviso (ADR-0009): el portal público ya no tiene inicio de sesión ni registro; el pasajero consulta con el código de compra y su documento de identidad, cédula o pasaporte (issue #85). El portal de administración sigue con las pantallas de la versión 1.1.0 y conserva dos desajustes con la API nueva (el formulario de registrar maleta y el contador de notificaciones sin leer) que corrige el issue #86.

La interfaz es HTML y JavaScript sin frameworks, servida por FastAPI (ADR-0005; diseño en `docs/design/ux-flows.md`). Son dos portales dentro de la misma aplicación (ADR-0008): el portal público para pasajeros, sin cuentas, y el portal de administración para agentes y supervisores, que es el único con inicio de sesión (`/admin/login`). Cada uno tiene su propia apariencia; el portal de administración usa el encabezado oscuro "BagTrack Administración" con la insignia del rol.

| Portal | Entrada | Acceso | Pantalla de inicio | Datos de demostración |
|---|---|---|---|---|
| Público | `/` (formulario de consulta) | código de compra y número de pasaporte, sin cuenta | `/track` | `Q4K7MZ` y `PA1234567` |
| Público | `/lost-bag` ("Perdí mi maleta") | número de vuelo, número de pasaporte y fecha del vuelo, sin cuenta | `/lost-bag` (maletas y reclamo) | `CM707`, `PM3000003` y la fecha de salida (ver "Probar el flujo «Perdí mi maleta»") |
| Administración | `/admin` y `/admin/login` | `agent` | `/admin/bags` | `agent1@example.com` |
| Administración | `/admin` y `/admin/login` | `supervisor` | `/admin/dashboard` | `supervisor@example.com` |

La contraseña del personal de demostración y los tickets están en la sección de datos simulados. El formulario de `/admin/login` solo guarda sesiones de personal. Ninguna página pública enlaza ni menciona la administración. Las páginas `/track*` sin consulta abierta llevan a `/`; `/admin` sin sesión lleva a `/admin/login`; al terminar la consulta o al vencer (401, 30 minutos) se vuelve a `/` con un aviso, y al cerrar la sesión del personal se vuelve a `/admin/login`.

Límite honesto: esta separación es de interfaz. Los guardas de página se ejecutan en el navegador y cualquiera puede abrir un cascarón HTML; lo que protege los datos es la API, que valida el JWT y el rol en cada endpoint (ADR-0002). El contrato de la API no cambió.

- Portal público (sin inicio de sesión): portada con el formulario de consulta (`/`); resumen de la compra con vuelo y maletas (`/track`); ruta de una maleta con explicación de su estado y acceso al reclamo cuando corresponde (`/track/bag?id=<id>`); nuevo reclamo (`/track/claims/new?bag_id=<id>`); reclamos de la compra (`/track/claims`) y detalle de un reclamo (`/track/claims/view?id=<id>`).
  - Entrada tolerante: el código de compra y el documento de identidad (cédula o pasaporte) se aceptan con mayúsculas o minúsculas, con o sin espacios y guiones (`q4k 7mz` y `pa 123 4567`); el cliente normaliza igual que el servidor, que sigue siendo quien decide.
  - Mensajes: 404 uniforme ("No encontramos una compra con ese ID de compra y ese número de pasaporte"), 429 con los minutos de espera y una cuenta regresiva a partir de `Retry-After` (el botón queda deshabilitado), 422 por campo, error de red y consulta vencida.
  - Privacidad: en `sessionStorage` solo quedan el token de consulta (`bagtrack_ticket_token`) y el resumen del ticket (`bagtrack_ticket`); el documento se borra del formulario tras enviarlo y nunca viaja en la URL. "Terminar consulta" borra ambos datos.
- Portal de administración, personal (`agent` y `supervisor`): maletas con búsqueda por etiqueta exacta y estado (`/admin/bags`), registrar maleta (`/admin/bags/new`), detalle de maleta con cambio de estado, ubicación y nota (`/admin/bags/view?id=<id>`), reclamos con filtros por estado y tipo (`/admin/claims`), detalle de reclamo con cambio de estado y comentario (`/admin/claims/view?id=<id>`) y notificaciones (`/admin/notifications`). Los selectores solo ofrecen las transiciones permitidas; el servidor sigue validando.
- Supervisor (`/admin/dashboard`, RF-10): reclamos abiertos y atrasados, total de maletas, distribución de maletas y reclamos por estado y tabla de reclamos atrasados enlazada a su detalle. Un agente que abre la ruta recibe el mensaje de acceso denegado (403 de la API); un pasajero es redirigido a `/`.
- URLs anteriores: `/staff/*` y `/supervisor/dashboard` redirigen con 308 a su equivalente en `/admin/*`, conservando la cadena de consulta. Las pantallas de cuentas de pasajero (`/login`, `/register`, `/notifications` y `/passenger/*`) ya no existen y responden 308 a `/` sin cadena de consulta, porque sus identificadores no sirven sin una consulta.

Notas técnicas:

- Los archivos estáticos están en `app/static/` (`/static/...`); las páginas HTML son cascarones sin datos, servidos por `app/routers/pages.py` y excluidos del esquema OpenAPI. Los datos llegan solo desde `/api/v1`.
- Los tokens se guardan en `sessionStorage` (la sesión termina al cerrar la pestaña): el del personal con `bagtrack_token` y el de consulta con `bagtrack_ticket_token`; `api.js` elige uno según `data-portal`. Un 401 limpia la sesión de su portal y vuelve al inicio de sesión del personal o a la portada con el aviso de consulta vencida.
- Todo texto que viene de la API se inserta con `textContent`; una prueba impide patrones de inyección de HTML en los módulos JavaScript.
- No hay navegador automatizado en las pruebas: la verificación visual es manual y no se registró una revisión visual y de teclado completa.

## Endpoints disponibles

Prefijo `/api/v1`. Contrato completo en `docs/specs/api.md`; la documentación interactiva está en `/docs`.

| Endpoint | Descripción |
|---|---|
| `POST /tracking/lookup` | Público: verifica código de compra y documento de identidad y devuelve un token de consulta de 30 minutos, el resumen del ticket y sus maletas; 404 uniforme y 429 con `Retry-After` tras demasiados fallos (RF-04) |
| `POST /tracking/lookup-by-flight` | Público: alternativa sin ID de compra; verifica número de vuelo, pasaporte y fecha de salida (hora de Panamá) y devuelve el mismo token y respuesta; mismo 404 uniforme y 429 por IP y por vuelo y fecha (RF-04, ADR-0010) |
| `GET /tracking/ticket`, `GET /tracking/bags`, `GET /tracking/bags/{id}` | Con token de consulta: resumen, maletas del ticket y detalle con la ruta (RF-04) |
| `POST /tracking/claims`, `GET /tracking/claims`, `GET /tracking/claims/{id}` | Con token de consulta: crear y consultar reclamos del ticket (RF-05, RF-06) |
| `POST /auth/login` | Inicia sesión del personal (agent, supervisor) y devuelve un JWT con `typ = "staff"` (RF-01) |
| `GET /tickets/{code}` | Muestra un ticket por su código de compra (agent, supervisor; RF-02) |
| `POST /bags` | Registra una maleta por `ticket_code` (agent, supervisor; RF-02) |
| `POST /bags/{id}/events` | Cambia el estado de una maleta y notifica al ticket (agent, supervisor; RF-03) |
| `GET /bags` | Lista todas las maletas con filtros `status`, `tag_code`, `ticket_code` y paginación (agent, supervisor; RF-04) |
| `GET /bags/{id}` | Detalle de una maleta (agent, supervisor; RF-04) |
| `GET /bags/{id}/events` | Historial de estados en orden cronológico (RF-04) |
| `GET /claims` | Lista reclamos con filtros opcionales `status` y `type` y paginación (agent, supervisor; RF-07) |
| `GET /claims/{id}` | Detalle de un reclamo (agent, supervisor; RF-07) |
| `PATCH /claims/{id}/status` | Cambia el estado de un reclamo con comentario (obligatorio en `resuelto` y `rechazado`) y notifica al ticket (agent, supervisor; RF-08) |
| `GET /notifications` | Bandeja de notificaciones de todos los tickets, de la más reciente a la más antigua, con filtro `ticket_code` y paginación (agent, supervisor; RF-09) |
| `GET /dashboard` | Panel del supervisor: totales por estado, reclamos abiertos y atrasados; 403 para `agent` (RF-10) |

## Cómo trabajan los roles de agentes

El proyecto usa nueve subagentes de Claude Code definidos en `.claude/agents/`. El director (autor del proyecto) decide cuándo interviene cada uno y aprueba cada fase; en este proyecto delegó las aprobaciones y autorizó la ejecución continua de las fases 2 a 8 el 2026-12-05 (ver la retrospectiva en `docs/ai-log.md`).

| Agente | Fase del ciclo | Aportes en este repositorio |
|---|---|---|
| `product-analyst` | Descubrimiento y backlog | `docs/specs/` (outcome, reglas de negocio, criterios de aceptación) y los issues del backlog (PR #33) |
| `architect` | Arquitectura | Diagrama original, ADR-0001 a ADR-0007, modelo de datos y especificación de la API (PR #34, #35 y #36) |
| `ux-designer` | UX/UI | `docs/design/ux-flows.md` con pantallas y wireframes (PR #50) |
| `backend-dev` | Desarrollo | API, modelos, migraciones, reglas de negocio, notificaciones, panel y seed (PR #37 a #49) y remediación de la revisión (PR #60) |
| `frontend-dev` | Desarrollo | Pantallas de pasajero, personal y supervisor (PR #51, #52 y #53) |
| `qa-engineer` | Testing | Trazabilidad de criterios de aceptación, contrato OpenAPI, rendimiento e informe de calidad (PR #61) |
| `code-reviewer` | Code review | Revisión de código de la Fase 6, publicada como comentario del issue #26 |
| `devops` | Despliegue | Fase 0, MailHog (PR #42), CI (PR #54), Dockerfile y Compose (PR #62), despliegue y prueba de humo (PR #63) |
| `docs-writer` | Feedback y mejoras | README, CHANGELOG, AI Log, retrospectiva y presentación (Fase 8) |

Los tres skills de `.claude/skills/` (`pr-checklist`, `conventional-commits` y `ai-log-entry`) guían la lista de verificación de los PR, el formato de commits y las entradas del AI Log. `.mcp.json` configura el servidor MCP de GitHub sin ningún token; para usarlo, define la variable de entorno antes de iniciar Claude Code (`export GITHUB_PERSONAL_ACCESS_TOKEN="<tu token>"`) y nunca guardes el token en el repositorio. En la práctica, las operaciones de GitHub de este proyecto se ejecutaron con `git` y `gh`; el uso del servidor MCP no quedó verificado (ver `docs/specs/temas-aplicados.md`).

## Flujo de trabajo

1. Cada tarea tiene un issue, con etiquetas de fase, prioridad, tipo y agente.
2. Se crea una rama `feat/<n>-nombre` desde `develop`; nada se confirma directamente en `main` ni en `develop`.
3. Los commits siguen conventional commits con el issue: `tipo(alcance): descripción (#issue)`. Después de una línea en blanco llevan `Authored-by: agent:<rol>` o `Authored-by: human` y, si los hizo un agente, `Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>`.
4. Se abre un Pull Request hacia `develop` con la plantilla de `.github/pull_request_template.md`; el CI debe pasar.
5. Revisión del `code-reviewer` y aprobación del director; el PR se integra con `gh pr merge --merge`.
6. Cada intervención relevante se registra en `docs/ai-log.md`.

Los commits de agentes comparten el mismo nombre de autor de Git; el rol que redactó cada cambio se identifica por el trailer `Authored-by`.

## Estructura del repositorio

```
/
├── README.md, CHANGELOG.md, CLAUDE.md
├── Dockerfile, docker-compose.yml, docker/entrypoint.sh
├── .claude/agents/ y skills/         # nueve subagentes y tres skills
├── .github/                          # CI (workflows/ci.yml), plantillas de PR e issues
├── app/                              # core, models, repositories, services, routers, schemas, static, seed.py
├── migrations/                       # Alembic
├── tests/                            # pruebas unitarias, de integración, de contrato y de JavaScript (tests/js)
├── scripts/smoke_test.py             # prueba de humo del despliegue
├── TEMAS/                            # materiales de los laboratorios del curso
└── docs/
    ├── ai-log.md                     # AI Development Log y retrospectiva
    ├── closing-checklist.md          # entregables del profesor con evidencia y pendientes
    ├── deployment.md, quality-report.md, future-improvements.md
    ├── architecture/                 # diagramas original y final (.drawio) y vistas Mermaid
    ├── adr/                          # decisiones de arquitectura (ADR-0001 a ADR-0007)
    ├── design/ux-flows.md            # flujos y wireframes
    ├── presentation/                 # guion, láminas y preguntas de la presentación
    └── specs/                        # PRD, outcome, business-rules, acceptance-criteria, api, data-model, temas-aplicados
```

## Documentación

- `docs/specs/PRD.md`: requisitos del producto y plan por fases (fuente de verdad).
- `CLAUDE.md`: reglas del proyecto, stack y comandos para los agentes.
- `docs/specs/`: `outcome.md`, `business-rules.md`, `acceptance-criteria.md`, `api.md`, `data-model.md` y `temas-aplicados.md`.
- `docs/architecture/README.md`: arquitectura original y final con diagramas.
- `docs/adr/README.md`: índice de decisiones de arquitectura.
- `docs/quality-report.md`: resultados de calidad, cobertura y rendimiento.
- `docs/deployment.md`: despliegue en Ubuntu, prueba de humo y operación.
- `docs/ai-log.md`: registro de interacciones con IA y retrospectiva.
- `docs/closing-checklist.md`: entregables del profesor con su evidencia y lo que falta.
- `docs/future-improvements.md`: mejoras futuras documentadas como issues.
- `docs/presentation/`: guion, láminas y preguntas probables de la presentación.

## Mejoras futuras

Quedaron fuera del MVP y registradas como issues: marcar notificaciones como leídas (#55), cabeceras de seguridad y CSP (#56), pruebas de concurrencia en PostgreSQL (#57), límite del panel (#58) y limitación de intentos de inicio de sesión (#59). Las tres priorizadas (#55, #57 y #59), con su justificación, están en `docs/future-improvements.md`.
