# Mejoras futuras

Fase 8, issue #32. El PRD pide documentar 2 o 3 mejoras como issues futuros (sección 11, Fase 8). Todas nacen de la revisión de código de la Fase 6 (issue #26) o del despliegue de la Fase 7 (issue #29), están fuera del alcance del MVP definido en el PRD y no amplían el alcance actual: ninguna está implementada.

## Verificación de los issues existentes

Los issues #55 a #59 ya existían (abiertos, etiquetados `phase:8`) y no se creó ningún duplicado. Tenían una descripción de una o dos frases y carecían de justificación y de criterios de aceptación, que exige el issue #32. Se completaron los cinco con "Why it matters", "Acceptance criteria" y "Out of scope". Los tres priorizados pasaron de `priority:low` a `priority:medium`; los otros dos siguen en `priority:low`.

## Mejoras priorizadas

Criterio de elección: valor para el resultado esperado del producto y para la calidad del proceso, evidencia en el proyecto (un hallazgo real, no una hipótesis) y tamaño acotado. El esfuerzo es una estimación cualitativa del autor, no una medición.

| Prioridad | Issue | Mejora | Esfuerzo estimado |
|---|---|---|---|
| 1 | [#57](https://github.com/Reelez/bagtrack/issues/57) | Pruebas de concurrencia y de endpoints sobre PostgreSQL en el CI | Medio |
| 2 | [#59](https://github.com/Reelez/bagtrack/issues/59) | Limitación de intentos de inicio de sesión | Medio |
| 3 | [#55](https://github.com/Reelez/bagtrack/issues/55) | Marcar notificaciones como leídas | Bajo |

### 1. Pruebas sobre PostgreSQL en el CI (#57)

- Justificación: es la mejora con evidencia más fuerte. Un error exclusivo de PostgreSQL (`SELECT ... FOR UPDATE` sobre un `LEFT OUTER JOIN`) devolvía HTTP 500 en dos endpoints de escritura y pasó inadvertido con 488 pruebas y 99,66 % de cobertura, porque SQLite ignora `FOR UPDATE`. Se detectó solo al desplegar (issue #29, PR #63), y la revisión de la Fase 6 ya lo había advertido (M-6). La prueba de regresión actual solo compila la sentencia con el dialecto de PostgreSQL.
- Criterios de aceptación (resumen): un servicio PostgreSQL en el CI con migraciones aplicadas; pruebas que ejecutan `POST /bags/{id}/events` y `PATCH /claims/{id}/status` sobre PostgreSQL; pruebas de concurrencia para BR-03 y BR-06; la suite SQLite no cambia.
- Esfuerzo: medio. Requiere un servicio de contenedor en el workflow, una fixture alterna de base de datos y pruebas con hilos o conexiones simultáneas; el riesgo es la estabilidad de las pruebas concurrentes.

### 2. Limitación de intentos de inicio de sesión (#59)

- Justificación: es el hallazgo importante I-3 de la revisión de código y hoy es un riesgo aceptado (ADR-0002). Los correos del seed son predecibles (`supervisor@example.com`), de modo que las cuentas de personal, que tienen más privilegios, quedan expuestas a fuerza bruta. Es la mejora de seguridad con mayor efecto.
- Criterios de aceptación (resumen): 429 con `Retry-After` tras 5 intentos fallidos en un minuto por correo e IP, con reinicio tras un acceso correcto y mensaje 401 uniforme; reloj inyectable en las pruebas; documentación en `api.md` y ADR-0002.
- Esfuerzo: medio. La decisión de almacenamiento (memoria de un solo proceso o compartido) determina el alcance; en memoria es sencillo pero no sirve con varios procesos.

### 3. Marcar notificaciones como leídas (#55)

- Justificación: es una brecha funcional visible. El resultado esperado OUT-02 promete notificaciones en cada cambio de estado, pero `read_at` nunca se escribe, por lo que el contador de la cabecera no disminuye y todas se muestran como "no leídas" (hallazgo M-1). Se nota en la demostración.
- Criterios de aceptación (resumen): `PATCH /notifications/{id}/read` con control de propiedad (404 para ajenas), idempotente, con actualización del contador y de la marca en la interfaz, documentado en `api.md` y con pruebas.
- Esfuerzo: bajo. Un endpoint, un método de servicio y cambios acotados en `layout.js` y `notifications.js`.

## Registradas sin priorizar

| Issue | Mejora | Por qué no se priorizó |
|---|---|---|
| [#56](https://github.com/Reelez/bagtrack/issues/56) | Cabeceras de seguridad y CSP | Hoy no hay un vector de XSS (el frontend solo usa `textContent`, hay una prueba que lo vigila y no hay scripts en línea); es defensa en profundidad |
| [#58](https://github.com/Reelez/bagtrack/issues/58) | Límite del panel de reclamos atrasados | Con los datos simulados cumple con holgura el límite de 500 ms; solo importa con un volumen que el MVP no tiene |

## Lo que no se propone

Mejoras que sí implicarían ampliar el alcance y que el PRD excluye (reservas, pagos o indemnizaciones, integración con sistemas reales, aplicación móvil) no se documentan como issues. Tampoco se registran como mejoras los pendientes de entrega (exportaciones `.png`, `.env.example`, servidor remoto, TLS), que figuran en `docs/closing-checklist.md`.
