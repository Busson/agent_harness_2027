# Runbook: lentidão de imagens na CDN

## Sinais
- Latência p95 da CDN acima de 800 ms; páginas abrem sem imagens.

## O que fazer
1. Veja se houve publicação de catálogo nos 30 minutos anteriores.
2. Faça o purge do cache da CDN. A propagação leva cerca de 20 minutos: avise o atendimento.
