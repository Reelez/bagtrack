# Informe de calidad de BagTrack

Fase 6, issues #27 y #24. Fecha de las mediciones: 2026-12-05. Todas las cifras provienen de ejecuciones locales (Windows 11, Python 3.12.10, SQLite) de los comandos indicados; ninguna se estimó.

## 1. Resultado de la puerta de calidad

| Comprobación | Comando | Resultado |
|---|---|---|
| Lint | `ruff check .` | Sin hallazgos |
| Formato | `ruff format --check .` | 118 archivos ya formateados |
| Seguridad | `bandit -r app` | 0 hallazgos en 1977 líneas (severidad baja, media y alta: 0) |
| Pruebas | `pytest --cov=app --cov-fail-under=80` | 488 pruebas aprobadas, 0 fallidas |
| Cobertura total | `pytest --cov=app` | 99,66 % (umbral exigido: 80 %) |

El mismo conjunto de comandos se ejecuta en `.github/workflows/ci.yml`; el resultado del run en GitHub se registra en el PR de esta fase.

## 2. Cobertura por módulo

Cobertura de líneas y ramas (`pytest --cov=app --cov-report=term-missing`).

| Paquete | Sentencias | Sin cubrir | Cobertura |
|---|---|---|---|
| `app/services` (lógica de negocio) | 224 | 0 | 100 % |
| `app/routers` | 151 | 0 | 100 % |
| `app/repositories` | 101 | 0 | 100 % |
| `app/schemas` | 154 | 0 | 100 % |
| `app/models` | 149 | 0 | 100 % |
| `app/core` | 92 | 1 | 99 % |
| `app/main.py` | 25 | 0 | 100 % |
| `app/seed.py` | 168 | 1 | 99 % |
| Total | 1064 | 2 | 99,66 % |

Líneas sin cubrir: `app/core/database.py` línea 29 y la rama 15->23, y `app/seed.py` línea 491 (la llamada de entrada `if __name__ == "__main__"`). Ningún servicio de negocio queda por debajo del 100 %, por lo que se supera con holgura el mínimo del 80 % exigido para servicios.

## 3. Trazabilidad de los criterios de aceptación

Cada CA-01 a CA-10 tiene al menos una prueba con su identificador en el nombre. La tabla completa está en `docs/specs/acceptance-criteria.md` (sección "Trazabilidad con pruebas automatizadas") y la prueba `tests/test_ca_traceability.py` falla si la tabla y el código divergen.

| CA | Pruebas con el identificador en el nombre |
|---|---|
| CA-01 | 2 |
| CA-02 | 1 |
| CA-03 | 1 |
| CA-04 | 2 |
| CA-05 | 1 |
| CA-06 | 1 |
| CA-07 | 6 |
| CA-08 | 3 |
| CA-09 | 2 |
| CA-10 | 3 |

Brechas encontradas: ninguna; los diez criterios ya estaban cubiertos por las fases 3 a 5. Lo que faltaba era el registro de la correspondencia y su verificación automática, que se agregaron en esta fase.

## 4. Contrato OpenAPI contra `docs/specs/api.md`

`tests/test_openapi_contract.py` aplica el procedimiento de la sección 9 de `api.md`. Compara el OpenAPI real de FastAPI con el documento en cinco aspectos: conjunto de rutas y métodos (13 endpoints documentados más `GET /health`), ausencia de rutas públicas no documentadas, códigos de respuesta documentados por endpoint, parámetros de consulta y roles permitidos. Los roles no aparecen en el esquema OpenAPI, por lo que se comprueban por comportamiento: cada rol llama a cada endpoint y debe recibir 403 exactamente cuando `api.md` no lo lista.

Diferencias encontradas entre documento y código: ninguna. El marcador de ruta se normaliza (`{id}` en el documento, `{bag_id}` o `{claim_id}` en el código), lo cual no es una diferencia de contrato.

## 5. Rendimiento

`tests/test_performance.py` (marcador `performance`, se ejecuta en la suite normal) carga los datos de `python -m app.seed` (3 usuarios, 10 vuelos, 36 maletas y 15 reclamos) en una base SQLite temporal, usa `time.perf_counter` y exige que la mediana de 7 ejecuciones (más una de calentamiento descartada) sea menor que 500 ms. El inicio de sesión se mide con el costo de bcrypt de producción (12 rondas); el resto de la suite lo reduce a 4 rondas por velocidad.

Medianas de tres ejecuciones consecutivas de la prueba:

| Petición | Ejecución 1 | Ejecución 2 | Ejecución 3 | Límite |
|---|---|---|---|---|
| `POST /api/v1/auth/login` | 194,6 ms | 191,2 ms | 202,2 ms | 500 ms |
| `GET /api/v1/bags` (agente) | 5,0 ms | 5,2 ms | 5,1 ms | 500 ms |
| `GET /api/v1/bags` (pasajero) | 4,9 ms | 4,8 ms | 4,2 ms | 500 ms |
| `GET /api/v1/claims` (agente) | 5,1 ms | 4,6 ms | 4,7 ms | 500 ms |
| `GET /api/v1/claims` (pasajero) | 4,7 ms | 4,5 ms | 3,9 ms | 500 ms |
| `GET /api/v1/dashboard` (supervisor) | 5,4 ms | 5,6 ms | 4,9 ms | 500 ms |

Además, `tests/test_dashboard_api.py::test_dashboard_responds_under_500_ms_with_simulated_volume` mide el panel con 500 maletas y 300 reclamos y también cumple el límite. El inicio de sesión es la petición más lenta porque bcrypt es costoso por diseño; su margen frente al límite es de aproximadamente 2,5 veces, el menor de todos.

## 6. Límites conocidos

- Las pruebas usan solo SQLite. PostgreSQL, la base de datos de producción, no se verificó en este entorno; el índice parcial de BR-06 y la concurrencia real (issue #57) quedan sin comprobar en ese motor.
- Las mediciones de rendimiento son de un equipo de desarrollo con SQLite y un solo cliente. No representan la latencia con PostgreSQL en contenedor, red real ni carga concurrente.
- No se hizo verificación en navegador. El frontend se probó por rutas, activos estáticos, funciones puras de JavaScript (si hay Node) y recorridos con `curl`; la revisión visual y de teclado sigue pendiente.
- La entrega de correo se prueba con un transporte simulado; no se verificó contra MailHog en ejecución.
- No se ejecutó ningún comando de Docker en esta fase, por lo que el despliegue con Docker Compose no está verificado aquí.
- Riesgos aceptados y mejoras futuras (limitación de intentos de login, cabeceras de seguridad, paginación del panel) siguen registrados en ADR-0002 y en los issues #55 a #59.
