# NoeSQL v0.9.6 strict dual frontend grammar (development)

This grammar describes the bounded source implementation in Database/noesql_dual.noqeri, not a PostgreSQL conformance claim. Native compilation and semantic regression qualification remain pending. The legacy parser is separate.

## Shared lexical rules

Identifiers are ASCII letters or underscores followed by ASCII letters, digits or underscores (up to 63 bytes). SQL unquoted identifiers are folded to lowercase; native names are case-sensitive. A qualified name contains one dot. SQL strings use single quotes and doubled single quotes; native strings use double quotes and doubled double quotes. Signed 64-bit decimal literals, boolean values, NULL and positional parameters $1 through $16 are supported. A statement may have one trailing semicolon. No stacked statements. The implementation is bounded to 1024 source bytes, 512 decoded text bytes, 16 tables, 16 fields, 512 base rows and 512 joined result rows.

## SQL grammar (EBNF)

```ebnf
statement = (create | alter | drop | insert | select | update | delete | control), [";"];
create = "create", "table", name, "(", field, {",", field}, ")";
alter = "alter", "table", name, "add", ["column"], field;
drop = "drop", "table", name;
field = name, ("int" | "integer" | "bigint" | "serial" | "text" | "bool" | "boolean"), {modifier};
modifier = "primary", "key" | "not", "null" | "unique" | "default", scalar | "references", name, "(", name, ")";
insert = "insert", "into", name, "(", names, ")", "values", "(", literal, {",", literal}, ")";
select = "select", projection, "from", name, ["as", name], [join], ["where", predicate], ["group", "by", names], ["having", aggregate, comparison, literal], ["order", "by", qualified, ["asc" | "desc"]], ["limit", integer];
join = ["inner" | ("left" | "right" | "full"), ["outer"]], "join", name, ["as", name], "on", qualified, "=", qualified;
projection = "*" | [qualified, {",", qualified}, ","], aggregate, {",", aggregate} | qualified, {",", qualified};
aggregate = ("count", "(", "*" | name, ")") | ("sum" | "min" | "max"), "(", name, ")";
update = "update", name, "set", assignments, "where", predicate;
delete = "delete", "from", name, "where", predicate;
predicate = qualified, (comparison, literal | "is", ["not"], "null" | "in", "(", "select", name, "from", name, ")");
comparison = "=" | "!=" | "<>" | "<" | "<=" | ">" | ">=";
control = "begin", ["transaction"] | "commit" | "rollback";
assignments = name, "=", literal, {",", name, "=", literal};
names = name, {",", name};
qualified = name, [".", name];
literal = scalar | "null" | parameter;
```

## NoeQL grammar (EBNF)

```ebnf
statement = (create | alter | drop | insert | select | update | delete | control), [";"];
create = "table", name, "{", field, {",", field}, "}";
alter = name, "alter", "add", field;
drop = name, "drop";
field = name, ":", ("int" | "text" | "bool" | "ref", name, ["(", name, ")"]), {modifier};
modifier = "key" | "auto" | "required" | "unique" | "=", scalar;
insert = name, "add", "{", name, ":", literal, {",", name, ":", literal}, "}";
select = name, "get", projection, ["as", name], [join], ["where", predicate], ["group", names], ["having", aggregate, comparison, literal], ["sort", qualified, ["asc" | "desc"]], ["take", integer];
join = ["inner" | ("left" | "right" | "full"), ["outer"]], "join", name, ["as", name], "on", qualified, "==", qualified;
update = name, "where", predicate, "set", assignments;
delete = name, "where", predicate, "delete";
predicate = qualified, (comparison, literal | "is", ["not"], "null" | "in", "(", name, "get", name, ")");
comparison = "==" | "!=" | "<" | "<=" | ">" | ">=";
control = "begin" | "commit" | "rollback";
```

The shared projection, aggregate, assignments, names and literal productions are as above, with native string quoting and equality.

## Semantic restrictions

