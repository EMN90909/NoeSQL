"""Offline SQLAlchemy compilation checks (not a database execution test)."""
import unittest

class OrmShapeTests(unittest.TestCase):
    def setUp(self):
        try:
            from sqlalchemy import Table, Column, Integer, Text, Boolean, MetaData
            from sqlalchemy.dialects.postgresql import psycopg
        except ImportError:
            self.skipTest("SQLAlchemy is not installed")
        self.d = psycopg.PGDialect_psycopg(paramstyle="numeric_dollar")
        self.t = Table("orm_users", MetaData(), Column("id", Integer, primary_key=True),
                       Column("name", Text, nullable=False, unique=True),
                       Column("active", Boolean, nullable=False))

    def compile(self, stmt):
        return " ".join(str(stmt.compile(dialect=self.d)).split())

    def test_ddl(self):
        from sqlalchemy.schema import CreateTable
        self.assertEqual(self.compile(CreateTable(self.t)),
                         "CREATE TABLE orm_users ( id SERIAL NOT NULL, name TEXT NOT NULL, active BOOLEAN NOT NULL, PRIMARY KEY (id), UNIQUE (name) )")

    def test_insert_returning(self):
        from sqlalchemy import insert, bindparam
        q = insert(self.t).values(name=bindparam("name"), active=bindparam("active")).returning(self.t.c.id)
        self.assertEqual(self.compile(q), "INSERT INTO orm_users (name, active) VALUES ($1::VARCHAR, $2) RETURNING orm_users.id")

    def test_select_alias_and_limit(self):
        from sqlalchemy import select, bindparam, Integer
        q = select(self.t.c.id.label("orm_users_id"), self.t.c.name.label("orm_users_name"), self.t.c.active.label("orm_users_active")).where(self.t.c.id == bindparam("key")).limit(bindparam("limit", type_=Integer))
        self.assertEqual(self.compile(q), "SELECT orm_users.id AS orm_users_id, orm_users.name AS orm_users_name, orm_users.active AS orm_users_active FROM orm_users WHERE orm_users.id = $1::INTEGER LIMIT $2::INTEGER")

    def test_update(self):
        from sqlalchemy import update, bindparam
        q = update(self.t).where(self.t.c.id == bindparam("key")).values(active=bindparam("active"))
        self.assertEqual(self.compile(q), "UPDATE orm_users SET active=$1 WHERE orm_users.id = $2::INTEGER")

    def test_delete(self):
        from sqlalchemy import delete, bindparam
        q = delete(self.t).where(self.t.c.id == bindparam("key"))
        self.assertEqual(self.compile(q), "DELETE FROM orm_users WHERE orm_users.id = $1::INTEGER")


if __name__ == "__main__":
    unittest.main(verbosity=2)
