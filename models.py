"""
OOP model layer for the Local Service Booking & Management System (NearFix).

Demonstrates the OOP concepts called for in the project spec:
- Inheritance:   Admin, Customer, Worker all extend the base User class.
- Encapsulation: sensitive fields (password hash) are name-mangled/private
                  and only reachable through methods, never read directly.
- Polymorphism:  each role overrides `dashboard_summary()` / `role_label()`
                  to return role-specific data through the same interface.
- ACID:          multi-statement booking, payment, and review updates execute
                  inside atomic transactions.
"""

import datetime
import math

import database as db
from auth_utils import hash_password, verify_password, needs_rehash
from exceptions import AuthError, DuplicateUserError, InvalidBookingError


def _now():
    return datetime.datetime.now().isoformat(timespec="seconds")


# ---------------------------------------------------------------------------
# Base class
# ---------------------------------------------------------------------------

class User:
    """Base class for every account in the system."""

    role_label = "User"

    def __init__(self, user_id, username, password_hash, role, created_at):
        self.id = user_id
        self.username = username
        self.__password_hash = password_hash  # encapsulated: no public getter
        self.role = role
        self.created_at = created_at

    # -- encapsulation: the only way to check a password is this method --
    def check_password(self, plain_password: str) -> bool:
        return verify_password(plain_password, self.__password_hash)

    def dashboard_summary(self) -> dict:
        """Polymorphic hook — overridden by each subclass."""
        return {}

    def get_notifications(self, unread_only: bool = False) -> list:
        return Notification.get_user_notifications(self.id, unread_only)

    @staticmethod
    def register(username, password, role, extra: dict):
        """
        Create a new account + role-profile row in an atomic transaction.
        Raises DuplicateUserError if the username is taken.
        """
        existing = db.fetch_one("SELECT id FROM users WHERE username=?", (username,))
        if existing:
            raise DuplicateUserError(f"Username '{username}' is already taken.")

        now_str = _now()
        pwd_hash = hash_password(password)

        with db.transaction() as cur:
            cur.execute(
                db.format_query("INSERT INTO users (username, password_hash, role, created_at) VALUES (?,?,?,?)"),
                (username, pwd_hash, role, now_str),
            )
            user_id = cur.lastrowid

            if role == "customer":
                cur.execute(
                    db.format_query("INSERT INTO customers (user_id, name, phone, address) VALUES (?,?,?,?)"),
                    (user_id, extra.get("name", ""), extra.get("phone", ""), extra.get("address", "")),
                )
            elif role == "worker":
                cur.execute(
                    db.format_query(
                        "INSERT INTO workers (user_id, name, phone, address, experience_years) VALUES (?,?,?,?,?)"
                    ),
                    (user_id, extra.get("name", ""), extra.get("phone", ""),
                     extra.get("address", ""), extra.get("experience_years", 0)),
                )
            return user_id

    @staticmethod
    def login(username, password):
        """
        Authenticate and return a role-specific object (Admin/Customer/Worker).
        Raises AuthError on bad credentials.
        """
        row = db.fetch_one("SELECT * FROM users WHERE username=?", (username,))
        if not row:
            raise AuthError("No account with that username.")

        # Rebuild a User just to reach the encapsulated check_password method.
        base = User(row["id"], row["username"], row["password_hash"], row["role"], row["created_at"])
        if not base.check_password(password):
            raise AuthError("Incorrect password.")

        # Rehash legacy password formats (e.g. salted SHA-256) to bcrypt upon successful authentication
        current_hash = row["password_hash"]
        if needs_rehash(current_hash):
            new_hash = hash_password(password)
            db.execute("UPDATE users SET password_hash=? WHERE id=?", (new_hash, row["id"]))
            current_hash = new_hash

        if row["role"] == "admin":
            return Admin(row["id"], row["username"], current_hash, row["created_at"])
        elif row["role"] == "customer":
            return Customer(row["id"], row["username"], current_hash, row["created_at"])
        elif row["role"] == "worker":
            return Worker(row["id"], row["username"], current_hash, row["created_at"])
        raise AuthError("Unknown role on account.")


# ---------------------------------------------------------------------------
# Admin
# ---------------------------------------------------------------------------

