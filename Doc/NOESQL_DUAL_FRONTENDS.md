# Dual query frontends — v0.9.6 experimental milestone

**Status:** source implementation; compilation, runtime, durability and cross-version
compatibility qualification pending. Do not use a production database with this branch.
The older untagged DSL parser is retained for legacy WAL replay and the legacy
`query` command. The new strict native subset is exposed with `noe`.

## One persistent engine, two frontends

Both syntaxes lower to `NoeDualPlan` in Database/noesql_dual.noqeri. The plan carries
typed literals, an operation, table, projection/assignment names and a single
optional typed comparison predicate. The common executor resolves catalog names and
checks value types before operating on the existing NoeDatabaseState and
relational primitives. This is distinct from the older bounded in-memory
NoeIrPlan API; unifying those two IRs and adding an optimizer are future work.
No Node, SQLite or PostgreSQL runtime is required by this source.

### Examples

Use an isolated disposable database with a compatible Noqeri SDK:

```sh
./bin/noesql sql demo.noeql 'CREATE TABLE users (id SERIAL PRIMARY KEY, name TEXT NOT NULL, email TEXT UNIQUE, active BOOLEAN)'
./bin/noesql noeql demo.noeql 'users add {name: "Alice", email: "alice@example.com", active: true}'
./bin/noesql sql demo.noeql "SELECT name, email FROM users WHERE active = TRUE LIMIT 10"
./bin/noesql sql demo.noeql "UPDATE users SET name = 'Amina' WHERE id = 1"
./bin/noesql noeql demo.noeql 'users get name, email where id == 1 take 1'
./bin/noesql sql demo.noeql 'DELETE FROM users WHERE id = 1'
```

SQL INTEGER PRIMARY KEY is not an implicit identity; use SERIAL PRIMARY KEY
for this experimental auto-key behavior. SERIAL is not a full PostgreSQL
sequence implementation. Native schema/insert field separators are commas.
SQL folds unquoted ASCII identifiers to lowercase; native identifiers are
case-sensitive. SQL text uses single quotes with doubled apostrophes.
Native text uses double quotes with doubled double quotes. CLI accepts one line
and one statement only; result display is human-readable, not a stable wire format.

## Implemented source surface (not a compatibility certification)

| Operation | SQL subset | Strict native subset |
|---|---|---|
| Create | CREATE TABLE with inline fields | table name { field: type, ... } |
| Insert | INSERT INTO name (columns) VALUES (literals) | name add { field: literal, ... } |
| Select | SELECT columns or * FROM name [WHERE field = literal] [LIMIT n] | name get columns or * [where field == literal] [take n] |
| Update | UPDATE name SET field = literal WHERE field = literal | name where field == literal set field = literal |
| Delete | DELETE FROM name WHERE field = literal | name where field == literal delete |

Types: signed 64-bit integer (checked decimal parsing), text and boolean.
Inline NOT NULL, UNIQUE (including boolean), integer PRIMARY KEY, SERIAL
PRIMARY KEY, and integer REFERENCES to an existing primary key are implemented
in source. Native `ref table_name` declarations resolve the single integer key.
Single-column ORDER BY / sort, = / ==, !=, SQL <>, <, <=, >, >= and
IS [NOT] NULL predicates are implemented. Text ordering is bytewise, not
locale-sensitive. NULL sorts last ascending and first descending. Only one
predicate and one order column are supported.

ALTER TABLE name ADD COLUMN field type and native name alter add field: type
append restricted non-key fields with optional scalar literal defaults, including
preflighted backfills of populated tables. DROP TABLE name / name drop use
RESTRICT and reject dependent schemas. No cascade, rename, column removal,
general migration or nonliteral default expressions.

Positional $1 through $16 placeholders are bound through noeDualCompileBound
and noeDualExecuteBound with typed NoeDualLiteral arguments. The WAL API
noeWalEngineExecuteBound serializes a validated bound DML plan into the same
dialect with escaped literals. This is not a binary bind protocol and is not
exposed through the CLI or network. noeDualTranslate serializes supported DML, DDL, joins, grouped aggregates,
IN subqueries and transaction statements in both directions. Identifiers whose
SQL case folding would change meaning are rejected. Inferred native FK target
columns cannot translate without catalog resolution; explicit ref table(column)
is supported.

Explicit NULL in INSERT/UPDATE is distinguished from omitted values; equality
with NULL never matches. BEGIN/COMMIT/ROLLBACK are available through
NoeDualSessionExecute, with one session per engine and read-your-writes.
The one-shot CLI rejects transaction control rather than claiming to retain
a session across invocations.

A bounded two-table equijoin supports INNER, LEFT, RIGHT and FULL joins,
explicit aliases, self-joins, wildcard projections, single predicates and
ordering. Missing outer rows are represented by a NULL sentinel. Result
cardinality above 512 is rejected before LIMIT; multiple joins and joined
aggregates are not implemented.

