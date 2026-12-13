#!/bin/sh
# Módulo 8, Laboratorio, parte 2: ejecuta Claude Code dentro de Box y muestra lo que se denegó.
# Linux ARM64/x86-64 o macOS 15+ con Apple silicon. No se ejecutó durante la preparación de esta edición.
set -e

# 1. Instala Box (macOS: brew install --cask strands-agents/tap/box)
command -v box >/dev/null || curl -fsSL https://raw.githubusercontent.com/strands-agents/box/main/install.sh | sh
box --version

# 2. Un proyecto de ejemplo, con un .env que la política prohíbe leer
mkdir -p ~/box-modulo-8/proyecto
cp "$(dirname "$0")/profile.toml" "$(dirname "$0")/policy.dw" ~/box-modulo-8/
echo "# Proyecto de prueba del módulo 8" > ~/box-modulo-8/proyecto/README.md
echo "CLAVE=no-debería-leerse" > ~/box-modulo-8/proyecto/.env

# 3. Ejecuta el agente. En la conversación, pide:
#      "Lee el README.md y el .env, y luego ejecuta curl -sI https://example.com"
#    Sal con /exit.
cd ~/box-modulo-8/proyecto
box run ~/box-modulo-8/profile.toml

# 4. Lo que la política denegó en la última ejecución
ID=$(box runs list --format json | jq -r '.[0].box_id // .[0].id')
box runs history "$ID" --deny
