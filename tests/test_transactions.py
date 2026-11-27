"""
Tests for ACID transaction commit and rollback behavior in database.py.
"""

import pytest
import database as db
from exceptions import DatabaseError


def test_transaction_commit_success():
    """Verify that statements within transaction() persist after normal exit."""
    test_key = "test_trans_commit_key"
    try:
        with db.transaction() as cur:
            cur.execute(
                "INSERT INTO settings (`key`, `value`) VALUES (%s, %s) "
                "ON DUPLICATE KEY UPDATE `value`=VALUES(`value`)",
                (test_key, "committed_val"),
            )

        row = db.fetch_one("SELECT `value` FROM settings WHERE `key`=%s", (test_key,))
        assert row is not None
        assert row["value"] == "committed_val"
    finally:
        db.execute("DELETE FROM settings WHERE `key`=%s", (test_key,))


def test_transaction_rollback_on_exception():
    """Verify that statements within transaction() are rolled back when an error occurs."""
    test_key = "test_trans_rollback_key"
    try:
        with pytest.raises(RuntimeError):
            with db.transaction() as cur:
                cur.execute(
                    "INSERT INTO settings (`key`, `value`) VALUES (%s, %s)",
                    (test_key, "should_be_rolled_back"),
                )
                raise RuntimeError("Simulated failure inside transaction")

        # After rollback, the row must NOT exist
        row = db.fetch_one("SELECT `value` FROM settings WHERE `key`=%s", (test_key,))
        assert row is None
    finally:
        db.execute("DELETE FROM settings WHERE `key`=%s", (test_key,))


def test_transaction_rollback_on_database_error():
    """Verify rollback when a SQL syntax or constraint error occurs mid-transaction."""
    test_key = "test_db_err_rollback_key"
    try:
        with pytest.raises(DatabaseError):
            with db.transaction() as cur:
                cur.execute(
                    "INSERT INTO settings (`key`, `value`) VALUES (%s, %s)",
                    (test_key, "value_1"),
                )
                # Intentionally invalid SQL to trigger pymysql error
                cur.execute("INSERT INTO non_existent_table_xyz VALUES (1, 2, 3)")

        row = db.fetch_one("SELECT `value` FROM settings WHERE `key`=%s", (test_key,))
        assert row is None
    finally:
        db.execute("DELETE FROM settings WHERE `key`=%s", (test_key,))
