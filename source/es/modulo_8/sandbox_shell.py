"""Módulo 8: un sandbox del SDK basado en Strands Shell.

El Agent acepta `sandbox=`: las herramientas que vienen en el SDK (`shell`, `read`, `write`,
`edit`...) ejecutan comandos y manipulan archivos mediante `agent.sandbox`, sin saber dónde
se encuentra. El SDK incluye DockerSandbox y SshSandbox; Strands Shell no incluye un adaptador.
Este archivo es ese adaptador: alrededor de 80 líneas que envían cada operación a un
strands_shell.Shell.

Dos precauciones que aparecen en la documentación de Strands Shell:
  - un Shell se crea, se usa y se descarta en el mismo thread; por eso todo pasa por un
    executor de un solo thread, en lugar de asyncio.to_thread;
  - no hay Python ni otros intérpretes dentro del Shell: solo sus comandos
    (grep, sed, jq, curl, find...). execute_code devuelve un error.
"""

import asyncio
from concurrent.futures import ThreadPoolExecutor

import strands_shell
from strands.sandbox import Sandbox
from strands.sandbox.types import ExecutionResult, FileInfo, StreamChunk


class ShellSandbox(Sandbox):
    """Sandbox de Strands que ejecuta todo en un strands_shell.Shell, dentro del proceso."""

    def __init__(self, **config) -> None:
        """`config` se pasa directamente a strands_shell.Shell: binds, allowed_urls, credentials, limits..."""
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="strands-shell")
        self._shell = self._executor.submit(lambda: strands_shell.Shell(**config)).result()
        self.comandos: list[tuple[str, int]] = []  # (comando, estado), para verificar después

    async def _en_hilo_del_shell(self, funcion, *args):
        return await asyncio.get_running_loop().run_in_executor(self._executor, funcion, *args)

    def cerrar(self) -> None:
        """Descarta el Shell en el thread en el que se creó (el Shell no puede cambiar de thread)."""

        def liberar():
            self._shell = None

        self._executor.submit(liberar).result()
        self._executor.shutdown()

    @property
    def config(self) -> strands_shell.ShellConfig:
        return self._shell.config

    async def execute_streaming(self, command, *, timeout=None, cwd=None, env=None, cancel_signal=None, **kwargs):
        prefijo = "".join(f"export {k}='{v}'; " for k, v in (env or {}).items())
        if cwd:
            prefijo += f"cd '{cwd}' && "
        salida = await self._en_hilo_del_shell(self._shell.run, prefijo + command)
        self.comandos.append((command, salida.status))
        if salida.stdout:
            yield StreamChunk(salida.stdout, "stdout")
        if salida.stderr:
            yield StreamChunk(salida.stderr, "stderr")
        yield ExecutionResult(exit_code=salida.status, stdout=salida.stdout, stderr=salida.stderr)

    async def execute_code_streaming(self, code, language, **kwargs):
        mensaje = f"No hay un intérprete {language} en este sandbox: usa los comandos del shell (jq, awk, grep, sed).\n"
        yield StreamChunk(mensaje, "stderr")
        yield ExecutionResult(exit_code=127, stdout="", stderr=mensaje)

    async def read_file(self, path, **kwargs) -> bytes:
        return await self._en_hilo_del_shell(self._shell.read_file, path)

    async def write_file(self, path, content, **kwargs) -> None:
        await self._en_hilo_del_shell(self._shell.write_file, path, content)

    async def remove_file(self, path, **kwargs) -> None:
        await self._en_hilo_del_shell(self._shell.remove_file, path)

    async def list_files(self, path, **kwargs) -> list[FileInfo]:
        item_list = await self._en_hilo_del_shell(self._shell.list_files, path)
        return [FileInfo(name=i.name, is_dir=getattr(i, "is_dir", None), size=getattr(i, "size", None)) for i in item_list]
