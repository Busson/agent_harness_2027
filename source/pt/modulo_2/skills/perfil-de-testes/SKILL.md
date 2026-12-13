---
name: perfil-de-testes
description: Use quando a tarefa for achar testes lentos, medir o tempo da suíte de testes ou explicar por que um teste demora num projeto Python com pytest.
---

# Perfil de testes com pytest

Objetivo: apontar o teste mais lento e a causa no código, com evidência medida, não suposta.

1. Meça antes de ler código. Rode a suíte uma vez com os tempos:
   `python -m pytest -q --durations=5 -p no:cacheprovider`
   O `--durations=5` lista os cinco testes mais lentos; o resto fica escondido.
2. Abra o teste mais lento e a função que ele chama. Procure, nesta ordem:
   - laço que procura item numa lista (`x in lista`) dentro de outro laço: tempo quadrático;
   - entrada grande criada no próprio teste;
   - espera fixa (`sleep`), rede ou disco;
   - fixture cara que roda a cada teste.
3. Confirme a hipótese com um número, por exemplo rodando só aquele teste com metade da entrada.
4. Responda com: nome do teste, tempo medido, arquivo e linha da causa, e a correção sugerida
   em uma frase. Não altere arquivos do projeto.
