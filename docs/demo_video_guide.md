# 5–7 Minute Demo Video & Technical Interview Guide

Use this structured script to record your **5–7 minute assessment demo video** and prepare for the **technical interview round**.

---

## Recording Checklist Before You Hit Record
- Browser open to the live deployed Streamlit URL (or `http://localhost:8501`).
- `.env` / Streamlit Secrets configured with `GROQ_API_KEY`, `GROQ_MODEL`, `DATABASE_URL` (Supabase), `ADMIN_PASSWORD_HASH`, and `SMTP_*`.
- Admin inbox open in another tab to show the real incoming email alert.
- Supabase Table Editor open in a third tab to prove cloud database persistence.

---

## Minute-by-Minute Script (Target: ~6 Minutes)

### 0:00 – 0:45 | Introduction & Problem Overview
- Introduce yourself and the project: **AI-Powered Business Automation Assistant** built for the **Codenixia Round-1 Practical Assessment**.
- State the 6 mandatory modules briefly: AI Chatbot, Lead Capture, Cloud Storage (Supabase PostgreSQL + SQLite dev), Email Automation Workflow, Authenticated Admin Dashboard, and Live Cloud Deployment.

### 0:45 – 1:45 | Home Page & System Architecture
- Walk through the **Home Page** (White + Sky Blue SaaS layout, Hero CTAs, Feature Cards, and clearly separated Verified Codenixia info vs. Placeholder inquiry tracks).
- Briefly show the architecture diagram (`docs/architecture.md`) explaining how `app.py` routes to modular services under `src/`.

### 1:45 – 3:00 | Live Demo: Groq AI Chatbot
- Click **Start Chatting** to open the **AI Chatbot** page.
- Point out the Privacy Notice and opt-in logging toggle (default OFF).
- Click a suggested question (e.g., *"What is the Codenixia AI / LLM / Automation Internship Program?"*) and also ask a follow-up question to demonstrate local multi-turn context.
- Ask about fees/schedules to show how the grounded prompt refuses to hallucinate and directs users to Lead Registration.

### 3:00 – 4:30 | Live Demo: Lead Registration & Automation Workflow
- Navigate to **Lead Registration**.
- Briefly trigger a validation error (e.g., unchecked privacy consent or invalid email) to show input + consent enforcement.
- Fill in valid details, check the Privacy Consent box, and click **Submit Registration**.
- Highlight:
  1. Unique `LD-YYYYMMDD-XXXXXX` reference ID.
  2. Database-first persistence in **Supabase PostgreSQL** (switch to Supabase tab and refresh `leads` table).
  3. Automatic **SMTP STARTTLS** email notification (switch to admin inbox tab to show the formatted HTML alert).
  4. Explain fault tolerance: *"If SMTP fails, the lead is still safely stored and `email_status` records `failed` instead of faking success."*

### 4:30 – 5:45 | Live Demo: Authenticated Admin Dashboard
- Open **Admin Dashboard** and sign in (explain that passwords are verified via salted **PBKDF2-HMAC-SHA256** hashes, never plaintext).
- Show the Storage Engine status badge (`Supabase PostgreSQL`), KPI cards, and interactive Plotly charts.
- Demonstrate search, multi-facet filtering, updating lead status (`New` → `Contacted`), and **Export Filtered CSV**.

### 5:45 – 6:30 | Code Structure, Testing & Wrap-Up
- Briefly show the clean modular layout (`src/`), `pytest` suite (`tests/`), and how secrets are isolated from Git.
- Thank the Codenixia review team and share your GitHub & live app links.

---

## Likely Technical Interview Questions & Crisp Answers
1. **How does the chatbot retain recent conversation context?**
   - Groq Chat Completions receives the verified knowledge instructions and recent chat turns with each request.
2. **Why Supabase PostgreSQL in production instead of SQLite?**
   - Cloud hosts like Streamlit Community Cloud use ephemeral containers that reset local files on reboot/redeploy. Supabase PostgreSQL provides durable ACID cloud persistence, while SQLite keeps local development and `pytest` runs fast and zero-config.
3. **How do you prevent lead data loss if SMTP goes down?**
   - `src/lead_manager.py` commits the validated record to the database *before* calling `send_lead_notification()`. SMTP exceptions are caught in `src/email_service.py` and persisted in `email_status` / `email_error`.
4. **How are admin passwords and user privacy protected?**
   - Passwords are stored only as salted PBKDF2-SHA256 hashes (600,000 iterations) verified in constant time with `hmac.compare_digest`, plus a 5-attempt lockout. Lead forms require explicit unchecked-by-default privacy consent, chat logging is opt-in with PII redaction, and Admins can permanently delete leads.
