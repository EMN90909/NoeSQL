#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
# Always run checks that do not require the native compiler.
bash -n bin/noesql
python3 tests/test_dual_cli_transport.py -v
if [ -z "${NOQERI:-}" ]; then
    NOQERI="$(command -v noqeri || true)"
fi
if [ -z "$NOQERI" ] || [ ! -x "$NOQERI" ]; then
    echo 'BLOCKED: Noqeri SDK is unavailable; native suite was NOT run.' >&2
    exit 2
fi
NOQERI="$(realpath "$NOQERI")"
export NOQERI
"$NOQERI" version
# Compiler must be installed alongside this checkout where imports expect ../Noqeri.
if [ ! -d ../Noqeri/Lib/std ]; then
    echo 'BLOCKED: sibling Noqeri standard library is missing.' >&2
    exit 2
fi
make test NOQERI="$NOQERI"
