#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
if python3 -c 'import sqlalchemy' 2>/dev/null; then
    python3 tests/test_pg_orm_shapes.py
fi
NOQERI="${NOQERI:-$(command -v noqeri || true)}"
if [ -z "$NOQERI" ] || [ ! -x "$NOQERI" ] || [ ! -d ../Noqeri/Lib/std ]; then
    echo 'BLOCKED: install Noqeri SDK and sibling standard library before native protocol tests.' >&2
    exit 2
fi
NOQERI="$(realpath "$NOQERI")"
export NOQERI
"$NOQERI" run tests/test_procedures.noqeri
"$NOQERI" run tests/test_pg_codec.noqeri
if [ "${NOESQL_PG_REQUIRE_ORM:-1}" = 1 ]; then
    python3 -c 'import psycopg, sqlalchemy' || {
        echo 'BLOCKED: install psycopg[binary] and SQLAlchemy for real driver/ORM tests.' >&2
        exit 2
    }
fi
tmp="$(mktemp -d /tmp/noesql-pg-test.XXXXXXXX)"
server=""
cleanup() {
    if [ -n "$server" ]; then kill "$server" 2>/dev/null || true; wait "$server" 2>/dev/null || true; fi
    rm -rf "$tmp"
}
trap cleanup EXIT
export NOESQL_PG_ALLOW_LOCAL=1
export NOESQL_PG_USER=noesql
export NOESQL_PG_DATABASE=noesql
export NOESQL_PG_PASSWORD="$(python3 -c 'import secrets; print(secrets.token_hex(24))')"
export NOESQL_PG_PORT="$(python3 -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1",0)); print(s.getsockname()[1]); s.close()')"
./bin/noesql serve-pg "$tmp/test.noedb" "$NOESQL_PG_PORT" >"$tmp/server.log" 2>&1 &
server=$!
if ! python3 - <<'PY'
import os, socket, time
port = int(os.environ["NOESQL_PG_PORT"])
for _ in range(100):
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=.2):
            break
    except OSError:
        time.sleep(.1)
else:
    raise SystemExit("Native listener did not start")
PY
then
    cat "$tmp/server.log" >&2
    exit 1
fi
python3 tests/test_pg_clients.py || {
    cat "$tmp/server.log" >&2
    exit 1
}
echo 'Native procedure, codec and PostgreSQL client tests passed.'
