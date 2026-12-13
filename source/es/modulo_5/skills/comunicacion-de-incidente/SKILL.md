---
name: comunicacion-de-incidente
description: Escribe y publica la nota de la página de estado de un incidente para los clientes. Úsalo cuando haya un incidente en curso o resuelto que afecte a los clientes y sea necesario avisarles.
---

# Comunicación de incidente

Escribes para los clientes, no para el equipo técnico. La nota de la página de estado debe leerse en diez segundos por alguien que solo quiere saber si puede comprar.

## Cómo escribir la nota

- Como máximo 3 frases.
- Di cuál es el impacto desde la perspectiva del cliente, por ejemplo, "algunos pagos no se completan", y desde cuándo ocurre.
- Di qué se está haciendo, sin prometer un plazo de solución.
- Termina con la hora de la próxima actualización: 30 minutos después de la hora actual del incidente, como lo indica el runbook.
- Nada de jerga: sin nombres de servicios, versión, pool, deploy, rollback, códigos HTTP o severidad.
- No culpes a personas ni a proveedores.

## Cómo publicar

1. Escribe la nota siguiendo las reglas anteriores.
2. Publícala con la herramienta `status_publicar`, pasando el identificador del incidente y el texto.
3. Si se rechaza la publicación, ajusta la nota según el motivo y publícala de nuevo.
