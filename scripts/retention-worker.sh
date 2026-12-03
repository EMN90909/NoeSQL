#!/usr/bin/env bash
# Run as a supervised process or from cron with --once. Explicit series
# allowlist prevents accidentally opening unrelated databases.
set -euo pipefail
once=0
if [[ "${1:-}" == --once ]]; then once=1; shift; fi
if (( $# < 2 )); then
    echo "usage: $0 [--once] database.noeql series [series ...]" >&2
    exit 2
fi
db=$1; shift
[[ "$db" == *.noeql && -f "$db/HEAD" ]] || { echo "existing .noeql database required" >&2; exit 2; }
for series in "$@"; do
    [[ "$series" =~ ^[a-z_][a-z0-9_]{0,39}$ ]] || { echo "invalid series" >&2; exit 2; }
done
interval="${NOESQL_RETENTION_INTERVAL:-60}"
[[ "$interval" =~ ^[1-9][0-9]{0,5}$ ]] || { echo "invalid interval" >&2; exit 2; }
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
while true; do
    for series in "$@"; do
        "$root/bin/noesql" noeql "$db" "model ts $series sweep {}"
    done
    (( once == 0 )) || exit 0
    sleep "$interval"
done
