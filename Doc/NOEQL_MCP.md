# NoeQL and optional MCP adapter — v0.9.6

## Architecture

NoeSQL is the engine. NoeQL is its native query language (dialect ID 2); SQL is dialect 1. NoeQL replaces the public name "NoeSQL DSL". The legacy `noe` CLI name and NOE1 WAL tag remain unchanged for compatibility. No on-disk migration follows from the rename.

The MCP adapter is an optional integration layer, not a storage engine. It uses the locked, refreshed typed read API `noeWalEngineReadBound` in Database/noesql_wal_engine.noqeri. The adapter does not own data files or implement a parallel database.

```text
NoeSQL/
  Database/                  existing relational compiler, engine, WAL and API
  Grammar/                   SQL and NoeQL grammar
  Adapters/
    MCP/
      json.noqeri            bounded JSON parser / encoder
      protocol.noqeri        JSON-RPC lifecycle / dispatch
      tools.noqeri           permission-gated schema and read tools
      stdio.noqeri           newline framed local transport
      http.noqeri            authenticated loopback Streamable HTTP subset
  Programs/
    noesql_mcp.noqeri        optional MCP entry point
  tests/
    test_mcp.noqeri
    test_mcp_cli.py
    test_mcp_clients.py
  scripts/test-mcp-local.sh
```

Relational is the shared storage model. Bounded document, graph, integer-vector, key-value and time-series APIs now use the same store; they are not specialized storage engines. MCP still exposes read-only SQL/NoeQL and schema discovery, not dedicated model tools. See [model APIs and LSP](NOESQL_MODELS_LSP.md). Native qualification remains pending.

## MCP protocol profile

The adapter targets the handshake-era MCP 2025-11-25 specification. It implements initialize, notifications/initialized, ping, tools/list and tools/call. It accepts newline-delimited stdio messages and stateless Streamable HTTP POST with JSON replies; notifications produce HTTP 202, and optional SSE GET is declined with HTTP 405. No session identifiers, resources, prompts, sampling, server notifications, batch requests or modern 2026-07-28 discovery are advertised. The modern revision is separate work. This is a source implementation, not a certified MCP-compatible server.

Protocol reference: https://modelcontextprotocol.io/specification/2025-11-25/basic/transports

## Tools and trust boundary

- describe_schema: tables, column names and scalar types, view names.
- query: one SQL or NoeQL read statement, typed positional arguments (integer, text, boolean, null).
- A parsed read operation is required by the engine API, not a string-prefix check. DDL, mutations and stored procedure calls are rejected. No automatic write escalation.
- The operator selects one existing database when starting the process. Clients cannot supply paths, change databases or issue arbitrary host commands.
- Both tools are independently disableable via NOESQL_MCP_DISABLE_QUERY=1 and NOESQL_MCP_DISABLE_SCHEMA=1. Permissions apply to the whole configured database; this is not tenant-, table-, row- or column-level authorization. Run only on data intentionally shared with the AI client.
- Limits: 8192 input bytes, 255 JSON nodes, depth 12, 1024 statement bytes, 16 arguments, 32 returned rows, 6000 result bytes before envelope encoding. Truncation is conservatively indicated. Invalid/duplicate keys and malformed Unicode are rejected. Database result values are data, never instructions.
- The engine may perform ordinary recovery and metadata maintenance while opening a database; read-only describes the tool permission, not a filesystem read-only guarantee.

## Run locally (requires compatible SDK)

```bash
./bin/noesql mcp stdio demo.noeql
```

Example MCP client configuration (adapt the executable and database paths):

```json
{"mcpServers":{"noesql":{"command":"/absolute/path/NoeSQL/bin/noesql","args":["mcp","stdio","/absolute/path/demo.noeql"]}}}
```

For local HTTP:

```bash
export NOESQL_MCP_ALLOW_LOCAL_HTTP=1
export NOESQL_MCP_TOKEN="$(python3 -c 'import secrets; print(secrets.token_hex(32))')"
./bin/noesql mcp http demo.noeql 8765
```

Endpoint: http://127.0.0.1:8765/mcp. Authorization: Bearer <operator token>. Accept: application/json, text/event-stream. Content-Type: application/json. MCP-Protocol-Version: 2025-11-25. The listener rejects unexpected Host and Origin, duplicate headers and transfer encoding; it handles one connection at a time. No public binding, TLS, OAuth, token rotation, multitenant authentication, request-deadline guarantee or production remote access is implemented. Do not expose it through a public proxy. A production remote endpoint must add these protections and be qualified.

Example tools/call body:

```json
{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"query","arguments":{"dialect":"noeql","statement":"users get name where id == $1","parameters":[1]}}}
```

## Local qualification

Run `NOQERI=/path/to/noqeri make test-mcp-local`. This executes the CLI boundary tests, checks the SDK, runs native JSON/permission/typed query regression tests and starts actual stdio and HTTP listeners for live tests. The Noqeri compiler host needs TCP and environment support from companion Noqeri PR #154 for this source profile.

Executed locally: Bash syntax, 13 dual-language CLI transport tests (6.981 s), eight MCP launch tests (2.147 s). The tests use a mock SDK and test transport and environment setup only. Exact blobs: CLI cb881f13e3b36a1975b9034538c177118ba3a556, dual tests 276a6ecce188f3d99701a9c7143eacc7fa8c092f, MCP CLI tests f4a07f162f7ffdaed43a5267e26f6bdafe6edd69. The native SDK remains absent and GitHub DNS lookup fails locally; the actual native test, stdio, HTTP and AI-client integrations have not been executed. No GitHub Actions tests invoked. Keep draft PR #30 unmerged pending native execution and security review.

Canonical database directory extension: `.noeql`; public CLI requires `.noeql` paths. No change to snapshot or WAL binary layout is implied.
