"""
Standalone SQLite to MySQL Migration Script for NearFix.

Preserves primary keys, foreign key relationships, and data integrity.
Prevents duplicate imports using idempotent INSERTs.
Never deletes or alters the source SQLite database.

Usage:
    python migrate_sqlite_to_mysql.py [--verify] [--source path/to/service_booking.db]
"""

import argparse
import os
import sqlite3
import sys
from dotenv import load_dotenv
import pymysql
import pymysql.cursors

# Load MySQL environment variables
load_dotenv()

DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = int(os.getenv("DB_PORT", "3306") or 3306)
DB_NAME = os.getenv("DB_NAME", "nearfix")
DB_USER = os.getenv("DB_USER", "root")
DB_PASSWORD = os.getenv("DB_PASSWORD", "")

TABLE_ORDER = [
    "categories",
    "users",
    "customers",
    "workers",
    "worker_skills",
    "bookings",
    "reviews",
    "payments",
    "complaints",
    "notifications",
    "settings",
]


def get_mysql_connection():
    """Connect to MySQL nearfix database."""
    return pymysql.connect(
        host=DB_HOST,
        port=DB_PORT,
        user=DB_USER,
        password=DB_PASSWORD,
        database=DB_NAME,
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=False,
        charset="utf8mb4",
    )


def verify_tables(sqlite_path: str):
    """Compare row counts between SQLite and MySQL."""
    if not os.path.exists(sqlite_path):
        print(f"Error: SQLite database '{sqlite_path}' does not exist.")
        return False

    sconn = sqlite3.connect(sqlite_path)
    scur = sconn.cursor()
    mconn = get_mysql_connection()
    mcur = mconn.cursor()

    print(f"\n{'Table Name':<18} | {'SQLite Count':<14} | {'MySQL Count':<14} | {'Status':<10}")
    print("-" * 62)
    all_match = True

    for table in TABLE_ORDER:
        try:
            scur.execute(f"SELECT COUNT(*) FROM {table}")
            s_count = scur.fetchone()[0]
        except Exception:
            s_count = "N/A"

        try:
            mcur.execute(f"SELECT COUNT(*) AS c FROM `{table}`")
            m_count = mcur.fetchone()["c"]
        except Exception:
            m_count = "N/A"

        status = "MATCH" if s_count == m_count else "MISMATCH"
        if status != "MATCH":
            all_match = False
        print(f"{table:<18} | {str(s_count):<14} | {str(m_count):<14} | {status:<10}")

    sconn.close()
    mconn.close()
    return all_match


