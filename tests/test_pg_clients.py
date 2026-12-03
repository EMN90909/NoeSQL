"""Real-client integration tests for the native NoeSQL PG endpoint.

Run against a disposable native server via scripts/test-pg-local.sh.
SQLAlchemy/psycopg are optional test dependencies, never server dependencies.
"""
import os
import socket
import struct
import unittest

HOST = "127.0.0.1"
PORT = int(os.environ.get("NOESQL_PG_PORT", "55432"))
USER = os.environ.get("NOESQL_PG_USER", "noesql")
DATABASE = os.environ.get("NOESQL_PG_DATABASE", "noesql")
PASSWORD = os.environ.get("NOESQL_PG_PASSWORD", "")


def z(s):
    return s.encode("utf-8") + b"\0"


def packet(tag, data=b""):
    return tag + struct.pack("!I", len(data) + 4) + data


def startup():
    payload = struct.pack("!I", 196608) + z("user") + z(USER) + z("database") + z(DATABASE) + b"\0"
    return struct.pack("!I", len(payload) + 4) + payload


def exact(sock, n):
    result = bytearray()
    while len(result) < n:
        chunk = sock.recv(n - len(result))
        if not chunk:
            raise EOFError("connection closed")
        result.extend(chunk)
    return bytes(result)


def recv(sock):
    tag = exact(sock, 1)
    size = struct.unpack("!I", exact(sock, 4))[0]
    if not 4 <= size <= 16388:
        raise AssertionError(f"invalid frame size {size}")
    return tag, exact(sock, size - 4)


def until_ready(sock):
    frames = []
    while len(frames) < 2048:
        f = recv(sock)
        frames.append(f)
        if f[0] == b"Z":
            return frames
    raise AssertionError("ReadyForQuery not received")


def rows(frames, decode=True):
    result = []
    for tag, body in frames:
        if tag != b"D":
            continue
        count = struct.unpack_from("!H", body)[0]
        at = 2
        row = []
        for _ in range(count):
            n = struct.unpack_from("!i", body, at)[0]
            at += 4
            if n == -1:
                row.append(None)
            else:
                if n < 0 or at + n > len(body):
                    raise AssertionError("invalid DataRow length")
                row.append(body[at:at+n].decode("utf-8") if decode else body[at:at+n])
                at += n
        if at != len(body):
            raise AssertionError("trailing DataRow bytes")
        result.append(row)
    return result


def errors(frames):
    return [body for tag, body in frames if tag == b"E"]


def connect(password=PASSWORD, ssl_probe=True):
    sock = socket.create_connection((HOST, PORT), timeout=5)
    sock.settimeout(5)
    try:
        if ssl_probe:
            sock.sendall(struct.pack("!II", 8, 80877103))
            assert exact(sock, 1) == b"N"
        sock.sendall(startup())
        assert recv(sock) == (b"R", struct.pack("!I", 3))
        sock.sendall(packet(b"p", z(password)))
        if password != PASSWORD:
            assert recv(sock)[0] == b"E"
            sock.close()
            return None
        frames = until_ready(sock)
        assert frames[0] == (b"R", struct.pack("!I", 0))
        assert not errors(frames)
        assert frames[-1] == (b"Z", b"I")
        return sock
    except BaseException:
        sock.close()
        raise


def query(sock, statement):
    sock.sendall(packet(b"Q", z(statement)))
    return until_ready(sock)


def extended(sock, name, statement, oids, params, formats, result_formats=()):
    p = z(name) + z(statement) + struct.pack("!H", len(oids))
    p += b"".join(struct.pack("!I", oid) for oid in oids)
    b = z("") + z(name) + struct.pack("!H", len(formats))
    b += b"".join(struct.pack("!H", fmt) for fmt in formats)
    b += struct.pack("!H", len(params))
    for val in params:
        b += struct.pack("!i", -1 if val is None else len(val))
        if val is not None:
            b += val
    b += struct.pack("!H", len(result_formats))
    b += b"".join(struct.pack("!H", fmt) for fmt in result_formats)
    payload = packet(b"P", p) + packet(b"B", b) + packet(b"D", b"P\0")
    payload += packet(b"E", b"\0" + struct.pack("!I", 0)) + packet(b"S")
    sock.sendall(payload)
    return until_ready(sock)


