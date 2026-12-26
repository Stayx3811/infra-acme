#!/usr/bin/env sh
# Lance le tableau de bord sous Linux ou macOS : ./lancer.sh [options]
cd "$(dirname "$0")" || exit 1

for python in python3.14 python3.13 python3.12 python3.11 python3; do
  if command -v "$python" >/dev/null 2>&1 &&
     "$python" -c 'import sys; sys.exit(sys.version_info < (3, 11))' 2>/dev/null; then
    exec "$python" lancer.py "$@"
  fi
done

echo "Python 3.11 ou plus récent est introuvable."
echo "  Debian, Ubuntu : sudo apt install python3"
echo "  Fedora         : sudo dnf install python3"
echo "  macOS          : brew install python"
exit 1
