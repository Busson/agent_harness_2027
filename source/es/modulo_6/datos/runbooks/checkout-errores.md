# Runbook: errores en el checkout

## Severidad
- SEV1: checkout fuera de servicio para todos o filtración de datos.
- SEV2: más del 10% de las compras fallan o un medio de pago completo dejó de funcionar.
- SEV3: degradación parcial, menos del 10% de fallas o solo lentitud.

## Primeros pasos
1. Confirma el síntoma en las métricas: tasa de errores y latencia p95 del checkout y de los servicios de los que depende.
2. Busca cambios recientes: deploys y modificaciones de configuración en las dos horas anteriores.
3. Busca en los logs de nivel ERROR los servicios con más errores desde el inicio del síntoma.
4. Si un cambio reciente coincide con el inicio de los errores, el primer remedio es hacer rollback.
   Solo después investiga la corrección definitiva.

## Comunicación
Actualiza la página de estado cada 30 minutos mientras el incidente esté abierto.
