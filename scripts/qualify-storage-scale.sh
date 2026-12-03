#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
sdk="${NOQERI:-noqeri}"
command -v "$sdk" >/dev/null 2>&1 || { echo "BLOCKED: Noqeri SDK unavailable" >&2; exit 2; }
[[ -f ../Noqeri/Lib/std/file.noqeri ]] || { echo "BLOCKED: sibling Noqeri stdlib unavailable" >&2; exit 2; }
rows="${NOESQL_SCALE_ROWS:-100000}"
[[ "$rows" =~ ^[1-9][0-9]{3,6}$ ]] && (( rows >= 1000 && rows <= 1000000 )) || { echo "Rows must be 1000..1000000" >&2; exit 2; }
work="$(mktemp -d "${TMPDIR:-/tmp}/noesql-scale.XXXXXXXX")"
trap 'rm -rf -- "$work"' EXIT
need=$((rows * 8256 + 67108864))
available="$(df -Pk "$work" | awk 'NR==2 {print $4}')"
[[ "$available" =~ ^[0-9]+$ ]] && (( available * 1024 >= need )) || { echo "Insufficient disk space for scale workload" >&2; exit 2; }
export NOESQL_SCALE_ROWS="$rows" NOESQL_SCALE_DIR="$work/scale.noeql"
if [[ -x /usr/bin/time ]]; then
    /usr/bin/time -v "$sdk" run tests/qualify_disk_scale.noqeri
else
    "$sdk" run tests/qualify_disk_scale.noqeri
fi