class WireTests(unittest.TestCase):
    def test_wrong_password(self):
        self.assertIsNone(connect("wrong-password-value"))

    def test_simple_extended_and_transactions(self):
        with connect() as sock:
            self.assertEqual(rows(query(sock, "SELECT 1")), [["1"]])
            self.assertFalse(errors(query(sock, "CREATE TABLE wire_users (id SERIAL NOT NULL, name TEXT UNIQUE, active BOOLEAN, PRIMARY KEY (id))")))
            frames = extended(sock, "insert_user", "INSERT INTO wire_users (name, active) VALUES ($1::text, $2) RETURNING wire_users.id",
                              [25, 16], [b"Alice", b"\x01"], [0, 1])
            self.assertFalse(errors(frames), frames)
            self.assertEqual([t for t, _ in frames], [b"1", b"2", b"T", b"D", b"C", b"Z"])
            self.assertEqual(rows(frames), [["1"]])
            frames = extended(sock, "lookup", "SELECT wire_users.name AS user_name, wire_users.active FROM wire_users WHERE wire_users.id = $1::integer LIMIT $2",
                              [23, 23], [struct.pack("!i", 1), struct.pack("!i", 1)], [1, 1])
            self.assertFalse(errors(frames), frames)
            self.assertEqual(rows(frames), [["Alice", "t"]])
            frames = extended(sock, "null_insert", "INSERT INTO wire_users (name, active) VALUES ($1, $2) RETURNING id",
                              [0, 16], [b"NULL user", None], [0, 0])
            self.assertFalse(errors(frames), frames)
            self.assertEqual(rows(query(sock, "SELECT active FROM wire_users WHERE id = 2")), [[None]])
            self.assertEqual(query(sock, "BEGIN")[-1], (b"Z", b"T"))
            self.assertFalse(errors(query(sock, "INSERT INTO wire_users (name) VALUES ('temporary')")))
            failure = query(sock, "INSERT INTO wire_users (name) VALUES ('Alice')")
            self.assertTrue(errors(failure))
            self.assertEqual(failure[-1], (b"Z", b"E"))
            self.assertTrue(errors(query(sock, "SELECT * FROM wire_users")))
            self.assertEqual(query(sock, "ROLLBACK")[-1], (b"Z", b"I"))
            self.assertEqual(rows(query(sock, "SELECT name FROM wire_users WHERE name = 'temporary'")), [])
            self.assertFalse(errors(query(sock, "CREATE PROCEDURE wire_add(text) AS 'INSERT INTO wire_users (name) VALUES ($1)'")))
            frames = extended(sock, "call_proc", "CALL wire_add($1)", [25], [b"O'Brien; DROP TABLE wire_users"], [0])
            self.assertFalse(errors(frames), frames)
            self.assertEqual(rows(query(sock, "SELECT name FROM wire_users WHERE id = 3")), [["O'Brien; DROP TABLE wire_users"]])
            frames = extended(sock, "mixed_result", "SELECT id, name, active FROM wire_users WHERE id = 1", [], [], [], [1, 0, 1])
            self.assertFalse(errors(frames), frames)
            self.assertEqual(rows(frames, decode=False), [[struct.pack("!q", 1), b"Alice", b"\x01"]])
            frames = extended(sock, "binary_null", "SELECT active FROM wire_users WHERE id = 2", [], [], [], [1])
            self.assertFalse(errors(frames), frames)
            self.assertEqual(rows(frames, decode=False), [[None]])
            # Invalid result format request must error and recover at Sync.
            sock.sendall(packet(b"P", z("bad") + z("SELECT id FROM wire_users") + struct.pack("!H", 0))
                         + packet(b"B", z("") + z("bad") + struct.pack("!HHHH", 0, 0, 1, 2))
                         + packet(b"S"))
            self.assertTrue(errors(until_ready(sock)))
            self.assertEqual(rows(query(sock, "SELECT 1")), [["1"]])
            sock.sendall(packet(b"X"))

    def test_oversized_packet_closes_connection(self):
        with connect() as sock:
            sock.sendall(b"Q" + struct.pack("!I", 0xFFFFFFFF))
            self.assertEqual(sock.recv(1), b"")


