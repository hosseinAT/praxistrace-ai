#!/bin/sh
set -eu
: "${ACR_NAME:?Missing ACR_NAME}" "${CI_COMMIT_SHA:?Missing commit}"
# Explicit build context. No .git history, local models, runtime data or CI secrets.
context="$(mktemp -d)"
trap 'rm -rf "$context"' EXIT
cp -R Dockerfile .dockerignore locks praxistrace data evaluation "$context/"
az acr build --registry "$ACR_NAME" --image "praxistrace:$CI_COMMIT_SHA" --build-arg PROFILE=cloud "$context"
