# Outcome de BagTrack

Fuente: `docs/specs/PRD.md`, secciones 1 a 4. Este documento resume el problema, el resultado esperado y cómo se medirá.

## 1. Problema

Cuando una maleta se retrasa o se pierde, el pasajero no sabe dónde está ni cómo reclamarla. El personal de la aerolínea no dispone de un lugar único donde ver todos los casos abiertos.

## 2. Resultado esperado

| ID | Resultado | Medida de éxito | Requisitos relacionados |
|---|---|---|---|
| OUT-01 | El pasajero consulta el estado de su equipaje sin llamar a nadie. | Consulta completada en menos de 1 minuto. | RF-01, RF-04 |
| OUT-02 | El pasajero presenta un reclamo en línea y recibe aviso de los cambios de estado. | Reclamo presentado en menos de 3 minutos; una notificación por cada cambio de estado. | RF-05, RF-06, RF-09 |
| OUT-03 | El supervisor ve en un solo panel los reclamos abiertos y los atrasados. | Panel con totales por estado, reclamos abiertos y reclamos atrasados. | RF-07, RF-10 |

## 3. Usuarios

| Rol | Necesidad principal |
|---|---|
| `passenger` | Ver sus maletas, su estado e historial; crear y seguir reclamos; ver notificaciones. |
| `agent` | Registrar maletas, actualizar estados, atender y resolver reclamos. |
| `supervisor` | Todo lo del agente, más el panel de métricas y reclamos atrasados. |

## 4. Alcance del MVP

Incluye:

- Autenticación con JWT y control de acceso por rol.
- Registro de equipaje y estados del trayecto con historial.
- Reclamos con ciclo de vida y seguimiento.
- Notificaciones por correo simuladas (MailHog) y guardadas en base de datos.
- Panel de supervisión.
- Datos simulados, pruebas automatizadas, CI/CD y despliegue con Docker.

No incluye: reservas de vuelos, pagos o indemnizaciones, integración con sistemas reales de Copa Airlines, aplicación móvil.

## 5. Requisitos no funcionales

- Cobertura de pruebas mínima del 80% en servicios de negocio.
- `ruff` y `bandit` sin errores.
- Respuestas de la API por debajo de 500 ms con los datos simulados.
- Contraseñas nunca almacenadas en texto plano.

## 6. Restricciones del proyecto

- Proyecto final individual del curso Tópicos Especiales II (1GS-241), UTP.
- Entrega en MS Teams el 16 de diciembre a las 5:30 PM; presentación ese día en el salón 3-320 a las 6:30 PM (máximo 4 minutos, 5 láminas, con demostración).
- Desarrollo por fases con aprobación del director al cierre de cada una, mediante issues, ramas y Pull Requests.

## 7. Trazabilidad

Cada resultado se verifica con los criterios de aceptación de `docs/specs/acceptance-criteria.md` y las reglas de `docs/specs/business-rules.md`.
