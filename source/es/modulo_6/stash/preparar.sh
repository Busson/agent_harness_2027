#!/bin/sh
# Módulo 6, Laboratorio, parte 2: crea el mount "guardia" y guarda las notas de la memoria del módulo.
# No se probó en el entorno en el que se escribió el libro. Ejecútalo en Linux o en WSL, desde la carpeta source:
#   sh modulo_6/stash/preparar.sh
set -eu

stash daemon start || true
stash create guardia --config modulo_6/stash/stash.toml
until stash status guardia | grep -q "ready"; do sleep 2; done

# Cada archivo de la memoria del ejercicio (salida/memoria/) se convierte en una nota local de Stash.
# Stash solicita un título y secciones conocidas; los hechos van en "## Key facts".
for archivo in modulo_6/salida/memoria/*.md; do
    nombre=$(basename "$archivo" .md)
    [ "$nombre" = "INDICE" ] && continue
    {
        head -n 1 "$archivo"
        echo
        echo "## Key facts"
        tail -n +2 "$archivo" | grep -v '^$'
    } | stash note save guardia --topic "$nombre"
done

ls -R /tmp/guardia-contexto | head -40