COUNT(*), COUNT(column), SUM(integer), MIN and MAX support up to eight
aggregate expressions and eight group keys, with a total projection cap of
16. HAVING compares a selected aggregate with a typed literal or bound
parameter. Empty SUM/MIN/MAX return NULL, COUNT returns zero, and signed SUM
overflow is rejected. Grouped ORDER BY on one grouping key is supported; aggregate-expression ordering and AVG remain unsupported.

Uncorrelated IN (SELECT column FROM table) and native IN (table get column)
are supported; arbitrary subqueries remain outstanding. UPDATE supports
multiple distinct field assignments with statement-level constraint preflight.

General migrations, quoted identifiers, comments, complex expressions, recursive and general CTEs,
materialized and general views, general window functions, stored procedures, LSP and PostgreSQL
wire protocol remain outstanding. Full-table mutations and explicit auto-key
or key mutation remain rejected. Existing engine capacities
(16 tables, 16 columns, 512 rows per table) still apply.

Legacy improvements: parser size and WAL limits now align, direct insert and
delete check table bounds, boolean uniqueness is checked on insert, secured
cell updates validate constraints, and legacy filtered updates preflight
all matched rows before mutation. This is not a complete remediation of the
historical audit, particularly parser strictness, authorization, crash
recovery, downgrade compatibility and persistent index correctness.


## Durability and compatibility

The existing transaction API can mix strict SQL and native mutation statements
in one transaction using SQL1: and NOE1: prefixes. These prefixes are also
persisted in the existing WAL statement-image payload and recognized during
replay. SELECT is not logged as a mutation; a locked refresh returns row and
column indices into the engine's local snapshot, valid until the next engine
operation. The caller must consume results before reusing the engine.

A source-level compatibility fence now publishes NQDB0006 snapshots before
tagged WAL writes, using noeWalEngineEnableDual under the writer lock. New readers accept NQDB0003 through NQDB0006 (subject to the legacy text-default restriction below); previous binaries reject newer magic versions. The CLI upgrades on the first strict mutation; the API requires
explicit enablement before a tagged mutation. The upgrade is irreversible
for older binaries. Stop legacy direct-snapshot writers, back up before
upgrading, and use disposable databases while qualification is pending.
Previously generated tagged WALs without the fence are rejected, not silently
replayed. Cross-version and crash tests have not yet verified this fence.
The direct-snapshot writer lock differs from the WAL lock, so mixed-version
direct writes are not covered by the fence. This remains a release blocker.

The strict frontend is for trusted local calls only, not an untrusted network
boundary. Full authorization and parameter protocol qualification remain open.

## Verification

```sh
make test NOQERI=/path/to/noqeri
/path/to/noqeri run tests/test_dual_frontends.noqeri
```

Regression tests exercise sorting, checked integer boundaries, schema changes, typed bindings, SQL/native interoperability, exact literals, rejected
stacked queries, unknown syntax, typed predicates, unique and FK preflight,
mixed-language transaction commit, reopen/replay and rollback. They are included
in the Makefile test target. Test source is committed; execute locally using
an installed, pinned Noqeri compiler. No GitHub Actions run is required. The historical
NoeSQL audit remains applicable until individually remediated and qualified.

## Remaining release gates

1. Compile and run all tests with pinned Noqeri SDK; run native AOT and
   single-binary qualification, fuzz parser/lexer and validate resource bounds.
2. Qualify the new compatibility fence, crash injection, replay validation,
   index correctness and legacy/strict parity; fix the outstanding P0 engine issues.
3. Qualify typed parameter binding and consolidate into a single trusted catalog-bound IR;
   qualify full i64, expand NULL semantics, constraints, schema migrations and session
   transaction statements; secure all execution entrypoints.
4. Qualify ORDER BY, joins, grouped aggregates, HAVING and IN subqueries; implement general subqueries, CTEs and views
   and cost-based plans; compare supported SQL semantics with PostgreSQL.
5. Qualify and extend translation from the typed plan, formal grammar, formatter and LSP;
   integrate Noebase only after a stable driver API exists.
6. Implement protocol, ORM and transaction compatibility independently;
   do not advertise PostgreSQL compatibility before conformance testing.

## Follow-up validation record

The repaired CLI shell blob `0786bbd02653dfd126f0c0c66b005a936be0fba3` passed `bash -n` and eight isolated transport cases using a mock SDK (SQL/DSL dispatch, arity, multiline, ASCII and UTF-8 byte limits, failure status and help). These checks do not execute query semantics. Native regression and CI results remain pending. The branch must not be merged as production-qualified until the compiler and downgrade/replay gates pass.

## v0.9.6 local validation record

Local `bash -n bin/noesql` passed. All eight transport tests passed locally in 2.711 seconds with a mock runtime. The exact tested Git blobs are `0786bbd02653dfd126f0c0c66b005a936be0fba3` (runner) and `d654705855f41224341067675eb10d3d0c6f31db` (test). No GitHub Actions tests were invoked for this milestone. The local environment does not contain the Noqeri SDK and cannot resolve github.com to clone the compiler. Consequently native query execution, downgrade, durability, conformance, and AOT qualification have not been performed. v0.9.6 is a development milestone, not a production release.

