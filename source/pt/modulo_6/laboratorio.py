"""Módulo 6, laboratório: o assistente de plantão que retoma a sessão e respeita um orçamento.

Parte 1. A conversa fica numa sessão em arquivos (FileSessionManager): feche o programa, abra de
novo com o mesmo --sessao e continue de onde parou. Cada pergunta tem um orçamento de tokens; se
ele acabar no meio da investigação, o assistente para e responde com o que já apurou. Resultados
grandes de ferramentas vão para arquivos (ContextOffloader).

Parte 2. Com --stash, o assistente ganha acesso a um diretório montado pelo Stash: ferramentas
genéricas de leitura (listar, ler, buscar) e uma para chamar ferramentas das fontes MCP do Stash.
Nenhuma ferramenta é de uma fonte específica; cada fonte nova aparece como arquivos. O Stash roda
em Linux e macOS; veja stash/stash.toml e stash/preparar.sh.

Rode da pasta source/pt:
    python -m modulo_6.laboratorio
    python -m modulo_6.laboratorio --sessao ontem --orcamento 6000
    python -m modulo_6.laboratorio --stash /tmp/plantao-contexto
    python -m modulo_6.laboratorio --pergunta "..."      # uma pergunta só, sem conversa
"""

import argparse
import json
import re
import shutil
import subprocess
from pathlib import Path

from strands import tool
from strands.session import FileSessionManager
from strands.vended_plugins.context_offloader import ContextOffloader, FileStorage

from comum.metricas import Cronometro, medir
from comum.passos import MostrarPassos
from modulo_6.assistente import FERRAMENTAS, PROMPT, SAIDA, criar_assistente
from modulo_6.orcamento import fechar_com_o_que_tem

PROMPT_STASH = (
    "\n\nVocê também tem um diretório de contexto montado pelo Stash. Comece lendo os arquivos de "
    "_sources/, que dizem o que cada fonte tem e como lê-la. As notas da equipe ficam em "
    "local/memories/. Leia só o que a pergunta pede."
)


def ferramentas_do_stash(raiz: Path, mount: str):
    """Ferramentas genéricas sobre o diretório montado. Valem para qualquer fonte."""

    def dentro(caminho: str) -> Path:
        alvo = (raiz / caminho.lstrip("/")).resolve()
        if alvo != raiz.resolve() and raiz.resolve() not in alvo.parents:
            raise ValueError("Use caminhos relativos ao diretório de contexto.")
        return alvo

    @tool
    def contexto_listar(caminho: str = "") -> list[str]:
        """Lista arquivos e pastas de um caminho do diretório de contexto (pastas terminam em /).

        Args:
            caminho: Caminho relativo à raiz do diretório de contexto; vazio para a raiz.
        """
        pasta = dentro(caminho)
        return sorted(f"{p.name}/" if p.is_dir() else p.name for p in pasta.iterdir())

    @tool
    def contexto_ler(caminho: str, inicio: int = 1, linhas: int = 200) -> str:
        """Lê um arquivo do diretório de contexto, a partir de uma linha.

        Args:
            caminho: Caminho relativo à raiz, por exemplo _sources/runbooks.md.
            inicio: Primeira linha a ler, contando de 1.
            linhas: Quantas linhas ler.
        """
        texto = dentro(caminho).read_text(encoding="utf-8").splitlines()
        trecho = texto[inicio - 1 : inicio - 1 + linhas]
        resto = len(texto) - (inicio - 1 + len(trecho))
        return "\n".join(trecho) + (f"\n[... mais {resto} linhas]" if resto > 0 else "")

    @tool
    def contexto_buscar(texto: str, caminho: str = "") -> list[str]:
        """Busca um texto, sem diferenciar maiúsculas, nos arquivos de um caminho do diretório de contexto.

        Args:
            texto: O que procurar.
            caminho: Pasta onde procurar, relativa à raiz; vazio para tudo.
        """
        padrao = re.compile(re.escape(texto), re.IGNORECASE)
        achados = []
        for arquivo in sorted(dentro(caminho).rglob("*")):
            if arquivo.is_file() and arquivo.suffix in {".md", ".json", ".txt"}:
                for numero, linha in enumerate(arquivo.read_text(encoding="utf-8").splitlines(), 1):
                    if padrao.search(linha):
                        achados.append(f"{arquivo.relative_to(raiz).as_posix()}:{numero}: {linha.strip()[:200]}")
        return achados[:50] or ["nada encontrado"]

    @tool
    def contexto_chamar(fonte: str, ferramenta: str, entrada: dict) -> str:
        """Chama uma ferramenta de uma fonte MCP do Stash. O esquema de cada ferramenta está em mcp/<fonte>/_tools/.

        O resultado também fica gravado em mcp/<fonte>/_tools_results/.

        Args:
            fonte: Nome da fonte, como em _sources/.
            ferramenta: Nome da ferramenta, como em mcp/<fonte>/_tools/.
            entrada: Os argumentos da ferramenta.
        """
        if not shutil.which("stash"):
            raise RuntimeError("O comando stash não está no PATH desta máquina.")
        saida = subprocess.run(
            ["stash", "tool", "call", mount, f"{fonte}/{ferramenta}", "--input", json.dumps(entrada)],
            capture_output=True,
            text=True,
            timeout=120,
        )
        if saida.returncode != 0:
            raise RuntimeError(saida.stderr.strip() or f"stash saiu com código {saida.returncode}")
        return saida.stdout

    return [contexto_listar, contexto_ler, contexto_buscar, contexto_chamar]


