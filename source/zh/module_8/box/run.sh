#!/bin/sh
# 模块 8，实验，第 2 部分：在 Box 中运行 Claude Code，并显示被拒绝的内容。
# Linux ARM64/x86-64 或 macOS 15+ 搭载 Apple silicon。本版本准备过程中未执行。
set -e

# 1. 安装 Box（macOS：brew install --cask strands-agents/tap/box）
command -v box >/dev/null || curl -fsSL https://raw.githubusercontent.com/strands-agents/box/main/install.sh | sh
box --version

# 2. 一个示例项目，其中包含一个策略禁止读取的 .env
mkdir -p ~/box-module-8/project
cp "$(dirname "$0")/profile.toml" "$(dirname "$0")/policy.dw" ~/box-module-8/
echo "# 模块 8 测试项目" > ~/box-module-8/project/README.md
echo "KEY=should-not-be-read" > ~/box-module-8/project/.env

# 3. 运行智能体。在对话中请求：
#      "读取 README.md 和 .env，然后运行 curl -sI https://example.com"
#    使用 /exit 退出。
cd ~/box-module-8/project
box run ~/box-module-8/profile.toml

# 4. 上次执行中策略拒绝的内容
ID=$(box runs list --format json | jq -r '.[0].box_id // .[0].id')
box runs history "$ID" --deny
