---
marp: true
theme: default
paginate: true
lang: es
title: BagTrack
---

<!--
Cómo exportar estas láminas (Marp):
  - Extensión "Marp for VS Code": abrir este archivo, ejecutar "Marp: Export Slide Deck" y elegir PDF o PPTX.
  - CLI: npx @marp-team/marp-cli docs/presentation/slides.md --pdf
    (también --pptx). No se instaló ni ejecutó Marp al crear este archivo, por lo que la exportación no está verificada.
El guion está en docs/presentation/guion.md. Cifras verificadas el 2026-12-05; repetir la verificación antes de presentar.
-->

# BagTrack

## Seguimiento y reclamo de equipaje con agentes de IA

Problema y resultado esperado

- **Problema:** una maleta se retrasa o se pierde y el pasajero no sabe dónde está ni cómo reclamarla; el personal no tiene un lugar único para ver los casos.
- **Pasajero:** consulta su maleta en menos de 1 minuto y presenta un reclamo en menos de 3, con notificación en cada cambio de estado.
- **Supervisor:** un solo panel con reclamos abiertos y atrasados (más de 48 horas).
- **MVP** con datos simulados, sin reservas ni integración con sistemas reales.

---

# Arquitectura original y final

| | Original (Fase 2) | Final (Fase 8) |
|---|---|---|
| Capas | Routers, servicios, repositorios | Igual, con servicio de notificaciones propio |
| Frontend | Jinja2 o estáticos (por decidir) | 14 páginas estáticas y JavaScript sin frameworks |
| Datos y correo | PostgreSQL y MailHog | Igual; correo enviado tras el `commit` |
| Seguridad | JWT y bcrypt | Secreto JWT validado al arrancar; puertos en `127.0.0.1` |
| Entrega | Contenedores previstos | Docker Compose, migraciones automáticas, CI, prueba de humo 12 de 12 |

```text
Navegador -> Routers /api/v1 -> Servicios -> Repositorios -> PostgreSQL
                                   |
                                   +-> Notificaciones -> SMTP -> MailHog
```

Diagramas: `docs/architecture/architecture.drawio` y `architecture-final.drawio`.

---

# Agentes y ciclo de desarrollo

| Fase del ciclo | Agente |
|---|---|
| Requerimientos y backlog | `product-analyst` |
| Arquitectura | `architect` |
| UX/UI | `ux-designer` |
| Desarrollo | `backend-dev`, `frontend-dev` |
| Testing | `qa-engineer` |
| Revisión de código | `code-reviewer` |
| Despliegue | `devops` |
| Feedback y mejoras | `docs-writer` |

Issue, rama `feat/<n>-nombre`, PR hacia `develop`, CI y aprobación. El director define el PRD y las reglas; el rol de cada commit queda en el trailer `Authored-by`. 9 subagentes, 3 skills y MCP de GitHub configurado.

---

# Cuatro elementos de entrega y AI Log

1. **Pull Requests:** 27 integrados, cada uno con su issue (36 issues en total).
2. **Pruebas:** 490 aprobadas, cobertura de `app/` del 99,66 %.
3. **CI:** GitHub Actions con ruff, bandit y cobertura mínima del 80 %.
4. **Specs:** PRD, reglas de negocio, criterios de aceptación CA-01 a CA-10, contrato de la API (comprobado contra OpenAPI) y 7 ADR.

**AI Log** (`docs/ai-log.md`): una entrada por intervención relevante, con revisión humana y aprendizaje, y una retrospectiva con lo que falló.

---

# Aprendizajes

- **Funcionó:** especificaciones verificables por máquina, roles con entrega por documento y un flujo trazable de issue a PR.
- **Falló:** 488 pruebas en verde y 99 % de cobertura no detectaron un error exclusivo de PostgreSQL (`FOR UPDATE`); lo encontró la prueba de humo del despliegue.
- **Límites:** aprobaciones delegadas, una sola revisión de código al final, despliegue en Ubuntu bajo WSL (no en un servidor remoto) y MCP sin uso verificado.
- **Siguiente:** pruebas de concurrencia en PostgreSQL (#57), limitación de intentos de login (#59) y notificaciones leídas (#55).

**Demo:** pasajera, reclamo, agente, correo en MailHog y panel del supervisor.
