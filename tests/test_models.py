"""
Comprehensive tests for User, Admin, Customer, Worker, Complaint, and Notification models.
"""

import datetime
import pytest
import database as db
from models import User, Admin, Customer, Worker, Complaint, Notification
from exceptions import AuthError, DuplicateUserError, InvalidBookingError


def test_admin_login_and_dashboard():
    admin = User.login("admin", "admin123")
    assert isinstance(admin, Admin)
    assert admin.role == "admin"
    assert admin.username == "admin"

    summary = admin.dashboard_summary()
    assert "total_customers" in summary
    assert "total_workers" in summary
    assert "total_bookings" in summary
    assert "pending_bookings" in summary
    assert "completed_jobs" in summary


def test_invalid_login():
    with pytest.raises(AuthError):
        User.login("non_existent_user_9999", "password")

    with pytest.raises(AuthError):
        User.login("admin", "wrong_password_123")


def test_customer_worker_full_lifecycle():
    ts = datetime.datetime.now().strftime("%f")
    cust_uname = f"t_cust_{ts}"
    wrk_uname = f"t_wrk_{ts}"

    # 1. Register Customer & Worker
    cust_id = User.register(
        cust_uname, "pass123", "customer",
        {"name": "Test Customer", "phone": "1234567890", "address": "123 Main St"}
    )
    wrk_id = User.register(
        wrk_uname, "pass123", "worker",
        {"name": "Test Worker", "phone": "0987654321", "address": "456 Side St", "experience_years": 4}
    )

    try:
        # Duplicate registration check
        with pytest.raises(DuplicateUserError):
            User.register(cust_uname, "pass123", "customer", {"name": "Dup Cust"})

        # 2. Login
        customer = User.login(cust_uname, "pass123")
        worker = User.login(wrk_uname, "pass123")
        assert isinstance(customer, Customer)
        assert isinstance(worker, Worker)

        # 3. Worker sets active & adds a skill
        cat = db.fetch_one("SELECT id FROM categories ORDER BY id LIMIT 1")
        cat_id = cat["id"]
        worker.set_active(True)
        worker.add_or_update_skill(cat_id, 350.0)

        # Verify skill was recorded
        skill = db.fetch_one("SELECT charge FROM worker_skills WHERE worker_id=? AND category_id=?", (wrk_id, cat_id))
        assert skill is not None
        assert skill["charge"] == 350.0

        # 4. Customer books service
        booking_date = (datetime.date.today() + datetime.timedelta(days=1)).isoformat()
        booking_time = "10:00"
        booking_id = customer.book_service(wrk_id, cat_id, booking_date, booking_time)
        assert booking_id > 0

        # Verify payment record was created
        payment = db.fetch_one("SELECT * FROM payments WHERE booking_id=?", (booking_id,))
        assert payment is not None
        assert payment["amount"] == 350.0
        assert payment["status"] == "Pending"

        # Verify worker received notification
        notifs = worker.get_notifications(unread_only=True)
        assert len(notifs) >= 1
        assert f"booking #{booking_id}" in notifs[0]["message"]

        # 5. Worker accepts booking
        worker.respond_to_booking(booking_id, accept=True)
        b_accepted = db.fetch_one("SELECT status FROM bookings WHERE id=?", (booking_id,))
        assert b_accepted["status"] == "Accepted"

        # 6. Worker marks booking completed
        worker.mark_completed(booking_id)
        b_completed = db.fetch_one("SELECT status FROM bookings WHERE id=?", (booking_id,))
        assert b_completed["status"] == "Completed"

        # Payment should be completed
        payment_done = db.fetch_one("SELECT status FROM payments WHERE booking_id=?", (booking_id,))
        assert payment_done["status"] == "Completed"

        # 7. Customer leaves a review
        customer.submit_review(booking_id, 5, "Excellent service!")
        b_reviewed = db.fetch_one("SELECT status FROM bookings WHERE id=?", (booking_id,))
        assert b_reviewed["status"] == "Reviewed"

        review = db.fetch_one("SELECT * FROM reviews WHERE booking_id=?", (booking_id,))
        assert review is not None
        assert review["rating"] == 5
        assert review["review_text"] == "Excellent service!"

        # 8. Customer files a complaint
        comp_id = customer.raise_complaint(booking_id, "Minor delay, but resolved.")
        assert comp_id > 0
        comp = db.fetch_one("SELECT * FROM complaints WHERE id=?", (comp_id,))
        assert comp is not None
        assert comp["status"] == "Open"

        # Admin resolves complaint
        Complaint.update_status(comp_id, "Resolved")
        comp_resolved = db.fetch_one("SELECT status FROM complaints WHERE id=?", (comp_id,))
        assert comp_resolved["status"] == "Resolved"

    finally:
        # Cleanup test users (cascading foreign keys clean up profiles, skills, bookings, reviews, payments)
        db.execute("DELETE FROM users WHERE id IN (?, ?)", (cust_id, wrk_id))