def perguntar(agente, pergunta: str, orcamento: int) -> None:
    with Cronometro() as c:
        resultado = agente(pergunta, limits={"total_tokens": orcamento})
    medida = medir("pergunta", resultado, c.segundos)
    if resultado.stop_reason.startswith("limit_"):
        print(f"\n[orçamento de {orcamento} tokens esgotado ({resultado.stop_reason}); respondendo com o que já apurei]")
        final = fechar_com_o_que_tem(agente)
        print(f"\n{str(final).strip()}")
        # A resposta de fechamento entra na sessão, para a conversa continuar dela.
        agente.messages.append({"role": "user", "content": [{"text": "(orçamento esgotado: resuma o que já foi apurado)"}]})
        agente.messages.append(final.message)
    print(f"\n[{medida.linha().strip()}  parada={resultado.stop_reason}]")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--sessao", default="plantao", help="id da sessão; o mesmo id retoma a conversa")
    parser.add_argument("--orcamento", type=int, default=20000, help="tokens (entrada + saída) por pergunta")
    parser.add_argument("--stash", help="diretório montado pelo Stash, como /tmp/plantao-contexto")
    parser.add_argument("--mount", default="plantao", help="nome do mount no Stash, para chamar ferramentas")
    parser.add_argument("--pergunta", help="faz uma pergunta só e sai")
    args = parser.parse_args()

    ferramentas = list(FERRAMENTAS)
    prompt = PROMPT
    if args.stash:
        ferramentas += ferramentas_do_stash(Path(args.stash), args.mount)
        prompt += PROMPT_STASH

    agente = criar_assistente(
        ferramentas=ferramentas,
        prompt=prompt,
        session_manager=FileSessionManager(session_id=args.sessao, storage_dir=str(SAIDA / "lab_sessoes")),
        plugins=[ContextOffloader(storage=FileStorage(str(SAIDA / "lab_artefatos")))],
        callback_handler=MostrarPassos(),
    )
    print(f"Sessão {args.sessao!r}: {len(agente.messages)} mensagens de antes. Orçamento: {args.orcamento} tokens por pergunta.")

    if args.pergunta:
        perguntar(agente, args.pergunta, args.orcamento)
        return
    print("Digite sua pergunta (ou 'sair').")
    while True:
        try:
            pergunta = input("\nvocê> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if pergunta.lower() in {"sair", "exit", "quit"}:
            break
        if pergunta:
            perguntar(agente, pergunta, args.orcamento)


if __name__ == "__main__":
    main()
