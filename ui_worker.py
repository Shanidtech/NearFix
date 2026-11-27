import streamlit as st
import pandas as pd

import database as db
from models import Notification
from exceptions import InvalidBookingError


def render(worker):
    st.sidebar.markdown(f"### 🔧 {worker.name or worker.username}")
    status = "🟢 Active" if worker.is_active else "🔴 Inactive"
    st.sidebar.caption(status)

    # Notifications in sidebar
    notifications = Notification.get_user_notifications(worker.id, unread_only=True)
    if notifications:
        with st.sidebar.expander(f"🔔 Notifications ({len(notifications)})", expanded=True):
            for n in notifications[:5]:
                st.caption(f"• {n['message']}")
                if st.button("✓ Mark Read", key=f"w_notif_{n['id']}"):
                    Notification.mark_as_read(n["id"])
                    st.rerun()

    page = st.sidebar.radio(
        "Menu",
        ["Dashboard", "My Profile & Skills", "Booking Requests", "Booking History", "Reviews"],
        key="worker_page",
    )

    if page == "Dashboard":
        _dashboard(worker)
    elif page == "My Profile & Skills":
        _profile(worker)
    elif page == "Booking Requests":
        _requests(worker)
    elif page == "Booking History":
        _history(worker)
    elif page == "Reviews":
        _reviews(worker)


def _dashboard(worker):
    st.title("Worker Dashboard")
    s = worker.dashboard_summary()
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Today's Jobs", s["todays_jobs"])
    c2.metric("Pending Requests", s["pending_requests"])
    c3.metric("Completed Jobs", s["completed_jobs"])
    c4.metric("Rating", f"{s['rating']:.1f} ⭐" if s["rating"] else "—")


def _profile(worker):
    st.title("My Profile & Skills")
    with st.form("edit_worker_profile"):
        name = st.text_input("Name", value=worker.name)
        phone = st.text_input("Phone", value=worker.phone)
        address = st.text_area("Address", value=worker.address)
        experience = st.number_input("Years of Experience", min_value=0, value=worker.experience_years)
        if st.form_submit_button("Save Profile"):
            worker.update_profile(name, phone, address, experience)
            st.success("Profile updated.")
            st.rerun()

    active_toggle = st.toggle("Available for new bookings", value=worker.is_active)
    if active_toggle != worker.is_active:
        worker.set_active(active_toggle)
        st.rerun()

    st.divider()
    st.subheader("My Skills & Service Charges")

    my_skills = db.fetch_all(
        """SELECT ws.id, c.id AS category_id, c.name, ws.charge
           FROM worker_skills ws JOIN categories c ON c.id = ws.category_id
           WHERE ws.worker_id=? ORDER BY c.name""",
        (worker.id,),
    )
    if my_skills:
        for sk in my_skills:
            cols = st.columns([3, 2, 1])
            cols[0].write(sk["name"])
            cols[1].write(f"₹{sk['charge']:.0f}")
            if cols[2].button("Remove", key=f"rm_skill_{sk['id']}"):
                worker.remove_skill(sk["category_id"])
                st.rerun()
    else:
        st.info("You haven't added any skills yet.")

    st.markdown("**Add / Update a skill**")
    all_categories = db.fetch_all("SELECT * FROM categories ORDER BY name")
    if not all_categories:
        st.warning("No service categories have been configured by the admin yet.")
        return

    cat_map = {c["name"]: c["id"] for c in all_categories}
    col1, col2, col3 = st.columns([2, 1, 1])
    with col1:
        cat_choice = st.selectbox("Service category", list(cat_map.keys()), key="add_skill_cat")
    with col2:
        charge = st.number_input("Charge (₹)", min_value=0.0, step=50.0, key="add_skill_charge")
    with col3:
        st.write("")
        st.write("")
        if st.button("Save Skill"):
            if charge <= 0:
                st.error("Please enter a charge greater than ₹0.")
            elif cat_choice not in cat_map:
                st.error("Invalid category selected.")
            else:
                try:
                    worker.add_or_update_skill(cat_map[cat_choice], charge)
                    st.success(f"Saved {cat_choice} at ₹{charge:.0f}.")
                    st.rerun()
                except InvalidBookingError as e:
                    st.error(str(e))


def _requests(worker):
    st.title("Booking Requests")
    rows = db.fetch_all(
        """SELECT b.id, cu.name AS customer, c.name AS category, b.booking_date, b.booking_time
           FROM bookings b
           JOIN customers cu ON cu.user_id = b.customer_id
           JOIN categories c ON c.id = b.category_id
           WHERE b.worker_id=? AND b.status='Pending'
           ORDER BY b.booking_date""",
        (worker.id,),
    )
    if not rows:
        st.info("No pending requests.")
        return

    for r in rows:
        with st.container(border=True):
            cols = st.columns([3, 2, 1, 1])
            cols[0].write(f"**{r['customer']}** — {r['category']}")
            cols[1].write(f"{r['booking_date']} {r['booking_time']}")
            if cols[2].button("Accept", key=f"acc_{r['id']}"):
                worker.respond_to_booking(r["id"], True)
                st.rerun()
            if cols[3].button("Reject", key=f"rej_{r['id']}"):
                worker.respond_to_booking(r["id"], False)
                st.rerun()

    st.divider()
    st.subheader("Accepted — mark as completed")
    accepted = db.fetch_all(
        """SELECT b.id, cu.name AS customer, c.name AS category, b.booking_date, b.booking_time
           FROM bookings b
           JOIN customers cu ON cu.user_id = b.customer_id
           JOIN categories c ON c.id = b.category_id
           WHERE b.worker_id=? AND b.status='Accepted'
           ORDER BY b.booking_date""",
        (worker.id,),
    )
    if not accepted:
        st.caption("Nothing in progress.")
    for r in accepted:
        with st.container(border=True):
            cols = st.columns([3, 2, 1])
            cols[0].write(f"**{r['customer']}** — {r['category']}")
            cols[1].write(f"{r['booking_date']} {r['booking_time']}")
            if cols[2].button("Mark Completed", key=f"comp_{r['id']}"):
                try:
                    worker.mark_completed(r["id"])
                    st.rerun()
                except InvalidBookingError as e:
                    st.error(str(e))


def _history(worker):
    st.title("Booking History")
    rows = db.fetch_all(
        """SELECT b.id, cu.name AS customer, c.name AS category, b.booking_date, b.booking_time, b.status
           FROM bookings b
           JOIN customers cu ON cu.user_id = b.customer_id
           JOIN categories c ON c.id = b.category_id
           WHERE b.worker_id=? AND b.status IN ('Completed','Reviewed','Rejected','Cancelled')
           ORDER BY b.booking_date DESC""",
        (worker.id,),
    )
    if not rows:
        st.info("No history yet.")
        return
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)


def _reviews(worker):
    st.title("My Reviews")
    rows = db.fetch_all(
        """SELECT cu.name AS customer, r.rating, r.review_text, r.created_at
           FROM reviews r JOIN customers cu ON cu.user_id = r.customer_id
           WHERE r.worker_id=? ORDER BY r.created_at DESC""",
        (worker.id,),
    )
    if not rows:
        st.info("No reviews yet.")
        return
    for r in rows:
        with st.container(border=True):
            st.write(f"{'⭐' * r['rating']} — **{r['customer']}**")
            if r["review_text"]:
                st.caption(r["review_text"])
