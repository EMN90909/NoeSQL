"""SDK-independent checks of the real CLI launch boundary, using a mock SDK."""
import os
import pathlib
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]


class McpCliTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = pathlib.Path(self.temp.name)
        self.db = self.root / "test database.noeql"
        self.db.mkdir()
        (self.db / "HEAD").touch()
        self.mock = self.root / "mock"
        self.mock.write_text("""#!/usr/bin/env python3
import os,sys
assert sys.argv[1] == "run"
assert sys.argv[2].endswith("/Programs/noesql_mcp.noqeri")
print(os.environ["NOESQL_MCP_TRANSPORT"])
print(os.environ["NOESQL_DB_PATH"])
print(os.environ.get("NOESQL_MCP_PORT", ""))
""")
        self.mock.chmod(0o700)
        self.env = {k: v for k,v in os.environ.items() if not k.startswith("NOESQL_MCP_")}
        self.env["NOQERI"] = str(self.mock)

    def run_cli(self, *args, **env):
        return subprocess.run(["bash", str(ROOT / "bin/noesql"), "mcp", *map(str,args)],
                              env={**self.env, **env}, capture_output=True, text=True, timeout=5)

    def test_stdio(self):
        r = self.run_cli("stdio", self.db)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.splitlines()[:2], ["stdio", str(self.db)])

    def test_missing_database(self):
        self.assertNotEqual(self.run_cli("stdio", self.root / "missing").returncode, 0)

    def test_stdio_rejects_port(self):
        self.assertNotEqual(self.run_cli("stdio", self.db, 8765).returncode, 0)

    def test_http_opt_in(self):
        self.assertNotEqual(self.run_cli("http", self.db, NOESQL_MCP_TOKEN="a"*32).returncode, 0)

    def test_http_token_validation(self):
        for token in ("", "short", "a"*513, "a"*32+" "):
            with self.subTest(token=token):
                self.assertNotEqual(self.run_cli("http", self.db, NOESQL_MCP_ALLOW_LOCAL_HTTP="1", NOESQL_MCP_TOKEN=token).returncode, 0)

    def test_http_port_validation(self):
        for port in ("0", "65536", "x", "-1", "123456"):
            self.assertNotEqual(self.run_cli("http", self.db, port, NOESQL_MCP_ALLOW_LOCAL_HTTP="1", NOESQL_MCP_TOKEN="a"*32).returncode, 0)

    def test_http_launch(self):
        token = "a"*32
        r = self.run_cli("http", self.db, 8766, NOESQL_MCP_ALLOW_LOCAL_HTTP="1", NOESQL_MCP_TOKEN=token)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.splitlines(), ["http", str(self.db), "8766"])
        self.assertNotIn(token, r.stdout+r.stderr)

    def test_invalid_transport(self):
        self.assertNotEqual(self.run_cli("public", self.db).returncode, 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
