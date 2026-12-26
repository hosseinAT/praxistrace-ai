#!/bin/sh
set -eu
: "${ACR_NAME:?}" "${CI_COMMIT_SHA:?}" "${AZURE_GROUP:?}" "${AZURE_APP:?}"
registry=$(az acr show -n "$ACR_NAME" --query loginServer -o tsv)
image="$registry/praxistrace:$CI_COMMIT_SHA"
az containerapp update --resource-group "$AZURE_GROUP" --name "$AZURE_APP" --image "$image" -o none
for attempt in $(seq 1 36); do
  ready=$(az containerapp show -g "$AZURE_GROUP" -n "$AZURE_APP" --query properties.latestReadyRevisionName -o tsv)
  if [ -n "$ready" ]; then
    actual=$(az containerapp revision show -g "$AZURE_GROUP" -n "$AZURE_APP" --revision "$ready" --query 'properties.template.containers[0].image' -o tsv)
    if [ "$actual" = "$image" ]; then
      printf 'Ready revision %s\n' "$ready"
      exit 0
    fi
  fi
  sleep 10
done
echo "New revision did not become ready in time." >&2
exit 1
