#!/usr/bin/env bash
# Explicit manager operation on the existing self-hosted runner.
set -euo pipefail
operation="${1:?Specify generate, train or list}"
if [[ $# != 1 ]]; then
  printf 'Unexpected positional arguments\n' >&2
  exit 2
fi
case "$operation" in
  generate)
    target=generator
    args=(generate --id "${DATASET_ID:?Dataset ID required}" --seed "${DATASET_SEED:-729}" --size "${DATASET_SIZE:-96}")
    case "${DATASET_PROFILE:?Profile required}" in
      extended)
        args+=(--kind primitive --profile extended)
        ;;
      objects-v2|objects-diverse-v1)
        args+=(--kind object --profile "$DATASET_PROFILE")
        ;;
      anatomy-v1)
        args+=(--kind anatomy --profile anatomy-v1)
        ;;
      appearance-v1)
        args+=(--kind appearance --profile appearance-v1)
        ;;
      *)
        printf 'Unsupported dataset profile\n' >&2
        exit 2
        ;;
    esac
    if [[ "$DATASET_PROFILE" == anatomy-v1 || "$DATASET_PROFILE" == appearance-v1 ]]; then
      args+=(--count "${DATASET_COUNT:?Total count required}")
    else
      args+=(--train-count "${DATASET_COUNT:?Train candidate count required}"
             --validation-count "${VALIDATION_COUNT:?Validation count required}"
             --test-count "${TEST_COUNT:?Test count required}")
    fi
    case "${RECIPES_ONLY:-false}" in
      true) args+=(--recipes-only) ;;
      false) ;;
      *) exit 2 ;;
    esac
    case "${DATASET_MATERIALS:-false}" in
      true)
        if [[ "$DATASET_PROFILE" != extended ]]; then
          printf 'Materials are built into objects, anatomy and appearance\n' >&2
          exit 2
        fi
        args+=(--materials)
        ;;
      false) ;;
      *) exit 2 ;;
    esac
    ;;
  train)
    target=training
    args=(train --dataset "${DATASET_ID:?Dataset ID required}" --run "${TRAINING_ID:?Run ID required}"
          --epochs "${EPOCHS:-25}" --batch-size "${BATCH_SIZE:-64}" --seed "${TRAINING_SEED:-729}")
    if [[ -n "${THREADS:-}" ]]; then args+=(--threads "$THREADS"); fi
    ;;
  list)
    target=generator
    args=(list)
    ;;
  *)
    printf 'Unsupported operation\n' >&2
    exit 2
    ;;
esac

# Existing operator-controlled persistent location. No permission changes.
root="${A7_DATASET_LIBRARY_DIR:-${A7_DATASET_RUNS_DIR:-$HOME/a7-dataset-runs}/library}"
if [[ "$operation" == list && ! -e "$root" ]]; then
  printf '{"datasets":[],"runs":[],"invalid":[]}\n'
  printf 'Catalog directory not initialized; no changes made.\n' >&2
  exit 0
fi
if [[ "$operation" == train && ! -d "$root" ]]; then
  printf 'Catalog directory does not exist. Generate a dataset first.\n' >&2
  exit 2
fi
if [[ "$operation" == generate ]]; then mkdir -p "$root"; fi
root="$(realpath "$root")"
[[ -d "$root" ]] || exit 2
revision="${GITHUB_SHA:?Commit identity required}"
[[ "$revision" =~ ^[a-f0-9]{40}$ ]] || exit 2
image="a7-dataset-manager-$target:$revision"
docker build --target "$target" -t "$image" .
if [[ "$target" == training ]]; then
  docker run --rm --entrypoint python "$image" -c 'import torch; print("torch",torch.__version__); assert torch.__version__.split("+")[0]=="2.9.1"; m=torch.nn.Linear(2,1); m(torch.ones(1,2)).sum().backward()'
fi
mount="$root:/data"
if [[ "$operation" == list ]]; then mount="$mount:ro"; fi
# No CPU/RAM/thread/duration quotas; only explicit optional thread argument.
# The manager publishes immutable records and keeps payloads on the host.
time docker run --rm --user "$(id -u):$(id -g)" -v "$mount" --entrypoint python "$image" \
  -m a7_dataset.manager --root /data "${args[@]}"
if [[ -n "${GITHUB_STEP_SUMMARY:-}" ]]; then
  printf 'Manager operation: %s\n\nRevision: %s\n\nLocal persistent library: %s\n\nNo dataset or weights uploaded; no automatic promotion.\n' \
    "$operation" "$revision" "$root" >> "$GITHUB_STEP_SUMMARY"
fi
