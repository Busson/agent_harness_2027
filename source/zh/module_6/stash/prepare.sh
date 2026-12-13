#!/bin/sh
# 模块 6，实验，第 2 部分：创建“on_call”挂载，并记录模块内存的笔记。
# 未在撰写本书所用的环境中测试。请在 Linux 或 WSL 中，从 source 文件夹运行：
#   sh module_6/stash/prepare.sh
set -eu

stash daemon start || true
stash create on_call --config module_6/stash/stash.toml
until stash status on_call | grep -q "ready"; do sleep 2; done

# 内存中的每个练习文件（output_data/memory_store/）都会成为 Stash 的本地笔记。
# Stash 要求提供标题和已知分区；事实内容放在“## Key facts”中。
for file in module_6/output_data/memory_store/*.md; do
    name=$(basename "$file" .md)
    [ "$name" = "INDEX" ] && continue
    {
        head -n 1 "$file"
        echo
        echo "## Key facts"
        tail -n +2 "$file" | grep -v '^$'
    } | stash note save on_call --topic "$name"
done

ls -R /tmp/on-call-context | head -40
