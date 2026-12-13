# Alerta INC-4127

Abierto el 2026-12-09 14:09 por el monitor sintético.

**Síntoma:** la tasa de errores del checkout pasó de 0,3% a 38% a partir de las 14:05.  
Los clientes informan «No fue posible completar el pago» al finalizar la compra.  
El soporte recibió 214 reclamos en 30 minutos.

Servicios involucrados en el checkout: `checkout` (frontend), `pagos`, `inventario`, `catalogo`, `cdn`.
