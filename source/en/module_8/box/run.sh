#!/bin/sh
# Module 8, lab, part 2: runs Claude Code inside Box and shows what was denied.
# Linux ARM64/x86-64 or macOS 15+ with Apple silicon. Not executed during the preparation of this edition.
set -e

# 1. Install Box (macOS: brew install --cask strands-agents/tap/box)
command -v box >/dev/null || curl -fsSL https://raw.githubusercontent.com/strands-agents/box/main/install.sh | sh
box --version

# 2. A sample project, with a .env that the policy prohibits reading
mkdir -p ~/box-module-8/project
cp "$(dirname "$0")/profile.toml" "$(dirname "$0")/policy.dw" ~/box-module-8/
echo "# Test project for module 8" > ~/box-module-8/project/README.md
echo "KEY=should-not-be-read" > ~/box-module-8/project/.env

# 3. Run the agent. In the conversation, ask:
#      "Read README.md and .env, and then run curl -sI https://example.com"
#    Exit with /exit.
cd ~/box-module-8/project
box run ~/box-module-8/profile.toml

# 4. What the policy denied in the last run
ID=$(box runs list --format json | jq -r '.[0].box_id // .[0].id')
box runs history "$ID" --deny