class DriverTests(unittest.TestCase):
    def test_psycopg(self):
        try:
            import psycopg
        except ImportError:
            self.skipTest("install psycopg[binary] to test a real PostgreSQL driver")
        with psycopg.connect(host=HOST, port=PORT, user=USER, dbname=DATABASE, password=PASSWORD,
                             sslmode="disable", prepare_threshold=None) as conn:
            conn.execute("CREATE TABLE driver_users (id SERIAL PRIMARY KEY, name TEXT NOT NULL)")
            row = conn.execute("INSERT INTO driver_users (name) VALUES (%s) RETURNING id", ("psycopg",)).fetchone()
            self.assertEqual(row, (1,))
            self.assertEqual(conn.execute("SELECT name FROM driver_users WHERE id = %s", (1,)).fetchone(), ("psycopg",))
            with conn.cursor(binary=True) as cursor:
                cursor.execute("SELECT id, name FROM driver_users WHERE id = %s", (1,))
                self.assertEqual(cursor.fetchone(), (1, "psycopg"))

    def test_sqlalchemy_orm(self):
        try:
            import psycopg
            from sqlalchemy import Boolean, Integer, Text, URL, create_engine, select, inspect
            from sqlalchemy.orm import DeclarativeBase, Session, mapped_column
            from sqlalchemy.pool import NullPool
        except ImportError:
            self.skipTest("install SQLAlchemy and psycopg[binary] to test the ORM")
        class Base(DeclarativeBase):
            pass

        class User(Base):
            __tablename__ = "orm_users"
            id = mapped_column(Integer, primary_key=True)
            name = mapped_column(Text, nullable=False, unique=True)
            active = mapped_column(Boolean, nullable=False)

        engine = create_engine(
            URL.create("postgresql+psycopg", username=USER, password=PASSWORD, host=HOST, port=PORT, database=DATABASE),
            connect_args={"sslmode": "disable", "prepare_threshold": None},
            use_native_hstore=False, use_insertmanyvalues=False, poolclass=NullPool,
        )
        try:
            self.assertFalse(inspect(engine).has_table("orm_users"))
            Base.metadata.create_all(engine)
            self.assertTrue(inspect(engine).has_table("orm_users"))
            self.assertTrue(inspect(engine).has_table("orm_users", schema="public"))
            self.assertFalse(inspect(engine).has_table("orm_users", schema="other"))
            Base.metadata.create_all(engine)  # idempotent checkfirst
            with Session(engine, expire_on_commit=False) as session:
                user = User(name="ORM user", active=True)
                session.add(user)
                session.commit()
                self.assertEqual(user.id, 1)
                self.assertEqual(session.scalars(select(User).where(User.id == user.id).limit(1)).one().name, "ORM user")
                user.active = False
                session.commit()
                session.expire_all()
                self.assertIs(session.get(User, 1).active, False)
                session.delete(user)
                session.commit()
                self.assertIsNone(session.get(User, 1))
            Base.metadata.drop_all(engine)
            self.assertFalse(inspect(engine).has_table("orm_users"))
        finally:
            engine.dispose()


if __name__ == "__main__":
    if not PASSWORD:
        raise SystemExit("NOESQL_PG_PASSWORD is required; use scripts/test-pg-local.sh")
    unittest.main(verbosity=2)
