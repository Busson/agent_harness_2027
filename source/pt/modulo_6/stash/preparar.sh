#!/bin/sh
# Módulo 6, laboratório, parte 2: cria o mount "plantao" e grava as notas da memória do módulo.
# Não testado no ambiente em que o livro foi escrito. Rode no Linux ou no WSL, da pasta source:
#   sh modulo_6/stash/preparar.sh
set -eu

stash daemon start || true
stash create plantao --config modulo_6/stash/stash.toml
until stash status plantao | grep -q "ready"; do sleep 2; done

# Cada arquivo da memória do exercício (saida/memoria/) vira uma nota local do Stash.
# O Stash pede um título e seções conhecidas; os fatos vão em "## Key facts".
for arquivo in modulo_6/saida/memoria/*.md; do
    nome=$(basename "$arquivo" .md)
    [ "$nome" = "INDICE" ] && continue
    {
        head -n 1 "$arquivo"
        echo
        echo "## Key facts"
        tail -n +2 "$arquivo" | grep -v '^$'
    } | stash note save plantao --topic "$nome"
done

ls -R /tmp/plantao-contexto | head -40
