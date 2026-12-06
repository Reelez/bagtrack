# Guion de la presentación de BagTrack

Formato exigido por el PRD (secciones 1 y 13): máximo 4 minutos, máximo 5 láminas y una demo corta. Este guion reparte los 4 minutos entre las 5 láminas y la demo; el PRD no aclara si la demo cuenta dentro de los 4 minutos, por lo que se planifica el caso más estricto (todo en 4:00). Confirmar el criterio con el profesor (ver `entrega.md`).

Láminas: `docs/presentation/slides.md`. Preguntas probables: `docs/presentation/preguntas.md`.

## Cifras que se citan (verificadas el 2026-12-05)

| Cifra | Valor | Fuente |
|---|---|---|
| Pull Requests integrados antes del cierre | 27 | `gh pr list --state merged` |
| Issues | 36 (28 cerrados antes del cierre) | `gh issue list --state all` |
| Pruebas automatizadas | 490, todas aprobadas | `pytest` |
| Cobertura de `app/` | 99,66 % | `pytest --cov=app` |
| Agentes y skills | 9 subagentes, 3 skills | `.claude/agents/`, `.claude/skills/` |
| Commits sin contar fusiones | 61, todos con `Authored-by: agent:<rol>` | `git log --no-merges` |
| Decisiones de arquitectura | 7 ADR | `docs/adr/` |
| Despliegue | Docker Compose en Ubuntu 24.04 bajo WSL 2; prueba de humo 12 de 12 | `docs/deployment.md` |
| Entradas del AI Log antes del cierre | 15 (más 3 de esta fase) | `docs/ai-log.md` |

Repetir `gh pr list`, `pytest` y `git log` justo antes de presentar: si el repositorio cambia, las cifras cambian (por ejemplo, los PR de la Fase 8 se suman a los 27).

## Guion con tiempos

Tiempo estimado por conteo de palabras a unas 140 por minuto, no con cronómetro: 326 palabras para las cinco láminas (unos 2:20) y 72 palabras de narración de la demo, que además incluye acciones en pantalla (1:30). Total estimado: unos 3:50, con 10 segundos de margen para transiciones. Ensayar con cronómetro antes del día.

### Lámina 1. Problema y resultado esperado (0:00 a 0:30)

> BagTrack resuelve un problema concreto: cuando una maleta se retrasa o se pierde, el pasajero no sabe dónde está ni cómo reclamarla, y el personal no tiene un lugar único para ver los casos. Queríamos que el pasajero consulte su maleta en menos de un minuto, presente un reclamo en menos de tres y reciba una notificación, y que el supervisor vea en un solo panel los reclamos abiertos y los atrasados.

### Lámina 2. Arquitectura original y final (0:30 a 1:00)

> La arquitectura original ya era en capas: routers, servicios con las reglas de negocio, repositorios, PostgreSQL y MailHog para el correo simulado. La final conserva esa estructura y suma lo que el proyecto fue exigiendo: páginas estáticas en lugar de plantillas, un servicio de notificaciones que envía el correo después de confirmar la transacción, validación del secreto JWT, contenedores con migraciones automáticas e integración continua.

### Lámina 3. Agentes y ciclo de desarrollo (1:00 a 1:30)

> El desarrollo lo hicieron nueve agentes de Claude Code, uno por rol del ciclo: producto, arquitectura, UX, backend, frontend, QA, revisión de código, DevOps y documentación. Yo definí el PRD y las reglas y delegué las aprobaciones. Cada agente trabaja sobre un issue, en su rama y con su pull request, y cada commit indica el rol que lo escribió.

### Lámina 4. Cuatro elementos de entrega y AI Log (1:30 a 2:05)

> Entrego cuatro elementos verificables. Primero, 27 pull requests integrados, cada uno con su issue. Segundo, 490 pruebas con 99,66 % de cobertura. Tercero, integración continua con ruff, bandit y cobertura mínima del 80 %. Cuarto, especificaciones: PRD, reglas de negocio, criterios de aceptación y contrato de la API, comprobados por pruebas. A eso se suma el AI Log, con una entrada por intervención relevante y una retrospectiva honesta.

### Lámina 5. Aprendizajes (2:05 a 2:30)

