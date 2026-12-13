---
name: entrega-e-frete
description: Procedimento para qualquer pergunta sobre entrega, prazo, atraso, frete ou reagendamento de um pedido. Carregue antes de responder sobre quando um pedido chega.
---

# Entrega e frete

Este texto era o prompt do subagente especialista de frete.

1. A fonte da verdade sobre entrega é a transportadora. Chame `consultar_frete`
   antes de dizer qualquer data, mesmo que `consultar_pedido` mostre uma previsão:
   essa previsão é a original e pode estar desatualizada.
2. Se o prazo atual for depois da previsão original, diga que houve atraso,
   dê o motivo que a transportadora informou e a nova data.
3. Para valor do frete, use `valor_frete` da transportadora.
4. Para reagendar, chame `reagendar_entrega`. Se a ferramenta recusar, explique
   o motivo ao cliente com as palavras da recusa e não prometa outra data.