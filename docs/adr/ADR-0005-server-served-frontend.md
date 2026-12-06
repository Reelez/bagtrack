# ADR-0005: Frontend HTML y JavaScript simple servido por FastAPI

- Estado: Aceptada
- Fecha: 2026-12-05
- Referencias: PRD sección 5, RF-10

## Contexto

El PRD pide HTML y JavaScript simple servido por FastAPI (Jinja2 o estático), sin frameworks pesados. Existen tres tipos de usuario con pantallas distintas.

## Opciones consideradas

1. Páginas estáticas (HTML, CSS, JS) que consumen la API REST con `fetch`.
   - Ventajas: una sola fuente de verdad (la API); sin duplicar lógica; sencillo de probar.
   - Desventajas: la autorización por rol de las pantallas se resuelve en el cliente (la API sigue siendo la barrera real).
2. Páginas renderizadas por Jinja2 con formularios.
   - Ventajas: sin JavaScript para casos simples.
   - Desventajas: duplica endpoints (HTML y JSON) y complica CSRF y pruebas.
3. SPA con framework.
   - Desventajas: contradice el PRD.

## Decisión

Se adopta la opción 1, con Jinja2 limitado a entregar la plantilla base de cada pantalla (maquetación común). Los datos se obtienen exclusivamente de `/api/v1`. Los archivos estáticos se montan en `/static` y las páginas en rutas fuera de `/api/v1` (por ejemplo, `/`, `/login`, `/bags`, `/claims`, `/dashboard`). Todo contenido dinámico se inserta con `textContent` o se escapa para mitigar XSS.

## Consecuencias

- La seguridad no depende del frontend: cada endpoint valida JWT y rol.
- El `frontend-dev` solo necesita el contrato de `docs/specs/api.md`.
- Las pantallas se diseñan en la fase de UX y se implementan en la Fase 5.