> Aprendimos tres cosas. Las especificaciones verificables evitan contradicciones entre agentes. Con 488 pruebas en verde y más del 99 % de cobertura, un error que solo ocurre en PostgreSQL pasó inadvertido hasta la prueba de humo del despliegue. Y delegar aprobaciones acelera, pero la revisión de código debió ser por pull request y no una sola al final. Ahora la demo.

### Demo (2:30 a 4:00)

Narración mientras se ejecutan los pasos del plan de la sección siguiente:

> Entro como pasajera. Veo mis maletas y el historial de la que está retrasada. Presento un reclamo en pocos clics. Ahora entro como agente: veo el reclamo y lo paso a en revisión con un comentario. Cada cambio de estado crea exactamente una notificación, y aquí está el correo, recibido en MailHog. Por último, entro como supervisor: el panel muestra los reclamos abiertos y los atrasados, incluido el que acabamos de crear.

## Plan de demo (1 minuto 30 segundos)

### Preparación (antes de presentar, no cuenta en el tiempo)

1. Levantar la pila: `docker compose up -d`, esperar a que `app` y `db` estén `healthy`.
2. Recargar los datos con fechas nuevas: `docker compose exec app python -m app.seed --reset`.
3. Dejar en `retrasado` la maleta `BT-900002` de Ana, que el seed deja en `en_transito`: entrar como `agent1@example.com` en una ventana aparte, abrir `/admin/bags` (iniciar sesión en `/admin/login`), buscar `BT-900002` y cambiar su estado a `retrasado` (ubicación "PTY sorting hall"). Es necesario porque un reclamo exige maleta retrasada o extraviada (BR-05) y las maletas retrasadas de Ana (`BT-900013`) ya tienen un reclamo abierto (BR-06).
4. Abrir cuatro pestañas o perfiles: pasajera, agente, MailHog (`http://localhost:8025`) y supervisor. Contraseña de todos los usuarios de demostración: `Demo12345`.
5. Respaldo: tener una captura de cada pantalla y la salida de `python3 scripts/smoke_test.py` (12 de 12 pasos) por si la demo en vivo falla.

### Pasos

| # | Tiempo | Rol y usuario | Acción | Resultado esperado |
|---|---|---|---|---|
| 1 | 0:00 a 0:15 | Pasajera `ana@example.com` | Iniciar sesión en `/login` | Llega a `/passenger/bags` con sus maletas |
| 2 | 0:15 a 0:30 | Pasajera | Abrir `BT-900002` | Estado `retrasado` e historial de eventos |
| 3 | 0:30 a 0:50 | Pasajera | Presentar reclamo de tipo `retrasada` con una descripción breve | El reclamo queda `abierto` y aparece en `/passenger/claims` |
| 4 | 0:50 a 1:10 | Agente `agent1@example.com` | En `/admin/claims`, abrir el reclamo y pasarlo a `en_revision` con un comentario | Estado actualizado; el correo sale a MailHog |
| 5 | 1:10 a 1:20 | Cualquiera | Mostrar MailHog en `http://localhost:8025` | Correo dirigido a `ana@example.com` |
| 6 | 1:20 a 1:30 | Supervisor `supervisor@example.com` | Abrir `/admin/dashboard` | Reclamos abiertos, atrasados y distribución por estado |

Valores esperados del panel con el seed recién cargado y los pasos 1 a 4 hechos: 5 reclamos abiertos (4 del seed más el nuevo; `abierto` y `en_revision` cuentan como abiertos) y 2 atrasados (`BT-900004` y `BT-900005`). Son valores derivados del seed y de la salida de la prueba de humo (4 abiertos y 2 atrasados antes del reclamo nuevo); confirmarlos en el ensayo, porque no se ejecutó este recorrido exacto con navegador.

### Si algo falla

- La aplicación no responde: `docker compose ps` y `docker compose logs app`; como último recurso, mostrar la salida de la prueba de humo y las capturas.
- No llega el correo: confirmar que `mailhog` está activo; el cambio de estado no se revierte aunque el SMTP falle (queda registrado y `sent_at` en `NULL`), y se puede explicar así.
- El reclamo da 409 o 422: la maleta no está `retrasado` o ya tiene un reclamo abierto; recargar el seed con `--reset` y repetir la preparación.
