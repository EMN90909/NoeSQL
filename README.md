# NoeSQL

A native Noqeri-authored database engine with two query languages: traditional SQL and **NoeQL**.

**Development version:** v0.9.6 (PR #30)  
**Database extension:** `.noeql`  
**License:** GPL-3.0-only  
**Status:** Experimental. Native v0.9.6 qualification is incomplete; not a production PostgreSQL replacement.

## Quick start

Build a compatible [Noqeri SDK](https://github.com/EMN90909/Noqeri) and ensure its standard library is available at `../Noqeri/Lib/std`. The examples below require that SDK. NoeSQL database code is authored in `.noqeri`; the compiler/runtime provides native operating-system services.

```bash
export NOQERI=/absolute/path/to/noqeri

./bin/noesql sql demo.noeql 'CREATE TABLE users (id SERIAL PRIMARY KEY, name TEXT NOT NULL)'
./bin/noesql noeql demo.noeql 'users add {name: "Alice"}'
./bin/noesql sql demo.noeql 'SELECT id, name FROM users'
./bin/noesql noeql demo.noeql 'users get id, name'
```

Both languages access the same persistent database and use the same typed query compiler. The older `noe` command remains a compatibility alias.

```bash
./bin/noesql translate sql noeql 'SELECT name FROM users WHERE id = 1'
./bin/noesql format noeql 'users get name where id == 1'
```

## Database format: .noeql

A `.noeql` database is a directory, not a single text file.

```text
demo.noeql/
  HEAD
  versions/
    generation-<number>.pages
  WAL.log
  WAL.lck
  tx_outcomes.log
```

The extension is a naming convention, not a binary format revision. Snapshots use the existing NQDB family (NQDB0007 for the current dual writer), and the WAL uses NWAL0001. New examples and default fixture names use `.noeql`. Existing `.noedb` databases remain accessible by their exact path; no automatic rename or data conversion occurs. Diagnostics without an explicit path prefer `production.noeql`, falling back to `production.noedb` if the new path is absent.

To copy an existing database to the new naming convention, first use a qualified build and stop legacy writers. Create a verified backup at a new path, inspect it, and keep the original until verification succeeds:

```bash
./bin/noesql backup old.noedb new.noeql
./bin/noesql doctor new.noeql
./bin/noesql check new.noeql
```

The backup path must not already exist. The backup API checkpoints the source; it is not a read-only filesystem operation. Do not rename a database while writers are active. See [format and durability documentation](Doc/NOESQL_FORMATS_AND_DURABILITY.md) and [dual frontend migration notes](Doc/NOESQL_DUAL_FRONTENDS.md) for snapshot compatibility constraints.

## Architecture

```text
SQL                 NoeQL               AI clients / ORMs
 |                    |                    |
 |                    |            MCP / PostgreSQL adapters
 +--------------------+--------------------+
                     |
            Shared typed query plans
                     |
      Relational execution and constraints
                     |
          WAL + immutable snapshots
                     |
                 .noeql
```

The engine implements relational storage, typed scalar values, constraints, transactional WAL, checksummed snapshot generations, recovery and integer B+ tree indexing. SQL and NoeQL are bounded frontends over the same engine. The optional MCP adapter is an integration protocol, not another storage engine.

| Capability | Development status |
|---|---|
| SQL and NoeQL | Bounded shared frontend |
| Transactions, WAL, snapshot recovery | Existing engine; v0.9.6 requalification pending |
| Joins, groups, aggregates, views, CTEs, windows | Restricted source implementations |
| Stored procedures | Typed bounded mutation routines |
| PostgreSQL protocol | Experimental loopback adapter |
| ORM compatibility | Initial SQLAlchemy/psycopg target; live qualification pending |
| MCP | Read-only stdio and authenticated loopback Streamable HTTP source |
| Document, graph, vector, key-value, time-series | Future native models |
| General SQL conformance and advanced optimizer | Incomplete |
| Production remote security and single-binary release | Unqualified |

The current relational engine is bounded (16 tables, 16 columns per table, 512 rows per table). These limits are not advertised as production scale.

## Optional MCP adapter

```bash
./bin/noesql mcp stdio demo.noeql
```

MCP provides schema discovery and typed read-only SQL/NoeQL queries. It cannot execute mutations or choose arbitrary database paths. Local HTTP requires an operator token and explicit opt-in; public remote exposure is not supported. See [MCP architecture and security](Doc/NOEQL_MCP.md).

## PostgreSQL clients

```bash
export NOESQL_PG_ALLOW_LOCAL=1
export NOESQL_PG_PASSWORD="$(python3 -c 'import secrets; print(secrets.token_hex(24))')"
./bin/noesql serve-pg demo.noeql 55432
```

This development listener is loopback-only. Full PostgreSQL compatibility, TLS/SCRAM and live ORM qualification remain outstanding. See [protocol and procedure documentation](Doc/NOESQL_PG_PROCEDURES_ORM.md).

## Repository structure

```text
Database/       Core engine, WAL, typed query compiler, PG adapter
Grammar/        SQL and NoeQL grammar
Adapters/MCP/   Optional native MCP protocol, tools and transports
Programs/       CLI and optional server entry points
bin/noesql      Command launcher
tests/          Native, local transport and real-client regressions
scripts/        Local qualification runners
Benchmarks/     Benchmark harnesses
Doc/            Technical documentation and historical release evidence
```

## Local qualification

```bash
make no-js no-c-family no-rust-zig
make test NOQERI="$NOQERI"
make test-pg-local NOQERI="$NOQERI"
make test-mcp-local NOQERI="$NOQERI"
```

The full test suite requires a compatible Noqeri SDK and sibling standard library. PostgreSQL integration also requires psycopg and SQLAlchemy. Companion [Noqeri PR #154](https://github.com/EMN90909/Noqeri/pull/154) addresses host TCP support; the complete compiler/runtime and native database suites must pass before release. Mock CLI tests are not native database execution tests.

Historical benchmark harnesses and release evidence are preserved under `Benchmarks/` and `Doc/`. Prior numbers are not v0.9.6 measurements or performance guarantees.

See [PR #30](https://github.com/EMN90909/NoeSQL/pull/30) for development and qualification status.
