# PRD: BagTrack, seguimiento y reclamo de equipaje con agentes de IA

> **Cómo usar este documento:** guárdalo como `docs/specs/PRD.md` en la raíz del repo y dile al agente en la terminal: *"Lee docs/specs/PRD.md completo. Empieza por la Fase 0 y no avances de fase sin mi aprobación."*

---

## 0. Instrucciones para el agente (leer primero)

Eres el equipo de desarrollo de este proyecto. Yo soy el director: apruebo cada fase.

1. **Trabaja por fases** (sección 11). Al terminar una fase, resume lo hecho y espera mi aprobación.
2. **Nada va directo a `main`.** Cada tarea tiene un issue, una rama `feat/<n>-nombre` y un Pull Request.
3. **Commits identificables.** Formato `tipo(alcance): descripción (#issue)` y al final una línea `Authored-by: agent:<rol>` o `Authored-by: human`. Los commits hechos por ti llevan además el trailer `Co-Authored-By`.
4. **Escribe pruebas junto con el código.** Un PR sin pruebas no se considera terminado.
5. **Registra en `docs/ai-log.md`** cada interacción relevante (formato en la sección 9).
6. **No inventes alcance.** Si algo no está en este PRD, pregúntame o anótalo como issue futuro.
7. **Nunca** incluyas secretos en el repo. Usa `.env` y `.env.example`.
8. Si una decisión es ambigua, propón 2 opciones con ventajas y desventajas y espera mi respuesta.

---

## 1. Contexto

- **Curso:** Tópicos Especiales II (1GS-241), UTP, Facultad de Ingeniería de Sistemas Computacionales. Proyecto final individual.
- **Pregunta guía:** ¿Cómo podemos utilizar IA con multiagentes para acelerar el ciclo completo de desarrollo de software sin sacrificar calidad?
- **Tema elegido:** aplicación web de seguimiento y reclamo de equipaje para una aerolínea tipo Copa Airlines, desarrollada con agentes de IA en todo el ciclo de desarrollo. MVP con datos simulados, sin reservas y sin integración con sistemas reales.
- **Fecha límite:** entrega en MS Teams el **16 de diciembre a las 5:30 PM**. Presentación el mismo día, salón 3-320, 6:30 PM (máx. 4 minutos, máx. 5 láminas, con demo).

## 2. Problema y resultado esperado (Outcome)

**Problema:** cuando una maleta se retrasa o se pierde, el pasajero no sabe dónde está ni cómo reclamarla, y el personal no tiene un lugar único para ver todos los casos.

**Resultado esperado:**
- El pasajero consulta el estado de su equipaje en menos de 1 minuto, sin llamar a nadie.
- El pasajero presenta un reclamo en línea en menos de 3 minutos y recibe una notificación cuando cambia el estado.
- El supervisor ve en un solo panel los reclamos abiertos y los atrasados.

## 3. Usuarios y roles

| Rol | Qué necesita |
|---|---|
| `passenger` | Ver sus maletas, consultar estado e historial, crear y seguir reclamos, ver notificaciones |
| `agent` | Registrar maletas, actualizar estados, atender y resolver reclamos |
| `supervisor` | Todo lo del agente, más el panel con métricas y reclamos atrasados |

## 4. Alcance

**Incluye (MVP):**
- Autenticación con JWT y control de acceso por rol.
- Registro de equipaje y estados del trayecto con historial.
- Reclamos con ciclo de vida y seguimiento.
- Notificaciones por correo simuladas (MailHog) y guardadas en base de datos.
- Panel de supervisión.
- Datos simulados (seed), pruebas automatizadas, CI/CD y despliegue con Docker.

**No incluye:** reservas de vuelos, pagos o indemnizaciones, integración con sistemas reales de Copa Airlines, app móvil.

## 4.1 Mapa de temas a cubrir (para la rúbrica)

El profesor evalúa "temas aplicados del semestre". Usa los conceptos vistos en clase que encajen. **Antes de empezar, pregúntame la lista de temas y laboratorios del semestre** y mapéalos aquí en `docs/specs/temas-aplicados.md`. Cobertura mínima sugerida:

