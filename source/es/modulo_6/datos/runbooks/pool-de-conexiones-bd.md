# Runbook: pool de conexiones de la base de datos agotado

## Señales
- Logs con `PoolTimeout` o "couldn't get a connection".
- La latencia p95 del servicio aumenta hasta acercarse al timeout del pool (5 s por defecto).
- Las conexiones en uso en la base de datos disminuyen o quedan atascadas en un valor fijo, igual al tamaño del pool.

## Qué hacer
1. Compara el tamaño del pool con el de la versión anterior (`DB_POOL_SIZE`). El valor predeterminado de la tienda es 50.
2. Si el tamaño cambió en un despliegue reciente, haz rollback del despliegue. No aumentes manualmente el pool en producción sin hablar con el equipo de Base de datos (#equipo-banco): la base de datos acepta como máximo 400 conexiones.
3. Después del rollback, confirma que los `PoolTimeout` se detuvieron y que la latencia volvió a la normalidad.
