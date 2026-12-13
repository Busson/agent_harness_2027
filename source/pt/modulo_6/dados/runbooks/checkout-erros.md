# Runbook: erros no checkout

## Severidade
- SEV1: checkout fora do ar para todos, ou vazamento de dados.
- SEV2: mais de 10% das compras falham, ou um meio de pagamento inteiro parou.
- SEV3: degradação parcial, abaixo de 10% de falhas, ou só lentidão.

## Primeiros passos
1. Confirme o sintoma nas métricas: taxa de erro e latência p95 do checkout e dos serviços de que ele depende.
2. Procure mudanças recentes: deploys e alterações de configuração nas duas horas anteriores.
3. Procure nos logs de nível ERROR os serviços com mais erros desde o início do sintoma.
4. Se uma mudança recente coincide com o início dos erros, o primeiro remédio é o rollback dela.
   Só depois investigue a correção definitiva.

## Comunicação
Atualize a página de status a cada 30 minutos enquanto o incidente estiver aberto.
