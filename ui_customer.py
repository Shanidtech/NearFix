import datetime

import streamlit as st
import pandas as pd

import database as db
from models import Notification, Complaint
from exceptions import InvalidBookingError


def render(customer):
    st.sidebar.markdown(f"### 👤 {customer.name or customer.username}")

    # Notifications in sidebar
    notifications = Notification.get_user_notifications(customer.id, unread_only=True)
    if notifications:
        with st.sidebar.expander(f"🔔 Notifications ({len(notifications)})", expanded=True):
            for n in notifications[:5]:
                st.caption(f"• {n['message']}")
                if st.button("✓ Mark Read", key=f"notif_{n['id']}"):
                    Notification.mark_as_read(n["id"])
                    st.rerun()

    page = st.sidebar.radio(
        "Menu",
        ["Dashboard", "Search Workers", "My Bookings", "Booking History", "Edit Profile"],
        key="customer_page",
    )

    if page == "Dashboard":
        _dashboard(customer)
    elif page == "Search Workers":
        _search_workers(customer)
    elif page == "My Bookings":
        _my_bookings(customer)
    elif page == "Booking History":
        _booking_history(customer)
    elif page == "Edit Profile":
        _edit_profile(customer)


def _dashboard(customer):
    st.title("Customer Dashboard")
    s = customer.dashboard_summary()
    c1, c2, c3 = st.columns(3)
    c1.metric("Upcoming Bookings", s["upcoming_bookings"])
    c2.metric("Booking History", s["booking_history"])
    c3.metric("Reviews Given", s["reviews_given"])

    st.subheader("Upcoming Bookings")
    rows = db.fetch_all(
        """SELECT b.id, w.name AS worker, c.name AS category, b.booking_date, b.booking_time, b.status
           FROM bookings b
           JOIN workers w ON w.user_id = b.worker_id
           JOIN categories c ON c.id = b.category_id
           WHERE b.customer_id=? AND b.status IN ('Pending','Accepted')
           ORDER BY b.booking_date, b.booking_time""",
        (customer.id,),
    )
    if rows:
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
    else:
        st.info("No upcoming bookings.")


def _search_workers(customer):
    st.title("Search Workers")
    categories = db.fetch_all("SELECT * FROM categories ORDER BY name")
    cat_names = ["All"] + [c["name"] for c in categories]

    col1, col2 = st.columns([2, 1])
    with col1:
        chosen = st.selectbox("Filter by service category", cat_names)
    with col2:
        min_rating = st.slider("Minimum rating", 0.0, 5.0, 0.0, 0.5)

    query = """
        SELECT w.user_id, w.name, w.phone, w.experience_years, w.avg_rating, w.total_jobs,
               c.name AS category, ws.charge, c.id AS category_id
        FROM workers w
        JOIN worker_skills ws ON ws.worker_id = w.user_id
        JOIN categories c ON c.id = ws.category_id
        WHERE w.is_active = 1 AND w.avg_rating >= ?
    """
    params = [min_rating]
    if chosen != "All":
        query += " AND c.name = ?"
        params.append(chosen)
    query += " ORDER BY w.avg_rating DESC"

    workers = db.fetch_all(query, tuple(params))
    if not workers:
        st.info("No workers match your filters.")
        return

    for w in workers:
        with st.container(border=True):
            top = st.columns([3, 1, 1, 1])
            top[0].markdown(f"**{w['name']}** — {w['category']}")
            top[1].write(f"⭐ {w['avg_rating']:.1f}")
            top[2].write(f"₹{w['charge']:.0f}")
            top[3].write(f"{w['experience_years']} yrs exp")

            with st.expander("Book this worker"):
                bdate = st.date_input(
                    "Date", min_value=datetime.date.today(), key=f"date_{w['user_id']}_{w['category_id']}"
                )
                btime = st.time_input("Time", key=f"time_{w['user_id']}_{w['category_id']}")
                if st.button("Confirm Booking", key=f"book_{w['user_id']}_{w['category_id']}"):
                    try:
                        customer.book_service(
                            w["user_id"], w["category_id"], bdate.isoformat(), btime.strftime("%H:%M")
                        )
                        st.success("Booking request sent!")
                        st.rerun()
                    except InvalidBookingError as e:
                        st.error(str(e))


