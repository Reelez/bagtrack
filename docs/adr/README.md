# Registro de decisiones de arquitectura (ADR)

Cada ADR documenta contexto, opciones consideradas, decisión y consecuencias. Estado posible: Propuesta, Aceptada, Reemplazada.

Las decisiones marcadas como "supuesto aprobado por delegación" fueron delegadas por el director al agente `architect` el 2026-12-05 y quedan sujetas a revisión del director.

| ADR | Título | Estado |
|---|---|---|
| [ADR-0001](ADR-0001-fastapi-sqlalchemy-stack.md) | Stack backend: FastAPI, SQLAlchemy, Alembic y PostgreSQL | Aceptada |
| [ADR-0002](ADR-0002-jwt-authentication-and-roles.md) | Autenticación JWT, roles y política de códigos 401, 403 y 404 | Aceptada (reemplazada en parte por ADR-0009) |
| [ADR-0003](ADR-0003-layered-architecture.md) | Arquitectura en capas con reglas de negocio en servicios | Aceptada |
| [ADR-0004](ADR-0004-mailhog-simulated-email.md) | Notificaciones persistidas y correo simulado con MailHog | Aceptada (reemplazada en parte por ADR-0009) |
| [ADR-0005](ADR-0005-server-served-frontend.md) | Frontend HTML y JavaScript simple servido por FastAPI | Aceptada |
| [ADR-0006](ADR-0006-status-transitions.md) | Transiciones de estado de maleta y de reclamo | Aceptada (supuesto por delegación) |
| [ADR-0007](ADR-0007-enum-storage-and-constraints.md) | Almacenamiento de enumeraciones y restricciones en base de datos | Aceptada (supuesto por delegación) |
| [ADR-0008](ADR-0008-public-and-admin-portals.md) | Portal público y portal de administración dentro de la misma aplicación | Aceptada (reemplazada en parte por ADR-0009) |
| [ADR-0009](ADR-0009-ticket-lookup-without-passenger-accounts.md) | Consulta de equipaje por código de compra y cédula, sin cuentas de pasajero | Propuesta (alcance decidido por el director; detalles por delegación) |
| [ADR-0010](ADR-0010-public-lookup-by-flight-passport-and-date.md) | Consulta pública por número de vuelo, pasaporte y fecha | Propuesta (alcance decidido por el director; detalles por delegación) |
