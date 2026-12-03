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

The extension is a naming convention, not a binary format revision. Snapshots use NQDB0007 for ordinary dual databases and NQDB0008 for dual databases containing time-series tables (optional numeric-block compression). The WAL uses NWAL0001. Older readers cannot open NQDB0008; back up before using this experimental format. The public CLI requires the exact .noeql suffix. Diagnostics default to production.noeql. Other extensions are no longer accepted by the public interface. No existing directories are automatically renamed or deleted. Historical incompatible storage images must not be converted by renaming them.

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

The current relational engine is bounded (16 tables, 16 columns per table, 512 rows per table). These limits are not advertised as production scale.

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

The editor-only JavaScript bridge is not a database runtime dependency. Native validation is pending. See the model-storage branch details below; the fixed-size engine is still not production-scale. See [advanced model and editor milestone](Doc/NOESQL_ADVANCED_MODELS_EDITOR.md).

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

## Experimental model storage hardening

```noeql
vector embeddings index
vector embeddings near [0.1, 0.2, 0.3] top 5
vector embeddings near [0.1, 0.2, 0.3] top 5 ef 128
vector embeddings exact [0.1, 0.2, 0.3] top 5
model doc people index {"path":["name"]}
model graph network index {}
model ts metrics retention {"retentionMs":2592000000}
model ts metrics sweep {}
```

Indexes are transactionally published in reserved tables. Document and graph projections are maintained incrementally; HNSW appends update graph links, and replacements/deletions repair affected neighborhoods and remap ordinals transactionally. Exact fallback remains available if no ready index exists. The vector index uses lazy visited-node reads, heap expansion, and bounded links. These are bounded experimental implementations, not production-grade indexes. Idle-series retention can be scheduled with `bash scripts/retention-worker.sh --once demo.noeql metrics` or run under a supervisor without `--once`. NQDB0008 compresses timestamp/value columns when profitable; metadata and WAL remain uncompressed. A new slotted-page primitive is not yet integrated into the executor. See [qualification and limits](Doc/NOESQL_MODEL_STORAGE_HARDENING.md).

### Experimental disk-storage profile

Create a **new** database directory with a separate disk format. Existing databases are not migrated or opened as disk databases automatically.

```bash
./bin/noesql disk-init large.noeql
./bin/noesql sql large.noeql 'CREATE TABLE users (id SERIAL PRIMARY KEY, name TEXT NOT NULL)'
./bin/noesql noeql large.noeql 'users add {name: "Alice"}'
./bin/noesql sql large.noeql 'SELECT COUNT(*) FROM users'
./bin/noesql sql large.noeql 'SELECT * FROM users LIMIT 100000'
./bin/noesql noeql large.noeql 'model kv cache put {"key":"session","value":42}'
./bin/noesql noeql large.noeql 'model kv cache get {"key":"session"}'
./bin/noesql noeql large.noeql 'model doc people put {"key":"alice","value":{"name":"Alice"}}'
./bin/noesql disk-put-file large.noeql assets report ./report.pdf
./bin/noesql disk-get-file large.noeql assets report ./copy.pdf
./bin/noesql disk-delete-file large.noeql assets report
./bin/noesql disk-vacuum large.noeql
```

The disk profile supports basic relational SQL and NoeQL (CREATE/DROP TABLE, INSERT, SELECT, COUNT, UPDATE and DELETE), document and key-value put/get/delete, and explicit binary file commands. Relational table and row counts have no fixed in-memory array quota; capacity follows disk space, filesystem and file-offset/sequence bounds. The legacy engine retains its 512-row/16-table limits. Advanced SQL (joins, sorts, foreign keys, views, procedures, and grouped aggregates), graph/vector/time-series execution, and automatic legacy migration remain outstanding. The disk profile uses an append-only copy-on-write store, bounded page cache, overflow pages (16 MiB per value), and exclusive offline vacuum. File import/export is intended for trusted local paths; import from a stable input file and export to a new file outside the database directory.

```bash
make test-storage-local NOQERI=/absolute/path/to/noqeri
make qualify-storage-scale NOQERI=/absolute/path/to/noqeri NOESQL_SCALE_ROWS=100000
```

The relational regression source creates 64 tables and inserts 2,048 rows into one table, then verifies streaming SELECT above the old cap, reopen, update, delete, uniqueness and drop/recreate. The separate record-store scale harness accepts 1,000–1,000,000 rows and reports write/reopen/sample-read times plus peak RSS when GNU time is installed. It is unexecuted here; neither native qualification nor production-scale performance is established. See [format details and release gates](Doc/NOESQL_MODEL_STORAGE_HARDENING.md).

The current disk relational profile retains the 16-column schema limit, 512-byte text-field limit and 1,024-byte statement parser limit; it rejects foreign keys and updates to primary/unique fields rather than silently bypassing constraints. INSERT with generated SERIAL avoids full uniqueness scans on that generated key. Other uniqueness checks and dirty-history queries can be expensive because row/catalog chains are linear; offline vacuum resets compacted table histories. Streaming SELECT emits row lines followed by the ROWS count. These are capacity changes, not a verified throughput or production readiness claim.
