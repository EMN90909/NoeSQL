# Model storage hardening — development branch

All changes are unqualified until native Noqeri execution and crash/recovery tests pass.

| Area | Source implementation | Limits |
|---|---|---|
| Vector | WAL-backed hierarchical adjacency, explicit index build, incremental append and invalidation on replace/delete, lazy neighbor reads, max-heap candidates, deterministic ties, base-layer connectivity | 511 indexed rows, 64 dimensions, fixed eight links/five levels, exhaustive build, no incremental replacement/deletion or recall benchmark |
| Document | Persisted scalar-path projection maintained by stable source ID | One path per collection, scan of projected values; no B-tree/GIN |
| Graph | Persisted edge-key adjacency projection, mutation-time maintenance, projection scan in traversal and pattern | Shortest-path uses existing snapshot adjacency; no ordered secondary tree |
| Series | NQDB0008 compressed numeric block in immutable snapshots, original insertion order restored, raw fallback when compression not profitable | No page-level storage, WAL/tag compression, background compaction |
| Retention | WAL-backed policies, read filtering, append pruning, explicit sweep and supervised script | External worker must be configured; no embedded scheduler |
| Storage | NPG1 variable-length slotted-page primitive with stable slots and compaction | Not yet integrated with file pager, WAL, catalog or query executor |

Vector indexes use source row ordinals and are maintained on append or invalidated on replacement/deletion atomically; document and graph projections use stable keys. A separate reserved table consumes one catalog slot; source table capacity remains 512 rows. Initial index creation and rebuilding invalidated indexes are explicit. A missing readiness marker triggers exact cosine or scan fallback. Existing trusted raw APIs are not a public safe mutation boundary.

NQDB0008 is an incompatible new snapshot revision for older readers. It retains NQDB0003–7 read support, and uses a per-table mode byte. Compressed time-series columns are losslessly decoded before restoring remaining cells; checksums cover the whole snapshot. Back up development databases before trying it.

## Native qualification commands
```sh
make test-models-local NOQERI=/path/to/noqeri
noqeri run tests/test_series_codec.noqeri
noqeri run tests/test_series_snapshot.noqeri
noqeri run tests/test_slotted_page.noqeri
make test NOQERI=/path/to/noqeri
```
No native SDK is available in the editing environment. These tests are source additions, not executed evidence.

## Remaining production work
Replace fixed in-memory table arrays with a dynamic catalog and disk-backed pager. Integrate stable page/slot IDs, a page cache, overflow records, free-page reclamation, independent index roots, page-level WAL/checkpoint recovery and migration. Wire all models to the shared store, finish incremental HNSW replacement/deletion and scalable document/graph secondary trees, validate index coverage after crashes, and qualify millions of rows under memory bounds with fault injection, recall and latency benchmarks. Do not advertise production scale before those gates pass.

## Incremental maintenance and experimental disk storage

Document projections now use stable source SERIAL IDs and update, insert and delete one projection plus metadata atomically. Graph projections use stable edge keys and maintain mutations in the same WAL transaction; the revised lookup scans projection entries rather than relying on sorted ordinals. Legacy projection markers are ignored or invalidated and require rebuild. HNSW appends preserve ordinals and update only changed adjacency rows plus the new node and readiness marker. Vector replacements and deletions still invalidate and fall back to exact search; neighbor selection scans existing vectors. All existing executor limits remain.

The separate disk-storage prototype implements immutable 4 KiB pages, 32-byte page digests, a 16-frame cache, append staging, exclusive locking, sync-before-atomic-root-publication and removal of unpublished tails on reopen. The disk catalog uses linked revisions, allowing more than 16 entries without a fixed catalog array. A record store adds variable-length binary key/value revisions and tombstones; catalog and record roots publish together. Lookups are linear, one record or catalog revision per page, no free-page reclamation or overflow values. The component uses a private directory separate from existing .noeql databases and is NOT wired into SQL/NoeQL execution or migration. Page count limit is 2^31-1, not a tested capacity claim. No full production release claim.

Run `make test-storage-local NOQERI=/absolute/path/to/noqeri` with sibling Noqeri SDK source. Tests exercise 1,024 catalog entries, 2,048 record revisions, cache eviction, reopen, rollback, orphan-tail recovery and deletion. Native execution remains unverified; crash injection, corruption coverage, compaction, multi-process concurrency, query integration and million-row performance remain gates.
