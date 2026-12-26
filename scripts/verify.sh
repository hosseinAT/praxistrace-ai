#!/bin/sh
set -eu
python -m ruff check praxistrace scripts tests
python -m ruff format --check praxistrace scripts tests
python -m mypy praxistrace
python -m pytest -m "not extras and not models" --cov=praxistrace --cov-fail-under=72 -q
python -m praxistrace evaluate --matrix
python -m praxistrace openapi > artifacts/openapi.json
python -c "import json;from pathlib import Path;p=Path;assert json.loads(p('docs/openapi.json').read_text()) == json.loads(p('artifacts/openapi.json').read_text())"
python scripts/check_bundle.py
