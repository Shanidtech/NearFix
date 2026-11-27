# Contributing to NearFix

Thank you for your interest in contributing to NearFix! We welcome community contributions, bug reports, and enhancements.

---

## Development Workflow

1. **Fork and Clone** the repository.
2. **Set up a Virtual Environment**:
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: .\venv\Scripts\activate
   pip install -r requirements.txt
   ```
3. **Configure Environment Variables**:
   Copy `.env.example` to `.env` and fill in your local MySQL credentials:
   ```bash
   cp .env.example .env
   ```
4. **Initialize Database**:
   Verify your MySQL server is running and initialize the database schema:
   ```bash
   python -c "import database as db; db.init_db()"
   ```
5. **Run the Test Suite**:
   Ensure all automated tests pass before committing code:
   ```bash
   pytest -v
   ```
6. **Start the Application**:
   ```bash
   streamlit run app.py
   ```

---

## Coding Standards

- Follow PEP 8 style conventions.
- Maintain atomic ACID transactions for multi-statement database operations using `with db.transaction() as cur:`.
- Use parameterized queries (`%s` / `?`) to prevent SQL injection.
- Keep credentials out of version control — never commit `.env` or sensitive records.
