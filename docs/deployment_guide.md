# Production Deployment Guide: Supabase + Transactional Email + Public HTTPS

This guide takes the project from a local single-user setup to a **multi-user public HTTPS website** backed by **Supabase PostgreSQL** and **production transactional email**.

Configure the chatbot with `GROQ_API_KEY` and `GROQ_MODEL` in `.env` locally or Streamlit Secrets in production. The model defaults to `llama-3.3-70b-versatile`.

---

## Step 1: Set Up Centralized Database (Supabase PostgreSQL)
Local SQLite (`data/leads.db`) only lives on one container and resets on cloud rebuilds. For a public multi-user website:
1. Create a free project at [supabase.com](https://supabase.com).
2. Click **Connect** (or **Project Settings → Database**) and select **Transaction / Session Pooler** (IPv4-compatible for Streamlit Cloud, Render, and Railway).
3. Copy the PostgreSQL URI:
   ```text
   postgresql://postgres.<project-ref>:<db-password>@aws-0-<region>.pooler.supabase.com:6543/postgres?sslmode=require
   ```
4. Set `DATABASE_URL` and `DB_BACKEND=postgres`. The app automatically initializes `leads`, `chat_logs`, and indexes on startup.

---

## Step 2: Configure Production Transactional Email
Choose one of the three supported transports:

### Option A (Recommended for Production): Resend HTTPS API
- Why: Works reliably on all cloud hosts (no blocked SMTP port 587) with proper SPF/DKIM sender verification.
1. Sign up at [resend.com](https://resend.com) and verify your sender domain (under **Domains**).
2. Generate an API key (`re_...`).
3. Set:
   ```text
   EMAIL_PROVIDER=resend
   RESEND_API_KEY=re_xxxxxxxxx
   EMAIL_FROM=Codenixia Academy <noreply@yourdomain.com>
   ADMIN_EMAIL=your-admin@yourdomain.com
   ```

### Option B: SendGrid HTTPS API
1. Verify your Single Sender or Domain in SendGrid.
2. Set `EMAIL_PROVIDER=sendgrid`, `SENDGRID_API_KEY`, `EMAIL_FROM`, and `ADMIN_EMAIL`.

### Option C: Gmail SMTP STARTTLS (`smtp.gmail.com:587`)
1. Enable 2-Step Verification on your Google Account and generate a 16-character **App Password**.
2. Set `EMAIL_PROVIDER=smtp`, `SMTP_HOST=smtp.gmail.com`, `SMTP_PORT=587`, `SMTP_USER`, `SMTP_PASSWORD`, and `ADMIN_EMAIL`.

---

## Step 3: Generate Your Salted Admin Password Hash
Run locally (never store plaintext passwords):
```powershell
.venv\Scripts\python.exe -m src.auth
```
Copy the generated `ADMIN_PASSWORD_HASH=pbkdf2_sha256$600000$...` string.

---

## Step 4: Deploy to a Public HTTPS URL

### Option 1: Streamlit Community Cloud (Fastest)
1. Push your repo to GitHub (`git status` must NOT show `.env`, `data/`, or `.venv/`).
2. Go to [share.streamlit.io](https://share.streamlit.io) → **New app** → choose your repo, `main`, `app.py`, and **Python 3.11+**.
3. Open **App Settings → Secrets** and paste your values from `.streamlit/secrets.toml.example`.
4. Click **Deploy** — Streamlit provides a public `https://<your-app>.streamlit.app` URL.

### Option 2: Render / Railway / Cloud Run (Using `Dockerfile`)
1. Connect the GitHub repo as a Docker Web Service (`Dockerfile` exposes port `8501`).
2. Add the same environment variables (`GROQ_API_KEY`, `GROQ_MODEL`, `DATABASE_URL`, `DB_BACKEND=postgres`, `ADMIN_PASSWORD_HASH`, `EMAIL_PROVIDER`, `RESEND_API_KEY`/`SMTP_*`, `EMAIL_FROM`, `ADMIN_EMAIL`).
3. Deploy to receive a managed public `https://...` URL.

---

## Step 5: Post-Deployment Verification Checklist
1. Open the public HTTPS URL from a separate browser/phone.
2. Submit a test student registration with a real email address.
3. Confirm:
   - Reference ID is displayed immediately.
   - Student receives `"Thank You for Joining Our Course!"`.
   - Admin receives the registration alert at `ADMIN_EMAIL`.
   - New record appears in Supabase Table Editor (`leads` table) AND in the website's **Admin Dashboard** (after signing in with your Admin password).
4. Confirm an unauthenticated visitor opening **Admin Dashboard** only sees the login screen and cannot view any student records.
