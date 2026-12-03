# Advanced model and editor milestone — v0.9.6 development

This development branch adds native source implementations, not a production certification. All models share the current relational WAL and snapshots. No new storage format was introduced.

## Editor

- Open NoeQL table declaration schema suggestions (valid declarations in up to eight open .nql documents); table and field completions, unambiguous go-to-definition, plaintext type hover.
- UTF-16 semantic tokens for keywords, types, identifiers, strings, numbers, operators, parameters and comments. Full-document sync and formatting remain bounded to the current compiler subset. Resolution is intentionally limited to simple table/column references; aliases, workspace indexing, live DB introspection, rename, incremental parsing and comprehensive diagnostics are not implemented.
- Tooling/VSCode contains the extension manifest, TextMate grammar, editor client, tests and standard-library offline VSIX packager. Node is required only inside the VS Code extension host and for editor tests, not by the database engine or native LSP. The no-JS guard exempts only Tooling/VSCode.
- Build: `make package-vscode`; install the generated unsigned VSIX with the editor's Install from VSIX command. Native NoeSQL and its compatible SDK are prerequisites; the native binary is not bundled. Do not publish or claim Marketplace/VS Code compatibility before a real host test.

## Model operations

Examples use the dedicated NoeQL model statement syntax. JSON arguments must be an object; the compiler inserts model, collection and op and rejects attempts to supply those keys. This is a separate grammar entry point and not a general relational expression or join.

```text
model doc people schema {"value":{"name":"string","age":"integer"}}
model doc people put {"key":"alice","value":{"name":"Alice","age":30}}
model doc people patch {"key":"alice","value":{"age":31}}
model kv cache put_ttl {"key":"session","value":true,"ttlMs":60000}
model kv cache cas {"key":"count","expected":1,"value":2}
model kv cache increment {"key":"count","delta":1}
model graph network shortest {"id":1,"target":3}
model graph network pattern {"id":1,"field":"weight","value":2}
model vecf embeddings put {"key":"a","value":[0.2,0.4,0.8]}
model vecf embeddings cosine {"value":[0.1,0.4,0.7],"k":3}
model ts metrics downsample {"first":0,"last":10000,"width":1000}
model ts metrics prune {"retentionMs":86400000}
```

Invoke with `noesql noeql database.noeql '<statement>'` or use the existing JSON model API.

Document: recursive object merge-patch, null-member deletion, persisted required top-level field/type schema; schema replacement validates existing documents. This is not full JSON Schema, and JSON path indexes are not implemented.

Graph: Dijkstra weighted shortest path and one-hop property patterns, transient adjacency linked lists rebuilt from a stable snapshot. Edge weight defaults to 1, must be an integer 0..10^12 when used for shortest paths; invalid stored weights reject the search. No persistent graph index or general graph pattern language.

Vector: separate vecf collection profile with bounded decimal/exponent JSON components, float arithmetic, dimension check and normalized exact cosine ranking (score reported as integer millionths, cosinePpm). Zero vectors cannot serve as cosine queries and are skipped in ranking. The existing integer-vector profile remains unchanged. No HNSW, approximate search or native binary embedding storage; the 384-byte payload ceiling and 64-component bound still apply.

KV: TTL expiry uses host clockMillis; reads treat expired values as absent, atomic CAS compares canonical serialized JSON bytes, and increment is transaction-locked with signed overflow checks. CAS and increment preserve unexpired TTL, ordinary puts reset expiry. Expired rows are not yet reclaimed by an automatic sweep; no distributed cache semantics.

Time-series: epoch-aligned downsampling with count/sum/min/max, checked integer sum and operator-triggered retention sweep derived from the host clock. No persisted automatic retention schedule or storage compression.

Integrity: live ordinary relational and legacy WAL writes to reserved nm_ model collections are rejected; model writes use a separate scoped native entry. Historical replay is unchanged. Trusted low-level raw engine APIs remain outside this boundary; the model namespace is not tenant authorization. This requires native security/recovery tests.

Capacity: fixed table/row/cell arrays remain. Increasing a constant would enlarge every snapshot and allocation, not produce scalable storage. Dynamic pager-backed records, catalog/index redesign, page cache, MVCC and large-scale crash/benchmark qualification are outstanding. No claims of production scalability.

## Verification

Locally executed with exact committed editor blobs:
- Node syntax check and 8/8 editor bridge unit tests passed (fragmentation, Unicode, header limits, correlation, error and close handling). Client blob 68497a058533ce7005e8912a97cb7ca2ed196a14; tests blob 6bd67dcb08bb4e0245ea086151b00c1709e3201f.
- Offline packager archive smoke test, XML parsing, entry allowlist and deterministic rebuild passed using exact package source/metadata blobs and a local GPL-3 license fixture, not the exact repository LICENSE. The resulting archive was not published, distributed or installed. Packager blob ef488525a4fbd8ecfce2b0a60d6a36fa0735ed99.

Native tests/test_advanced_models_lsp.py covers schema enforcement and patch, reserved namespace, atomic KV/expiry, shortest path, float cosine, downsampling/pruning, and editor schema/definition/hover/token requests. Native tests were not executed: Noqeri SDK absent and GitHub DNS unavailable in local container. Run `make test-models-local NOQERI=/path/to/noqeri` and `make test-vscode-local` with appropriate dependencies. No GitHub Actions tests invoked. PR #30 must remain unmerged pending native qualification.

Re-ran the unchanged exact-blob CLI transport suite locally: 17/17 passed in 8.508 seconds (runner 4f49054c5ecf1d6a715bb4b7aed25780e3b7fe08; tests 6770f298278e2597b7857ee435b8f39c7cc0d4f5). This is mock-SDK transport verification, not database execution.
