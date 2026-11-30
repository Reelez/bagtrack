---
name: conventional-commits
description: Formato de commits de BagTrack con conventional commits, referencia al issue y marca humano/agente. Úsala cada vez que vayas a crear un commit.
---

# Conventional commits con marca humano/agente

## Formato

```
tipo(alcance): descripción en inglés, en imperativo (#issue)

Authored-by: agent:<rol>
Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
```

- Tipos: `feat`, `fix`, `docs`, `test`, `refactor`, `chore`, `ci`.
- El alcance es el área afectada, por ejemplo `auth`, `bags`, `claims`, `agents`, `ci`.
- La descripción va en inglés, en minúsculas y sin punto final.
- Todo commit referencia el issue con `(#n)`.

## Marca humano/agente

Cada commit lleva exactamente un trailer `Authored-by`:

- `Authored-by: human` cuando lo escribe el director.
- `Authored-by: agent:<rol>` cuando lo escribe un agente. Roles válidos: `product-analyst`, `architect`, `ux-designer`, `backend-dev`, `frontend-dev`, `qa-engineer`, `code-reviewer`, `devops`, `docs-writer`.

## Regla de Co-Authored-By

Los commits hechos por un agente incluyen además `Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>`. Esta regla aplica solo a este repositorio y fue aprobada por el director. Los commits `Authored-by: human` no la llevan.

## Reglas adicionales

- Un commit por unidad de trabajo lógica (código con sus pruebas y documentación).
- Nunca se hace commit directo a `main` ni a `develop`; todo entra por PR.
