#!/bin/bash
# Prepares a Claude Code cloud session: a current uv, both CPython 3.15 builds, the project's tools.
# Does nothing on a local machine. Stdout becomes session context, so setup output goes to a log.
[ "$CLAUDE_CODE_REMOTE" = "true" ] || exit 0
cd "$CLAUDE_PROJECT_DIR" || exit 0
log=/tmp/cloud-session-start.log
: >"$log"
problems=()

# `uv tool` installs here. Put it first so an older preinstalled uv doesn't win.
export PATH="$HOME/.local/bin:$PATH"
[ -n "$CLAUDE_ENV_FILE" ] && echo 'export PATH="$HOME/.local/bin:$PATH"' >>"$CLAUDE_ENV_FILE"

# uv only knows the Python builds that existed when it was released. Any uv command in this folder
# fails when uv is older than required-version in pyproject.toml, so upgrade from outside it.
if ! uv python list --only-installed >>"$log" 2>&1; then
  (cd / && uv tool install --force uv) >>"$log" 2>&1 || problems+=("Could not upgrade uv from PyPI.")
  hash -r
fi

if ! uv python install 3.15 3.15t >>"$log" 2>&1; then
  problems+=("Could not install CPython 3.15 and 3.15t. The environment probably blocks releases.astral.sh: ask the user to add it to the allowed domains (see README.md). Don't benchmark on another Python version.")
elif ! uv sync --locked >>"$log" 2>&1; then
  problems+=("uv sync --locked failed.")
fi

if [ ${#problems[@]} -eq 0 ]; then
  echo "Cloud setup finished: $(uv --version), $(uv run python -V) and 3.15t are ready."
else
  echo "Cloud setup problems (details in $log):"
  printf -- '- %s\n' "${problems[@]}"
fi
exit 0
