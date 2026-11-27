"""
Tests for standalone SQLite to MySQL migration script.

Migration tests verify that all SQLite source data is present in MySQL.
MySQL may have additional records from application usage and test runs,
so we check that MySQL counts are >= SQLite counts (not exact equality).
"""

import os
import sqlite3
import pytest
import pymysql
import pymysql.cursors
from migrate_sqlite_to_mysql import verify_tables, migrate, get_mysql_connection, TABLE_ORDER


def test_migration_verify_tables():
    """Verify all SQLite source data exists in MySQL (MySQL >= SQLite counts)."""
    sqlite_path = os.path.join(os.path.dirname(__file__), "..", "service_booking.db")
    if not os.path.exists(sqlite_path):
        pytest.skip("SQLite source database not found")

    sconn = sqlite3.connect(sqlite_path)
    scur = sconn.cursor()
    mconn = get_mysql_connection()
    mcur = mconn.cursor()

    for table in TABLE_ORDER:
        try:
            scur.execute(f"SELECT COUNT(*) FROM {table}")
            s_count = scur.fetchone()[0]
        except Exception:
            continue

        mcur.execute(f"SELECT COUNT(*) AS c FROM `{table}`")
        m_count = mcur.fetchone()["c"]
        assert m_count >= s_count, (
            f"Table '{table}': MySQL has {m_count} rows but SQLite has {s_count} — data may be missing"
        )

    sconn.close()
    mconn.close()


def test_migration_idempotent_run():
    """Running migration twice should succeed without duplicating data."""
    sqlite_path = os.path.join(os.path.dirname(__file__), "..", "service_booking.db")
    if not os.path.exists(sqlite_path):
        pytest.skip("SQLite source database not found")

    # Record pre-migration counts
    mconn = get_mysql_connection()
    mcur = mconn.cursor()
    pre_counts = {}
    for table in TABLE_ORDER:
        mcur.execute(f"SELECT COUNT(*) AS c FROM `{table}`")
        pre_counts[table] = mcur.fetchone()["c"]
    mconn.close()

    # Run migration (should be idempotent via ON DUPLICATE KEY)
    success = migrate(sqlite_path)
    assert success is True

    # Verify counts did not change (idempotent)
    mconn = get_mysql_connection()
    mcur = mconn.cursor()
    for table in TABLE_ORDER:
        mcur.execute(f"SELECT COUNT(*) AS c FROM `{table}`")
        post_count = mcur.fetchone()["c"]
        assert post_count == pre_counts[table], (
            f"Table '{table}': count changed from {pre_counts[table]} to {post_count} after re-migration"
        )
    mconn.close()
