"""
Database layer for the Local Service Booking & Management System (NearFix).

Configured for MySQL using PyMySQL and environment variables:
    DB_HOST (default: localhost)
    DB_PORT (default: 3306)
    DB_NAME (default: nearfix)
    DB_USER (default: root)
    DB_PASSWORD (default: "")

All SQL operations are kept in this module (CREATE / INSERT / UPDATE / DELETE /
SELECT / JOIN / GROUP BY / ORDER BY) and exposed through consistent helpers.
"""

import os
import datetime
import json
import sqlite3
from contextlib import contextmanager
from dotenv import load_dotenv
import pymysql
import pymysql.cursors

from exceptions import DatabaseError

# Load environment variables from .env
load_dotenv()

DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = int(os.getenv("DB_PORT", "3306") or 3306)
DB_NAME = os.getenv("DB_NAME", "nearfix")
DB_USER = os.getenv("DB_USER", "root")
DB_PASSWORD = os.getenv("DB_PASSWORD", "")

DEFAULT_CATEGORIES = [
    "Electrician", "Plumber", "Carpenter", "Painter", "House Cleaning",
    "AC Technician", "CCTV Installation", "Gardening", "Welding",
    "Mason", "Water Tank Cleaning",
]

BOOKING_STATUSES = ["Pending", "Accepted", "Rejected", "Completed", "Cancelled", "Reviewed"]


def _now():
    return datetime.datetime.now().isoformat(timespec="seconds")


def verify_connection():
    """Verify MySQL connectivity and credentials to DB_NAME."""
    try:
        conn = pymysql.connect(
            host=DB_HOST,
            port=DB_PORT,
            user=DB_USER,
            password=DB_PASSWORD,
            database=DB_NAME,
            connect_timeout=10,
        )
        conn.close()
        return True
    except pymysql.MySQLError as e:
        raise DatabaseError(
            f"Failed to connect to MySQL database '{DB_NAME}' at {DB_HOST}:{DB_PORT} as '{DB_USER}': {e}"
        ) from e


@contextmanager
def get_conn():
    """Context-managed PyMySQL connection returning DictCursor rows."""
    try:
        conn = pymysql.connect(
            host=DB_HOST,
            port=DB_PORT,
            user=DB_USER,
            password=DB_PASSWORD,
            database=DB_NAME,
            cursorclass=pymysql.cursors.DictCursor,
            autocommit=False,
            charset="utf8mb4",
        )
    except pymysql.MySQLError as e:
        raise DatabaseError(f"Database connection error: {e}") from e

    try:
        yield conn
        conn.commit()
    except pymysql.MySQLError as e:
        conn.rollback()
        raise DatabaseError(str(e)) from e
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


@contextmanager
def transaction():
    """
    Context manager for multi-statement atomic transactions.
    Automatically commits on normal exit, rolls back on exception.
    """
    with get_conn() as conn:
        with conn.cursor() as cur:
            yield cur


