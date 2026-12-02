# Dual query frontends — experimental milestone

**Status:** source implementation; compilation, runtime, durability and cross-version
compatibility qualification pending. Do not use a production database with this branch.
The older untagged DSL parser is retained for legacy WAL replay and the legacy
`query` command. The new strict native subset is exposed with `noe`.

## One persistent engine, two frontends

Both syntaxes lower to `NoeDualPlan` in Database/noesql_dual.noqeri. The plan carries
typed literals, an operation, table, projection/assignment names and a single
optional equality predicate. The common executor resolves catalog names and
checks value types before operating on the existing NoeDatabaseState and
relational primitives. This is distinct from the older bounded in-memory
NoeIrPlan API; unifying those two IRs and adding an optimizer are future work.
No Node, SQLite or PostgreSQL runtime is required by this source.

### Examples

Use an isolated disposable database with a compatible Noqeri SDK:

```sh
./bin/noesql sql demo.noedb 'CREATE TABLE users (id SERIAL PRIMARY KEY, name TEXT NOT NULL, email TEXT UNIQUE, active BOOLEAN)'
./bin/noesql noe demo.noedb 'users add {name: "Alice", email: "alice@example.com", active: true}'
./bin/noesql sql demo.noedb "SELECT name, email FROM users WHERE active = TRUE LIMIT 10"
./bin/noesql sql demo.noedb "UPDATE users SET name = 'Amina' WHERE id = 1"
./bin/noesql noe demo.noedb 'users get name, email where id == 1 take 1'
./bin/noesql sql demo.noedb 'DELETE FROM users WHERE id = 1'
```

SQL INTEGER PRIMARY KEY is not an implicit identity; use SERIAL PRIMARY KEY
for this experimental auto-key behavior. SERIAL is not a full PostgreSQL
sequence implementation. Native schema/insert field separators are commas.
SQL folds unquoted ASCII identifiers to lowercase; native identifiers are
case-sensitive. SQL text uses single quotes with doubled apostrophes.
Native text uses double quotes without escape syntax. CLI accepts one line
and one statement only; result display is human-readable, not a stable wire format.

## Implemented source surface (not a compatibility certification)

| Operation | SQL subset | Strict native subset |
|---|---|---|
| Create | CREATE TABLE with inline fields | table name { field: type, ... } |
| Insert | INSERT INTO name (columns) VALUES (literals) | name add { field: literal, ... } |
| Select | SELECT columns or * FROM name [WHERE field = literal] [LIMIT n] | name get columns or * [where field == literal] [take n] |
| Update | UPDATE name SET field = literal WHERE field = literal | name where field == literal set field = literal |
| Delete | DELETE FROM name WHERE field = literal | name where field == literal delete |

Types: integer subset (at most 18 decimal digits), text, boolean. SQL
inline NOT NULL, UNIQUE (integer/text), integer PRIMARY KEY, SERIAL PRIMARY KEY,
and integer REFERENCES to an existing table's primary key are supported in
source. Native required/unique/key/auto modifiers are supported; native
foreign-key declaration syntax is not added yet. No explicit NULL literal,
defaults, quoted identifiers, comments, expression evaluation, multiple
assignments, joins, sorting, aggregates, CTEs, ALTER/DROP, transaction
statements, parameter binding, translator, formatter, LSP or PostgreSQL wire
protocol. Unsupported syntax is rejected rather than silently ignored by the
new parser. Existing legacy parser behavior and audit issues are not globally
fixed. Existing engine capacities (16 tables, 16 columns/table, 512 rows/table)
still apply. Full-table mutations, explicit inserts into auto keys, key updates,
and unsupported boolean uniqueness are rejected by the strict path.

## Durability and compatibility

The existing transaction API can mix strict SQL and native mutation statements
in one transaction using SQL1: and NOE1: prefixes. These prefixes are also
persisted in the existing WAL statement-image payload and recognized during
replay. SELECT is not logged as a mutation; a locked refresh returns row and
column indices into the engine's local snapshot, valid until the next engine
operation. The caller must consume results before reusing the engine.

**Critical release blocker:** older engines do not recognize these tagged WAL
images and do not reliably reject incompatible WALs. A durable format version
or capability fence and downgrade tests must land before enabling this on
production databases. Back up existing databases and use a separate test database.
This branch does not make authorization, parameterization, or network API
claims. The strict frontend is for trusted local calls only, not an untrusted
network boundary. Do not concatenate untrusted values into query text.

## Verification

```sh
make test NOQERI=/path/to/noqeri
/path/to/noqeri run tests/test_dual_frontends.noqeri
```

Regression tests exercise SQL/native interoperability, exact literals, rejected
stacked queries, unknown syntax, typed predicates, unique and FK preflight,
mixed-language transaction commit, reopen/replay and rollback. They are included
in the existing Makefile CI target. Test source is committed; execution results
must be obtained from CI with the exact compiler revision. The historical
NoeSQL audit remains applicable until individually remediated and qualified.

## Remaining release gates

1. Compile and run all tests with pinned Noqeri SDK; run native AOT and
   single-binary qualification, fuzz parser/lexer and validate resource bounds.
2. Enforce durable compatibility fence, crash injection, replay validation,
   index correctness and legacy/strict parity; fix the outstanding P0 engine issues.
3. Add typed parameter binding and a single trusted catalog-bound IR;
   support full i64, NULL semantics, constraints, schema migrations and session
   transaction statements; secure all execution entrypoints.
4. Implement ORDER BY, JOIN, GROUP BY, aggregates, subqueries, CTEs, views
   and cost-based plans; compare supported SQL semantics with PostgreSQL.
5. Add translation from the typed plan, formal grammar, formatter and LSP;
   integrate Noebase only after a stable driver API exists.
6. Implement protocol, ORM and transaction compatibility independently;
   do not advertise PostgreSQL compatibility before conformance testing.
