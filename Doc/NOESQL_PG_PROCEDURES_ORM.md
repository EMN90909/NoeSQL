# Stored procedures, PostgreSQL transport and ORM milestone — v0.9.6

Status: experimental native source implementation; not a qualified PostgreSQL server. The three features share the existing NoeSQL engine, not a PostgreSQL proxy or a separate database.

## Stored procedures

```sql
CREATE PROCEDURE add_event(text, boolean)
LANGUAGE SQL AS $$
  INSERT INTO events (name, active) VALUES ($1, false);
  UPDATE events SET active = $2 WHERE name = $1;
$$;
CALL add_event('first', true);
DROP PROCEDURE add_event;
```

Equivalent native form:

```noe
procedure add_event(text, bool) as "events add {name: $1, active: false}", "events where name == $1 set active = $2"
call add_event("first", true)
add_event drop procedure
```

Create the referenced table before defining the routine. Up to 16 procedures, 16 typed positional inputs and four DML steps; dollar-quoted SQL bodies are limited to 512 bytes, overall source to 1024 bytes. The routine catalog is persisted in NQDB0007 snapshots. Calls bind typed arguments, render ordinary DML WAL images and execute inside one writer transaction. Any failed step rolls back the transaction; CALL itself is not replayed. Definition-time checks resolve table/column dependencies, argument types and unsupported assignments. DROP TABLE RESTRICT also checks routine dependencies. Standard SQL body support is bounded: unlabelled dollar quotes, literal quoting, LANGUAGE SQL before or after the body, no nested calls, result sets, OUT parameters, overloaded signatures, PL/pgSQL, loops, DDL or transaction control in a procedure.

## PostgreSQL protocol adapter

The native Noqeri TCP adapter implements a subset of PostgreSQL v3 startup, authentication, ParameterStatus, ReadyForQuery, simple query, Parse/Bind/Describe/Execute/Close/Flush/Sync, errors and transaction status, text and binary parameters and results for integer, boolean and text, NULL, prepared statements and portals. Both SQL and DSL continue to use the same persisted database. The wire endpoint speaks SQL.

Development-only listener, one connection at a time, bound to 127.0.0.1. Authentication is cleartext password on loopback. TLS requests are declined; do not expose it directly or through a public proxy. No SCRAM/TLS, multi-user authorization, cancellation, COPY, streaming cursors, replication, full PostgreSQL catalog or production concurrency guarantees. The advertised server version supports a small driver initialization subset, not full PostgreSQL 14 conformance. Integer columns are exposed as INT8, text as TEXT, booleans as BOOL. Frame size, statement/portal count and result cardinality are bounded. Unsupported messages must fail, rather than silently pretending to execute.

Example local development launch after installing the compatible SDK and sibling Noqeri standard library:

```bash
export NOESQL_PG_ALLOW_LOCAL=1
export NOESQL_PG_PASSWORD="$(python3 -c 'import secrets; print(secrets.token_hex(24))')"
./bin/noesql serve-pg demo.noeql 55432
```

Default database and username are both noesql. Connect to 127.0.0.1:55432, sslmode=disable. Keep the password private.

## ORM integration

Initial target is SQLAlchemy 2.x using psycopg 3, with explicit models and scalar types Integer/Text/Boolean. The branch supports table-level single-column keys, qualified projections, aliases, casts on supported parameters, parameterized LIMIT, INSERT RETURNING, typed values, transaction handling and CRUD. The exact SQLAlchemy table-existence query shapes are resolved from the real table/view catalog, including the public schema visibility filter. This enables default checkfirst create/drop and has_table for those shapes, not general PostgreSQL reflection.

Example connection configuration (read the password from the environment):

```python
import os
from sqlalchemy import URL, create_engine
from sqlalchemy.pool import NullPool

engine = create_engine(
    URL.create("postgresql+psycopg", username="noesql",
               password=os.environ["NOESQL_PG_PASSWORD"],
               host="127.0.0.1", port=55432, database="noesql"),
    connect_args={"sslmode": "disable", "prepare_threshold": None},
    use_native_hstore=False, use_insertmanyvalues=False, poolclass=NullPool,
)
```

Use simple models and a single connection at a time. These options deliberately disable features outside the implemented subset. Django, Prisma, Hibernate, GORM, Drizzle, Alembic migrations, schema reflection beyond table existence, bulk inserts and unsupported PostgreSQL types are not qualified.

## Qualification

```bash
NOQERI=/path/to/noqeri make test-pg
```

The local runner first executes the offline SQLAlchemy compiler contract if installed, then requires the native compiler and standard library, runs native procedure and codec tests, launches a disposable loopback server, and runs actual raw protocol, psycopg and SQLAlchemy integration cases. Install psycopg[binary] and SQLAlchemy as test dependencies; neither is part of the native server.

Local result recorded for this milestone: SQLAlchemy 2.0.50 query-generation tests 5/5 passed, Bash syntax passed, and the actual committed runner exited 2 at the missing-SDK gate. The exact local blobs were `29103da78cb5b1ae29b88f5f335b0e28bf048855` (offline tests) and `78b5dc8e10ba84458a26bce60b9b8e4762c8de49` (runner). psycopg is also absent in the local environment. Native procedure execution, binary codec, TCP, actual driver/ORM CRUD, downgrade and durability tests remain unexecuted. No GitHub Actions tests were invoked. Do not merge under the local-native-test-before-merge requirement or advertise production compatibility until the full qualification succeeds.

### Required Noqeri runtime dependency

The existing TCP and environment declarations lacked host dispatch implementations. Companion draft [Noqeri PR #154](https://github.com/EMN90909/Noqeri/pull/154) supplies POSIX interpreter-host socket operations and environment reads. Its exact standalone C++ socket regression compiled and passed locally with g++ and real loopback I/O; this is not a full SDK or PostgreSQL integration test. Windows networking and AOT remain pending. C++ changes are confined to the compiler/bootstrap repository, not NoeSQL. Build the companion SDK before native qualification.

In the initial local qualification pass, 11 CLI transport tests, six listener-launch tests and five actual SQLAlchemy query-generation tests passed (22 SDK-independent tests). Later branch changes still require requalification. The native runner remained blocked by the absent Noqeri SDK and sibling library; GitHub DNS resolution also failed, and psycopg is absent. No Actions tests were invoked.

Canonical database directory extension: `.noeql`; explicit legacy `.noedb` paths remain supported. No change to snapshot or WAL binary layout is implied.
