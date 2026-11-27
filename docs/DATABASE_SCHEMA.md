# NearFix Database Documentation

The NearFix database is built on **MySQL 8.0+** using the `InnoDB` storage engine with `utf8mb4` encoding to ensure ACID transactions and referential integrity.

---

## 1. Connection Architecture

The application connects using **PyMySQL** via environment variables loaded from `.env`:

| Variable | Description | Default |
| :--- | :--- | :--- |
| `DB_HOST` | Database host address | `localhost` |
| `DB_PORT` | MySQL connection port | `3306` |
| `DB_NAME` | Dedicated project database | `nearfix` |
| `DB_USER` | MySQL user account | `root` |
| `DB_PASSWORD` | User password | *(empty)* |

---

## 2. Relational Schema & Tables

### `users`
Core authentication table representing base system accounts.
- `id` (INT, AUTO_INCREMENT, PRIMARY KEY)
- `username` (VARCHAR(191), UNIQUE, NOT NULL)
- `password_hash` (VARCHAR(255), NOT NULL) - bcrypt (`$2b$...`) with legacy SHA-256 fallback
- `role` (VARCHAR(50), NOT NULL) - `'admin'`, `'customer'`, or `'worker'`
- `created_at` (VARCHAR(50), NOT NULL) - ISO 8601 timestamp

### `customers`
Profiles for user accounts with the `'customer'` role.
- `user_id` (INT, PRIMARY KEY, FK -> `users(id)` ON DELETE CASCADE)
- `name` (VARCHAR(255), NOT NULL)
- `phone` (VARCHAR(50))
- `address` (TEXT)

### `workers`
Profiles for skilled service providers with the `'worker'` role.
- `user_id` (INT, PRIMARY KEY, FK -> `users(id)` ON DELETE CASCADE)
- `name` (VARCHAR(255), NOT NULL)
- `phone` (VARCHAR(50))
- `address` (TEXT)
- `experience_years` (INT, DEFAULT 0)
- `is_active` (INT, DEFAULT 1) - Availability toggle for booking requests
- `avg_rating` (DOUBLE, DEFAULT 0.0) - Dynamically aggregated worker score
- `total_jobs` (INT, DEFAULT 0) - Completed job counter

### `categories`
Master service category catalog (e.g., Electrician, Plumber).
- `id` (INT, AUTO_INCREMENT, PRIMARY KEY)
- `name` (VARCHAR(191), UNIQUE, NOT NULL)

### `worker_skills`
Many-to-many relationship mapping workers to categories with pricing.
- `id` (INT, AUTO_INCREMENT, PRIMARY KEY)
- `worker_id` (INT, FK -> `workers(user_id)` ON DELETE CASCADE)
- `category_id` (INT, FK -> `categories(id)` ON DELETE RESTRICT)
- `charge` (DOUBLE, NOT NULL) - Service rate in INR (₹)
- `UNIQUE KEY uk_worker_category (worker_id, category_id)`

### `bookings`
Service appointment orders and lifecycle tracking.
- `id` (INT, AUTO_INCREMENT, PRIMARY KEY)
- `customer_id` (INT, FK -> `customers(user_id)` ON DELETE CASCADE)
- `worker_id` (INT, FK -> `workers(user_id)` ON DELETE CASCADE)
- `category_id` (INT, FK -> `categories(id)` ON DELETE RESTRICT)
- `booking_date` (VARCHAR(50), NOT NULL) - YYYY-MM-DD
- `booking_time` (VARCHAR(50), NOT NULL) - HH:MM
- `status` (VARCHAR(50), DEFAULT `'Pending'`) - `'Pending'`, `'Accepted'`, `'Rejected'`, `'Completed'`, `'Cancelled'`, `'Reviewed'`
- `created_at` (VARCHAR(50), NOT NULL)

### `reviews`
Post-completion customer feedback and 1-5 star ratings.
- `id` (INT, AUTO_INCREMENT, PRIMARY KEY)
- `booking_id` (INT, UNIQUE, FK -> `bookings(id)` ON DELETE CASCADE)
- `customer_id` (INT)
- `worker_id` (INT)
- `rating` (INT, NOT NULL) - 1 to 5
- `review_text` (TEXT)
- `created_at` (VARCHAR(50), NOT NULL)

### `payments`
Recorded settlement records for completed and pending jobs.
- `id` (INT, AUTO_INCREMENT, PRIMARY KEY)
- `booking_id` (INT, UNIQUE, FK -> `bookings(id)` ON DELETE CASCADE)
- `amount` (DOUBLE, NOT NULL)
- `method` (VARCHAR(50), DEFAULT `'Cash'`) - `'Cash'`, `'UPI'`, `'Bank Transfer'`
- `status` (VARCHAR(50), DEFAULT `'Pending'`) - `'Pending'`, `'Completed'`

### `complaints`
Dispute and issue resolution tracking.
- `id` (INT, AUTO_INCREMENT, PRIMARY KEY)
- `booking_id` (INT, FK -> `bookings(id)` ON DELETE CASCADE)
- `raised_by` (INT, FK -> `users(id)` ON DELETE CASCADE)
- `description` (TEXT)
- `status` (VARCHAR(50), DEFAULT `'Open'`) - `'Open'`, `'Resolved'`
- `created_at` (VARCHAR(50), NOT NULL)

### `notifications`
System and in-app status notifications for users.
- `id` (INT, AUTO_INCREMENT, PRIMARY KEY)
- `user_id` (INT, FK -> `users(id)` ON DELETE CASCADE)
- `message` (TEXT)
- `is_read` (INT, DEFAULT 0)
- `created_at` (VARCHAR(50), NOT NULL)

### `settings`
Key-value application configuration parameters.
- `key` (VARCHAR(191), PRIMARY KEY)
- `value` (TEXT)

---

## 3. Migration and Integrity Verification

A migration script (`migrate_sqlite_to_mysql.py`) is provided:

```bash
# Verify row counts between SQLite source and MySQL target
python migrate_sqlite_to_mysql.py --verify

# Execute idempotent migration
python migrate_sqlite_to_mysql.py
```
