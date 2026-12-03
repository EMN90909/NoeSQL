#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
bash -n bin/noesql
python3 tests/test_dual_cli_transport.py
python3 tests/test_mcp_cli.py
NOQERI="${NOQERI:-$(command -v noqeri || true)}"
if [ -z "$NOQERI" ] || [ ! -x "$NOQERI" ] || [ ! -d ../Noqeri/Lib/std ]; then
    echo 'BLOCKED: native Noqeri SDK and sibling standard library are required.' >&2
    exit 2
fi
export NOQERI="$(realpath "$NOQERI")"
"$NOQERI" run tests/test_mcp.noqeri
python3 tests/test_mcp_clients.py
