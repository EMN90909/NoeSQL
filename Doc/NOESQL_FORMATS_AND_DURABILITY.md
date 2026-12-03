# Current native database format — v0.9.6 development

The canonical database directory extension is **.noeql**. The pure Noqeri engine stores checksummed immutable NQDB snapshots (NQDB0003 for the legacy writer and NQDB0007 for the current dual writer), an NWAL0001 journal, a HEAD generation pointer and an outcome ledger. The public CLI now requires .noeql paths. The naming change alone does not change the binary layout.

Current directory databases can be copied using the qualified CLI's backup command to a new .noeql directory. Verify the result using doctor and check and retain the source. Stop legacy writers before operating on an upgraded snapshot. A historical single-file NQDB0002/Zig/JS database is **not** the same format and cannot be converted by renaming it.

The development branch now has an existing-only open boundary for diagnostics, SELECT, backup and MCP. Missing HEAD with orphaned snapshots, WAL or ledger is rejected instead of reinitializing the directory. The backup path rejects pre-existing staging directories instead of recursively deleting them. These new native safeguards require runtime qualification. Do not infer crash or multi-writer correctness from the SDK-independent tests.

Local validation in this update: Bash syntax passed and 14 mock-SDK CLI transport tests passed (9.649 s). The runner and test files exactly matched Git blobs f50c8b739c37b398446708e12f852186fad7fd65 and 047133bad63b675db153054dc22d7888597d0824. The new tests/test_database_paths.py native suite covers legacy copy, cold read, missing paths, orphaned state, staging protection and default selection, but was not executed. The Noqeri SDK is absent in the local environment; GitHub DNS failed and the published SDK archive could not be downloaded. No GitHub Actions tests were invoked. Native database, driver, ORM, MCP, scalability and multi-model qualification remain outstanding.

---

## Historical reference/Zig format documentation (October 2026)

The material below is retained for historical reference only. It describes removed reference/Zig components, not the current pure Noqeri directory engine. Its commands and historical benchmarks are not current release instructions.

# NoeSQL unified [retired-extension] format (19 October 2026)

`[retired-extension]` now uses the same `NQDB0002` page and `NQTX0002` WAL wire format as Zig. See [unified format details](NOESQL_UNIFIED_NOEDB_FORMAT.md). Legacy reference `.nqd`/`.nqdb` files remain JSON/NWAL and are migrated explicitly, never silently.

# NoeSQL .nqds source and [retired-extension] storage (19 October 2026)

## Naming contract

- `.nqds` is a NoeSQL query, schema, migration, and named-query source script. The reference CLI accepts it; legacy `.nqd` and `.noe` scripts still work.
- `[retired-extension]` is the preferred database filename in the reference runtime and Zig pager. Legacy `.nqdb` (both) and `.nqd` (reference only) remain accepted.
- **The shared extension now means shared page/WAL bytes** for `[retired-extension]`. The Zig pager can open reference checkpoints and read reference payload pages. The native Noqeri SQL executor is not yet connected. Legacy `.nqd`/`.nqdb` files still use their original JSON/NWAL; embedded SQLite continues to use `.sqlite`.

## Reference durability and isolation

On Linux, the `[retired-extension]` bridge holds an exclusive `flock` on the **same persistent `.lck` inode as Zig** for reads and writes, clones state to guarantee atomic reference program execution, appends an NQTX0002 WAL transaction, fsyncs the journal and directory, atomically replaces an NQDB0002 checkpoint, syncs the directory, and truncates the WAL. Incomplete WAL transactions are ignored or truncated before a new write. A crash releases the OS lock without unlinking `.lck`. Read-only programs do not write a new transaction. Legacy JSON files continue using `.lock` and NWAL.

These are **bounded guarantees**, not production-grade ACID certification. The bridge serializes readers and writers rather than using MVCC; its full-state payload is limited to 15 data pages per atomic mutation; and cross-platform, filesystem power-loss, large-database, and native Noqeri SQL release qualification remain blocked. An error before WAL fsync may leave an uncertain commit outcome. This pager fails closed on a corrupt checkpoint even if a separate WAL image survives; do not promise automatic recovery from arbitrary checkpoint corruption.

## Native qualification

`npm run test:zig` verifies the isolated Zig pager. `npm run build:native-link` still requires pinned self-hosted Noqeri Stage-2 compiler provenance and actual machine-code generation and linking. `npm run qualify:native-e2e` demands a real native CLI that accepts `.nqds` and `[retired-extension]`, executes the relational workflow, recovers storage, and produces genuine `NQDB0002` bytes. Neither script may fall back to the JS reference or an untrusted compiler. Native SQL and public npm publication remain blocked until these gates pass on verified artifacts.

## Grouped reference execution optimization (19 October 2026)

The bounded reference relational selector now computes grouped count, sum, min and max in streaming per-group state, preserving NULL semantics, checked integer overflow, and the 100,000 matching-row safety limit. A pure predicate on base-table columns is evaluated before an inner join only when the expression is a safe combination of comparisons and boolean operators. Query-local hash join remains the equality-join path. These improvements avoid retaining every matched row solely to aggregate it; they are not evidence of native SQL parity or a cost-based optimizer comparable to established databases.

## Monotonic reference commit sequence

New reference checkpoints include a safe-integer `storageSequence` that increases once per committed write (legacy checkpoints without the field are treated as sequence zero). When both a valid checkpoint and a committed WAL exist, the reader refuses a lower WAL sequence and refuses conflicting same-sequence images. For `[retired-extension]` the WAL/checkpoint generation is the Zig v2 generation and the reference state must match it; stale WAL generations are rejected. A corrupt checkpoint is rejected before replay, consistent with the Zig pager. Checksums do not prevent malicious rollback or authenticated tampering. A scalable native row/index layout and compiled Noqeri SQL executor are still required.
