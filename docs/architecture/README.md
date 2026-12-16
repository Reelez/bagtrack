# Arquitectura de BagTrack

Este documento reúne la versión original de la arquitectura (Fase 2) y la versión final del sistema implementado y desplegado (Fase 8).

| Versión | Diagrama editable | Vista en Markdown |
|---|---|---|
| Original (Fase 2) | `docs/architecture/architecture.drawio` | Sección "Vista general (versión original)" |
| Final (Fase 8) | `docs/architecture/architecture-final.drawio` | Sección "Arquitectura final" |

- Los diagramas `.drawio` se abren con draw.io / diagrams.net.
- Exportaciones `.png`: `architecture.png` y `architecture-final.png`, generadas el 2026-12-15 con el CLI de draw.io (`draw.io.exe -x -f png -s 2 -b 10`) a partir de los `.drawio` sin modificarlos. Para regenerarlas tras un cambio, ejecutar el mismo comando sobre cada archivo.
- Decisiones: ver `docs/adr/README.md`.
## Vista general (versión original)

```mermaid
flowchart LR
    subgraph Cliente
        B["Navegador<br/>HTML + JavaScript simple<br/>(pasajero, agente, supervisor)"]
    end

    subgraph Compose["Docker Compose (servidor Ubuntu)"]
        subgraph App["Contenedor app: FastAPI (Python 3.12)"]
            FE["Frontend servido por FastAPI<br/>(Jinja2 / estáticos)"]
            R["Routers /api/v1<br/>auth, bags, claims, notifications, dashboard"]
            S["Servicios<br/>reglas de negocio BR-01..BR-10<br/>notificaciones"]
            RP["Repositorios<br/>SQLAlchemy + modelos ORM"]
            C["Núcleo<br/>config (.env), JWT, bcrypt, sesión BD"]
        end
        DB[("PostgreSQL")]
        MH["MailHog<br/>SMTP 1025 / web 8025"]
    end

    B -->|"HTTP (JSON + JWT)"| FE
    B -->|"HTTP (JSON + JWT)"| R
    R --> S
    S --> RP
    RP -->|SQL| DB
    S -->|"SMTP (notificaciones)"| MH
    C -.-> R
    C -.-> S
```

## Capas y responsabilidades

| Capa | Responsabilidad | No debe hacer |
|---|---|---|
| Routers | Validar entrada con Pydantic, resolver usuario y rol desde el JWT, delegar en servicios, traducir excepciones de dominio a códigos HTTP | Contener reglas de negocio ni consultar la base de datos |
| Servicios | Aplicar BR-01 a BR-10, orquestar transacciones, crear notificaciones y enviarlas por SMTP | Conocer FastAPI ni detalles HTTP |
| Repositorios | Consultas y persistencia con SQLAlchemy | Decidir reglas de negocio |
| Núcleo | Configuración por variables de entorno, hashing, emisión y verificación de JWT, sesión de base de datos | Depender de servicios |

Estructura de código prevista en `app/`: `routers/`, `services/`, `repositories/`, `models/`, `schemas/`, `core/`, `templates/`, `static/`.

## Flujos principales

1. Cambio de estado de maleta: router (rol agent o supervisor) -> servicio valida la transición (BR-03) -> repositorio guarda `bag_events` y actualiza `bags.status` y se crea la notificación en la misma transacción -> tras confirmar, se envía el correo a MailHog y se marca `sent_at`.
2. Creación de reclamo: router (rol passenger) -> servicio valida propiedad (BR-04), elegibilidad (BR-05) y unicidad de reclamo abierto (BR-06) -> persiste el reclamo y la notificación -> envío SMTP.
3. Panel: router (rol supervisor) -> servicio agrega totales y calcula reclamos atrasados (BR-08) -> respuesta JSON.

## Arquitectura final

Diagrama editable: `docs/architecture/architecture-final.drawio`. Refleja el sistema tal como quedó implementado y verificado en la Fase 7 (Docker Compose sobre Ubuntu 24.04 bajo WSL 2 para desarrollo local) y su despliegue posterior en Railway (servicio app y PostgreSQL administrado, migraciones al iniciar el contenedor, sin MailHog).

