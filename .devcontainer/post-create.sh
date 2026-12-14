#!/usr/bin/env bash
# Runs once after the Dev Container is created: installs uv and every class's packages.
set -euo pipefail

UV_VERSION="0.13.10"

if ! command -v uv >/dev/null 2>&1 || [ "$(uv --version | awk '{print $2}')" != "$UV_VERSION" ]; then
  echo "Installing uv $UV_VERSION ..."
  curl -LsSf "https://astral.sh/uv/${UV_VERSION}/install.sh" | sh
fi
export PATH="$HOME/.local/bin:$PATH"
# uv's cache and the projects are on different file systems: copy, without a warning.
export UV_LINK_MODE=copy
uv --version

for project in classes/*/start; do
  if [ -f "$project/pyproject.toml" ]; then
    echo "Installing packages in $project ..."
    (cd "$project" && uv sync --locked)
  fi
done

echo "Done. Next: bash scripts/check-setup.sh"