class Admin(User):
    role_label = "Admin"

    def __init__(self, user_id, username, password_hash, created_at):
        super().__init__(user_id, username, password_hash, "admin", created_at)

    def dashboard_summary(self) -> dict:
        counts = db.fetch_one("""
            SELECT
                (SELECT COUNT(*) FROM customers) AS total_customers,
                (SELECT COUNT(*) FROM workers) AS total_workers,
                (SELECT COUNT(*) FROM bookings) AS total_bookings,
                (SELECT COUNT(*) FROM bookings WHERE status='Pending') AS pending_bookings,
                (SELECT COUNT(*) FROM bookings WHERE status IN ('Completed','Reviewed')) AS completed_jobs
        """)
        top_service = db.fetch_one("""
            SELECT c.name AS category, COUNT(*) AS n
            FROM bookings b JOIN categories c ON c.id = b.category_id
            GROUP BY b.category_id ORDER BY n DESC LIMIT 1
        """)
        top_worker = db.fetch_one("""
            SELECT name, avg_rating FROM workers
            WHERE total_jobs > 0 ORDER BY avg_rating DESC, total_jobs DESC LIMIT 1
        """)
        counts["most_popular_service"] = top_service["category"] if top_service else "—"
        counts["highest_rated_worker"] = (
            f"{top_worker['name']} ({top_worker['avg_rating']:.1f}★)" if top_worker else "—"
        )
        return counts


# ---------------------------------------------------------------------------
# Customer
# ---------------------------------------------------------------------------

class Customer(User):
    role_label = "Customer"

    def __init__(self, user_id, username, password_hash, created_at):
        super().__init__(user_id, username, password_hash, "customer", created_at)
        profile = db.fetch_one("SELECT * FROM customers WHERE user_id=?", (user_id,))
        self.name = profile["name"] if profile else ""
        self.phone = profile["phone"] if profile else ""
        self.address = profile["address"] if profile else ""

    def dashboard_summary(self) -> dict:
        upcoming = db.fetch_one(
            "SELECT COUNT(*) AS n FROM bookings WHERE customer_id=? AND status IN ('Pending','Accepted')",
            (self.id,),
        )["n"]
        history = db.fetch_one(
            "SELECT COUNT(*) AS n FROM bookings WHERE customer_id=? AND status IN ('Completed','Reviewed','Cancelled','Rejected')",
            (self.id,),
        )["n"]
        reviews_given = db.fetch_one(
            "SELECT COUNT(*) AS n FROM reviews WHERE customer_id=?", (self.id,)
        )["n"]
        return {"upcoming_bookings": upcoming, "booking_history": history, "reviews_given": reviews_given}

    def update_profile(self, name, phone, address):
        db.execute(
            "UPDATE customers SET name=?, phone=?, address=? WHERE user_id=?",
            (name, phone, address, self.id),
        )
        self.name, self.phone, self.address = name, phone, address

    def book_service(self, worker_id, category_id, booking_date, booking_time):
        worker = db.fetch_one("SELECT * FROM workers WHERE user_id=?", (worker_id,))
        if not worker or not worker["is_active"]:
            raise InvalidBookingError("This worker is not available for booking.")

        skill = db.fetch_one(
            "SELECT * FROM worker_skills WHERE worker_id=? AND category_id=?",
            (worker_id, category_id),
        )
        if not skill:
            raise InvalidBookingError("This worker does not offer the selected service.")

        try:
            parsed_date = datetime.date.fromisoformat(booking_date)
        except ValueError:
            raise InvalidBookingError("Invalid date format.")
        if parsed_date < datetime.date.today():
            raise InvalidBookingError("Booking date cannot be in the past.")

        now_str = _now()
        with db.transaction() as cur:
            cur.execute(
                db.format_query(
                    "INSERT INTO bookings (customer_id, worker_id, category_id, booking_date, booking_time, status, created_at) "
                    "VALUES (?,?,?,?,?,?,?)"
                ),
                (self.id, worker_id, category_id, booking_date, booking_time, "Pending", now_str),
            )
            booking_id = cur.lastrowid
            cur.execute(
                db.format_query("INSERT INTO payments (booking_id, amount, method, status) VALUES (?,?,?,?)"),
                (booking_id, skill["charge"], "Cash", "Pending"),
            )
            cur.execute(
                db.format_query("INSERT INTO notifications (user_id, message, is_read, created_at) VALUES (?,?,?,?)"),
                (worker_id, f"New booking #{booking_id} request from {self.name or self.username} for {booking_date} {booking_time}.", 0, now_str),
            )
            return booking_id

    def cancel_booking(self, booking_id):
        booking = db.fetch_one("SELECT * FROM bookings WHERE id=? AND customer_id=?", (booking_id, self.id))
        if not booking:
            raise InvalidBookingError("Booking not found.")
        if booking["status"] not in ("Pending", "Accepted"):
            raise InvalidBookingError(f"Cannot cancel a booking that is already '{booking['status']}'.")
        now_str = _now()
        with db.transaction() as cur:
            cur.execute(db.format_query("UPDATE bookings SET status='Cancelled' WHERE id=?"), (booking_id,))
            cur.execute(
                db.format_query("INSERT INTO notifications (user_id, message, is_read, created_at) VALUES (?,?,?,?)"),
                (booking["worker_id"], f"Booking #{booking_id} was cancelled by {self.name or self.username}.", 0, now_str),
            )

    def submit_review(self, booking_id, rating, review_text):
        booking = db.fetch_one("SELECT * FROM bookings WHERE id=? AND customer_id=?", (booking_id, self.id))
        if not booking:
            raise InvalidBookingError("Booking not found.")
        if booking["status"] != "Completed":
            raise InvalidBookingError("You can only review a completed booking.")

        now_str = _now()
        with db.transaction() as cur:
            cur.execute(
                db.format_query(
                    "INSERT INTO reviews (booking_id, customer_id, worker_id, rating, review_text, created_at) "
                    "VALUES (?,?,?,?,?,?)"
                ),
                (booking_id, self.id, booking["worker_id"], rating, review_text, now_str),
            )
            cur.execute(db.format_query("UPDATE bookings SET status='Reviewed' WHERE id=?"), (booking_id,))
            cur.execute(
                db.format_query("SELECT AVG(rating) AS avg_r, COUNT(*) AS n FROM reviews WHERE worker_id=?"),
                (booking["worker_id"],),
            )
            agg = cur.fetchone()
            avg_rating = round(agg["avg_r"], 2) if agg and agg["avg_r"] is not None else 0
            cur.execute(
                db.format_query("UPDATE workers SET avg_rating=? WHERE user_id=?"),
                (avg_rating, booking["worker_id"]),
            )
            cur.execute(
                db.format_query("INSERT INTO notifications (user_id, message, is_read, created_at) VALUES (?,?,?,?)"),
                (booking["worker_id"], f"New {rating}★ review from {self.name or self.username} for booking #{booking_id}.", 0, now_str),
            )

    def raise_complaint(self, booking_id, description):
        booking = db.fetch_one("SELECT * FROM bookings WHERE id=? AND customer_id=?", (booking_id, self.id))
        if not booking:
            raise InvalidBookingError("Booking not found.")
        return Complaint.raise_complaint(booking_id, self.id, description)


