#!/bin/zsh
set -eu
cd "${0:A:h}"
umask 077
exec "${MACROPULSE_PYTHON:-$HOME/venvs/mp-dev/bin/python}" -I web/briefing_key.py
