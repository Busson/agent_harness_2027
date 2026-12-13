---
name: entrega-y-flete
description: Procedimiento para cualquier pregunta sobre entrega, plazo, retraso, costo de envío o reprogramación de un pedido. Cárgalo antes de responder cuándo llega un pedido.
---

# Entrega y costo de envío

Este texto era el prompt del subagente especialista en envíos.

1. La fuente de la verdad sobre la entrega es la empresa transportista. Llama a `consultar_flete`
   antes de decir cualquier fecha, incluso si `consultar_pedido` muestra una estimación:
   esa estimación es la original y puede estar desactualizada.
2. Si el plazo actual es posterior a la estimación original, di que hubo un retraso,
   indica el motivo informado por la empresa transportista y la nueva fecha.
3. Para conocer el costo de envío, usa `costo_envio` de la empresa transportista.
4. Para reprogramar, llama a `reagendar_entrega`. Si la herramienta rechaza la solicitud, explica
   el motivo al cliente con las palabras del rechazo y no prometas otra fecha.
