# Runbook: pool de conexões do banco esgotado

## Sinais
- Logs com `PoolTimeout` ou "couldn't get a connection".
- Latência p95 do serviço sobe para perto do timeout do pool (5 s por padrão).
- Conexões em uso no banco caem ou ficam presas num valor fixo, igual ao tamanho do pool.

## O que fazer
1. Compare o tamanho do pool com o da versão anterior (`DB_POOL_SIZE`). O padrão da loja é 50.
2. Se o tamanho mudou num deploy recente, faça o rollback do deploy. Não aumente o pool na mão
   em produção sem falar com o time de Banco (#time-banco): o banco aceita no máximo 400 conexões.
3. Depois do rollback, confirme que os `PoolTimeout` pararam e que a latência voltou.
