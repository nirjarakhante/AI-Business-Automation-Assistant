# AI-Powered Business Automation Assistant

A modular, multi-user **AI-Powered Business Automation Assistant** built with **Python and Streamlit**, featuring an AI chatbot, automated lead capture and management, transactional email notifications, and an interactive admin analytics dashboard. Uses **SQLite for local database storage**, with support for PostgreSQL integration, along with Pandas and Plotly for data analysis and visualization.
---

## Key Features

1. **AI Assistant / Chatbot (`src/chatbot.py`, `src/pages/chatbot_page.py`)**
   - Powered by Groq Chat Completions, configured with `GROQ_API_KEY` and `GROQ_MODEL`.
   - Grounded strictly in verified Codenixia assessment information alongside clearly marked placeholder inquiry tracks.
   - Privacy-first: opt-in-only anonymized conversation logging (default OFF) with PII redaction.
2. **Public Multi-User Student Registration (`src/validation.py`, `src/pages/lead_form_page.py`)**
   - Any visitor on any device can register with strict input validation, unique `LD-YYYYMMDD-XXXXXXXX` Reference IDs, and mandatory privacy consent.
   - Regular visitors only see their own submission confirmation—never other students' records.
3. **Centralized Cloud Database (`src/database.py`)**
   - **Production / Multi-User**: **Supabase PostgreSQL** (`psycopg[binary]`) via `DATABASE_URL` with enforced SSL (`sslmode=require`) and indexed queries.
   - **Local Development / Testing**: **SQLite** (`sqlite3`) when `DATABASE_URL` is unset or `DB_BACKEND=sqlite`.
   - Concurrent registrations never overwrite each other; existing rows are preserved via idempotent schema migrations.
4. **Transactional Email Automation (`src/email_service.py`, `src/lead_manager.py`)**
   - Supports **Resend HTTPS API**, **SendGrid HTTPS API**, and **Gmail/Custom SMTP STARTTLS**.
   - Sends an HTML confirmation email (`"Thank You for Joining Our Course!"`) to the student and a separate alert to `ADMIN_EMAIL`.
   - Zero-data-loss guarantee: records persist to the database *before* email delivery, and failures are reported honestly without leaking credentials.
5. **Authenticated Admin Dashboard (`src/auth.py`, `src/analytics.py`, `src/pages/admin_dashboard_page.py`)**
   - Gated behind salted **PBKDF2-HMAC-SHA256** authentication (`ADMIN_PASSWORD_HASH`) + failed-attempt throttling.
   - Queries live records directly from the centralized database (with manual **Refresh** and optional **30s Auto-Refresh**).
   - Displays Total Registrations, Registered Students, Today's Registrations, Email Delivery Rate, interactive Plotly charts, complete student table, Search + Course + Date + Status filters, **Individual Student Details** view, status/delete lifecycle controls, and CSV export.

---

## Local Setup & Commands

```powershell
python -m venv .venv
.venv\Scripts\pip.exe install -r requirements.txt
copy .env.example .env
.venv\Scripts\python.exe -m src.auth   # Generate ADMIN_PASSWORD_HASH
.venv\Scripts\python.exe -m pytest tests/ -v
.venv\Scripts\streamlit.exe run app.py
```

---

## Production Deployment (Supabase + Transactional Email + Public HTTPS)
See [docs/deployment_guide.md](docs/deployment_guide.md) for complete step-by-step setup on:
- **Supabase PostgreSQL** (`DATABASE_URL`, `DB_BACKEND=postgres`)
- **Resend / SendGrid / Gmail SMTP** (`EMAIL_PROVIDER`, `RESEND_API_KEY` / `SENDGRID_API_KEY` / `SMTP_*`, `EMAIL_FROM`, `ADMIN_EMAIL`)
- **Streamlit Community Cloud** or **Docker (`Dockerfile`)** for public HTTPS hosting.
