import datetime

import streamlit as st
import pandas as pd
import matplotlib.pyplot as plt

import database as db
from models import Complaint
from exceptions import AppError


def render(admin):
    st.sidebar.markdown(f"### 🛡️ {admin.username} (Admin)")
    page = st.sidebar.radio(
        "Menu",
        ["Dashboard", "Manage Customers", "Manage Workers", "Manage Services",
         "Manage Bookings", "Reviews", "Complaints", "Reports"],
        key="admin_page",
    )

    if page == "Dashboard":
        _dashboard(admin)
    elif page == "Manage Customers":
        _manage_customers()
    elif page == "Manage Workers":
        _manage_workers()
    elif page == "Manage Services":
        _manage_services()
    elif page == "Manage Bookings":
        _manage_bookings()
    elif page == "Reviews":
        _reviews()
    elif page == "Complaints":
        _complaints()
    elif page == "Reports":
        _reports()


def _dashboard(admin):
    st.title("Admin Dashboard")
    s = admin.dashboard_summary()
    c1, c2, c3 = st.columns(3)
    c1.metric("Total Customers", s["total_customers"])
    c2.metric("Total Workers", s["total_workers"])
    c3.metric("Total Bookings", s["total_bookings"])
    c4, c5 = st.columns(2)
    c4.metric("Pending Bookings", s["pending_bookings"])
    c5.metric("Completed Jobs", s["completed_jobs"])
    c6, c7 = st.columns(2)
    c6.metric("Most Popular Service", s["most_popular_service"])
    c7.metric("Highest Rated Worker", s["highest_rated_worker"])


def _manage_customers():
    st.title("Manage Customers")
    rows = db.fetch_all(
        """SELECT u.id, c.name, c.phone, c.address, u.username, u.created_at
           FROM customers c JOIN users u ON u.id = c.user_id ORDER BY u.created_at DESC"""
    )
    if rows:
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
    else:
        st.info("No customers yet.")


def _manage_workers():
    st.title("Manage Workers")
    rows = db.fetch_all(
        """SELECT u.id, w.name, w.phone, w.experience_years, w.avg_rating,
                  w.total_jobs, w.is_active, u.username
           FROM workers w JOIN users u ON u.id = w.user_id ORDER BY w.avg_rating DESC"""
    )
    if not rows:
        st.info("No workers yet.")
        return

    for w in rows:
        with st.container(border=True):
            cols = st.columns([3, 2, 2, 1])
            cols[0].write(f"**{w['name']}** ({w['username']})")
            cols[1].write(f"⭐ {w['avg_rating']:.1f} · {w['total_jobs']} jobs")
            cols[2].write(f"{w['experience_years']} yrs exp")
            label = "Deactivate" if w["is_active"] else "Activate"
            if cols[3].button(label, key=f"toggle_worker_{w['id']}"):
                db.execute("UPDATE workers SET is_active=? WHERE user_id=?", (0 if w["is_active"] else 1, w["id"]))
                st.rerun()


def _manage_services():
    st.title("Manage Services / Categories")
    rows = db.fetch_all("SELECT * FROM categories ORDER BY name")

    for c in rows:
        cols = st.columns([4, 1])
        cols[0].write(c["name"])
        if cols[1].button("Remove", key=f"rm_cat_{c['id']}"):
            in_use_skills = db.fetch_one("SELECT COUNT(*) AS n FROM worker_skills WHERE category_id=?", (c["id"],))["n"]
            in_use_bookings = db.fetch_one("SELECT COUNT(*) AS n FROM bookings WHERE category_id=?", (c["id"],))["n"]
            if in_use_skills:
                st.error("Cannot remove — workers currently offer this service.")
            elif in_use_bookings:
                st.error("Cannot remove — this service is referenced by existing bookings.")
            else:
                db.execute("DELETE FROM categories WHERE id=?", (c["id"],))
                st.rerun()

    st.divider()
    with st.form("add_category"):
        new_cat = st.text_input("New category name")
        submitted = st.form_submit_button("Add Category")
        if submitted:
            if not new_cat.strip():
                st.error("Please enter a category name.")
            else:
                existing = db.fetch_one("SELECT id FROM categories WHERE name=?", (new_cat.strip(),))
                if existing:
                    st.error("That category already exists.")
                else:
                    db.execute("INSERT INTO categories (name) VALUES (?)", (new_cat.strip(),))
                    st.success(f"Added '{new_cat.strip()}'.")
                    st.rerun()


def _manage_bookings():
    st.title("Manage Bookings")
    status_filter = st.selectbox("Filter by status", ["All"] + db.BOOKING_STATUSES)
    query = """SELECT b.id, cu.name AS customer, w.name AS worker, c.name AS category,
                      b.booking_date, b.booking_time, b.status, p.amount, p.method, p.status AS payment_status
               FROM bookings b
               JOIN customers cu ON cu.user_id = b.customer_id
               JOIN workers w ON w.user_id = b.worker_id
               JOIN categories c ON c.id = b.category_id
               LEFT JOIN payments p ON p.booking_id = b.id"""
    params = ()
    if status_filter != "All":
        query += " WHERE b.status=?"
        params = (status_filter,)
    query += " ORDER BY b.id DESC"

    rows = db.fetch_all(query, params)
    if rows:
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
    else:
        st.info("No bookings match this filter.")


