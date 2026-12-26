#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
if [ ! -x .venv/bin/python ]; then
  python3 -m venv .venv
fi
.venv/bin/python -m pip install -r locks/core.txt
export PT_MODE=demo PT_ALLOW_CLOUD=false PT_ENCODER=hash PT_GENERATOR=extractive PT_BACKEND=numpy PT_PIPELINE=native
exec .venv/bin/python -m praxistrace serve