# ---------------------------------------------------------------------------
# Worker
# ---------------------------------------------------------------------------

class Worker(User):
    role_label = "Worker"

    def __init__(self, user_id, username, password_hash, created_at):
        super().__init__(user_id, username, password_hash, "worker", created_at)
        profile = db.fetch_one("SELECT * FROM workers WHERE user_id=?", (user_id,))
        self.name = profile["name"] if profile else ""
        self.phone = profile["phone"] if profile else ""
        self.address = profile["address"] if profile else ""
        self.experience_years = profile["experience_years"] if profile else 0
        self.is_active = bool(profile["is_active"]) if profile else False
        self.avg_rating = profile["avg_rating"] if profile else 0
        self.total_jobs = profile["total_jobs"] if profile else 0

    def dashboard_summary(self) -> dict:
        today = datetime.date.today().isoformat()
        todays_jobs = db.fetch_one(
            "SELECT COUNT(*) AS n FROM bookings WHERE worker_id=? AND booking_date=? AND status='Accepted'",
            (self.id, today),
        )["n"]
        pending = db.fetch_one(
            "SELECT COUNT(*) AS n FROM bookings WHERE worker_id=? AND status='Pending'", (self.id,)
        )["n"]
        completed = db.fetch_one(
            "SELECT COUNT(*) AS n FROM bookings WHERE worker_id=? AND status IN ('Completed','Reviewed')",
            (self.id,),
        )["n"]
        return {
            "todays_jobs": todays_jobs,
            "pending_requests": pending,
            "completed_jobs": completed,
            "rating": self.avg_rating,
        }

    def update_profile(self, name, phone, address, experience_years):
        db.execute(
            "UPDATE workers SET name=?, phone=?, address=?, experience_years=? WHERE user_id=?",
            (name, phone, address, experience_years, self.id),
        )
        self.name, self.phone, self.address, self.experience_years = name, phone, address, experience_years

    def set_active(self, is_active: bool):
        db.execute("UPDATE workers SET is_active=? WHERE user_id=?", (int(is_active), self.id))
        self.is_active = is_active

    def add_or_update_skill(self, category_id, charge):
        if charge <= 0:
            raise InvalidBookingError("Service charge must be greater than zero.")
        existing = db.fetch_one(
            "SELECT id FROM worker_skills WHERE worker_id=? AND category_id=?", (self.id, category_id)
        )
        if existing:
            db.execute("UPDATE worker_skills SET charge=? WHERE id=?", (charge, existing["id"]))
        else:
            db.execute(
                "INSERT INTO worker_skills (worker_id, category_id, charge) VALUES (?,?,?)",
                (self.id, category_id, charge),
            )

    def remove_skill(self, category_id):
        db.execute(
            "DELETE FROM worker_skills WHERE worker_id=? AND category_id=?", (self.id, category_id)
        )

    def respond_to_booking(self, booking_id, accept: bool):
        booking = db.fetch_one("SELECT * FROM bookings WHERE id=? AND worker_id=?", (booking_id, self.id))
        if not booking:
            raise InvalidBookingError("Booking not found.")
        if booking["status"] != "Pending":
            raise InvalidBookingError("This booking has already been responded to.")
        new_status = "Accepted" if accept else "Rejected"
        now_str = _now()
        with db.transaction() as cur:
            cur.execute(db.format_query("UPDATE bookings SET status=? WHERE id=?"), (new_status, booking_id))
            cur.execute(
                db.format_query("INSERT INTO notifications (user_id, message, is_read, created_at) VALUES (?,?,?,?)"),
                (booking["customer_id"], f"Your booking #{booking_id} has been {new_status.lower()} by {self.name or self.username}.", 0, now_str),
            )

    def mark_completed(self, booking_id):
        booking = db.fetch_one("SELECT * FROM bookings WHERE id=? AND worker_id=?", (booking_id, self.id))
        if not booking:
            raise InvalidBookingError("Booking not found.")
        if booking["status"] != "Accepted":
            raise InvalidBookingError("Only an accepted booking can be marked completed.")
        now_str = _now()
        with db.transaction() as cur:
            cur.execute(db.format_query("UPDATE bookings SET status='Completed' WHERE id=?"), (booking_id,))
            cur.execute(db.format_query("UPDATE workers SET total_jobs = total_jobs + 1 WHERE user_id=?"), (self.id,))
            cur.execute(db.format_query("UPDATE payments SET status='Completed' WHERE booking_id=?"), (booking_id,))
            cur.execute(
                db.format_query("INSERT INTO notifications (user_id, message, is_read, created_at) VALUES (?,?,?,?)"),
                (booking["customer_id"], f"Your service #{booking_id} was marked completed by {self.name or self.username}. Please leave a review!", 0, now_str),
            )


