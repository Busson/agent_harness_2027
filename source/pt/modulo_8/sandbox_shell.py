"""Módulo 8: um sandbox do SDK feito sobre o Strands Shell.

O Agent aceita `sandbox=`: as ferramentas que vêm no SDK (`shell`, `read`, `write`,
`edit`...) rodam comandos e mexem em arquivos pelo `agent.sandbox`, sem saber onde ele
está. O SDK traz DockerSandbox e SshSandbox; o Strands Shell não traz um adaptador.
Este arquivo é esse adaptador: cerca de 80 linhas que mandam cada operação para um
strands_shell.Shell.

Dois cuidados que vêm da documentação do Strands Shell:
  - um Shell é criado, usado e descartado na mesma thread; por isso tudo passa por um
    executor de uma thread só, em vez de asyncio.to_thread;
  - não há Python nem outros interpretadores dentro do Shell: só os comandos dele
    (grep, sed, jq, curl, find...). execute_code devolve erro.
"""

import asyncio
from concurrent.futures import ThreadPoolExecutor

import strands_shell
from strands.sandbox import Sandbox
from strands.sandbox.types import ExecutionResult, FileInfo, StreamChunk


class ShellSandbox(Sandbox):
    """Sandbox do Strands que executa tudo num strands_shell.Shell, dentro do processo."""

    def __init__(self, **config) -> None:
        """`config` vai direto para strands_shell.Shell: binds, allowed_urls, credentials, limits..."""
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="strands-shell")
        self._shell = self._executor.submit(lambda: strands_shell.Shell(**config)).result()
        self.comandos: list[tuple[str, int]] = []  # (comando, status), para conferir depois

    async def _na_thread_do_shell(self, funcao, *args):
        return await asyncio.get_running_loop().run_in_executor(self._executor, funcao, *args)

    def fechar(self) -> None:
        """Descarta o Shell na thread em que ele foi criado (o Shell não pode mudar de thread)."""

        def soltar():
            self._shell = None

        self._executor.submit(soltar).result()
        self._executor.shutdown()

    @property
    def config(self) -> strands_shell.ShellConfig:
        return self._shell.config

    async def execute_streaming(self, command, *, timeout=None, cwd=None, env=None, cancel_signal=None, **kwargs):
        prefixo = "".join(f"export {k}='{v}'; " for k, v in (env or {}).items())
        if cwd:
            prefixo += f"cd '{cwd}' && "
        saida = await self._na_thread_do_shell(self._shell.run, prefixo + command)
        self.comandos.append((command, saida.status))
        if saida.stdout:
            yield StreamChunk(saida.stdout, "stdout")
        if saida.stderr:
            yield StreamChunk(saida.stderr, "stderr")
        yield ExecutionResult(exit_code=saida.status, stdout=saida.stdout, stderr=saida.stderr)

    async def execute_code_streaming(self, code, language, **kwargs):
        mensagem = f"Não há interpretador {language} neste sandbox: use os comandos do shell (jq, awk, grep, sed).\n"
        yield StreamChunk(mensagem, "stderr")
        yield ExecutionResult(exit_code=127, stdout="", stderr=mensagem)

    async def read_file(self, path, **kwargs) -> bytes:
        return await self._na_thread_do_shell(self._shell.read_file, path)

    async def write_file(self, path, content, **kwargs) -> None:
        await self._na_thread_do_shell(self._shell.write_file, path, content)

    async def remove_file(self, path, **kwargs) -> None:
        await self._na_thread_do_shell(self._shell.remove_file, path)

    async def list_files(self, path, **kwargs) -> list[FileInfo]:
        itens = await self._na_thread_do_shell(self._shell.list_files, path)
        return [FileInfo(name=i.name, is_dir=getattr(i, "is_dir", None), size=getattr(i, "size", None)) for i in itens]
