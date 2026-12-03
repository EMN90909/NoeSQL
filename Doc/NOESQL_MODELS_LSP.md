# Multi-model engine and NoeQL language server — v0.9.6 development

## Storage architecture

All public database paths require the exact .noeql extension. There is no legacy extension fallback. The current storage layout and NQDB0007/NWAL0001 bytes are unchanged. Internal snapshot and staging helpers continue to accept opaque directory paths; they do not implement extension-dependent formats. No existing database directory is automatically deleted, renamed or converted.

The five new model APIs use typed relational-backed collections within the same database, using the existing writer lock, WAL, snapshot, backup and recovery machinery. They are not independent storage engines. Collection names match lowercase ASCII identifiers up to 40 bytes, with the reserved naming convention nm_<model>_<collection>. The common row schema has id, k, payload, x and y. Each collection uses one of the engine's 16 table slots and has at most 512 rows. Keys are capped at 128 bytes, serialized payloads at 384 bytes, results at 6000 bytes, and CLI requests at 1024 bytes. Canonical SQL rendering can impose a smaller bound for heavily escaped payloads. Over-limit requests fail rather than silently truncating.

The model API validates collection schema, typed input and model-specific rules. Direct relational SQL/NoeQL writes to internal nm_ tables are not prohibited by this milestone and can bypass model invariants; use model APIs exclusively for mutations. This is not a multi-tenant authorization boundary. All model mutations run within a transaction, with no separate storage file.

## Public native operations

```bash
./bin/noesql model demo.noeql '{"model":"doc","collection":"people","op":"put","key":"alice","value":{"name":"Alice","age":30}}'
./bin/noesql model demo.noeql '{"model":"doc","collection":"people","op":"find","path":["age"],"value":30}'
./bin/noesql model demo.noeql '{"model":"kv","collection":"cache","op":"put","key":"session","value":{"active":true}}'
./bin/noesql model demo.noeql '{"model":"kv","collection":"cache","op":"get","key":"session"}'
./bin/noesql model demo.noeql '{"model":"graph","collection":"network","op":"vertex","id":1,"value":{"name":"Alice"}}'
./bin/noesql model demo.noeql '{"model":"graph","collection":"network","op":"vertex","id":2,"value":{"name":"Bob"}}'
./bin/noesql model demo.noeql '{"model":"graph","collection":"network","op":"edge","id":1,"from":1,"to":2,"value":{}}'
./bin/noesql model demo.noeql '{"model":"graph","collection":"network","op":"traverse","id":1,"depth":4}'
./bin/noesql model demo.noeql '{"model":"vec","collection":"embeddings","op":"put","key":"a","value":[100,200,300]}'
./bin/noesql model demo.noeql '{"model":"vec","collection":"embeddings","op":"search","value":[110,200,300],"k":1}'
./bin/noesql model demo.noeql '{"model":"ts","collection":"metrics","op":"append","timestamp":1760000000000,"sample":42,"value":{"unit":"count"}}'
./bin/noesql model demo.noeql '{"model":"ts","collection":"metrics","op":"aggregate","first":1760000000000,"last":1760000100000}'
```

Document: object insert/replace/get/delete and nested object path scalar matching; JSON number matching uses lexical equality, not decimal coercion. No JSON indexes, array path queries, document patch or schema validator.

KV: arbitrary bounded valid JSON values, insert/replace/get/delete; no TTL, CAS, atomic counters or distributed cache semantics.

Graph: directed vertices and edges with positive integer identities and JSON properties; endpoint checks, vertex deletion restriction, edge deletion, bounded breadth-first traversal with minimum hop counts and cycle suppression. No graph pattern language, weighted shortest paths or adjacency indexes.

Vector: integer components within +/-1,000,000, consistent dimension per nonempty collection, maximum dimension 64 (payload budget may lower practical dimension), exact squared Euclidean top-k scan, deterministic ties by physical row order, k up to 32. No floating-point embeddings, cosine metric, HNSW or approximate indexes.

Time series: one integer sample per nonnegative Unix millisecond timestamp, JSON tags, duplicate timestamp rejection, inclusive ordered range and count/sum/min/max, checked integer sum overflow; deletion by decimal timestamp key. No downsampling, compression, retention policy, floating-point metrics, or time index.

All of these are source implementations of bounded model APIs. There is not yet a dedicated NoeQL model grammar or integrated SQL syntax for model-specific operations; the JSON command and typed native functions are the public entry points.

## Language server

```bash
./bin/noesql lsp
```

A native LSP stdio server uses Content-Length framing, initialize/shutdown/exit, full-text document sync, UTF-16 range coordinates, parser-backed diagnostics, keyword completion and whole-document formatting via the NoeQL renderer. It supports up to eight open documents, 8192-byte request messages and one statement per document, within the query compiler's limits. No database connection or filesystem access is required. It does not yet implement incremental sync, schema-aware completions, hover, go-to-definition, semantic tokens, rename, editor extension packaging or fully general LSP header handling. Noqeri host stdio support must be verified.

## Local qualification

```bash
NOQERI=/path/to/noqeri make test-models-local
```

Actual local verification in this round: Bash syntax passed; 17/17 SDK-independent CLI tests passed in 10.444 seconds. Exact tested Git blob hashes: runner 4f49054c5ecf1d6a715bb4b7aed25780e3b7fe08, tests 6770f298278e2597b7857ee435b8f39c7cc0d4f5. Those tests verify path rejection, command transport and argument checks only. The native tests/test_models_lsp.py suite exercises actual database creation, close/reopen, document and KV mutations, graph cycles and dangling endpoints, vector ranking and dimension rejection, time-series aggregation, and the LSP lifecycle. It has not executed: the local SDK is absent, GitHub DNS fails, and the release archive remains inaccessible. No GitHub Actions tests invoked. Do not merge or publish as fully working before native local qualification, integration and security review.
