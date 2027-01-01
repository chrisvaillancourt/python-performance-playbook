#!/bin/bash
# Installs Python 3.15 for one agent of the test and writes the input.
set -e
export PATH="$HOME/.local/bin:$PATH"
(cd / && uv tool install --quiet --force uv)  # An older uv doesn't know Python 3.15.
hash -r
uv python install --quiet 3.15 3.15t
uv run --no-project -p 3.15+gil python make_data.py data
echo "$(uv --version), $(uv run --no-project -p 3.15+gil python -V), input in data/: $(ls data | tr '\n' ' ')"
