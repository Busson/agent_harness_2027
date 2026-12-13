#!/bin/sh
# Module 6, Lab, part 2: creates the "on_call" mount and records the module memory notes.
# Not tested in the environment where the book was written. Run on Linux or in WSL, from the source folder:
#   sh module_6/stash/prepare.sh
set -eu

stash daemon start || true
stash create on_call --config module_6/stash/stash.toml
until stash status on_call | grep -q "ready"; do sleep 2; done

# Each memory file from the exercise (output_data/memory_store/) becomes a local Stash note.
# Stash requires a title and known sections; the facts go in "## Key facts".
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
