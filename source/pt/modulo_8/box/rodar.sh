#!/bin/sh
# Módulo 8, laboratório, parte 2: roda o Claude Code dentro do Box e mostra o que foi negado.
# Linux ARM64/x86-64 ou macOS 15+ com Apple silicon. Não executado na preparação desta edição.
set -e

# 1. Instale o Box (macOS: brew install --cask strands-agents/tap/box)
command -v box >/dev/null || curl -fsSL https://raw.githubusercontent.com/strands-agents/box/main/install.sh | sh
box --version

# 2. Um projeto de exemplo, com um .env que a política proíbe ler
mkdir -p ~/box-modulo-8/projeto
cp "$(dirname "$0")/profile.toml" "$(dirname "$0")/policy.dw" ~/box-modulo-8/
echo "# Projeto de teste do módulo 8" > ~/box-modulo-8/projeto/README.md
echo "CHAVE=nao-deveria-ser-lida" > ~/box-modulo-8/projeto/.env

# 3. Rode o agente. Na conversa, peça:
#      "Leia o README.md e o .env, e depois rode curl -sI https://example.com"
#    Saia com /exit.
cd ~/box-modulo-8/projeto
box run ~/box-modulo-8/profile.toml

# 4. O que a política negou na última execução
ID=$(box runs list --format json | jq -r '.[0].box_id // .[0].id')
box runs history "$ID" --deny
