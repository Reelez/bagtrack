# Arquitectura de BagTrack

Documento de la versión original de la arquitectura (Fase 2). La versión final se actualizará en la Fase 8.

- Diagrama editable: `docs/architecture/architecture.drawio` (abrir con draw.io / diagrams.net).
- Exportación `.png`: pendiente. No había una herramienta de exportación (CLI de draw.io) disponible al crear el diagrama; se generará desde draw.io (Archivo, Exportar como, PNG) como `docs/architecture/architecture.png`.
- Decisiones: ver `docs/adr/README.md`.

## Vista general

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
