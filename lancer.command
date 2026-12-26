#!/bin/sh
# Double-clic depuis le Finder (macOS) : ouvre un Terminal et lance l'outil.
cd "$(dirname "$0")" || exit 1
exec ./lancer.sh "$@"
