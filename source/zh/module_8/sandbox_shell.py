"""模块 8：基于 Strands Shell 构建的 SDK sandbox。

Agent 接受 `sandbox=`：SDK 中自带的工具（`shell`、`read`、`write`、`edit`……）通过
`agent.sandbox` 运行命令和操作文件，而无需知道 sandbox 位于何处。SDK 提供
DockerSandbox 和 SshSandbox；Strands Shell 没有提供适配器。
本文件就是这个适配器：大约 80 行代码，将每个操作发送给
strands_shell.Shell。

Strands Shell 文档中提到的两个注意事项：
  - Shell 必须在创建它的同一线程中使用和释放；因此所有操作都通过单线程
    executor 完成，而不是使用 asyncio.to_thread；
  - Shell 中没有 Python 或其他解释器：只能使用它支持的命令
    （grep、sed、jq、curl、find……）。execute_code 会返回错误。
"""

import asyncio
from concurrent.futures import ThreadPoolExecutor

import strands_shell
from strands.sandbox import Sandbox
from strands.sandbox.types import ExecutionResult, FileInfo, StreamChunk


class ShellSandbox(Sandbox):
    """Strands sandbox，在进程内的 strands_shell.Shell 中执行所有操作。"""

    def __init__(self, **config) -> None:
        """`config` 会直接传递给 strands_shell.Shell：binds、allowed_urls、credentials、limits……"""
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="strands-shell")
        self._shell = self._executor.submit(lambda: strands_shell.Shell(**config)).result()
        self.commands: list[tuple[str, int]] = []  # （命令、状态），供之后检查

    async def _in_shell_thread(self, function, *args):
        return await asyncio.get_running_loop().run_in_executor(self._executor, function, *args)

    def close(self) -> None:
        """在创建 Shell 的线程中释放 Shell（Shell 不能切换线程）。"""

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
        message = f"此 sandbox 中没有 {language} 解释器：请使用 Shell 命令（jq、awk、grep、sed）。\n"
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
