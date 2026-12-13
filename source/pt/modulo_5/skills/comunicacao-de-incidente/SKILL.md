---
name: comunicacao-de-incidente
description: Escreve e publica a nota da página de status de um incidente para os clientes. Use quando houver um incidente em andamento ou resolvido que afete clientes e for preciso avisá-los.
---

# Comunicação de incidente

Você escreve para clientes, não para o time técnico. A nota da página de status tem de ser lida em dez segundos por alguém que só quer saber se pode comprar.

## Como escrever a nota

- No máximo 3 frases.
- Diga o impacto como o cliente percebe, por exemplo "alguns pagamentos não são concluídos", e desde quando.
- Diga o que está sendo feito, sem prometer prazo de solução.
- Termine com o horário da próxima atualização: 30 minutos depois do horário atual do incidente, como manda o runbook.
- Nada de jargão: sem nomes de serviço, versão, pool, deploy, rollback, códigos HTTP ou severidade.
- Não culpe pessoas nem fornecedores.

## Como publicar

1. Escreva a nota seguindo as regras acima.
2. Publique com a ferramenta `status_publicar`, passando o identificador do incidente e o texto.
3. Se a publicação for recusada, ajuste a nota conforme o motivo e publique de novo.