- Diseño de API REST y modelo de datos relacional
- Autenticación y autorización
- Pruebas unitarias e integración
- Control de versiones con ramas, issues y PRs
- CI/CD y contenedores
- Agentes, MCP, skills y markdowns de contexto
- Revisión de código y seguridad

## 5. Stack tecnológico

| Capa | Tecnología |
|---|---|
| Lenguaje | Python 3.12 |
| Backend | FastAPI + SQLAlchemy + Alembic |
| Base de datos | PostgreSQL (SQLite permitido solo en pruebas) |
| Frontend | HTML + JavaScript simple servido por FastAPI (Jinja2 o estático); sin frameworks pesados |
| Autenticación | JWT (`python-jose` o `pyjwt`), contraseñas con `passlib[bcrypt]` |
| Correo simulado | MailHog (SMTP en contenedor) |
| Pruebas | pytest, pytest-cov, httpx |
| Calidad | ruff (lint y formato), bandit (seguridad) |
| CI/CD | GitHub Actions |
| Despliegue | Docker Compose en servidor Ubuntu |

## 6. Requisitos funcionales

| ID | Requisito | Rol |
|---|---|---|
| RF-01 | Registrarse e iniciar sesión | todos |
| RF-02 | Registrar una maleta con código de etiqueta, vuelo, dueño y descripción | agent |
| RF-03 | Actualizar el estado de una maleta con ubicación y nota; queda en el historial | agent |
| RF-04 | Ver mis maletas y el historial de estados de cada una | passenger |
| RF-05 | Crear un reclamo sobre una de mis maletas (tipo: retrasada, extraviada, dañada) | passenger |
| RF-06 | Ver el estado de mis reclamos | passenger |
| RF-07 | Listar reclamos con filtros por estado y tipo | agent, supervisor |
| RF-08 | Cambiar el estado de un reclamo con comentario | agent |
| RF-09 | Generar una notificación (guardada y enviada por SMTP simulado) en cada cambio de estado de maleta o reclamo | sistema |
| RF-10 | Panel con totales por estado, reclamos abiertos y reclamos atrasados | supervisor |
| RF-11 | Cargar datos simulados con un comando | desarrollador |

## 7. Reglas de negocio

| ID | Regla |
|---|---|
| BR-01 | El código de etiqueta tiene formato `BT-` seguido de 6 dígitos y es único. |
| BR-02 | Estados de maleta: `registrado`, `en_transito`, `retrasado`, `llegado`, `entregado`, `extraviado`. |
| BR-03 | Transiciones válidas: `registrado→en_transito`; `en_transito→llegado\|retrasado\|extraviado`; `retrasado→llegado\|extraviado`; `llegado→entregado`; `extraviado→llegado`. `entregado` es final. Cualquier otra es rechazada con error 409. |
| BR-04 | Un pasajero solo ve y reclama sus propias maletas. |
| BR-05 | Solo se puede crear un reclamo si la maleta está en `retrasado` o `extraviado`, o si el tipo es `dañada` y la maleta está en `llegado` o `entregado`. |
| BR-06 | Solo puede haber un reclamo abierto por maleta. |
| BR-07 | Estados de reclamo: `abierto`, `en_revision`, `resuelto`, `rechazado`. `resuelto` y `rechazado` son finales y exigen comentario. |
| BR-08 | Un reclamo está **atrasado** si lleva más de 48 horas sin resolverse. |
| BR-09 | Cada cambio de estado de maleta o reclamo crea exactamente una notificación para el dueño. |
| BR-10 | Solo `agent` y `supervisor` pueden cambiar estados; `passenger` solo crea reclamos. |

## 8. Modelo de datos

```
users(id, name, email UNIQUE, password_hash, role, created_at)
flights(id, number, origin, destination, departure_at)
bags(id, tag_code UNIQUE, owner_id→users, flight_id→flights,
     description, weight_kg, status, created_at)
bag_events(id, bag_id→bags, status, location, note, created_by→users, created_at)
claims(id, bag_id→bags, claimant_id→users, type, description,
       status, resolution_note, created_at, resolved_at)
notifications(id, user_id→users, subject, body, related_bag_id, related_claim_id,
              sent_at, read_at)
```

