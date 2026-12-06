# ADR-0002: Autenticación JWT, roles y política de códigos 401, 403 y 404

- Estado: Aceptada. Reemplazada en parte por ADR-0009 (2026-12-06): se eliminan el rol `passenger` y `POST /auth/register`; los tokens llevan `typ`.
- Fecha: 2026-12-05
- Referencias: RF-01, BR-04, BR-10, CA-04, CA-08, issue #17

## Contexto

El PRD exige autenticación con JWT, contraseñas con bcrypt y tres roles: `passenger`, `agent` y `supervisor`. El PRD deja abierto el código de respuesta para accesos no permitidos (CA-04 admite 404 o 403; CA-08 solo pide que el acceso se deniegue).

## Opciones consideradas

Para el transporte del token:

1. JWT en la cabecera `Authorization: Bearer`, sin estado en el servidor.
   - Ventajas: simple, estándar, fácil de probar con `httpx`.
   - Desventajas: no se puede revocar antes de expirar sin lista de bloqueo.
2. Sesión con cookie.
   - Ventajas: revocación sencilla.
   - Desventajas: se aparta del PRD y exige protección CSRF.

Para el acceso denegado por propiedad (un pasajero consulta la maleta de otro):

- A. 403: confirma al llamador que el recurso existe.
- B. 404: oculta la existencia del recurso.

## Decisión

1. Se usa JWT Bearer firmado con HS256. Claims: `sub` (id de usuario), `role`, `iat` y `exp`. Vigencia por defecto de 60 minutos, configurable por `.env` (`JWT_SECRET`, `JWT_ALGORITHM`, `JWT_EXPIRE_MINUTES`). El secreto nunca se guarda en el repositorio. Las contraseñas se guardan con `passlib[bcrypt]`.
2. Política de códigos (supuesto aprobado por delegación del director):
   - Sin token, token inválido, expirado o credenciales incorrectas: **401**, con cabecera `WWW-Authenticate: Bearer`.
   - Usuario autenticado cuyo **rol** no permite el endpoint (por ejemplo, `passenger` en `POST /bags` o `GET /dashboard`): **403**.
   - Usuario autenticado que accede a un recurso que existe pero **no le pertenece** (BR-04, CA-04): **404**, para no revelar su existencia. CA-04 admite explícitamente 404 o 403.
3. El registro público (`POST /auth/register`) crea siempre usuarios con rol `passenger`. Los usuarios `agent` y `supervisor` se crean con el seed (RF-11). Es un supuesto de diseño aprobado por delegación, porque el PRD no define cómo se crean los roles de personal.
4. El rol `supervisor` hereda todas las capacidades de `agent`, según la sección 3 del PRD. En consecuencia, `POST /bags` admite `agent` y `supervisor`, aunque la tabla de la API del PRD solo menciona `agent`. CA-08 no se ve afectado, porque verifica el caso `passenger`.
5. La autorización se implementa como dependencias de FastAPI en los routers (`require_roles(...)`). La verificación de propiedad se hace en el servicio.

## Consecuencias

- Las pruebas de CA-08 esperan 403 y las de CA-04 esperan 404.
- No hay revocación de tokens; se mitiga con vigencia corta. Un refresh token queda fuera del MVP.
- El frontend guarda el token en `localStorage` o memoria y lo envía en cada petición; el riesgo de XSS se mitiga escapando todo contenido dinámico.
- La configuración falla al arrancar si `JWT_SECRET` está vacío, es el valor de ejemplo `change-me` o tiene menos de 32 caracteres, y `JWT_ALGORITHM` solo admite `HS256` (revisión de código, hallazgo I-2).

## Riesgos aceptados

Registrados tras la revisión de código de la Fase 6 (issue #26). No se incorporan al MVP porque el PRD no los exige; el primero tiene un issue futuro.

- Fuerza bruta en `POST /auth/login` (hallazgo I-3): no hay limitación de intentos. El mensaje 401 uniforme evita la enumeración, pero no frena el adivinado de contraseñas de personal. Mitigación futura: contador por correo e IP con respuesta 429 (issue #59).
- Enumeración de correos en `POST /auth/register` (hallazgo N-4): el 409 por correo duplicado revela si una cuenta existe. Está especificado en `docs/specs/api.md`, por lo que se acepta. Cualquier cambio requiere modificar primero la especificación.