- One two-input equijoin; aliases must be explicit AS and distinct. Self-joins require distinct visible names. Outer joins NULL-extend missing sides; joined results use a sentinel row reference, not a stored row. Overflow of the bounded result set is an error before limit application.
- Up to eight grouping keys and eight aggregates, with a combined projection cap of 16. Group key projections precede aggregates. All selected scalar columns must appear in GROUP BY. HAVING compares an aggregate already present in the projection with a typed literal or bound parameter. COUNT, SUM, MIN and MAX are supported; SUM is checked signed integer arithmetic. AVG and exact decimal types are not implemented. Grouped ordering by one group key is supported; grouping over joins is not supported.
- IN accepts one uncorrelated single-column table scan, without nested filters or recursive subqueries. NULL comparisons do not match.
- UPDATE may assign multiple distinct non-key, non-auto fields; all constraints are preflighted before mutation. A WHERE predicate is mandatory.
- Additive ALTER accepts scalar literal defaults and preflights backfill constraints; no destructive column migrations. DROP TABLE is RESTRICT only. One integer primary key per table. Native inferred foreign-key column names cannot translate to SQL without catalog context; explicit ref table(column) is translatable.
- The canonical serializer provides formatting and translation of supported plans; no LSP service or materialized views are implemented. The bounded procedure and experimental PostgreSQL adapter milestone is documented in Doc/NOESQL_PG_PROCEDURES_ORM.md. Restricted CTEs and ranking windows are described below.
- Transaction control is session-only; one-shot CLI commands do not retain sessions. The compatibility fence and native regression tests must pass before production use.

## Additional bounded read grammar

```ebnf
sql_cte = "with", name, "as", "(", "select", names, "from", name, ["where", predicate], ")", select;
noe_cte = "with", name, "as", "(", name, "get", names, ["where", predicate], ")", select;
window = ("row_number" | "rank" | "dense_rank"), "(", ")", "over", "(", ["partition", "by", name], "order", "by", name, ["asc" | "desc"], ")";
window_projection = [qualified, {",", qualified}, ","], window;
```

A CTE is one nonrecursive projection/filter over one base table; its outer SELECT must name that CTE. No CTE joins or nested CTE predicates. The window projection may have scalar columns before one ranking window and may not combine with joins or aggregates. Ranking is computed before final LIMIT. Group ordering accepts a single group key. The formatter/translator CLI uses the shared plan renderer. Native qualification remains pending.

## Persistent view DDL (bounded)

```ebnf
sql_create_view = "create", "view", name, "as", "select", names, "from", name, ["where", predicate];
noe_create_view = "view", name, "as", "(", name, "get", names, ["where", predicate], ")";
sql_drop_view = "drop", "view", name;
noe_drop_view = name, "drop", "view";
```

One base table, named columns and one optional non-subquery predicate; parameters in definitions are forbidden. A view is read-only, and shares the table namespace. A dependent view prevents dropping its base table. Up to 16 persisted views, each definition no more than 512 bytes. Native qualification pending.

## Procedure and ORM extensions

The routine catalog adds bounded typed CREATE PROCEDURE, CALL and DROP PROCEDURE, including native `procedure name(type, ...) as "mutation", ...`, `call name(value, ...)`, and `name drop procedure`. SQL procedures accept bounded mutation bodies, including unlabelled dollar-quoted LANGUAGE SQL bodies. Calls use the durable session API and expand to ordinary WAL mutations. Supported ORM SQL extends the base grammar with qualified columns, restricted quoted identifiers, projection aliases, single-column table constraints, scalar casts, bound LIMIT and INSERT RETURNING. See the milestone document for precise limits and test gates.

NoeQL is the public name of dialect 2. The previous `noe` spelling is retained as a compatibility alias; grammar and WAL tags are unchanged.

## Experimental compact vector syntax

`vector <collection> index` explicitly builds a persistent bounded cosine graph. `vector <collection> near [<JSON numbers>] [top <1..32>] [ef <top..512>]` searches it (defaults: top 10, ef 64). `vector <collection> exact [<JSON numbers>] [top <1..32>]` uses exact cosine. The original `model vecf ...` syntax remains supported. This grammar is implemented in the model compiler; editor support is pending.

## Disk-backed relational profile

Databases initialized with `disk-init` support the basic relational subset in both dialects; the table/row count is disk-bound rather than fixed at 16/512. Disk SELECT streams rows and accepts LIMIT (NoeQL `take`) greater than 512; legacy databases retain the old cap. Supported: CREATE/DROP TABLE, INSERT, SELECT, COUNT, UPDATE and DELETE with a simple predicate, scalar types, defaults, required fields, integer primary keys and insert-time uniqueness. Key-changing updates and foreign keys are rejected. Joins, ordering, grouped aggregates, views, procedures and multi-statement sessions are not supported by this profile. Native qualification is pending.
