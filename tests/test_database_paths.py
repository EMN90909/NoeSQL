"""Native CLI regression tests for database naming and safe opening.

Requires the real SDK and a disposable database; no mock runtime.
"""
import pathlib
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
CLI = ["bash", str(ROOT / "bin/noesql")]


class DatabasePaths(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = pathlib.Path(self.temp.name)

    def invoke(self, *args, success=True):
        r = subprocess.run(CLI + [str(a) for a in args], cwd=self.root,
                           capture_output=True, text=True, timeout=60)
        if success:
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        else:
            self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
        return r

    def create(self, db):
        self.invoke("sql", db, "CREATE TABLE notes (id SERIAL PRIMARY KEY, body TEXT NOT NULL)")
        self.invoke("noeql", db, 'notes add {body: "retained"}')

    def test_backup_copy_and_cold_read(self):
        old = self.root / "old.noeql"
        new = self.root / "new.noeql"
        self.create(old)
        self.invoke("backup", old, new)
        self.assertTrue((old / "heap.pages").is_file())
        self.assertTrue((new / "heap.pages").is_file())
        self.invoke("check", new)
        for db in (old, new):
            r = self.invoke("sql", db, "SELECT body FROM notes")
            self.assertIn("body: retained", r.stdout)
        self.invoke("backup", old, new, success=False)

    def test_missing_path_does_not_create(self):
        for args in (("sql", "SELECT * FROM notes"), ("noeql", "notes get *"),
                     ("check", None), ("explain", "SELECT * FROM notes")):
            db = self.root / (args[0] + ".noeql")
            cmd = [args[0], db]
            if args[1] is not None:
                cmd.append(args[1])
            self.invoke(*cmd, success=False)
            self.assertFalse(db.exists())

    def test_orphaned_generations_are_not_reinitialized(self):
        db = self.root / "damaged.noeql"
        self.create(db)
        (db / "heap.pages").unlink()
        wal_before = (db / "WAL.log").read_bytes() if (db / "WAL.log").is_file() else b""
        self.invoke("sql", db, "CREATE TABLE other (id INTEGER PRIMARY KEY)", success=False)
        self.assertFalse((db / "heap.pages").exists())
        wal_after = (db / "WAL.log").read_bytes() if (db / "WAL.log").is_file() else b""
        self.assertEqual(wal_before, wal_after)

    def test_existing_staging_directory_is_preserved(self):
        db = self.root / "source.noeql"
        target = self.root / "backup.noeql"
        staging = self.root / "backup.noeql.staging"
        self.create(db)
        staging.mkdir()
        marker = staging / "keep"
        marker.write_bytes(b"do not delete")
        self.invoke("backup", db, target, success=False)
        self.assertEqual(marker.read_bytes(), b"do not delete")
        self.assertFalse(target.exists())

    def test_default_path(self):
        new = self.root / "production.noeql"
        self.create(new)
        self.assertIn("production.noeql", self.invoke("check").stdout)

    def test_other_extensions_rejected(self):
        old = self.root / "retired.db"
        self.invoke("sql", old, "CREATE TABLE notes (id INTEGER PRIMARY KEY)", success=False)
        self.assertFalse(old.exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