TABLES = [
    """
    CREATE TABLE IF NOT EXISTS users (
        id INT AUTO_INCREMENT PRIMARY KEY,
        username VARCHAR(191) UNIQUE NOT NULL,
        password_hash VARCHAR(255) NOT NULL,
        role VARCHAR(50) NOT NULL,
        created_at VARCHAR(50) NOT NULL
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
    """,
    """
    CREATE TABLE IF NOT EXISTS customers (
        user_id INT PRIMARY KEY,
        name VARCHAR(255) NOT NULL,
        phone VARCHAR(50),
        address TEXT,
        CONSTRAINT fk_customers_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
    """,
    """
    CREATE TABLE IF NOT EXISTS workers (
        user_id INT PRIMARY KEY,
        name VARCHAR(255) NOT NULL,
        phone VARCHAR(50),
        address TEXT,
        experience_years INT DEFAULT 0,
        is_active INT DEFAULT 1,
        avg_rating DOUBLE DEFAULT 0,
        total_jobs INT DEFAULT 0,
        CONSTRAINT fk_workers_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
    """,
    """
    CREATE TABLE IF NOT EXISTS categories (
        id INT AUTO_INCREMENT PRIMARY KEY,
        name VARCHAR(191) UNIQUE NOT NULL
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
    """,
    """
    CREATE TABLE IF NOT EXISTS worker_skills (
        id INT AUTO_INCREMENT PRIMARY KEY,
        worker_id INT,
        category_id INT,
        charge DOUBLE NOT NULL,
        UNIQUE KEY uk_worker_category (worker_id, category_id),
        CONSTRAINT fk_worker_skills_worker FOREIGN KEY (worker_id) REFERENCES workers(user_id) ON DELETE CASCADE,
        CONSTRAINT fk_worker_skills_category FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE CASCADE
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
    """,
    """
    CREATE TABLE IF NOT EXISTS bookings (
        id INT AUTO_INCREMENT PRIMARY KEY,
        customer_id INT,
        worker_id INT,
        category_id INT,
        booking_date VARCHAR(50) NOT NULL,
        booking_time VARCHAR(50) NOT NULL,
        status VARCHAR(50) NOT NULL DEFAULT 'Pending',
        created_at VARCHAR(50) NOT NULL,
        CONSTRAINT fk_bookings_customer FOREIGN KEY (customer_id) REFERENCES customers(user_id) ON DELETE CASCADE,
        CONSTRAINT fk_bookings_worker FOREIGN KEY (worker_id) REFERENCES workers(user_id) ON DELETE CASCADE,
        CONSTRAINT fk_bookings_category FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE RESTRICT
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
    """,
    """
    CREATE TABLE IF NOT EXISTS reviews (
        id INT AUTO_INCREMENT PRIMARY KEY,
        booking_id INT UNIQUE,
        customer_id INT,
        worker_id INT,
        rating INT NOT NULL,
        review_text TEXT,
        created_at VARCHAR(50) NOT NULL,
        CONSTRAINT fk_reviews_booking FOREIGN KEY (booking_id) REFERENCES bookings(id) ON DELETE CASCADE
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
    """,
    """
    CREATE TABLE IF NOT EXISTS payments (
        id INT AUTO_INCREMENT PRIMARY KEY,
        booking_id INT UNIQUE,
        amount DOUBLE NOT NULL,
        method VARCHAR(50) NOT NULL DEFAULT 'Cash',
        status VARCHAR(50) NOT NULL DEFAULT 'Pending',
        CONSTRAINT fk_payments_booking FOREIGN KEY (booking_id) REFERENCES bookings(id) ON DELETE CASCADE
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
    """,
    """
    CREATE TABLE IF NOT EXISTS complaints (
        id INT AUTO_INCREMENT PRIMARY KEY,
        booking_id INT,
        raised_by INT,
        description TEXT,
        status VARCHAR(50) DEFAULT 'Open',
        created_at VARCHAR(50) NOT NULL,
        CONSTRAINT fk_complaints_booking FOREIGN KEY (booking_id) REFERENCES bookings(id) ON DELETE CASCADE,
        CONSTRAINT fk_complaints_user FOREIGN KEY (raised_by) REFERENCES users(id) ON DELETE CASCADE
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
    """,
    """
    CREATE TABLE IF NOT EXISTS notifications (
        id INT AUTO_INCREMENT PRIMARY KEY,
        user_id INT,
        message TEXT,
        is_read INT DEFAULT 0,
        created_at VARCHAR(50) NOT NULL,
        CONSTRAINT fk_notifications_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
    """,
    """
    CREATE TABLE IF NOT EXISTS settings (
        `key` VARCHAR(191) PRIMARY KEY,
        `value` TEXT
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
    """
]


def _migrate_from_sqlite_if_needed(cur):
    sqlite_path = os.path.join(os.path.dirname(__file__), "service_booking.db")
    if not os.path.exists(sqlite_path):
        return

    cur.execute("SELECT COUNT(*) AS c FROM users")
    if cur.fetchone()["c"] > 0:
        return

    try:
        sconn = sqlite3.connect(sqlite_path)
        sconn.row_factory = sqlite3.Row
        scur = sconn.cursor()

        cats = scur.execute("SELECT id, name FROM categories").fetchall()
        for c in cats:
            cur.execute("INSERT IGNORE INTO categories (id, name) VALUES (%s, %s)", (c["id"], c["name"]))

        users = scur.execute("SELECT id, username, password_hash, role, created_at FROM users").fetchall()
        for u in users:
            cur.execute(
                "INSERT IGNORE INTO users (id, username, password_hash, role, created_at) VALUES (%s, %s, %s, %s, %s)",
                (u["id"], u["username"], u["password_hash"], u["role"], u["created_at"])
            )

        custs = scur.execute("SELECT user_id, name, phone, address FROM customers").fetchall()
        for cu in custs:
            cur.execute(
                "INSERT IGNORE INTO customers (user_id, name, phone, address) VALUES (%s, %s, %s, %s)",
                (cu["user_id"], cu["name"], cu["phone"], cu["address"])
            )

        wrks = scur.execute("SELECT user_id, name, phone, address, experience_years, is_active, avg_rating, total_jobs FROM workers").fetchall()
        for w in wrks:
            cur.execute(
                "INSERT IGNORE INTO workers (user_id, name, phone, address, experience_years, is_active, avg_rating, total_jobs) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
                (w["user_id"], w["name"], w["phone"], w["address"], w["experience_years"], w["is_active"], w["avg_rating"], w["total_jobs"])
            )

        skills = scur.execute("SELECT id, worker_id, category_id, charge FROM worker_skills").fetchall()
        for s in skills:
            cur.execute(
                "INSERT IGNORE INTO worker_skills (id, worker_id, category_id, charge) VALUES (%s, %s, %s, %s)",
                (s["id"], s["worker_id"], s["category_id"], s["charge"])
            )

        bkgs = scur.execute("SELECT id, customer_id, worker_id, category_id, booking_date, booking_time, status, created_at FROM bookings").fetchall()
        for b in bkgs:
            cur.execute(
                "INSERT IGNORE INTO bookings (id, customer_id, worker_id, category_id, booking_date, booking_time, status, created_at) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
                (b["id"], b["customer_id"], b["worker_id"], b["category_id"], b["booking_date"], b["booking_time"], b["status"], b["created_at"])
            )

        revs = scur.execute("SELECT id, booking_id, customer_id, worker_id, rating, review_text, created_at FROM reviews").fetchall()
        for r in revs:
            cur.execute(
                "INSERT IGNORE INTO reviews (id, booking_id, customer_id, worker_id, rating, review_text, created_at) VALUES (%s, %s, %s, %s, %s, %s, %s)",
                (r["id"], r["booking_id"], r["customer_id"], r["worker_id"], r["rating"], r["review_text"], r["created_at"])
            )

        pmts = scur.execute("SELECT id, booking_id, amount, method, status FROM payments").fetchall()
        for p in pmts:
            cur.execute(
                "INSERT IGNORE INTO payments (id, booking_id, amount, method, status) VALUES (%s, %s, %s, %s, %s)",
                (p["id"], p["booking_id"], p["amount"], p["method"], p["status"])
            )

        comps = scur.execute("SELECT id, booking_id, raised_by, description, status, created_at FROM complaints").fetchall()
        for cm in comps:
            cur.execute(
                "INSERT IGNORE INTO complaints (id, booking_id, raised_by, description, status, created_at) VALUES (%s, %s, %s, %s, %s, %s)",
                (cm["id"], cm["booking_id"], cm["raised_by"], cm["description"], cm["status"], cm["created_at"])
            )

        notes = scur.execute("SELECT id, user_id, message, is_read, created_at FROM notifications").fetchall()
        for n in notes:
            cur.execute(
                "INSERT IGNORE INTO notifications (id, user_id, message, is_read, created_at) VALUES (%s, %s, %s, %s, %s)",
                (n["id"], n["user_id"], n["message"], n["is_read"], n["created_at"])
            )

        sttgs = scur.execute("SELECT key, value FROM settings").fetchall()
        for st in sttgs:
            cur.execute(
                "INSERT IGNORE INTO settings (`key`, `value`) VALUES (%s, %s)",
                (st["key"], st["value"])
            )

        sconn.close()
    except Exception:
        pass


