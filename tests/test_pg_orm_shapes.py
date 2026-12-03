"""Offline SQLAlchemy compiler contract, not a live database test."""
import re
import unittest

from sqlalchemy import Boolean, Column, Integer, MetaData, Table, Text, select
from sqlalchemy.dialects.postgresql.psycopg import PGDialect_psycopg
from sqlalchemy.schema import CreateTable


def wire_sql(compiled):
    names = {}
    def replace(match):
        key = match.group(1)
        if key not in names:
            names[key] = len(names) + 1
        return "$" + str(names[key])
    return " ".join(re.sub(r"%\(([^)]+)\)s", replace, str(compiled)).split()).lower()


class OrmShapeTests(unittest.TestCase):
    def setUp(self):
        self.dialect = PGDialect_psycopg()
        self.dialect.server_version_info = (14, 0)
        self.users = Table("orm_users", MetaData(),
                           Column("id", Integer, primary_key=True),
                           Column("name", Text, nullable=False, unique=True),
                           Column("active", Boolean, nullable=False))

    def sql(self, statement):
        return wire_sql(statement.compile(dialect=self.dialect))

    def test_catalog_visibility(self):
        prefix = ("select pg_catalog.pg_class.relname from pg_catalog.pg_class join "
                  "pg_catalog.pg_namespace on pg_catalog.pg_namespace.oid = "
                  "pg_catalog.pg_class.relnamespace where pg_catalog.pg_class.relname = "
                  "$1::varchar and pg_catalog.pg_class.relkind = any "
                  "(array[$2::varchar, $3::varchar, $4::varchar, $5::varchar, $6::varchar])")
        visible = " and pg_catalog.pg_table_is_visible(pg_catalog.pg_class.oid) and pg_catalog.pg_namespace.nspname != $7::varchar"
        explicit = " and pg_catalog.pg_namespace.nspname = $7::varchar"
        self.assertEqual(self.sql(self.dialect._has_table_query(None)), prefix + visible)
        self.assertEqual(self.sql(self.dialect._has_table_query("public")), prefix + explicit)
        self.assertEqual(self.sql(self.dialect._has_table_query("other")), prefix + explicit)

    def test_create_table(self):
        self.assertEqual(self.sql(CreateTable(self.users)),
                         "create table orm_users ( id serial not null, name text not null, active boolean not null, primary key (id), unique (name) )")

    def test_insert_returning(self):
        self.assertEqual(self.sql(self.users.insert().values(name="user", active=True).returning(self.users.c.id)),
                         "insert into orm_users (name, active) values ($1::varchar, $2) returning orm_users.id")

    def test_select_limit(self):
        self.assertEqual(self.sql(select(self.users).where(self.users.c.id == 1).limit(1)),
                         "select orm_users.id, orm_users.name, orm_users.active from orm_users where orm_users.id = $1::integer limit $2::integer")

    def test_update_delete(self):
        self.assertEqual(self.sql(self.users.update().where(self.users.c.id == 1).values(active=False)),
                         "update orm_users set active=$1 where orm_users.id = $2::integer")
        self.assertEqual(self.sql(self.users.delete().where(self.users.c.id == 1)),
                         "delete from orm_users where orm_users.id = $1::integer")


if __name__ == "__main__":
    unittest.main(verbosity=2)