Entrega el modelo como `docs/specs/data-model.md` con un diagrama entidad-relación en Mermaid, y migraciones con Alembic.

### API (prefijo `/api/v1`)

| Método y ruta | Descripción | Roles |
|---|---|---|
| `POST /auth/register`, `POST /auth/login` | Registro y login | público |
| `GET /bags`, `GET /bags/{id}` | Mis maletas (pasajero) o todas (agent/supervisor) | todos |
| `POST /bags` | Registrar maleta | agent |
| `POST /bags/{id}/events` | Cambiar estado | agent, supervisor |
| `GET /bags/{id}/events` | Historial | dueño, agent, supervisor |
| `POST /claims` | Crear reclamo | passenger |
| `GET /claims`, `GET /claims/{id}` | Listar y ver reclamos | todos (según rol) |
| `PATCH /claims/{id}/status` | Cambiar estado del reclamo | agent, supervisor |
| `GET /notifications` | Mis notificaciones | todos |
| `GET /dashboard` | Métricas | supervisor |

Documenta la API en `docs/specs/api.md` y valida contra el OpenAPI que genera FastAPI.

## 9. Criterios de aceptación

Escribe cada criterio como prueba automatizada y enlázala al RF o BR.

- **CA-01** Dado un pasajero con una maleta en `retrasado`, cuando crea un reclamo, entonces el reclamo queda `abierto` y se crea una notificación.
- **CA-02** Dado un pasajero con una maleta en `registrado`, cuando intenta crear un reclamo, entonces recibe error 422 (BR-05).
- **CA-03** Dada una maleta `entregado`, cuando un agente intenta cambiarla a `en_transito`, entonces recibe error 409 (BR-03).
- **CA-04** Dado un pasajero A, cuando consulta la maleta de un pasajero B, entonces recibe 404 o 403 (BR-04).
- **CA-05** Dado un reclamo abierto hace más de 48 horas, cuando el supervisor abre el panel, entonces aparece en "atrasados" (BR-08).
- **CA-06** Dado un reclamo, cuando un agente lo marca `resuelto` sin comentario, entonces recibe error 422 (BR-07).
- **CA-07** Cada cambio de estado produce exactamente una notificación (BR-09).
- **CA-08** Un `passenger` no puede acceder a `/dashboard` ni a `POST /bags` (BR-10).

**Requisitos no funcionales:** cobertura de pruebas mínima del 80% en servicios de negocio; ruff y bandit sin errores; respuestas de la API por debajo de 500 ms con los datos simulados; contraseñas nunca en texto plano.

## 10. Multiagentes (roles)

Implementa estos roles como subagentes de Claude Code en `.claude/agents/<rol>.md`, cada uno con su descripción, herramientas permitidas y reglas. Yo soy el director y decido cuándo interviene cada uno.

| Agente | Fase del ciclo | Responsabilidad |
|---|---|---|
| `product-analyst` | Idea, descubrimiento, requerimientos, backlog | Convierte este PRD en historias, issues con criterios de aceptación y prioridades |
| `architect` | Arquitectura | Mantiene el diagrama de arquitectura, el modelo de datos y las decisiones (ADR) |
| `ux-designer` | UX/UI | Propone pantallas y flujos simples en Markdown/ASCII o HTML estático |
| `backend-dev` | Desarrollo | Implementa API, modelos y reglas de negocio |
| `frontend-dev` | Desarrollo | Implementa las pantallas de pasajero, agente y supervisor |
| `qa-engineer` | Testing | Escribe pruebas unitarias e integración a partir de los criterios de aceptación |
| `code-reviewer` | Code review | Revisa cada PR: errores, seguridad, mantenibilidad; comenta en el PR |
| `devops` | Deployment | Dockerfile, docker-compose, GitHub Actions y despliegue |
| `docs-writer` | Feedback y mejoras | README, changelog, AI Development Log y retrospectiva |

