"""
Integration tests for PyMySQL database connection, schema, and queries in nearfix.
"""

import pytest
import database as db
from exceptions import DatabaseError


def test_verify_connection():
    assert db.verify_connection() is True


def test_database_tables_exist():
    expected_tables = {
        "users",
        "customers",
        "workers",
        "categories",
        "worker_skills",
        "bookings",
        "reviews",
        "payments",
        "complaints",
        "notifications",
        "settings",
    }
    with db.get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SHOW TABLES;")
            tables = {list(r.values())[0] for r in cur.fetchall()}
            assert expected_tables.issubset(tables)


def test_fetch_one_and_fetch_all():
    row = db.fetch_one("SELECT id, name FROM categories ORDER BY id LIMIT 1")
    assert row is not None
    assert "id" in row
    assert "name" in row

    rows = db.fetch_all("SELECT id, name FROM categories ORDER BY id")
    assert isinstance(rows, list)
    assert len(rows) >= 1


def test_format_query():
    query = "SELECT * FROM users WHERE id=? AND role=?"
    formatted = db.format_query(query)
    assert formatted == "SELECT * FROM users WHERE id=%s AND role=%s"


def test_settings_query():
    setting = db.fetch_one("SELECT `key`, `value` FROM settings WHERE `key`=%s", ("cancellation_window_hours",))
    assert setting is not None
    assert setting["key"] == "cancellation_window_hours"