```mermaid
flowchart LR
    subgraph Cliente
        B["Navegador<br/>HTML + JavaScript sin frameworks<br/>JWT en sessionStorage"]
    end

    subgraph Compose["Docker Compose (Ubuntu 24.04 bajo WSL 2)"]
        subgraph App["Contenedor app: FastAPI (Python 3.12, usuario sin privilegios)"]
            EP["entrypoint.sh<br/>alembic upgrade head, luego uvicorn"]
            PG["Páginas estáticas<br/>14 páginas HTML + app/static"]
            R["Routers /api/v1<br/>auth, bags, claims, notifications, dashboard, health"]
            S["Servicios<br/>BR-01..BR-10, máquinas de estado, panel"]
            N["Servicio de notificaciones<br/>guarda en la transacción, envía tras el commit"]
            RP["Repositorios<br/>SQLAlchemy, with_for_update(of=...)"]
            C["Núcleo<br/>config validada, JWT HS256, bcrypt, sesión BD"]
        end
        DB[("PostgreSQL 16<br/>volumen bagtrack_pgdata")]
        MH["MailHog<br/>SMTP 1025 / web 8025"]
        SM["scripts/smoke_test.py<br/>12 pasos"]
    end

    subgraph Desarrollo["Ciclo de desarrollo"]
        AG["Agentes de IA (Claude Code)<br/>9 subagentes, 3 skills"]
        GH["GitHub<br/>issues, ramas feat/n-nombre, PRs"]
        CI["GitHub Actions<br/>ruff, bandit, pytest, cobertura 80%"]
    end

    B -->|"HTML y estáticos"| PG
    B -->|"HTTP (JSON + JWT)"| R
    R --> S
    S --> N
    S --> RP
    N --> RP
    RP -->|SQL| DB
    N -->|"SMTP"| MH
    EP -.->|migraciones| DB
    C -.-> R
    C -.-> S
    SM -.->|HTTP| R
    AG -->|"push y PR"| GH
    GH -->|dispara| CI
```

Cambios respecto de la versión original:

| Aspecto | Original (Fase 2) | Final (Fase 8) |
|---|---|---|
| Frontend | Jinja2 o archivos estáticos (por decidir) | Solo archivos estáticos: 14 páginas HTML sin datos servidas por `app/routers/pages.py` y módulos JavaScript en `app/static/` (ADR-0005); no se usa Jinja2 |
| Notificaciones | Parte de los servicios | Servicio propio (`notification_service` y `mailer`): guarda en la transacción y envía por SMTP después del `commit`; un fallo de SMTP no revierte el cambio |
| Despliegue | Contenedores previstos | Dockerfile, servicio `app` en Compose, entrypoint con migraciones, healthchecks y prueba de humo 12 de 12 |
| Repositorios | Acceso a datos con SQLAlchemy | Además, bloqueo de filas con `with_for_update(of=...)`, corregido tras el primer despliegue sobre PostgreSQL (issue #29) |
| Seguridad | JWT y bcrypt | Además, `JWT_SECRET` validado al arrancar (mínimo 32 caracteres, algoritmo HS256) y PostgreSQL y MailHog solo en `127.0.0.1` |
| Calidad | No incluida | CI con ruff, bandit y pytest con cobertura mínima del 80% |
| Seed | No incluido | `python -m app.seed` idempotente (RF-11) |

Límites del diagrama final: el entorno local se verificó en Ubuntu bajo WSL 2 y el despliegue en Railway usa la terminación TLS de la plataforma; no hay proxy inverso propio. El diagrama no dibuja componentes que no existen.

El diagrama interactivo del portal de administración (`app/static/diagrams/architecture.html`) es una salida generada con Archify; no se edita a mano. Se sirve sin autenticación bajo `/static/` y contiene JavaScript propio de la herramienta. Después de regenerarlo hay que revisar que no haga solicitudes de red ni incluya secretos. Una política CSP para `/static/diagrams/` queda como mejora futura.