### MCP, skills y markdowns
- **MCP:** conecta el **GitHub MCP** para que los agentes creen issues, ramas y PRs. Opcional: un MCP de PostgreSQL de solo lectura para inspeccionar datos.
- **Skills:** crea al menos 2 en `.claude/skills/`, por ejemplo `pr-checklist` (lista de verificación antes de abrir un PR) y `conventional-commits` (formato de commits con la marca humano/agente).
- **Markdowns de contexto:** `CLAUDE.md` en la raíz con las reglas del proyecto (resumen de la sección 0, stack y comandos útiles).

## 11. Plan por fases

Cada fase termina con PRs mergeados, pruebas en verde y una entrada en el AI Log. **Detente al final de cada fase.**

| Fase | Objetivo | Entregables |
|---|---|---|
| **0. Preparación** | Estructura del proyecto | Repo con ramas `main` y `develop`, `CLAUDE.md`, `.claude/agents/`, skills, MCP de GitHub, plantilla de PR e issues, `docs/` con carpetas vacías, `.env.example` |
| **1. Descubrimiento y backlog** | Requerimientos | `docs/specs/` (outcome, business-rules, acceptance-criteria), backlog como issues etiquetados por prioridad y fase, mapa de temas aplicados |
| **2. Arquitectura y datos** | Diseño | `docs/architecture/architecture.drawio` (versión original), `data-model.md`, `api.md`, ADRs en `docs/adr/` |
| **3. Núcleo backend** | Auth, maletas y estados | Modelos, migraciones, RF-01 a RF-04, BR-01 a BR-04, pruebas |
| **4. Reclamos y notificaciones** | Flujo de reclamos | RF-05 a RF-09, BR-05 a BR-10, MailHog, pruebas |
| **5. Frontend y panel** | Interfaz | Pantallas de pasajero, agente y supervisor, RF-10, seed (RF-11) |
| **6. Calidad y CI/CD** | Aseguramiento | GitHub Actions (ruff, bandit, pytest con cobertura), revisión de todos los PRs por `code-reviewer`, correcciones |
| **7. Despliegue** | Publicar | Dockerfile, docker-compose, despliegue en Ubuntu, prueba de humo |
| **8. Cierre** | Feedback y mejoras | README final, changelog, AI Log completo, diagrama final, guion y láminas de la presentación, 2 o 3 mejoras documentadas como issues futuros |

## 12. Entregables obligatorios del profesor (checklist)

Estructura objetivo del repo:

```
/
├── README.md
├── CHANGELOG.md                  # historial de cambios
├── CLAUDE.md
├── .claude/agents/ y skills/
├── app/                          # código
├── tests/                        # pruebas unitarias e integración
├── migrations/
├── docs/
│   ├── ai-log.md                 # AI Development Log
│   ├── architecture/             # diagrama original y final (.drawio + .png)
│   ├── specs/                    # PRD, outcome, architecture, business-rules,
│   │                             # api, acceptance-criteria, data-model, ai-log
│   └── adr/
├── .github/workflows/ci.yml
└── docker-compose.yml
```

- [ ] Repositorio Git con uso de ramas
- [ ] Issues
- [ ] Commits identificables (humano / agente)
- [ ] PRs (humano y/o agente)
- [ ] Pruebas automatizadas y pruebas unitarias
- [ ] Historial de cambios (`CHANGELOG.md`)
- [ ] Modelo de datos
- [ ] Diagrama de arquitectura final
- [ ] README (qué es, cómo instalar y ejecutar, cómo correr pruebas, roles de agentes)
- [ ] AI Development Log
- [ ] Specs (outcome, architecture, business-rules, api, acceptance-criteria, ai-log)

### Formato del AI Development Log (`docs/ai-log.md`)

Una entrada por interacción relevante:

```
## AAAA-MM-DD · Fase N · agente: <rol>
- Objetivo: qué le pedí
- Prompt/instrucción (resumen):
- Resultado: qué produjo (archivos, PR, issue)
- Revisión humana: qué corregí o rechacé y por qué
- Aprendizaje: qué funcionó o no con la IA
```

## 13. Presentación (referencia para la Fase 8)

