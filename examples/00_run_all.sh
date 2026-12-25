#!/usr/bin/env bash
# Design every example circuit, one after the other, and print the results table.
#   ./examples/00_run_all.sh RUNS_DIR [JOBS]        about 2 hours with 4 jobs
#   ./examples/00_run_all.sh --smoke                only validate the requirements
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
if [ "${1:-}" = "--smoke" ]; then
    for f in "$here"/*.yaml; do scitex-eda requirements validate "$f"; done
    exit
fi
runs=${1:?RUNS_DIR is missing}
mkdir -p "$runs"
for f in "$here"/*.yaml; do
    name=$(basename "$f" .yaml)
    scitex-eda requirements freeze "$f" -o "$runs/$name.lock.json"
    scitex-eda flow execute "$runs/$name.lock.json" --run-dir "$runs/$name" --jobs "${2:-4}" || echo "$name: not a pass"
done
scitex-eda result show "$runs"/*/ --format markdown