def _my_bookings(customer):
    st.title("My Bookings")
    rows = db.fetch_all(
        """SELECT b.id, w.name AS worker, c.name AS category, b.booking_date, b.booking_time,
                  b.status, p.amount, p.status AS payment_status
           FROM bookings b
           JOIN workers w ON w.user_id = b.worker_id
           JOIN categories c ON c.id = b.category_id
           LEFT JOIN payments p ON p.booking_id = b.id
           WHERE b.customer_id=? AND b.status IN ('Pending','Accepted')
           ORDER BY b.booking_date""",
        (customer.id,),
    )
    if not rows:
        st.info("No active bookings.")
        return

    for r in rows:
        with st.container(border=True):
            cols = st.columns([3, 2, 2, 1])
            cols[0].write(f"**{r['worker']}** — {r['category']}")
            cols[1].write(f"{r['booking_date']} {r['booking_time']}")
            cols[2].write(f"Status: **{r['status']}** · ₹{r['amount']:.0f} ({r['payment_status']})")
            if r["status"] in ("Pending", "Accepted"):
                if cols[3].button("Cancel", key=f"cancel_{r['id']}"):
                    try:
                        customer.cancel_booking(r["id"])
                        st.success("Booking cancelled.")
                        st.rerun()
                    except InvalidBookingError as e:
                        st.error(str(e))


def _booking_history(customer):
    st.title("Booking History")
    rows = db.fetch_all(
        """SELECT b.id, w.name AS worker, c.name AS category, b.booking_date, b.booking_time, b.status
           FROM bookings b
           JOIN workers w ON w.user_id = b.worker_id
           JOIN categories c ON c.id = b.category_id
           WHERE b.customer_id=? AND b.status IN ('Completed','Reviewed','Cancelled','Rejected')
           ORDER BY b.booking_date DESC""",
        (customer.id,),
    )
    if not rows:
        st.info("No past bookings yet.")
        return

    for r in rows:
        with st.container(border=True):
            cols = st.columns([3, 2, 2])
            cols[0].write(f"**{r['worker']}** — {r['category']}")
            cols[1].write(f"{r['booking_date']} {r['booking_time']}")
            cols[2].write(f"Status: **{r['status']}**")

            if r["status"] == "Completed":
                with st.expander("Leave a review"):
                    rating = st.slider("Rating", 1, 5, 5, key=f"rating_{r['id']}")
                    text = st.text_area("Review", key=f"review_{r['id']}")
                    if st.button("Submit Review", key=f"submit_review_{r['id']}"):
                        try:
                            customer.submit_review(r["id"], rating, text)
                            st.success("Thanks for your review!")
                            st.rerun()
                        except InvalidBookingError as e:
                            st.error(str(e))

            with st.expander("Report an Issue / Complaint"):
                desc = st.text_area("Describe the issue", key=f"comp_desc_{r['id']}")
                if st.button("Submit Complaint", key=f"sub_comp_{r['id']}"):
                    if desc.strip():
                        try:
                            customer.raise_complaint(r["id"], desc.strip())
                            st.success("Complaint submitted to admin.")
                            st.rerun()
                        except Exception as e:
                            st.error(str(e))
                    else:
                        st.error("Please describe your issue.")


def _edit_profile(customer):
    st.title("Edit Profile")
    with st.form("edit_customer_profile"):
        name = st.text_input("Name", value=customer.name)
        phone = st.text_input("Phone", value=customer.phone)
        address = st.text_area("Address", value=customer.address)
        if st.form_submit_button("Save Changes"):
            customer.update_profile(name, phone, address)
            st.success("Profile updated.")
            st.rerun()
