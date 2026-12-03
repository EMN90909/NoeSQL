"""End-to-end opt-in disk profile tests; requires the real native SDK."""
import json
import pathlib
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
CLI = ["bash", str(ROOT / "bin/noesql")]


class DiskExecutor(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = pathlib.Path(self.temp.name)
        self.db = self.base / "disk.noeql"
        self.call("disk-init", str(self.db))

    def call(self, *args, ok=True):
        proc = subprocess.run(CLI + list(args), cwd=ROOT,
                              capture_output=True, text=True, timeout=120)
        if ok:
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            return json.loads(proc.stdout.strip().splitlines()[-1])
        self.assertNotEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def model(self, model, collection, op, key, ok=True, **kw):
        request = {"key": key, **kw}
        return self.call("noeql", str(self.db),
                         f"model {model} {collection} {op} " +
                         json.dumps(request, separators=(",", ":")), ok=ok)

    def test_model_reopen_and_format_isolation(self):
        self.model("doc", "people", "put", "alice", value={"name": "Alice"})
        self.assertEqual(self.model("doc", "people", "get", "alice"),
                         {"name": "Alice"})
        self.model("kv", "cache", "put", "a", value=42)
        self.assertEqual(self.model("kv", "cache", "get", "a"), 42)
        self.model("kv", "cache", "put", "a", value=43)
        self.model("doc", "people", "delete", "alice")
        self.model("doc", "people", "get", "alice", ok=False)
        self.call("sql", str(self.db), "CREATE TABLE bad (id INTEGER REFERENCES other(id))", ok=False)
        self.call("noeql", str(self.db), "vector embeddings near [1,0]", ok=False)
        self.assertFalse((self.db / "HEAD").exists())
        reclaimed = self.call("disk-vacuum", str(self.db))["reclaimedPages"]
        self.assertGreater(reclaimed, 0)
        self.assertEqual(self.model("kv", "cache", "get", "a"), 43)
        self.model("doc", "people", "get", "alice", ok=False)
        self.call("disk-init", str(self.db), ok=False)

    def test_relational_sql_and_noeql(self):
        def sql(statement, ok=True, dialect="sql"):
            proc = subprocess.run(CLI + [dialect, str(self.db), statement],
                                  cwd=ROOT, capture_output=True, text=True, timeout=120)
            if ok:
                self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            else:
                self.assertNotEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            return proc.stdout
        sql("CREATE TABLE people (id SERIAL PRIMARY KEY, name TEXT NOT NULL)")
        sql("INSERT INTO people (name) VALUES ('Alice')")
        sql('people add {name: "Bob"}', dialect="noeql")
        self.assertIn("count: 2", sql("SELECT COUNT(*) FROM people"))
        self.assertIn("name: Alice", sql("SELECT name FROM people WHERE id = 1"))
        sql("UPDATE people SET name = 'Carol' WHERE id = 1")
        self.assertIn("name: Carol", sql("SELECT name FROM people WHERE id = 1"))
        sql("DELETE FROM people WHERE id = 2")
        self.assertIn("count: 1", sql("SELECT COUNT(*) FROM people"))
        self.assertIn("ROWS:1", sql("SELECT * FROM people LIMIT 10000"))
        self.call("disk-vacuum", str(self.db))
        self.assertIn("name: Carol", sql("SELECT name FROM people WHERE id = 1"))
        sql("DROP TABLE people")
        sql("SELECT * FROM people", ok=False)

    def test_streamed_blob(self):
        source = self.base / "source.bin"
        source.write_bytes(bytes(range(256)) * 4096)
        dest = self.base / "output.bin"
        self.call("disk-put-file", str(self.db), "assets", "file", str(source))
        self.call("disk-get-file", str(self.db), "assets", "file", str(dest))
        self.assertEqual(source.read_bytes(), dest.read_bytes())
        self.call("disk-get-file", str(self.db), "assets", "file", str(dest), ok=False)
        self.call("disk-delete-file", str(self.db), "assets", "file")
        missing = self.base / "missing.bin"
        self.call("disk-get-file", str(self.db), "assets", "file", str(missing), ok=False)
        self.assertFalse(missing.exists())
        self.assertGreater(self.call("disk-vacuum", str(self.db))["reclaimedPages"], 0)


if __name__ == "__main__":
    unittest.main()
