# Preguntas probables y respuestas honestas

Preparación para la sesión de preguntas de la presentación. Las respuestas se basan en el repositorio; cuando algo no está verificado se dice así. Documentos de apoyo: `docs/closing-checklist.md`, `docs/quality-report.md`, `docs/deployment.md` y la retrospectiva de `docs/ai-log.md`.

## Sobre el proceso con IA

**1. ¿Qué hizo usted y qué hizo la IA?**
Definí el tema y el PRD, creé el repositorio y las reglas, y dirigí las fases. Los agentes escribieron los 61 commits (todos con `Authored-by: agent:<rol>`; ninguno con `Authored-by: human`), las especificaciones, el código, las pruebas, el CI, el despliegue y la documentación. Las aprobaciones de los PR las delegué: el comentario "Approved by director" lo publicó el agente en mi nombre y las fusiones se hicieron con mi cuenta. Aprobé de forma explícita la Fase 1 y el 2026-12-05 autoricé la ejecución continua de las fases 2 a 8.

**2. Entonces, ¿revisó el código?**
No PR por PR. El `code-reviewer` hizo una revisión consolidada de los PR #33 a #53 (issue #26), después de integrarlos, y sus hallazgos se corrigieron en el PR #60. Los PR #54 y #60 a #63 no tienen comentario de revisión. Es una debilidad reconocida en la retrospectiva.

**3. ¿Cómo sabe que los agentes no inventaron resultados?**
Las cifras de la presentación se obtuvieron con comandos (`gh`, `git log`, `pytest`) al escribir los documentos, y el CI las repite en cada PR. Aun así, la autoría por rol es una convención del trailer: todos los commits comparten el mismo autor de Git, y, según lo reportado por el orquestador, en varias intervenciones los comandos `git` y `gh` los ejecutó él y no el subagente que redactó el contenido.

**4. ¿Se usó el MCP de GitHub?**
Está configurado en `.mcp.json` sin token, pero no hay evidencia de que se haya usado ni se verificó su arranque. Las operaciones de GitHub se hicieron con `git` y `gh`. Los skills tampoco tienen registro de invocación.

**5. ¿Qué aceleró la IA y qué costó?**
Las fusiones de los PR #33 a #63 ocurrieron en unas 1,6 horas de reloj (22:35 UTC del 2026-12-05 a 00:13 UTC del 2026-12-06). Eso mide cuándo se integró, no cuánto trabajo humano ni cuántos recursos de cómputo se usaron; no se midió el tiempo de desarrollo ni el costo, así que no afirmo un factor de aceleración.

## Sobre calidad y pruebas

**6. Con 99,66 % de cobertura, ¿por qué hubo un error en el despliegue?**
Porque la cobertura mide líneas ejecutadas, no equivalencia con el motor de producción. Las pruebas usan SQLite, que ignora `FOR UPDATE`; en PostgreSQL esa sentencia sobre un `LEFT OUTER JOIN` devolvía HTTP 500 en `POST /bags/{id}/events` y `PATCH /claims/{id}/status`. Lo detectó la prueba de humo del issue #29 y se corrigió en el PR #63 con una prueba de regresión que compila la sentencia con el dialecto de PostgreSQL.

**7. ¿Está probada la concurrencia?**
No sobre PostgreSQL. Solo hay una prueba que compila la sentencia con el dialecto de PostgreSQL y una prueba de la carrera de reclamos duplicados respaldada por un índice parcial en SQLite. Las pruebas de concurrencia reales están registradas como el issue #57.

**8. ¿Cumple el requisito de 500 ms?**
Con datos simulados y SQLite, un solo cliente: medianas de 4 a 6 ms por endpoint y unos 195 ms en el inicio de sesión, que usa bcrypt con el costo de producción. No se midió contra PostgreSQL, con red real ni bajo carga.

**9. ¿Probó la interfaz en un navegador?**
No con herramientas automatizadas. Hay pruebas de rutas, activos estáticos, funciones puras de JavaScript y un recorrido con `curl`; la revisión visual y de teclado quedó pendiente. La demo en vivo será la primera revisión completa con navegador.

## Sobre seguridad y despliegue

**10. ¿Es seguro?**
Dentro del alcance de un MVP: contraseñas con bcrypt, JWT con algoritmo fijado y secreto validado al arrancar, roles aplicados en los servicios, 404 uniforme para recursos ajenos, texto de la API insertado con `textContent` y `bandit` sin hallazgos. Riesgos aceptados y no resueltos: no hay limitación de intentos de inicio de sesión (#59), no hay cabeceras de seguridad ni CSP (#56), el registro permite enumerar correos (ADR-0002) y no hay TLS.

**11. ¿Está desplegado en un servidor real?**
No. Se desplegó con Docker Compose en Ubuntu 24.04 bajo WSL 2, como sustituto de un servidor; la prueba de humo pasó 12 de 12 pasos. No se verificaron cortafuegos, DNS, TLS, acceso por red ni reinicio del anfitrión.

**12. ¿Qué pasa si falla el envío del correo?**
El cambio de estado ya está confirmado: el envío ocurre después del `commit`, el fallo se registra y `sent_at` queda en `NULL`. No hay reintento automático.

## Sobre alcance y producto

**13. ¿El producto usa IA?**
No. La IA se usó para construirlo, no está dentro del producto: las reglas de negocio son lógica determinista (por ejemplo, BR-03 y BR-05). Por eso los temas de chat, RAG o IA local se marcaron como no aplicados en `docs/specs/temas-aplicados.md`.

**14. ¿Se integra con Copa Airlines?**
No. Es un MVP con datos simulados (`python -m app.seed`), sin reservas, pagos ni sistemas reales, como define el PRD.

**15. ¿Qué haría después?**
Las tres mejoras priorizadas en `docs/future-improvements.md`: pruebas de concurrencia en PostgreSQL (#57), limitación de intentos de inicio de sesión (#59) y marcado de notificaciones como leídas (#55), porque hoy `read_at` nunca se escribe. También están registrados las cabeceras de seguridad (#56) y el límite del panel (#58).

**16. ¿Qué cambiaría del proceso?**
Pediría la revisión del `code-reviewer` en cada PR antes de integrar, ejecutaría la prueba de humo sobre PostgreSQL desde la Fase 4 en lugar de la Fase 7, y comprobaría al inicio los límites del entorno (reglas de denegación, herramientas por subagente y finales de línea).