def _reviews():
    st.title("All Reviews")
    rows = db.fetch_all(
        """SELECT cu.name AS customer, w.name AS worker, r.rating, r.review_text, r.created_at
           FROM reviews r
           JOIN customers cu ON cu.user_id = r.customer_id
           JOIN workers w ON w.user_id = r.worker_id
           ORDER BY r.created_at DESC"""
    )
    if not rows:
        st.info("No reviews yet.")
        return
    for r in rows:
        with st.container(border=True):
            st.write(f"{'⭐' * r['rating']} **{r['worker']}** — reviewed by {r['customer']}")
            if r["review_text"]:
                st.caption(r["review_text"])


def _complaints():
    st.title("Customer Complaints")
    rows = Complaint.get_all_complaints()
    if not rows:
        st.info("No complaints submitted.")
        return
    for c in rows:
        with st.container(border=True):
            cols = st.columns([3, 2, 1])
            cols[0].write(f"**Booking #{c['booking_id']}** — Raised by **{c['username']}**")
            cols[0].caption(c["description"])
            cols[1].write(f"Status: **{c['status']}** · {c['created_at']}")
            if c["status"] == "Open":
                if cols[2].button("Mark Resolved", key=f"res_comp_{c['id']}"):
                    Complaint.update_status(c["id"], "Resolved")
                    st.success("Complaint resolved.")
                    st.rerun()


def _reports():
    st.title("Reports & Statistics")

    bookings_df = pd.DataFrame(db.fetch_all(
        """SELECT b.id, b.booking_date, b.status, c.name AS category, w.name AS worker, cu.name AS customer
           FROM bookings b
           JOIN categories c ON c.id = b.category_id
           JOIN workers w ON w.user_id = b.worker_id
           JOIN customers cu ON cu.user_id = b.customer_id"""
    ))

    if bookings_df.empty:
        st.info("No booking data yet — reports will appear once bookings exist.")
        return

    bookings_df["booking_date"] = pd.to_datetime(bookings_df["booking_date"])
    bookings_df["month"] = bookings_df["booking_date"].dt.to_period("M").astype(str)

    tab1, tab2, tab3, tab4 = st.tabs(
        ["Daily / Monthly Bookings", "Service Popularity", "Worker Performance", "Customer Activity"]
    )

    with tab1:
        st.subheader("Bookings per Day")
        daily = bookings_df.groupby(bookings_df["booking_date"].dt.date).size()
        fig, ax = plt.subplots()
        daily.plot(kind="bar", ax=ax, color="#4C72B0")
        ax.set_ylabel("Bookings")
        ax.set_xlabel("Date")
        plt.xticks(rotation=45, ha="right")
        st.pyplot(fig)
        plt.close(fig)

        st.subheader("Bookings per Month")
        monthly = bookings_df.groupby("month").size()
        fig2, ax2 = plt.subplots()
        monthly.plot(kind="line", marker="o", ax=ax2, color="#55A868")
        ax2.set_ylabel("Bookings")
        st.pyplot(fig2)
        plt.close(fig2)

        st.download_button(
            "Download Daily Bookings CSV",
            daily.rename("bookings").reset_index().to_csv(index=False),
            "daily_bookings.csv",
            "text/csv",
        )

    with tab2:
        st.subheader("Service Popularity")
        pop = bookings_df.groupby("category").size().sort_values(ascending=False)
        fig3, ax3 = plt.subplots()
        pop.plot(kind="bar", ax=ax3, color="#C44E52")
        ax3.set_ylabel("Bookings")
        plt.xticks(rotation=45, ha="right")
        st.pyplot(fig3)
        plt.close(fig3)

        st.download_button(
            "Download Service Usage CSV",
            pop.rename("bookings").reset_index().to_csv(index=False),
            "service_usage.csv",
            "text/csv",
        )

    with tab3:
        st.subheader("Worker Performance")
        workers_df = pd.DataFrame(db.fetch_all(
            "SELECT name, avg_rating, total_jobs FROM workers ORDER BY avg_rating DESC"
        ))
        if not workers_df.empty:
            fig4, ax4 = plt.subplots()
            ax4.bar(workers_df["name"], workers_df["avg_rating"], color="#8172B2")
            ax4.set_ylabel("Average Rating")
            plt.xticks(rotation=45, ha="right")
            st.pyplot(fig4)
            plt.close(fig4)

            st.dataframe(workers_df, use_container_width=True, hide_index=True)
            st.download_button(
                "Download Worker Performance CSV",
                workers_df.to_csv(index=False),
                "worker_performance.csv",
                "text/csv",
            )

    with tab4:
        st.subheader("Customer Activity")
        activity = bookings_df.groupby("customer").size().sort_values(ascending=False).rename("bookings")
        st.dataframe(activity.reset_index(), use_container_width=True, hide_index=True)
        st.download_button(
            "Download Customer Activity CSV",
            activity.reset_index().to_csv(index=False),
            "customer_activity.csv",
            "text/csv",
        )
