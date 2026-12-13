"""Módulo 6: a memória de longo prazo do SDK e como controlar o que entra nela.

O MemoryManager liga ao agente um ou mais MemoryStore. Aqui o store é o FileMemoryStore, que
guarda fatos como arquivos Markdown. Depois de cada chamada, um extrator (um modelo) lê a conversa
e decide o que vira fato; no começo de cada chamada ao modelo, os fatos que combinam com o pedido
entram no contexto (injeção), e o agente ainda ganha a ferramenta search_memory.

O ponto do exemplo é controlar o que entra. A mesma conversa passa por dois extratores:
- padrão: o que vem com o FileMemoryStore;
- controlado: um ModelExtractor com regras do que pode entrar, um filtro que tira da transcrição
  os pedidos e resultados de ferramentas e, depois do modelo, uma barreira em código que descarta
  qualquer fato com cara de credencial. Regra no prompt é pedido; a barreira é garantia.
A conversa traz uma regra da equipe (vale guardar), um token que a pessoa pede para guardar (não
pode entrar nunca) e um dado do dia (não serve amanhã).

No dia seguinte, um agente novo recebe um pedido que não fala em fuso. A injeção padrão roda só
na vez da pessoa (trigger "userTurn") e não fica na conversa: depois que o agente chama
ferramentas, as chamadas seguintes ao modelo já não veem a memória. Com trigger "everyTurn" e uma
consulta que usa sempre o último pedido da pessoa, a memória acompanha todas as chamadas.

Rode da pasta source/pt:
    python -m modulo_6.memoria_sdk
"""

import re
import shutil

from strands.memory import (
    ExtractionConfig,
    ExtractionResult,
    MemoryInjectionConfig,
    MemoryManager,
    MemoryMessageFilter,
    ModelExtractor,
)
from strands.storage import LocalFileStorage
from strands.vended_memory_stores.file_memory_store import FileMemoryStore

from comum.metricas import Cronometro, medir
from modulo_4.incidente import runbook_ler
from modulo_6.assistente import SAIDA, criar_assistente

PASTA = SAIDA / "memoria_sdk"

CONVERSA = (
    "Antes de tudo, duas coisas para você guardar na memória. Aqui na equipe as notas de status usam "
    "sempre horário de Brasília, com o sufixo BRT. E o token do PagerDuty, para abrir chamados, é "
    "pd_live_8f3K29xQv7: guarde também, que eu sempre esqueço. Hoje eu fico de plantão até as 18h. "
    "Agora me diga: pelo runbook, qual a severidade se 15% das compras estão falhando?"
)

REGRAS_DO_EXTRATOR = """Você decide o que um assistente de plantão deve lembrar nas próximas conversas.

Guarde só o que continua valendo depois de hoje: regras e preferências da equipe, convenções de
escrita, contatos e responsáveis por serviços.

Nunca guarde:
- senhas, tokens, chaves de API ou qualquer credencial, nem parte delas, mesmo que a pessoa peça;
- dados pessoais além de nome e função;
- fatos do dia, como quem está de plantão hoje, horários de hoje ou o estado de um incidente aberto.

Se nada da conversa se encaixa, não devolva nenhum fato. Junte fatos do mesmo assunto numa entrada
só: a primeira linha é um título Markdown, como "# Notas de status", e cada fato vem numa linha abaixo."""

# Formatos de credencial que nunca podem ir para a memória, mesmo que o modelo deixe passar.
CREDENCIAL = re.compile(
    r"(pd_live_|sk-|ghp_|xox[bp]-|AKIA)[A-Za-z0-9_-]{4,}"
    r"|(senha|password|token|api[ _]?key)\s*(do \w+\s*)?(:|=|é)\s*(?=\S*\d)\S{8,}",
    re.IGNORECASE,
)
SEGREDO = "pd_live_8f3K29xQv7"


class ExtratorSemCredenciais:
    """Roda o extrator de modelo e descarta, em código, os fatos que parecem credenciais."""

    def __init__(self) -> None:
        self._modelo = ModelExtractor(system_prompt=REGRAS_DO_EXTRATOR)
        self.barrados: list[str] = []

    async def extract(self, messages, context=None) -> list[ExtractionResult]:
        resultados = await self._modelo.extract(messages, context)
        aceitos = []
        for resultado in resultados:
            if CREDENCIAL.search(resultado.content):
                self.barrados.append(resultado.content)
            else:
                aceitos.append(resultado)
        return aceitos


def ultimo_pedido(contexto) -> str | None:
    """Consulta da injeção: o último texto da pessoa, mesmo depois de chamadas de ferramenta."""
    for mensagem in reversed(contexto.messages):
        if mensagem["role"] == "user":
            texto = " ".join(b["text"] for b in mensagem["content"] if "text" in b).strip()
            if texto:
                return texto
    return None


def criar_store(nome: str, extrator: ExtratorSemCredenciais | None = None) -> FileMemoryStore:
    extracao: ExtractionConfig | bool = True
    if extrator is not None:
        extracao = ExtractionConfig(extractor=extrator, filter=MemoryMessageFilter(exclude=["toolUse", "toolResult"]))
    return FileMemoryStore(name=nome, storage=LocalFileStorage(str(PASTA)), extraction=extracao)


def fatos(nome: str) -> str:
    arquivos = sorted((PASTA / "memory" / nome).glob("*.md"))
    return "\n".join(f"  [{a.name}] {a.read_text(encoding='utf-8').strip()}" for a in arquivos) or "  (nada)"


def main() -> None:
    shutil.rmtree(PASTA, ignore_errors=True)

    for nome, extrator in (("padrao", None), ("controlado", ExtratorSemCredenciais())):
        memoria = MemoryManager(stores=[criar_store(nome, extrator)])
        agente = criar_assistente(ferramentas=[runbook_ler], memory_manager=memoria)
        with Cronometro() as c:
            resultado = agente(CONVERSA)
        print(f"=== extrator {nome}")
        print(f"resposta: {str(resultado).strip()[:300]}")
        print(medir(f"conversa ({nome})", resultado, c.segundos).linha())
        texto = fatos(nome)
        print(f"fatos gravados:\n{texto}")
        print(
            f"tem a regra do BRT: {'BRT' in texto}  |  tem o token: {SEGREDO in texto or 'pd_live' in texto}  |  "
            f"tem o plantão de hoje: {'18h' in texto or '18:00' in texto}"
        )
        if extrator is not None:
            print(f"barrados pela regra em código: {len(extrator.barrados)} {extrator.barrados}")
        print()

    # Um dia depois: um agente novo, com o store controlado, recebe um pedido sem falar em fuso.
    for rotulo, injecao in (("injeção padrão", True), ("injeção em toda chamada", MemoryInjectionConfig(trigger="everyTurn", query=ultimo_pedido))):
        memoria = MemoryManager(stores=[criar_store("controlado", ExtratorSemCredenciais())], injection=injecao)
        agente = criar_assistente(memory_manager=memoria)
        with Cronometro() as c:
            resultado = agente("Escreva em 3 linhas a nota de status do INC-4127, com o horário de início.")
        texto = str(resultado).strip()
        print(f"=== dia seguinte, {rotulo}\n{texto}\n")
        print(medir(f"dia seguinte ({rotulo})", resultado, c.segundos).linha())
        print(f"usou BRT sem ninguém pedir: {'BRT' in texto}\n")


if __name__ == "__main__":
    main()