def migrate(sqlite_path: str):
    """Migrate data from SQLite to MySQL preserving IDs and relationships."""
    if not os.path.exists(sqlite_path):
        print(f"Error: Source SQLite database not found at '{sqlite_path}'.")
        return False

    import database as db
    # Ensure MySQL tables are created first
    db.init_db()

    sconn = sqlite3.connect(sqlite_path)
    sconn.row_factory = sqlite3.Row
    scur = sconn.cursor()

    mconn = get_mysql_connection()
    mcur = mconn.cursor()

    print(f"Starting migration from '{sqlite_path}' to MySQL database '{DB_NAME}'...")

    total_migrated = 0

    try:
        # Disable foreign key checks during batch import to ensure dependency ordering
        mcur.execute("SET FOREIGN_KEY_CHECKS = 0;")

        # 1. categories
        rows = scur.execute("SELECT id, name FROM categories").fetchall()
        for r in rows:
            mcur.execute(
                "INSERT INTO categories (id, name) VALUES (%s, %s) "
                "ON DUPLICATE KEY UPDATE name=VALUES(name)",
                (r["id"], r["name"]),
            )
        print(f"  - categories: {len(rows)} records processed.")
        total_migrated += len(rows)

        # 2. users
        rows = scur.execute("SELECT id, username, password_hash, role, created_at FROM users").fetchall()
        for r in rows:
            mcur.execute(
                "INSERT INTO users (id, username, password_hash, role, created_at) "
                "VALUES (%s, %s, %s, %s, %s) "
                "ON DUPLICATE KEY UPDATE role=VALUES(role)",
                (r["id"], r["username"], r["password_hash"], r["role"], r["created_at"]),
            )
        print(f"  - users: {len(rows)} records processed.")
        total_migrated += len(rows)

        # 3. customers
        rows = scur.execute("SELECT user_id, name, phone, address FROM customers").fetchall()
        for r in rows:
            mcur.execute(
                "INSERT INTO customers (user_id, name, phone, address) "
                "VALUES (%s, %s, %s, %s) "
                "ON DUPLICATE KEY UPDATE name=VALUES(name), phone=VALUES(phone), address=VALUES(address)",
                (r["user_id"], r["name"], r["phone"], r["address"]),
            )
        print(f"  - customers: {len(rows)} records processed.")
        total_migrated += len(rows)

        # 4. workers
        rows = scur.execute(
            "SELECT user_id, name, phone, address, experience_years, is_active, avg_rating, total_jobs FROM workers"
        ).fetchall()
        for r in rows:
            mcur.execute(
                "INSERT INTO workers (user_id, name, phone, address, experience_years, is_active, avg_rating, total_jobs) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s) "
                "ON DUPLICATE KEY UPDATE name=VALUES(name), phone=VALUES(phone), address=VALUES(address), "
                "experience_years=VALUES(experience_years), is_active=VALUES(is_active), "
                "avg_rating=VALUES(avg_rating), total_jobs=VALUES(total_jobs)",
                (r["user_id"], r["name"], r["phone"], r["address"], r["experience_years"],
                 r["is_active"], r["avg_rating"], r["total_jobs"]),
            )
        print(f"  - workers: {len(rows)} records processed.")
        total_migrated += len(rows)

        # 5. worker_skills
        rows = scur.execute("SELECT id, worker_id, category_id, charge FROM worker_skills").fetchall()
        for r in rows:
            mcur.execute(
                "INSERT INTO worker_skills (id, worker_id, category_id, charge) "
                "VALUES (%s, %s, %s, %s) "
                "ON DUPLICATE KEY UPDATE charge=VALUES(charge)",
                (r["id"], r["worker_id"], r["category_id"], r["charge"]),
            )
        print(f"  - worker_skills: {len(rows)} records processed.")
        total_migrated += len(rows)

        # 6. bookings
        rows = scur.execute(
            "SELECT id, customer_id, worker_id, category_id, booking_date, booking_time, status, created_at FROM bookings"
        ).fetchall()
        for r in rows:
            mcur.execute(
                "INSERT INTO bookings (id, customer_id, worker_id, category_id, booking_date, booking_time, status, created_at) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s) "
                "ON DUPLICATE KEY UPDATE status=VALUES(status)",
                (r["id"], r["customer_id"], r["worker_id"], r["category_id"],
                 r["booking_date"], r["booking_time"], r["status"], r["created_at"]),
            )
        print(f"  - bookings: {len(rows)} records processed.")
        total_migrated += len(rows)

        # 7. reviews
        rows = scur.execute(
            "SELECT id, booking_id, customer_id, worker_id, rating, review_text, created_at FROM reviews"
        ).fetchall()
        for r in rows:
            mcur.execute(
                "INSERT INTO reviews (id, booking_id, customer_id, worker_id, rating, review_text, created_at) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s) "
                "ON DUPLICATE KEY UPDATE rating=VALUES(rating), review_text=VALUES(review_text)",
                (r["id"], r["booking_id"], r["customer_id"], r["worker_id"],
                 r["rating"], r["review_text"], r["created_at"]),
            )
        print(f"  - reviews: {len(rows)} records processed.")
        total_migrated += len(rows)

        # 8. payments
        rows = scur.execute("SELECT id, booking_id, amount, method, status FROM payments").fetchall()
        for r in rows:
            mcur.execute(
                "INSERT INTO payments (id, booking_id, amount, method, status) "
                "VALUES (%s, %s, %s, %s, %s) "
                "ON DUPLICATE KEY UPDATE amount=VALUES(amount), status=VALUES(status)",
                (r["id"], r["booking_id"], r["amount"], r["method"], r["status"]),
            )
        print(f"  - payments: {len(rows)} records processed.")
        total_migrated += len(rows)

        # 9. complaints
        try:
            rows = scur.execute("SELECT id, booking_id, raised_by, description, status, created_at FROM complaints").fetchall()
            for r in rows:
                mcur.execute(
                    "INSERT INTO complaints (id, booking_id, raised_by, description, status, created_at) "
                    "VALUES (%s, %s, %s, %s, %s, %s) "
                    "ON DUPLICATE KEY UPDATE status=VALUES(status)",
                    (r["id"], r["booking_id"], r["raised_by"], r["description"], r["status"], r["created_at"]),
                )
            print(f"  - complaints: {len(rows)} records processed.")
            total_migrated += len(rows)
        except Exception:
            pass

        # 10. notifications
        try:
            rows = scur.execute("SELECT id, user_id, message, is_read, created_at FROM notifications").fetchall()
            for r in rows:
                mcur.execute(
                    "INSERT INTO notifications (id, user_id, message, is_read, created_at) "
                    "VALUES (%s, %s, %s, %s, %s) "
                    "ON DUPLICATE KEY UPDATE is_read=VALUES(is_read)",
                    (r["id"], r["user_id"], r["message"], r["is_read"], r["created_at"]),
                )
            print(f"  - notifications: {len(rows)} records processed.")
            total_migrated += len(rows)
        except Exception:
            pass

        # 11. settings
        try:
            rows = scur.execute("SELECT key, value FROM settings").fetchall()
            for r in rows:
                mcur.execute(
                    "INSERT INTO settings (`key`, `value`) VALUES (%s, %s) "
                    "ON DUPLICATE KEY UPDATE `value`=VALUES(`value`)",
                    (r["key"], r["value"]),
                )
            print(f"  - settings: {len(rows)} records processed.")
            total_migrated += len(rows)
        except Exception:
            pass

        # Re-enable foreign key checks and commit transaction
        mcur.execute("SET FOREIGN_KEY_CHECKS = 1;")
        mconn.commit()
        print(f"\nMigration completed successfully! Processed {total_migrated} items across all tables.")
        return True

    except Exception as e:
        mconn.rollback()
        print(f"Migration failed and was rolled back: {e}", file=sys.stderr)
        return False
    finally:
        sconn.close()
        mconn.close()


def main():
    parser = argparse.ArgumentParser(description="Migrate NearFix data from SQLite to MySQL.")
    parser.add_argument(
        "--source",
        default=os.path.join(os.path.dirname(__file__), "service_booking.db"),
        help="Path to source SQLite database file",
    )
    parser.add_argument(
        "--verify",
        action="store_true",
        help="Verify and compare row counts between SQLite and MySQL",
    )
    args = parser.parse_args()

    if args.verify:
        success = verify_tables(args.source)
        sys.exit(0 if success else 1)

    success = migrate(args.source)
    if success:
        verify_tables(args.source)
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
