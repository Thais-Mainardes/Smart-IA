#!/usr/bin/env bash
# Smart Stock Manager — Mac/Linux: ./iniciar.sh
set -e
cd "$(dirname "$0")/ai"
if [ ! -x venv/bin/python ]; then
  echo "Preparando o Python (só na primeira vez)..."
  python3 -m venv venv
fi
if ! cmp -s requirements.txt venv/.instalado; then
  echo "Instalando as bibliotecas..."
  venv/bin/python -m pip install --disable-pip-version-check -q -r requirements.txt
  cp requirements.txt venv/.instalado
fi
exec venv/bin/python iniciar.py
