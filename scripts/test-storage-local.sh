#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
sdk="${NOQERI:-noqeri}"
if ! command -v "$sdk" >/dev/null 2>&1; then
    echo "BLOCKED: Noqeri SDK executable unavailable: $sdk" >&2
    exit 2
fi
if [[ ! -f ../Noqeri/Lib/std/file.noqeri ]]; then
    echo "BLOCKED: sibling Noqeri standard library unavailable" >&2
    exit 2
fi
export NOQERI="$(command -v "$sdk")"
for test in tests/test_series_codec.noqeri tests/test_series_snapshot.noqeri tests/test_slotted_page.noqeri tests/test_disk_catalog.noqeri tests/test_disk_records.noqeri tests/test_disk_overflow.noqeri tests/test_disk_vacuum.noqeri tests/test_disk_relational.noqeri; do
    echo "Running $test"
    "$NOQERI" run "$test"
done
python3 tests/test_advanced_models_lsp.py
python3 tests/test_disk_executor.py
echo "Storage component qualification completed"
