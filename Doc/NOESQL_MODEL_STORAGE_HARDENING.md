# Model storage hardening — experimental development branch

No native compilation or execution has been verified for this branch. Do not use it for production or irreplaceable data.

| Area | Source implementation | Remaining limits |
|---|---|---|
| Vector | WAL-backed hierarchical adjacency, incremental append and neighborhood repair on public replacement/delete, lazy neighbor reads and heap expansion | 511 indexed rows, 64 dimensions, eight links/five levels, exhaustive construction, ordinal remapping on delete, no measured recall |
| Document | Stable-ID scalar projection, mutation-time maintenance | One path, projection scan, no scalable secondary tree |
| Graph | Stable-edge-key adjacency projection, mutation-time maintenance | Projection scan, no scalable secondary tree |
| Series | NQDB0008 numeric-block snapshot compression | No persistent compressed page-level executor; tags and WAL remain raw |
| Retention | WAL-backed policy, filtering, append pruning, explicit sweep, supervised worker | Worker must be configured externally |
| Legacy storage | Fixed arrays and WAL, NPG1 slotted page primitive | Slotted pages are not wired into the executor |
| Disk profile | Disk catalog, copy-on-write page store, bounded cache, record and overflow chains, vacuum, basic SQL/NoeQL relational CRUD and document/KV execution | No advanced SQL, schema validation/patch/find, graph/vector/series, TTL/CAS, multi-statement sessions, scalable indexes, migration or concurrent readers |

## Legacy vector index
Public float-vector replacement removes incident links, reselects affected neighborhoods, repairs connectivity and publishes changed rows and readiness metadata in the same WAL transaction. Deletion shifts legacy row ordinals and rewrites affected references without rebuilding all graph topology. Work can still be linear in the collection and may rewrite many rows. Raw internal model APIs are not safe public mutation boundaries. If no ready index exists, exact cosine remains the fallback. NQDB0008 is a new snapshot revision; older readers cannot open it. Back up experimental databases before changing formats.

## Experimental disk format
A new directory created by disk-init contains ROOT, PAGES and PAGER.lock. Immutable frames hold 4096 payload bytes plus a 32-byte digest. NPGM0002 ROOT stores a generation, page high-water mark, catalog root and page-file epoch; NPGM0001 remains readable. The 16-frame FIFO cache stores 64 KiB of payload bytes. The source handle holds an exclusive lock. Commit syncs the page file before atomically renaming the synced root manifest and syncing its directory. Recovery truncates unpublished tails. Disk catalog and record histories are backward-linked immutable revisions, not B-trees.

NREC1 inline records support values that fit a page; larger values use NOV1 chunks (4072 bytes each) with strictly backward references, per-frame digests, validated lengths and a 16 MiB value cap. File import/export uses bounded buffers. Input must be stable; output must be a new trusted local path outside database storage.

Vacuum is exclusive and offline. It copies only the newest live records and overflow chains into a fresh staging store, publishes a new page-file epoch via ROOT, and removes the old page file only after successful directory sync. It is quadratic in long revision histories, requires temporary disk space, and does not provide online free-list reuse. If publication is uncertain, both page files are preserved; a leftover .vacuum directory or orphan page file may need operator inspection. Never remove a page file selected by ROOT. Use a verified backup before maintenance.

The disk profile accepts basic relational SQL/NoeQL CREATE, DROP, INSERT, SELECT, COUNT, UPDATE and DELETE, basic doc/kv put/get/delete and binary file operations. Unsupported queries fail rather than opening legacy storage in the same directory. The legacy engine rejects disk markers. There is no automatic migration, cross-format backup/restore, PostgreSQL/MCP integration or native single-binary release claim.

## Qualification
```sh
make test-storage-local NOQERI=/path/to/noqeri
make qualify-storage-scale NOQERI=/path/to/noqeri NOESQL_SCALE_ROWS=100000
make test NOQERI=/path/to/noqeri
```

Native component and CLI test sources cover index readiness after mutation, 1,024 catalog entries, 2,048 record revisions, overflow and 1 MiB binary file round-trips, reopen, rollback, orphan-tail recovery, and vacuum. The scale harness accepts 1,000–1,000,000 record writes in 1,000-record commit batches, checks sampled reads after reopen, reports elapsed times and optionally peak RSS. One million rows need about 8.26 GB of page frames before filesystem overhead; no measured result is available.

Local shell syntax checks passed for the exact two qualification scripts (verified Git blob hashes); both SDK preflights exited 2 because noqeri is unavailable. Direct GitHub access from the local runtime failed DNS resolution. Native test execution, crash injection across vacuum/manifest boundaries, corrupted-page tests, cross-process stress, scalable secondary trees, overflow-aware migration, full executor integration and scale performance are still release gates.

## Disk-bound relational capacity

The disk relational executor stores an immutable typed schema and 64-bit sequence/live counters as an @meta record, with typed ROW1 rows keyed by stable internal sequence. The linked catalog has no fixed table array. Every SELECT scans with a fixed-size row cursor and emits results incrementally; no 512-row result array is used. The disk-specific parser permits LIMIT above 512 and defaults to the signed 64-bit range on 64-bit hosts. Legacy parser and executor limits are unchanged. The pager now derives its maximum page count from the host file offset/size type divided by the 4,128-byte frame size instead of an arbitrary 2^31-1 page limit. Real capacity remains constrained by free disk, filesystem limits, record overhead and sequence arithmetic; not literally infinite.

The disk profile supports scalar int/bool/text, NOT NULL, defaults, one integer primary key, SERIAL and insert-time UNIQUE checks. Key-changing updates, foreign keys, joins, sorting, grouping other than simple COUNT, views and procedures fail closed. A table still has at most 16 columns and text fields at most 512 bytes. Catalog/history lookup is linear; dirty-history scans can be quadratic, and each statement commits separately. Vacuum copies only live rows and resets compacted history metadata. No native test results are available. The new test_disk_relational.noqeri regression source creates 64 tables, inserts 2,048 rows, checks SELECT and LIMIT 1500 after reopen, and checks updates, deletion, uniqueness and drop/recreate. Existing databases require explicit migration tooling before these capacity changes apply.
