# 🏠 NearFix — Local Service Booking & Management System

<div align="center">

![Python](https://img.shields.io/badge/Python-3.9+-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-1.32+-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)
![MySQL](https://img.shields.io/badge/MySQL-8.0+-4479A1?style=for-the-badge&logo=mysql&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-green?style=for-the-badge)
![Tests](https://img.shields.io/badge/Tests-23%20Passed-brightgreen?style=for-the-badge)

**A full-stack Python platform connecting local residents with trusted skilled service providers.**

[Features](#-features) · [Screenshots](#-screenshots) · [Architecture](#-architecture) · [Quick Start](#-quick-start) · [Database Schema](#-database-schema) · [Testing](#-testing) · [Contributing](#contributing) · [License](#license)

</div>

---

## ✨ Features

### 🛡️ Admin Portal
- **Real-Time Dashboard** — Platform-wide statistics: customers, workers, bookings, top services, and highest-rated providers
- **Service Catalog Management** — Add/remove service categories with smart dependency protection (prevents deletion when workers or bookings reference a category)
- **Worker Oversight** — Activate/deactivate worker accounts to control marketplace availability
- **Booking Monitor** — Filter and review all bookings system-wide by status
- **Complaint Resolution** — Review and resolve customer-reported disputes
- **Analytics & Reports** — Interactive Matplotlib charts (daily/monthly bookings, service popularity, worker performance, customer activity) with CSV export

### 👤 Customer Portal
- **Smart Worker Search** — Filter by service category, minimum rating, and pricing
- **Instant Booking** — Schedule appointments with preferred date and time slots
- **Live Order Tracking** — Pending → Accepted → Completed lifecycle with real-time notifications
- **Reviews & Ratings** — 1–5 star feedback system upon job completion
- **Issue Reporting** — File complaints attached directly to specific bookings
- **In-App Notifications** — Alerts when workers accept, reject, or complete jobs

### 🔧 Worker Portal
- **Availability Toggle** — Instant online/offline switch for receiving new requests
- **Skills & Pricing** — Configure trade skills with customizable service charges (₹)
- **Request Management** — Accept or reject incoming booking requests
- **Job Completion** — Mark jobs done, triggering payment settlement and review prompts
- **Performance Dashboard** — Track ratings, completed jobs, and customer feedback

---

## 📸 Screenshots

<details>
<summary><strong>Click to expand screenshot gallery</strong></summary>

| Screen | Preview |
|:-------|:--------|
| **Login Screen** | ![Login](screenshots/01_login_screen.png) |
| **Admin Dashboard** | ![Admin Dashboard](screenshots/02_admin_dashboard.png) |
| **Manage Workers** | ![Manage Workers](screenshots/03_manage_workers.png) |
| **Manage Bookings** | ![Manage Bookings](screenshots/04_manage_bookings.png) |
| **Reports & Analytics** | ![Reports](screenshots/05_reports.png) |
| **Manage Services** | ![Manage Services](screenshots/06_manage_services.png) |
| **Customer Dashboard** | ![Customer Dashboard](screenshots/07_customer_dashboard.png) |
| **Search Workers** | ![Search Workers](screenshots/08_search_workers.png) |

</details>

---

## 🏗️ Architecture

```mermaid
graph TB
    subgraph Frontend["Streamlit Frontend"]
        APP[app.py<br/>Authentication Router]
        UI_A[ui_admin.py<br/>Admin Portal]
        UI_C[ui_customer.py<br/>Customer Portal]
        UI_W[ui_worker.py<br/>Worker Portal]
    end

    subgraph Business["Business Logic Layer"]
        MODELS[models.py<br/>User · Admin · Customer · Worker<br/>Complaint · Notification]
        AUTH[auth_utils.py<br/>bcrypt Hashing<br/>Legacy Fallback]
        EXC[exceptions.py<br/>Custom Error Hierarchy]
    end

    subgraph Data["Data Layer"]
        DB[database.py<br/>PyMySQL · DictCursor<br/>Transaction Manager]
        MYSQL[(MySQL 8.0+<br/>nearfix database<br/>InnoDB · 11 Tables)]
    end

    APP --> UI_A & UI_C & UI_W
    UI_A & UI_C & UI_W --> MODELS
    MODELS --> AUTH
    MODELS --> DB
    DB --> MYSQL

    style Frontend fill:#FF4B4B,color:#fff
    style Business fill:#3776AB,color:#fff
    style Data fill:#4479A1,color:#fff
```

### Object-Oriented Design

| OOP Concept | Implementation |
|:------------|:---------------|
| **Inheritance** | `Admin`, `Customer`, `Worker` extend the base `User` class |
| **Encapsulation** | Password hashes are name-mangled (`__password_hash`) — accessible only via `check_password()` |
| **Polymorphism** | Each role overrides `dashboard_summary()` to return role-specific metrics |
| **ACID Transactions** | Multi-statement operations (booking + payment + notification) execute within `db.transaction()` |

---

## 🚀 Quick Start

### Prerequisites
- **Python 3.9+**
- **MySQL Server 8.0+** running locally or remotely

### 1. Clone & Install

```bash
git clone https://github.com/Shanidtech/NearFix.git
cd NearFix

python -m venv venv
.\venv\Scripts\activate         # Windows
# source venv/bin/activate      # macOS/Linux

pip install -r requirements.txt
```

### 2. Configure Environment

```bash
cp .env.example .env
# Edit .env with your MySQL credentials
```

```env
DB_HOST=localhost
DB_PORT=3306
DB_NAME=nearfix
DB_USER=root
DB_PASSWORD=your_mysql_password
```

### 3. Create the Database

```sql
CREATE DATABASE IF NOT EXISTS nearfix
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;
```

> Tables are created automatically when the application starts.

### 4. Run Tests

```bash
pytest -v
```

### 5. Launch the Application

```bash
streamlit run app.py
```

Open **http://localhost:8501** in your browser.

> **First-Time Setup**: If no administrator account exists, NearFix displays a secure setup screen to create your initial admin credentials. You can also pre-seed credentials using `ADMIN_USERNAME` and `ADMIN_INITIAL_PASSWORD` in your `.env` file.

---

## 🗄️ Database Schema

The application uses **11 InnoDB tables** with strict foreign key constraints:

```mermaid
erDiagram
    users ||--o| customers : "1:1"
    users ||--o| workers : "1:1"
    users ||--o{ notifications : "1:N"
    users ||--o{ complaints : "raised_by"
    customers ||--o{ bookings : "1:N"
    workers ||--o{ bookings : "1:N"
    workers ||--o{ worker_skills : "1:N"
    categories ||--o{ worker_skills : "1:N"
    categories ||--o{ bookings : "RESTRICT"
    bookings ||--o| reviews : "1:1"
    bookings ||--o| payments : "1:1"
    bookings ||--o{ complaints : "1:N"

    users {
        int id PK
        varchar username UK
        varchar password_hash
        varchar role
        varchar created_at
    }

    customers {
        int user_id PK_FK
        varchar name
        varchar phone
        text address
    }

    workers {
        int user_id PK_FK
        varchar name
        int experience_years
        int is_active
        double avg_rating
        int total_jobs
    }

    categories {
        int id PK
        varchar name UK
    }

    bookings {
        int id PK
        int customer_id FK
        int worker_id FK
        int category_id FK
        varchar status
    }

    payments {
        int id PK
        int booking_id FK_UK
        double amount
        varchar method
        varchar status
    }

    reviews {
        int id PK
        int booking_id FK_UK
        int rating
        text review_text
    }
```

> Full schema documentation: [`docs/DATABASE_SCHEMA.md`](docs/DATABASE_SCHEMA.md)

---

## 📁 Project Structure

```
NearFix/
├── app.py                      # Main entrypoint & authentication router
├── database.py                 # MySQL connection layer, DDL & transactions
├── models.py                   # OOP models (User, Admin, Customer, Worker)
├── auth_utils.py               # bcrypt hashing with legacy SHA-256 fallback
├── exceptions.py               # Custom exception hierarchy
├── migrate_sqlite_to_mysql.py  # Standalone SQLite → MySQL migration tool
├── ui_admin.py                 # Admin portal views
├── ui_customer.py              # Customer portal views
├── ui_worker.py                # Worker portal views
├── tests/                      # pytest test suite (23 tests)
│   ├── test_auth.py            # Authentication & hashing
│   ├── test_database.py        # Connectivity & queries
│   ├── test_models.py          # Business logic & lifecycle
│   ├── test_transactions.py    # ACID commit & rollback
│   └── test_migration.py       # Migration verification
├── docs/
│   └── DATABASE_SCHEMA.md      # Detailed table documentation
├── screenshots/                # Application screenshots
├── requirements.txt            # Python dependencies
├── .env.example                # Environment template
├── .gitignore                  # Git exclusion rules
├── LICENSE                     # MIT License
├── CONTRIBUTING.md             # Contribution guidelines
└── README.md
```

---

## 🧪 Testing

The project includes **23 automated tests** covering:

| Category | Tests | Coverage |
|:---------|------:|:---------|
| Authentication | 8 | bcrypt hashing, legacy fallbacks, auto-rehash |
| Database | 5 | Connectivity, schema, queries, settings |
| Models | 5 | Admin/Customer/Worker lifecycle, authorization isolation, FK constraints |
| Transactions | 3 | Commit, rollback on exception, rollback on DB error |
| Migration | 2 | Data integrity, idempotent re-migration |

```bash
# Run with verbose output
pytest -v

# Expected: 23 passed
```

---

## 🔐 Security

- **Password Hashing**: Industry-standard `bcrypt` with automatic salt generation
- **Legacy Support**: Salted SHA-256 and plaintext passwords are verified and auto-upgraded to bcrypt on successful login
- **Timing-Attack Resistant**: Legacy hash comparisons use `hmac.compare_digest`
- **SQL Injection Prevention**: All queries use parameterized statements (`%s` placeholders)
- **Environment Isolation**: Credentials loaded from `.env` (excluded from version control)
- **No Hardcoded Secrets**: Admin account created via secure UI setup or environment variables

---

## 🛣️ Roadmap

- [ ] Payment gateway integration (Razorpay / Stripe)
- [ ] Real-time chat between customers and workers
- [ ] Email/SMS notifications
- [ ] Worker location tracking and proximity search
- [ ] Mobile-responsive PWA wrapper
- [ ] Admin role management and multi-admin support
- [ ] Rate limiting and API endpoint security

---

## Contributing

Contributions are welcome! Please read [`CONTRIBUTING.md`](CONTRIBUTING.md) for development setup, coding standards, and submission guidelines.

---

## License

This project is licensed under the **MIT License** — see the [`LICENSE`](LICENSE) file for details.

---

## 👨‍💻 Developer

**Muhammed Shanid**

[![GitHub](https://img.shields.io/badge/GitHub-Shanidtech-181717?style=flat-square&logo=github)](https://github.com/Shanidtech)

---

## 📌 Topics

`python` · `streamlit` · `mysql` · `pymysql` · `service-booking` · `marketplace` · `oop` · `bcrypt` · `database-migration` · `acid-transactions` · `hyperlocal-services` · `role-based-access`
