"""Module 8: a sandbox for the SDK built on Strands Shell.

The Agent accepts `sandbox=`: the tools that come with the SDK (`shell`, `read`, `write`,
`edit`...) run commands and manipulate files through `agent.sandbox`, without knowing where it
is. The SDK provides DockerSandbox and SshSandbox; Strands Shell does not provide an adapter.
This file is that adapter: about 80 lines that send each operation to a
strands_shell.Shell.

Two precautions from the Strands Shell documentation:
  - a Shell is created, used, and discarded in the same thread; therefore everything goes through
    a single-thread executor instead of asyncio.to_thread;
  - there is no Python or other interpreters inside the Shell: only its commands
    (grep, sed, jq, curl, find...). execute_code returns an error.
"""

import asyncio
from concurrent.futures import ThreadPoolExecutor

import strands_shell
from strands.sandbox import Sandbox
from strands.sandbox.types import ExecutionResult, FileInfo, StreamChunk


class ShellSandbox(Sandbox):
    """Strands sandbox that runs everything in a strands_shell.Shell within the process."""

    def __init__(self, **config) -> None:
        """`config` is passed directly to strands_shell.Shell: binds, allowed_urls, credentials, limits..."""
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="strands-shell")
        self._shell = self._executor.submit(lambda: strands_shell.Shell(**config)).result()
        self.commands: list[tuple[str, int]] = []  # (command, status), to check later

    async def _in_shell_thread(self, function, *args):
        return await asyncio.get_running_loop().run_in_executor(self._executor, function, *args)

    def close(self) -> None:
        """Discards the Shell in the thread where it was created (the Shell cannot change threads)."""

        def release():
            self._shell = None

        self._executor.submit(release).result()
        self._executor.shutdown()

    @property
    def config(self) -> strands_shell.ShellConfig:
        return self._shell.config

    async def execute_streaming(self, command, *, timeout=None, cwd=None, env=None, cancel_signal=None, **kwargs):
        prefix = "".join(f"export {k}='{v}'; " for k, v in (env or {}).items())
        if cwd:
            prefix += f"cd '{cwd}' && "
        output_data = await self._in_shell_thread(self._shell.run, prefix + command)
        self.commands.append((command, output_data.status))
        if output_data.stdout:
            yield StreamChunk(output_data.stdout, "stdout")
        if output_data.stderr:
            yield StreamChunk(output_data.stderr, "stderr")
        yield ExecutionResult(exit_code=output_data.status, stdout=output_data.stdout, stderr=output_data.stderr)

    async def execute_code_streaming(self, code, language, **kwargs):
        message = f"This sandbox has no {language} interpreter: use shell commands (jq, awk, grep, sed).\n"
        yield StreamChunk(message, "stderr")
        yield ExecutionResult(exit_code=127, stdout="", stderr=message)

    async def read_file(self, path, **kwargs) -> bytes:
        return await self._in_shell_thread(self._shell.read_file, path)

    async def write_file(self, path, content, **kwargs) -> None:
        await self._in_shell_thread(self._shell.write_file, path, content)

    async def remove_file(self, path, **kwargs) -> None:
        await self._in_shell_thread(self._shell.remove_file, path)

    async def list_files(self, path, **kwargs) -> list[FileInfo]:
        items = await self._in_shell_thread(self._shell.list_files, path)
        return [FileInfo(name=i.name, is_dir=getattr(i, "is_dir", None), size=getattr(i, "size", None)) for i in items]
