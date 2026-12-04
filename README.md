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

The extension is a naming convention, not a binary format revision. Snapshots use NQDB0007 for the current dual writer and the WAL uses NWAL0001. The public CLI requires the exact .noeql suffix. Diagnostics default to production.noeql. Other extensions are no longer accepted by the public interface. No existing directories are automatically renamed or deleted. Historical incompatible storage images must not be converted by renaming them.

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
| Document, graph, vector, key-value, time-series | Bounded relational-backed native model APIs; unqualified |
| NoeQL language server | Native stdio source; unqualified |
| General SQL conformance and advanced optimizer | Incomplete |
| Production remote security and single-binary release | Unqualified |

The current relational engine is bounded (16 tables, 16 columns per table, 512 rows per table). These limits are not advertised as production scale. The disk-capacity foundation adds an unpublished-generation page stream and extends the separate ROW1/IR column-width boundary to the u16 format maximum (65,535); the original WAL SQL/NoeQL engine still has its original limits. `make test-capacity-components` checks the new components; `make test-capacity-engine` is the outstanding live-engine acceptance gate and is expected to fail until the catalog, row storage and executor migration is complete.

## Experimental disk-backed tables (NQDT0001)

```bash
./bin/noesql disk-init large.noeql
./bin/noesql disk-sql large.noeql 'CREATE TABLE items (id INTEGER PRIMARY KEY, name TEXT)'
./bin/noesql disk-noeql large.noeql 'items add {id: 1, name: "Alice"}'
./bin/noesql disk-sql large.noeql 'SELECT COUNT(*) FROM items'
make test-disk-table-live
```

This separate opt-in backend stores each table in its own file, reads schema
descriptors on demand, and streams rows. It does not allocate arrays for all
tables, columns, or rows. ADD COLUMN can grow the schema beyond 16 fields;
CREATE and explicit projection/insert lists retain the existing parser's
16-item per-statement budget. Unbounded SELECT, explicit LIMIT and COUNT(*) stream without the
old 512-result cap. Standard sql/noeql commands recognize DISK_FORMAT after
explicit disk-init; disk-sql/disk-noeql also remain available. Scalar columns use 16 bytes and text columns use 528 bytes.

Single-statement mutations use an exclusive database lock and a synced staging
image followed by rename and directory sync. The entire changed table is
copied on writes; this is not a production-scale performance claim. The
supported subset is CREATE, ADD COLUMN, INSERT, SELECT with simple predicates
or COUNT(*), UPDATE, DELETE and DROP, with integer, boolean and bounded text,
required, unique, primary key and constant defaults. Unsupported features
(including foreign keys, auto sequences, joins, ORDER BY, routines, multi-statement
transactions, WAL, multi-model, MCP and PostgreSQL adapters) are not integrated.
Use only trusted private database directories. This backend has no per-page
checksums, secondary indexes, or existing NQDB migration; it cannot open an
existing WAL database. Native qualification is pending.

## Multi-model operations

The shared engine now includes bounded document, key-value, graph, exact integer-vector and time-series APIs. These use the same database, transaction and recovery path, not separate storage engines.

```bash
./bin/noesql model demo.noeql '{"model":"doc","collection":"people","op":"put","key":"alice","value":{"name":"Alice"}}'
./bin/noesql model demo.noeql '{"model":"kv","collection":"cache","op":"get","key":"session"}'
./bin/noesql model demo.noeql '{"model":"vec","collection":"embeddings","op":"search","value":[1,2,3],"k":3}'
```

Use model APIs for writes to model collections; the new live WAL scope rejects ordinary relational writes to reserved model tables. Raw trusted engine APIs still require care. See [model operations, limitations and release gates](Doc/NOESQL_MODELS_LSP.md). Specialized indexes, full model grammar and production qualification remain outstanding.

## NoeQL language server

```bash
./bin/noesql lsp
```

The optional native stdio language server provides full-text synchronization, diagnostics, keyword and open-schema completions, definitions, hover, semantic highlighting and canonical formatting for the supported NoeQL subset. Native client interoperability remains unverified.

## Advanced models and editor tooling

The development branch adds persisted document schema rules and recursive patches, graph weighted shortest paths and one-hop patterns, bounded float-vector cosine search, atomic key-value CAS/increment and TTL, and time-series downsampling and operator-triggered retention. The dedicated NoeQL model grammar routes to the same transactional API.

```bash
./bin/noesql noeql demo.noeql 'model doc people patch {"key":"alice","value":{"active":true}}'
./bin/noesql noeql demo.noeql 'model vecf embeddings cosine {"value":[0.1,0.2,0.3],"k":3}'
```

The native language server includes open-declaration schema suggestions, definition navigation, hover and semantic highlighting. The optional VS Code client and packaging tools live in `Tooling/VSCode`.

```bash
make test-vscode-local
make package-vscode
```

The editor-only JavaScript bridge is not a database runtime dependency. Native validation is pending; HNSW, persistent JSON/graph indexes, time-series compression, automatic retention and production-scale storage are not complete. See [advanced model and editor milestone](Doc/NOESQL_ADVANCED_MODELS_EDITOR.md).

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
Adapters/LSP/   Optional native NoeQL language server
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
make test-models-local NOQERI="$NOQERI"
```

The full test suite requires a compatible Noqeri SDK and sibling standard library. PostgreSQL integration also requires psycopg and SQLAlchemy. Companion [Noqeri PR #154](https://github.com/EMN90909/Noqeri/pull/154) addresses host TCP support; the complete compiler/runtime and native database suites must pass before release. Mock CLI tests are not native database execution tests.

Historical benchmark harnesses and release evidence are preserved under `Benchmarks/` and `Doc/`. Prior numbers are not v0.9.6 measurements or performance guarantees.

See [PR #30](https://github.com/EMN90909/NoeSQL/pull/30) for development and qualification status.