# ---------------------------------------------------------------------------
# Complaint & Notification Models
# ---------------------------------------------------------------------------

class Complaint:
    """Manages complaints raised by customers or workers."""

    @staticmethod
    def raise_complaint(booking_id: int, raised_by: int, description: str) -> int:
        return db.execute(
            "INSERT INTO complaints (booking_id, raised_by, description, status, created_at) VALUES (?,?,?,?,?)",
            (booking_id, raised_by, description, "Open", _now()),
        )

    @staticmethod
    def get_user_complaints(user_id: int) -> list:
        return db.fetch_all(
            "SELECT c.*, b.booking_date, b.booking_time FROM complaints c "
            "LEFT JOIN bookings b ON b.id = c.booking_id WHERE c.raised_by=? ORDER BY c.created_at DESC",
            (user_id,),
        )

    @staticmethod
    def get_all_complaints() -> list:
        return db.fetch_all(
            "SELECT c.*, u.username, b.booking_date, b.booking_time FROM complaints c "
            "JOIN users u ON u.id = c.raised_by "
            "LEFT JOIN bookings b ON b.id = c.booking_id ORDER BY c.created_at DESC"
        )

    @staticmethod
    def update_status(complaint_id: int, status: str):
        db.execute("UPDATE complaints SET status=? WHERE id=?", (status, complaint_id))


class Notification:
    """Manages system and transactional user notifications."""

    @staticmethod
    def send(user_id: int, message: str) -> int:
        return db.execute(
            "INSERT INTO notifications (user_id, message, is_read, created_at) VALUES (?,?,?,?)",
            (user_id, message, 0, _now()),
        )

    @staticmethod
    def get_user_notifications(user_id: int, unread_only: bool = False) -> list:
        query = "SELECT * FROM notifications WHERE user_id=?"
        params = [user_id]
        if unread_only:
            query += " AND is_read=0"
        query += " ORDER BY created_at DESC"
        return db.fetch_all(query, tuple(params))

    @staticmethod
    def mark_as_read(notification_id: int):
        db.execute("UPDATE notifications SET is_read=1 WHERE id=?", (notification_id,))

    @staticmethod
    def mark_all_read(user_id: int):
        db.execute("UPDATE notifications SET is_read=1 WHERE user_id=?", (user_id,))
