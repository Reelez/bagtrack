---
name: ai-log-entry
description: Plantilla para registrar una interacción relevante con IA en docs/ai-log.md. Úsala al terminar cualquier intervención relevante de un agente.
---

# Entrada del AI Development Log

Agrega al final de `docs/ai-log.md` una entrada por interacción relevante, con este formato:

```
## AAAA-MM-DD · Fase N · agente: <rol>
- Objetivo: qué se pidió
- Prompt/instrucción (resumen):
- Resultado: qué produjo (archivos, PR, issue)
- Revisión humana: qué se corrigió o rechazó y por qué
- Aprendizaje: qué funcionó o no con la IA
```

## Reglas

- Sé honesto: si algo falló, no se pudo verificar o se corrigió, regístralo.
- No incluyas secretos ni datos personales.
- Si la revisión humana aún no ocurrió, indícalo como "pendiente" y actualiza la entrada después.
- Escribe en español profesional neutro.
