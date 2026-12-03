# Model storage hardening (experimental)

This branch is not a release. Native SDK qualification has not been run.

## Implemented source
- `model ts metrics retention {"retentionMs":60000}`: configure a WAL-backed retention duration, prune existing expired samples transactionally, reject expired appends, and filter expired samples from range/aggregate/downsample. Duration zero disables retention. On a successful append, expired rows are physically removed. Idle series are not swept by a background worker. A policy uses one row of the current bounded table.
- `model vecf embeddings hnsw {"value":[1,0],"k":5,"efSearch":64}`: experimental hierarchical proximity search. It builds the graph from each stable snapshot using exhaustive neighbor selection and scores all vectors at query time. It is not a persistent or production HNSW index, has no recall guarantee, and may return fewer than k results. Exact cosine remains available.
- NTS1 lossless timestamp delta / ZigZag-varint value codec with optional value deltas, strict bounded decoder, and native regression source. It is not wired into persistent series pages, does not encode tags, and provides no durability on its own.

## Remaining work
Persistent secondary JSON and graph indexes require stable record IDs, independent index roots and transactional index maintenance (including updates/deletes, recovery and rebuild). Current in-memory table arrays and single primary B-tree do not supply these guarantees. Production storage requires a dynamic catalog, page cache, page-level WAL or copy-on-write commit protocol, variable-length cells, free-space accounting, migration, and crash/recovery qualification. Do not raise the array limits as a substitute. Persist HNSW graph and implement bounded candidate construction, lazy vector reads, index integrity checks and recall/latency tests. Integrate compressed series blocks, tags, range scans, WAL, retention-aware compaction and a scheduled idle-series sweeper.

## Qualification
Run `make test-models-local NOQERI=/path/to/noqeri` and `noqeri run tests/test_series_codec.noqeri`, then the full engine regression suite. Verify retention with real clock and reopen, index mutation and rollback, malformed blocks, crash injection, and large workloads before any production claims.
