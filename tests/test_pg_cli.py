"""SDK-independent tests of the PostgreSQL listener's CLI boundary."""
import os
import pathlib
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]


class PgCliTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.mock = pathlib.Path(self.temp.name) / "noqeri"
        self.mock.write_text("""#!/usr/bin/env python3
import os, sys
assert sys.argv[1] == "run"
assert sys.argv[2].endswith("/Programs/noesql_pg.noqeri")
assert os.environ["NOESQL_PG_ALLOW_LOCAL"] == "1"
assert len(os.environ["NOESQL_PG_PASSWORD"]) >= 16
print(os.environ["NOESQL_DB_PATH"])
print(os.environ["NOESQL_PG_PORT"])
""")
        self.mock.chmod(0o700)
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("NOESQL_PG_")}
        self.env["NOQERI"] = str(self.mock)

    def invoke(self, *args, opt_in="1", password="local-test-password-123"):
        env = {**self.env, "NOESQL_PG_ALLOW_LOCAL": opt_in, "NOESQL_PG_PASSWORD": password}
        return subprocess.run(["bash", str(ROOT / "bin/noesql"), "serve-pg", *args],
                              env=env, capture_output=True, text=True, timeout=5)

    def test_requires_opt_in(self):
        self.assertNotEqual(self.invoke("db.noeql", opt_in="0").returncode, 0)

    def test_requires_password(self):
        self.assertNotEqual(self.invoke("db.noeql", password="").returncode, 0)
        self.assertNotEqual(self.invoke("db.noeql", password="too short").returncode, 0)

    def test_port_validation(self):
        for port in ["0", "65536", "-1", "not-a-port", "123456"]:
            with self.subTest(port=port):
                self.assertNotEqual(self.invoke("db.noeql", port).returncode, 0)

    def test_arity(self):
        self.assertNotEqual(self.invoke().returncode, 0)
        self.assertNotEqual(self.invoke("db.noeql", "55432", "extra").returncode, 0)

    def test_default_port(self):
        result = self.invoke("demo.noeql")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "demo.noeql\n55432\n")

    def test_explicit_port_and_path(self):
        result = self.invoke("/tmp/demo database.noeql", "55433")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "/tmp/demo database.noeql\n55433\n")
        self.assertNotIn("local-test-password", result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
