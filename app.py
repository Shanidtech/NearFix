import streamlit as st

import database as db
from models import User, Customer, Worker, Admin
from exceptions import AuthError, DuplicateUserError
import ui_admin
import ui_customer
import ui_worker

st.set_page_config(page_title="Local Service Booking & Management System", page_icon="🏠", layout="wide")

try:
    db.init_db()
except Exception as e:
    st.error(f"⚠️ Database initialization failed: {e}")
    st.info("Please verify that your MySQL server is running and settings in `.env` are correct.")
    st.stop()


def _login_form():
    st.subheader("Login")
    with st.form("login_form"):
        username = st.text_input("Username")
        password = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Login")
    if submitted:
        try:
            user = User.login(username, password)
            st.session_state["user"] = user
            st.rerun()
        except AuthError as e:
            st.error(str(e))


def _register_form():
    st.subheader("Register")
    role = st.selectbox("I am a...", ["customer", "worker"], format_func=lambda r: r.capitalize())
    with st.form("register_form"):
        username = st.text_input("Choose a username")
        password = st.text_input("Choose a password", type="password")
        name = st.text_input("Full name")
        phone = st.text_input("Phone number")
        address = st.text_input("Address")
        experience = None
        if role == "worker":
            experience = st.number_input("Years of experience", min_value=0, value=0)
        submitted = st.form_submit_button("Register")

    if submitted:
        if not username or not password or not name:
            st.error("Username, password, and name are required.")
            return
        try:
            extra = {"name": name, "phone": phone, "address": address}
            if role == "worker":
                extra["experience_years"] = experience
            User.register(username, password, role, extra)
            st.success("Registration successful! Please log in.")
        except DuplicateUserError as e:
            st.error(str(e))


def _admin_setup_screen():
    st.title("🛡️ Initial Administrator Setup")
    st.info("No administrator account detected. Please configure the initial administrator credentials.")
    with st.form("admin_setup_form"):
        admin_user = st.text_input("Administrator Username", value="admin")
        admin_pass = st.text_input("Administrator Password", type="password")
        admin_pass_confirm = st.text_input("Confirm Password", type="password")
        submitted = st.form_submit_button("Create Administrator Account")

    if submitted:
        if not admin_user.strip() or not admin_pass:
            st.error("Username and password are required.")
            return
        if admin_pass != admin_pass_confirm:
            st.error("Passwords do not match.")
            return
        if len(admin_pass) < 6:
            st.error("Password must be at least 6 characters long.")
            return

        try:
            User.register(admin_user.strip(), admin_pass, "admin", {})
            st.success("Administrator account created successfully! Please log in.")
            st.rerun()
        except DuplicateUserError as e:
            st.error(str(e))


def _auth_screen():
    if not db.has_admin_user():
        _admin_setup_screen()
        return

    st.title("🏠 Local Service Booking & Management System")
    st.caption("Connecting customers with trusted local skilled workers.")
    tab1, tab2 = st.tabs(["Login", "Register"])
    with tab1:
        _login_form()
    with tab2:
        _register_form()


def _logout_button():
    if st.sidebar.button("Log out"):
        del st.session_state["user"]
        st.rerun()


def main():
    if "user" not in st.session_state:
        _auth_screen()
        return

    user = st.session_state["user"]
    _logout_button()

    if isinstance(user, Admin):
        ui_admin.render(user)
    elif isinstance(user, Customer):
        ui_customer.render(user)
    elif isinstance(user, Worker):
        ui_worker.render(user)
    else:
        st.error("Unknown user role — please log out and back in.")


if __name__ == "__main__":
    main()