## Advanced-query follow-up

The formal bounded grammar is in `Grammar/noesql-dual-v0.9.6.md`. Native regression source now covers outer/self joins, multi-column grouping, multiple aggregates, HAVING, IN subqueries, multi-column update atomicity, literal defaults, additive backfill and canonical translation. Local Bash validation and all eight SDK-independent CLI transport tests passed again (2.162 seconds), with exact Git blob hashes matching the earlier record. No Actions tests were invoked. Native execution remains blocked by the missing local SDK and DNS failure; no production or full PostgreSQL compatibility claim is made.

## Follow-up: CTE, grouped ordering, windows and tooling

The native source implements grouped ordering by one projected group key, sorting group values and aggregate cells together before LIMIT. One nonrecursive, read-only CTE may project named columns from a base table and apply one typed predicate; its outer SELECT reads only those columns and combines the CTE filter with its own. Nested/recursive CTEs, CTE joins and mutation CTEs are rejected. Single-table ROW_NUMBER, RANK and DENSE_RANK support one optional partition key and one required window order key. Rankings run over filtered rows before LIMIT; window ordering is independent from final output ordering. Multiple windows, joined windows, frames and analytic aggregates remain unsupported.

The canonical renderer is exposed as `./bin/noesql format sql 'SELECT id FROM users'` and `./bin/noesql translate sql noeql 'SELECT id FROM users'`. The native compiler must execute the actual renderer; shell transport tests use a mock. The CLI has a one-line argument transport and is not a language server.

### Local results

Bash syntax passed, and all 11 mock-transport tests passed locally in 3.829 seconds. Git blob hashes were verified: runner `6815ed9726b960392decd5efbc8e5c5e05ede72b`, tests `089f6ac67f487f2c5fe0d330c4641c6850e8f640`. No GitHub Actions tests were invoked. Native compiler absent, DNS unavailable. Native CTE/window/grouping/translation regression cases were added but not executed. PR #30 remains unqualified for merging under the local-test-before-merge requirement.

## Persistent filtered views and snapshot revision 6

`CREATE VIEW names AS SELECT name, id FROM users WHERE active = true` and `view names as (users get name, id where active == true)` create a durable read-only view over one base table. `DROP VIEW names` / `names drop view` remove it. View and table names share a namespace; DROP TABLE RESTRICT rejects a base table referenced by a view. View reads use the same bounded CTE path with projection isolation and the base snapshot's current rows. Definitions are capped at 512 encoded bytes, with up to 16 views. No view-to-view dependencies, joins inside/over views, materialization, recursive views, or view mutation is implemented. View definitions are canonical native statements persisted in snapshots and replayed via tagged WAL DDL. Snapshot checkpoint verification checks the catalog definitions.

The new dual snapshot writer publishes NQDB0006. NQDB0005 introduced field defaultText serialization; NQDB0006 additionally stores a bounded view catalog and uses the former reserved header word for its count. Older 3/4 snapshots with text defaults are rejected because they did not serialize those values and cannot recover them without external evidence. Old 3/4/5 files without that ambiguity remain readable, and an explicit writer-lock upgrade precedes new view WAL operations. Old binaries must not operate on the upgraded database. Snapshot strings reject truncation and reads reject short payloads or unexpected trailing payload bytes. Mixed legacy direct-snapshot writers remain unsupported; stop them before upgrading. Cross-version and crash qualification remains pending.

### Local validation for this follow-up

Bash syntax passed. The 11 SDK-independent CLI tests were run in the local container in 3.774 seconds; the runner and test blobs matched `6815ed9726b960392decd5efbc8e5c5e05ede72b` and `089f6ac67f487f2c5fe0d330c4641c6850e8f640`. `command -v noqeri` returned no path and `git ls-remote https://github.com/EMN90909/Noqeri.git HEAD` failed with DNS resolution error. No GitHub Actions tests were invoked. Native view/format migration/default persistence regression source has been added, but native execution has not occurred. Do not merge under the requested native-local-test gate or publish as production-ready until qualification succeeds.

## PostgreSQL protocol and procedure follow-up

The subsequent development milestone adds NQDB0007 stored procedures, the experimental PostgreSQL v3 loopback adapter and SQLAlchemy/psycopg integration source. The current support and verification status supersedes the earlier outstanding-feature notes; see [stored procedures, PostgreSQL transport and ORM milestone](NOESQL_PG_PROCEDURES_ORM.md). Native qualification is still pending.

The native query language is now named **NoeQL**. Historic `noe` CLI examples remain accepted; persisted NOE1 tags and dialect ID 2 are unchanged.

Canonical database directory extension: `.noeql`; explicit legacy `.noedb` paths remain supported. No change to snapshot or WAL binary layout is implied.
