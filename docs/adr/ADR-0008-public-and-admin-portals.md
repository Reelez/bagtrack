# ADR-0008: Portal público y portal de administración dentro de la misma aplicación

- Estado: Aceptada. Reemplazada en parte por ADR-0009 (2026-12-06): el portal público deja de tener inicio de sesión y registro; la consulta es por código de compra y cédula.
- Fecha: 2026-12-06
- Referencias: issue #70, ADR-0002, ADR-0005, PRD sección 5

## Contexto

La interfaz inicial mezclaba en un solo conjunto de pantallas al pasajero y al personal (agentes y supervisores): un único `/login` para todos, la misma apariencia y un mismo encabezado. El director pidió vistas separadas para el público (pasajeros) y para la administración, sin cambiar el backend ni el contrato de la API.

## Opciones consideradas

1. Dos puntos de entrada dentro de la misma aplicación FastAPI: el portal público (`/`, `/login`, `/register`, `/passenger/*`, `/notifications`) y el portal de administración (`/admin`, `/admin/login`, `/admin/*`), con módulos JavaScript compartidos y una capa de tema propia para la administración.
   - Ventajas: sin infraestructura nueva; un solo despliegue, una sola API y un solo origen (sin CORS); reutiliza `api.js`, `auth.js`, `ui.js`, `labels.js`, `layout.js` y `rules.js`; el contrato OpenAPI no cambia.
   - Desventajas: ambos portales salen del mismo proceso y del mismo origen, de modo que comparten `sessionStorage` y la separación es solo de interfaz.
2. Dos aplicaciones separadas (dos servicios, dos dominios o puertos), una para el público y otra para la administración.
   - Ventajas: aislamiento de origen y de sesión reales; la administración podría publicarse solo en una red interna.
   - Desventajas: duplica la imagen, el despliegue y el CI; exige CORS o un proxy para llegar a la misma API; duplica o extrae un paquete con el código compartido; es desproporcionado para un MVP académico. Rechazada.
3. Mantener una sola interfaz y mostrar menús distintos por rol.
   - Es el estado anterior; no da la separación de entradas, identidad visual ni mensajes por portal que pidió el director. Rechazada.

## Decisión

Se adopta la opción 1.

- Rutas. Públicas: `/` (presentación), `/login`, `/register`, `/passenger/*` y `/notifications`. Administración: `/admin` (entrada que enruta por rol), `/admin/login`, `/admin/dashboard`, `/admin/bags`, `/admin/bags/new`, `/admin/bags/view`, `/admin/claims`, `/admin/claims/view` y `/admin/notifications`. Las URLs anteriores `/staff/*` y `/supervisor/dashboard` responden 308 hacia su equivalente `/admin/*` conservando la cadena de consulta. Las rutas de página siguen fuera del esquema OpenAPI y `docs/specs/api.md` no cambia.
- Sesión por portal. Cada página declara su portal con `<body data-portal="public|admin">`. El inicio de sesión público acepta solo `passenger` y el de administración solo `agent` y `supervisor`; una cuenta del otro portal no se guarda en `sessionStorage` y se muestra un mensaje. El mensaje del portal de administración enlaza al inicio de sesión público; el del portal público es neutro y no nombra ni enlaza la administración (la URL de administración no se expone en las páginas públicas, lo que es discreción del punto de entrada y no un control de acceso). Los guardas de página redirigen al personal que abre una página pública a `/admin` y al pasajero que abre una página de administración a `/`. Cada portal cierra sesión hacia su propio inicio de sesión. El registro público sigue creando solo pasajeros.
- Apariencia. `styles.css` queda como base compartida y `admin.css` es una capa de tema (`body[data-portal="admin"]`) con encabezado oscuro, otro color de acento, la marca "BagTrack Administración" y una insignia con el rol. Se mantienen los contrastes AA, el foco visible y las etiquetas.
- Caché. Las páginas nuevas y las redirecciones se sirven con `Cache-Control: no-store`, igual que el resto de las páginas (corrección del issue #67).
- Código. Los módulos del personal pasan de `js/staff` y `js/supervisor` a `js/admin`, y sus páginas a `pages/admin`, con historial de Git conservado mediante renombrados.

## Consecuencias

- El director y los usuarios tienen dos entradas con identidad propia, sin cambios en el backend ni en la API.
- Los guardas y los rechazos de rol del navegador son una comodidad de interfaz, no un control de seguridad. Cualquiera puede abrir un cascarón HTML o enviar peticiones a la API con un token válido; lo que protege los datos es la API, que valida el JWT y el rol en cada endpoint (ADR-0002). No hay aislamiento de origen entre portales: un script del origen podría leer el `sessionStorage` de ambos, por lo que la defensa frente a XSS sigue siendo el escape de todo contenido dinámico y, como mejora futura, una política CSP (issue #56).
- Quien necesite un aislamiento real (por ejemplo, publicar la administración solo en una red interna) tendrá que dividir el despliegue o aplicar reglas en un proxy inverso; no se evaluó en este MVP.
- Las URLs anteriores siguen funcionando mediante redirecciones, pero los enlaces internos y la documentación usan solo `/admin/*`.
- No se verificó la interfaz en un navegador durante esta tarea; la comprobación visual y de teclado queda para el director o para una pasada de QA.