def init_db():
    """Create tables if they don't exist and seed default data (idempotent)."""
    verify_connection()

    with get_conn() as conn:
        with conn.cursor() as cur:
            for sql in TABLES:
                cur.execute(sql)

            # Try migrating any existing data from local SQLite database if MySQL tables are empty
            _migrate_from_sqlite_if_needed(cur)

            cur.execute("SELECT COUNT(*) AS c FROM categories")
            if cur.fetchone()["c"] == 0:
                cur.executemany(
                    "INSERT INTO categories (name) VALUES (%s)",
                    [(c,) for c in DEFAULT_CATEGORIES],
                )

            cur.execute("SELECT COUNT(*) AS c FROM users WHERE role='admin'")
            if cur.fetchone()["c"] == 0:
                admin_initial_pwd = os.getenv("ADMIN_INITIAL_PASSWORD")
                if admin_initial_pwd:
                    from auth_utils import hash_password
                    admin_uname = os.getenv("ADMIN_USERNAME", "admin")
                    cur.execute(
                        "INSERT INTO users (username, password_hash, role, created_at) VALUES (%s,%s,%s,%s)",
                        (admin_uname, hash_password(admin_initial_pwd), "admin", _now()),
                    )

            cur.execute("SELECT COUNT(*) AS c FROM settings")
            if cur.fetchone()["c"] == 0:
                cur.execute(
                    "INSERT INTO settings (`key`, `value`) VALUES (%s,%s)",
                    ("cancellation_window_hours", json.dumps(2)),
                )


def has_admin_user() -> bool:
    """Return True if an administrator account exists in the database."""
    row = fetch_one("SELECT COUNT(*) AS c FROM users WHERE role='admin'")
    return bool(row and row["c"] > 0)


def format_query(query: str) -> str:
    """Format standard query for MySQL execution."""
    q = query.replace("?", "%s")
    if "settings" in q.lower() and "key" in q.lower():
        q = q.replace("(key, value)", "(`key`, `value`)").replace("(key,value)", "(`key`, `value`)")
    return q


def fetch_all(query, params=()):
    with get_conn() as conn:
        with conn.cursor() as cur:
            formatted = format_query(query)
            if params:
                cur.execute(formatted, params)
            else:
                cur.execute(formatted)
            return cur.fetchall()


def fetch_one(query, params=()):
    with get_conn() as conn:
        with conn.cursor() as cur:
            formatted = format_query(query)
            if params:
                cur.execute(formatted, params)
            else:
                cur.execute(formatted)
            return cur.fetchone()


def execute(query, params=()):
    with get_conn() as conn:
        with conn.cursor() as cur:
            formatted = format_query(query)
            if params:
                cur.execute(formatted, params)
            else:
                cur.execute(formatted)
            return cur.lastrowid
