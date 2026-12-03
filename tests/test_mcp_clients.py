"""Native MCP integration tests; no mock database or mock protocol server."""
import http.client
import json
import os
import pathlib
import secrets
import socket
import subprocess
import tempfile
import time
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
CLI = ["bash", str(ROOT / "bin/noesql")]

def rpc(method, ident=None, params=None):
    body = {"jsonrpc": "2.0", "method": method}
    if ident is not None:
        body["id"] = ident
    if params is not None:
        body["params"] = params
    return body

def initialize():
    return rpc("initialize", 1, {"protocolVersion": "2025-11-25", "capabilities": {}, "clientInfo": {"name": "local-test", "version": "1"}})

def query(statement, dialect="noeql", parameters=None, ident=3):
    args = {"dialect": dialect, "statement": statement}
    if parameters is not None:
        args["parameters"] = parameters
    return rpc("tools/call", ident, {"name": "query", "arguments": args})

class Integration(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db = str(pathlib.Path(self.temp.name) / "fixture.noeql")
        for statement in (
            "CREATE TABLE notes (id SERIAL PRIMARY KEY, body TEXT NOT NULL)",
            "INSERT INTO notes (body) VALUES ('hello')",
        ):
            subprocess.run(CLI+["sql", self.db, statement], check=True, capture_output=True, timeout=30)

    def test_stdio(self):
        msgs = [initialize(), rpc("notifications/initialized"), rpc("tools/list", 2),
                query("notes get body where id == $1", parameters=[1]),
                query("DELETE FROM notes WHERE id = 1", "sql", ident=4),
                query("SELECT body FROM notes", "sql", ident=5)]
        result = subprocess.run(CLI+["mcp", "stdio", self.db],
                                input="".join(json.dumps(x)+"\n" for x in msgs), text=True,
                                capture_output=True, check=True, timeout=45)
        responses = [json.loads(line) for line in result.stdout.splitlines()]
        self.assertEqual([x["id"] for x in responses], [1,2,3,4,5])
        self.assertEqual(responses[0]["result"]["protocolVersion"], "2025-11-25")
        self.assertEqual({x["name"] for x in responses[1]["result"]["tools"]}, {"query", "describe_schema"})
        self.assertEqual(responses[2]["result"]["structuredContent"]["rows"], [["hello"]])
        self.assertTrue(responses[3]["result"]["isError"])
        self.assertEqual(responses[4]["result"]["structuredContent"]["rows"], [["hello"]])

    def test_http(self):
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        token = secrets.token_hex(32)
        env = {**os.environ, "NOESQL_MCP_ALLOW_LOCAL_HTTP": "1", "NOESQL_MCP_TOKEN": token}
        with tempfile.TemporaryFile() as logs:
            proc = subprocess.Popen(CLI+["mcp", "http", self.db, str(port)], env=env, stdout=logs, stderr=logs)
            try:
                for _ in range(100):
                    try:
                        with socket.create_connection(("127.0.0.1", port), timeout=.2):
                            break
                    except OSError:
                        if proc.poll() is not None:
                            self.fail("native MCP server exited before listening")
                        time.sleep(.1)
                else:
                    self.fail("native MCP listener did not start")

                def call(msg, method="POST", **override):
                    headers = {"Authorization": "Bearer "+token, "Content-Type": "application/json",
                               "Accept": "application/json, text/event-stream", "MCP-Protocol-Version": "2025-11-25"}
                    headers.update(override)
                    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
                    try:
                        conn.request(method, "/mcp", body=json.dumps(msg) if method=="POST" else None, headers=headers)
                        res = conn.getresponse()
                        return res.status, res.read()
                    finally:
                        conn.close()

                status, body = call(initialize())
                self.assertEqual(status, 200)
                self.assertEqual(json.loads(body)["result"]["protocolVersion"], "2025-11-25")
                self.assertEqual(call(rpc("notifications/initialized"))[0], 202)
                status, body = call(query("SELECT body FROM notes WHERE id = $1", "sql", [1]))
                self.assertEqual(status, 200)
                self.assertEqual(json.loads(body)["result"]["structuredContent"]["rows"], [["hello"]])
                self.assertEqual(call(rpc("tools/list", 2), Authorization="Bearer wrong")[0], 401)
                self.assertEqual(call(rpc("tools/list", 2), Origin="https://untrusted.example")[0], 403)
                self.assertEqual(call(rpc("tools/list", 2), Host="untrusted.example")[0], 403)
                self.assertEqual(call(rpc("tools/list", 2), method="GET")[0], 405)
            finally:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=5)

if __name__ == "__main__":
    unittest.main(verbosity=2)