def test_authorization_isolation():
    """Verify that users cannot tamper with, respond to, or cancel other users' bookings."""
    ts = datetime.datetime.now().strftime("%f")
    cust_a_id = User.register(f"ca_{ts}", "pass", "customer", {"name": "Cust A"})
    cust_b_id = User.register(f"cb_{ts}", "pass", "customer", {"name": "Cust B"})
    wrk_a_id = User.register(f"wa_{ts}", "pass", "worker", {"name": "Wrk A"})
    wrk_b_id = User.register(f"wb_{ts}", "pass", "worker", {"name": "Wrk B"})

    try:
        cust_a = User.login(f"ca_{ts}", "pass")
        cust_b = User.login(f"cb_{ts}", "pass")
        wrk_a = User.login(f"wa_{ts}", "pass")
        wrk_b = User.login(f"wb_{ts}", "pass")

        cat = db.fetch_one("SELECT id FROM categories ORDER BY id LIMIT 1")
        wrk_a.set_active(True)
        wrk_a.add_or_update_skill(cat["id"], 200.0)

        # Cust A books Wrk A
        bdate = (datetime.date.today() + datetime.timedelta(days=2)).isoformat()
        b_id = cust_a.book_service(wrk_a_id, cat["id"], bdate, "14:00")

        # 1. Customer B cannot cancel Customer A's booking
        with pytest.raises(InvalidBookingError):
            cust_b.cancel_booking(b_id)

        # 2. Worker B cannot accept Worker A's booking
        with pytest.raises(InvalidBookingError):
            wrk_b.respond_to_booking(b_id, accept=True)

        # Worker A accepts
        wrk_a.respond_to_booking(b_id, accept=True)

        # 3. Worker B cannot mark completed Worker A's booking
        with pytest.raises(InvalidBookingError):
            wrk_b.mark_completed(b_id)

        # Worker A completes
        wrk_a.mark_completed(b_id)

        # 4. Customer B cannot review Customer A's booking
        with pytest.raises(InvalidBookingError):
            cust_b.submit_review(b_id, 4, "Unauthorized review")

        # 5. Customer B cannot file complaint against Customer A's booking
        with pytest.raises(InvalidBookingError):
            cust_b.raise_complaint(b_id, "Unauthorized complaint")

    finally:
        db.execute("DELETE FROM users WHERE id IN (?, ?, ?, ?)", (cust_a_id, cust_b_id, wrk_a_id, wrk_b_id))


def test_category_deletion_restricted_when_bookings_exist():
    """Verify that deleting a category referenced by bookings is blocked by the foreign key constraint."""
    # Find a category with active bookings
    row = db.fetch_one("""
        SELECT c.id, c.name FROM categories c
        JOIN bookings b ON b.category_id = c.id
        LIMIT 1
    """)
    assert row is not None
    cat_id = row["id"]

    from exceptions import DatabaseError
    with pytest.raises(DatabaseError):
        db.execute("DELETE FROM categories WHERE id=?", (cat_id,))
