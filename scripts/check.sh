#!/usr/bin/env bash
# All quality gates. "Green" means this script exits 0.
set -euo pipefail
cd "$(dirname "$0")/.."
unset VIRTUAL_ENV   # never use another project's active venv
PKG_IMPORT="$(python3 - <<'PY'
import tomllib; d = tomllib.load(open("pyproject.toml", "rb"))
print(d["project"]["name"].replace("-", "_"))
PY
)"
step() { printf '\n\033[1m== %s\033[0m\n' "$*"; }

step "sync"
# Every extra but `local` and `colbert` (both pull in torch, gigabytes): their adapters run on fakes here.
if [ -f uv.lock ]; then uv sync --all-extras --no-extra local --no-extra colbert --frozen; else uv sync --all-extras --no-extra local --no-extra colbert; fi
step "ruff check";   uv run ruff check .
step "ruff format";  uv run ruff format --check .
step "import layers"; uv run python scripts/check_layers.py   # design/current.md §3.1
step "simplicity";   uv run python scripts/check_simple.py   # CONTRIBUTING.md "Keep it simple"
step "pyright";      uv run pyright
step "pytest (default suite + coverage)"
uv run pytest --cov="src/${PKG_IMPORT}" --cov-branch --cov-report=term-missing:skip-covered --cov-fail-under=90
step "build";        rm -rf dist && uv build
step "wheel smoke test (fresh venv, no extras)"
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
uv venv -q "$TMP/venv"
uv pip install -q --python "$TMP/venv/bin/python" dist/*.whl
"$TMP/venv/bin/python" - <<PY
import importlib, sys
m = importlib.import_module("${PKG_IMPORT}")
assert m.__version__, "missing __version__"
from ragcourt.testing import corpus_path
corpus = sorted(p.name for p in corpus_path().iterdir())
assert len(corpus) == 13, f"the bundled corpus is not in the wheel: {corpus}"
print("import ok:", m.__name__, m.__version__, "and the bundled corpus")
PY
(cd "$TMP" && "$TMP/venv/bin/ragcourt" demo -q > /dev/null && test -f .ragcourt/demo/report.html)   # the recording is in the wheel
if [ -f examples/quickstart.py ]; then   # the README quickstart, with only the wheel installed
  (cd "$TMP" && "$TMP/venv/bin/python" "$OLDPWD/examples/quickstart.py")
fi
printf '\n\033[32mALL GATES GREEN\033[0m\n'
