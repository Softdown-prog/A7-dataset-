#!/usr/bin/env bash
set -euo pipefail
[[ "${GITHUB_SHA:-}" =~ ^[a-f0-9]{40}$ ]] || exit 2
# Existing runner only. No persistent library/weights/docker socket inside container.
image="a7-dataset-manager-generator:$GITHUB_SHA"
docker build --target generator -t "$image" .
mkdir -p out/assets
input="$(realpath out/selected/vps)"
output="$(realpath out/assets)"
for request in "$input"/*.json; do
  [[ -f "$request" && ! -L "$request" ]] || exit 2
  id="$(basename "$request" .json)"
  [[ "$id" =~ ^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$ ]] || exit 2
  docker run --rm --network none --read-only --tmpfs /tmp --cap-drop ALL \
    --security-opt no-new-privileges --user "$(id -u):$(id -g)" \
    -v "$input:/requests:ro" -v "$output:/results" --entrypoint python "$image" \
    -m a7_dataset.asset_request --request "/requests/$id.json" --output "/results/$id" --revision "$GITHUB_SHA"
done
