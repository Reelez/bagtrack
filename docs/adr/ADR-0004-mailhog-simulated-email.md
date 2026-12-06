# ADR-0004: Notificaciones persistidas y correo simulado con MailHog

- Estado: Aceptada. Reemplazada en parte por ADR-0009 (2026-12-06): el destinatario es el ticket y el correo se envía a `tickets.email` si existe.
- Fecha: 2026-12-05
- Referencias: RF-09, BR-09, CA-01, CA-07

## Contexto

Cada cambio de estado de maleta o reclamo debe crear exactamente una notificación para el dueño, guardada en base de datos y enviada por SMTP simulado (MailHog). No debe depender de servicios de correo reales.

## Opciones consideradas

1. Crear la notificación dentro de la misma transacción del cambio de estado y enviar el correo después del `commit`, de forma síncrona.
   - Ventajas: atomicidad (BR-09: exactamente una); simple; sin cola.
   - Desventajas: una falla de SMTP agrega latencia o error si no se maneja.
2. Cola de tareas (Celery o similar) para el envío.
   - Ventajas: desacopla el envío.
   - Desventajas: infraestructura adicional fuera del stack del PRD.

## Decisión

Se adopta la opción 1:

- El servicio crea la fila de `notifications` en la misma transacción que el cambio de estado. Si la transacción falla, no hay notificación; si se confirma, hay exactamente una.
- Después del `commit`, el servicio envía el correo con `smtplib` al host `MAIL_HOST` y puerto `MAIL_PORT` (MailHog: 1025) con un tiempo de espera corto (2 s) y marca `sent_at`.
- Si el envío falla, se registra el error en el log y `sent_at` queda `NULL`. La falla de SMTP **no** revierte el cambio de estado ni devuelve error al cliente.
- Alcance de BR-09 (supuesto aprobado por delegación): se considera cambio de estado la creación de un reclamo (estado inicial `abierto`, según CA-01), cada evento posterior de maleta (`POST /bags/{id}/events`) y cada cambio de estado de reclamo. El registro inicial de una maleta (`POST /bags`) crea el evento `registrado` pero no genera notificación, porque no es un cambio de estado. Los destinatarios son el dueño de la maleta (`bags.owner_id`) en cambios de maleta y el solicitante del reclamo (`claims.claimant_id`) en eventos de reclamo.
- Las pruebas reemplazan el envío SMTP por un doble de prueba.

## Consecuencias

- `sent_at NULL` permite identificar notificaciones no enviadas; el reenvío queda como mejora futura.
- La interfaz web de MailHog (puerto 8025) sirve para la demostración.
- En el MVP no hay envío asíncrono; si MailHog no responde, la petición se retrasa hasta el tiempo de espera.