Máx. 5 láminas y 4 minutos: (1) problema y outcome, (2) arquitectura original y final, (3) agentes y ciclo de desarrollo, (4) cuatro elementos de entrega (por ejemplo PRs, pruebas, CI, specs) más el AI Log, (5) aprendizajes. Luego, demo corta: login de pasajero, consulta de maleta, reclamo, cambio de estado por el agente, notificación y panel del supervisor.

## 14. Definición de terminado (DoD)

Una tarea está terminada cuando: tiene issue y PR enlazados, pruebas pasando en CI, revisión del `code-reviewer` y mía, documentación actualizada y entrada en el AI Log.

---

## Cambio de alcance 2026-12-06

Nota agregada por el agente `architect` (issue #81). El texto anterior de este PRD se conserva sin cambios como referencia histórica; donde contradiga esta nota, prevalece esta nota.

**Decisión del director (chat, 2026-12-06):**

- El portal público no tiene inicio de sesión ni registro. Se eliminan el rol `passenger`, el autorregistro y el inicio de sesión de pasajeros. El único inicio de sesión es el del personal (`agent`, `supervisor`) en el portal de administración.
- El pasajero consulta su equipaje con el código de compra de su ticket y su cédula. Esa identidad está vinculada al vuelo comprado y el resultado muestra el estado, el vuelo (número, origen y destino, salida) y la ruta de lugares por los que pasó cada maleta.
- La experiencia debe ser sencilla: entrada tolerante (mayúsculas, espacios y guiones) y mensajes claros en español.
- Un pasajero verificado, sin cuenta, puede presentar y seguir reclamos sobre las maletas de ese ticket.

**Cambios respecto de este PRD** (detalles por delegación en ADR-0009, sujetos a revisión del director):

| Sección | Antes | Ahora |
|---|---|---|
| 3. Usuarios y roles | `passenger`, `agent`, `supervisor` | `agent` y `supervisor` con cuenta; el pasajero es un actor sin cuenta que se verifica con código de compra y cédula |
| 4. Alcance | Autenticación JWT para todos | JWT para el personal y token de consulta de 30 minutos para el pasajero verificado; limitación de intentos en la consulta. Se agrega la entidad `tickets` como dato simulado de solo lectura; las reservas siguen fuera de alcance |
| 6. RF-01 | Registrarse e iniciar sesión (todos) | Iniciar sesión (solo personal); sin registro |
| 6. RF-02 | Maleta con código, vuelo, dueño y descripción | Maleta con código, código de compra y descripción; el vuelo y el pasajero salen del ticket |
| 6. RF-04 a RF-06 | "Mis maletas" y "mis reclamos" del pasajero con cuenta | Maletas, ruta y reclamos del ticket verificado |
| 7. Reglas | BR-04, BR-09 y BR-10 por usuario | BR-04, BR-05, BR-09 y BR-10 por ticket; nuevas BR-11 (verificación) y BR-12 (limitación de intentos), en `docs/specs/business-rules.md` |
| 8. Modelo de datos | `owner_id`, `claimant_id` y `user_id` apuntan a `users` | Nueva tabla `tickets`; `bags`, `claims` y `notifications` apuntan a `tickets`; se elimina `bags.flight_id` (`docs/specs/data-model.md`) |
| 8. API | `/auth/register`, lecturas del pasajero en `/bags`, `/claims` y `/notifications` | Sin `/auth/register`; consulta pública en `/tracking/*`; `GET /tickets/{code}` para el personal; `/notifications` como bandeja del personal (`docs/specs/api.md`, sección 10) |
| 9. Criterios | CA-01 a CA-08 con pasajero con cuenta | CA-01 a CA-10 redactados por ticket y nuevos CA-11 a CA-17 (`docs/specs/acceptance-criteria.md`) |
| 13. Demo | Login de pasajero, consulta y reclamo | Consulta con código de compra y cédula, ruta de la maleta y reclamo, sin login de pasajero |

Implementación: issues #82 a #88. Versión resultante: 2.0.0 (cambio incompatible; la migración vacía los datos operativos y se vuelve a cargar el seed).
