#!/bin/zsh
set -eu
source_dir="${0:A:h}"
cd "$source_dir"
exec "$HOME/venvs/mp-dev/bin/python" -B ../publish/preview.py --source "$source_dir" "$@"
