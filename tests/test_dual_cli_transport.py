"""Test the CLI request transport independently of the Noqeri SDK."""
import os
import pathlib
import subprocess
import tempfile
import unittest
import shutil

ROOT = pathlib.Path(__file__).resolve().parents[1]

class TransportTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = pathlib.Path(self.temp.name)
        (self.root / "bin").mkdir()
        (self.root / "Programs").mkdir()
        self.cli = self.root / "bin" / "noesql"
        shutil.copy2(ROOT / "bin" / "noesql", self.cli)
        self.cli.chmod(0o700)
        self.mock = self.root / "mock"
        self.mock.write_text('''#!/usr/bin/env python3
import sys,re,pathlib,os
s=pathlib.Path(sys.argv[2]).read_text()
req=pathlib.Path(re.search(r'let req: string = "([^"]+)"',s)[1])
status=pathlib.Path(re.search(r'let status: string = "([^"]+)"',s)[1])
assert req.stat().st_mode & 0o077 == 0
assert req.parent.stat().st_mode & 0o077 == 0
print(req.read_text(),end='')
status.write_text(os.environ.get('MOCK_STATUS','0'))
''')
        self.mock.chmod(0o700)

    def invoke(self, *args, status="0"):
        result = subprocess.run([str(self.cli), *args],
            env={**os.environ, "NOQERI": str(self.mock), "MOCK_STATUS": status},
            capture_output=True, text=True, timeout=10)
        self.assertFalse(list((self.root / "Programs").glob(".noesql_runner*")))
        return result

    def test_sql(self):
        result = self.invoke("sql", "demo.noeql", "SELECT * FROM users")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "sql\ndemo.noeql\nSELECT * FROM users\n")

    def test_native(self):
        result = self.invoke("noe", "demo.noeql", "users get *")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "noe\ndemo.noeql\nusers get *\n")

    def test_arity(self):
        self.assertNotEqual(self.invoke("sql", "db").returncode, 0)

    def test_newline(self):
        self.assertNotEqual(self.invoke("sql", "db.noeql", "SELECT\n*").returncode, 0)

    def test_length(self):
        self.assertNotEqual(self.invoke("sql", "db.noeql", "x"*1025).returncode, 0)

    def test_utf8_byte_length(self):
        self.assertNotEqual(self.invoke("sql", "db.noeql", "\u00e9"*513).returncode, 0)

    def test_error(self):
        self.assertNotEqual(self.invoke("sql", "db.noeql", "SELECT *", status="-1").returncode, 0)

    def test_format(self):
        result = self.invoke("format", "sql", "SELECT * FROM users")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "format\nsql\nSELECT * FROM users\n")

    def test_translate(self):
        result = self.invoke("translate", "sql", "noe", "SELECT * FROM users")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "translate\nsql\nnoe\nSELECT * FROM users\n")

    def test_invalid_translate(self):
        for args in [("translate", "sql", "noe"), ("translate", "invalid", "noe", "x"),
                     ("translate", "sql", "invalid", "x"), ("format", "sql", "x"*1025),
                     ("format", "noe", ""), ("format", "sql", "SELECT\n*")]:
            with self.subTest(args=args):
                self.assertNotEqual(self.invoke(*args).returncode, 0)

    def test_noeql(self):
        result = self.invoke("noeql", "demo.noeql", "users get *")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "noeql\ndemo.noeql\nusers get *\n")

    def test_translate_noeql(self):
        result = self.invoke("translate", "sql", "noeql", "SELECT * FROM users")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "translate\nsql\nnoeql\nSELECT * FROM users\n")

    def test_noncanonical_extension_rejected(self):
        for path in ("legacy.db", "missing_suffix", "demo.noeql.bak"):
            self.assertNotEqual(self.invoke("noeql", path, "users get *").returncode, 0)

    def test_model(self):
        request = '{"model":"kv","collection":"cache","op":"put","key":"a","value":1}'
        result = self.invoke("model", "demo.noeql", request)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "model\ndemo.noeql\n"+request+"\n")

    def test_model_requires_canonical_path(self):
        self.assertNotEqual(self.invoke("model", "demo.db", "{}").returncode, 0)

    def test_lsp_rejects_extra_arguments(self):
        self.assertNotEqual(self.invoke("lsp", "extra").returncode, 0)

    def test_help(self):
        result = self.invoke("help")
        self.assertEqual(result.returncode, 0)
        self.assertIn("noesql sql", result.stdout)

if __name__ == "__main__":
    unittest.main()
