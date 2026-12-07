# System Architecture & Data Flow

## High-Level Architecture Diagram

```mermaid
flowchart LR
    User["Visitor / Student / Client"] --> UI["Streamlit SaaS Web App (app.py)"]

    subgraph Pages["Application Pages (src/pages)"]
        Home["Home Page"]
        Chat["AI Chatbot Page"]
        LeadForm["Lead Registration Form"]
        Admin["Admin Dashboard"]
    end

    UI --> Home
    UI --> Chat
    UI --> LeadForm
    UI --> Admin

    Chat -->|"Groq Chat Completions + Grounded KB"| Groq["Groq API"]
    Chat -->|"Opt-in Anonymized Logs (PII Redacted)"| DB["DatabaseRepository (src/database.py)"]

    LeadForm -->|"Input & Privacy Consent Check"| Validator["Validation Module (src/validation.py)"]
    Validator -->|"Valid Payload"| Workflow["Lead Workflow (src/lead_manager.py)"]
    Workflow -->|"1. Persist Lead First (Zero Data Loss)"| DB
    Workflow -->|"2. Trigger Automated Email Alert"| Email["SMTP Service (src/email_service.py)"]
    Email -->|"STARTTLS Alert"| Inbox["Admin Email Inbox"]
    Workflow -->|"3. Update email_status"| DB

    DB -->|"Production / Cloud (DATABASE_URL)"| Supabase[("Supabase PostgreSQL")]
    DB -->|"Local Dev / pytest"| SQLite[("Local SQLite")]

    Admin -->|"Salted PBKDF2-SHA256 Auth"| Auth["Auth Module (src/auth.py)"]
    Admin -->|"KPIs, Charts & CSV Export"| Analytics["Analytics (Pandas + Plotly)"]
    Analytics --> DB
```

## Module Responsibilities

| Module | Purpose |
|---|---|
| `app.py` | Streamlit entry point, custom sidebar navigation, and page router. |
| `src/config.py` | Loads `.env` / `st.secrets`, defines Sky-Blue theme tokens, and separates verified Codenixia PDF facts from labeled placeholders. |
| `src/auth.py` | Salted PBKDF2-HMAC-SHA256 password hashing & constant-time verification (`hmac.compare_digest`). |
| `src/database.py` | Dual-backend repository (`Supabase PostgreSQL` primary for cloud, `SQLite` for local dev/testing) using parameterized queries. |
| `src/validation.py` | Sanitizes inputs, validates formats/bounds, and enforces explicit privacy consent before submission. |
| `src/chatbot.py` | Calls Groq Chat Completions with a grounded system instruction and recent local conversation history. |
| `src/email_service.py` | Sends STARTTLS HTML lead notifications via `smtplib` and returns honest delivery statuses (`sent`, `not_configured`, `failed`). |
| `src/lead_manager.py` | Orchestrates Validate + Consent → DB Insert → Email Notification → Status Update → Honest User Confirmation. |
| `src/analytics.py` | Computes real KPIs, multi-facet Pandas filtering, CSV serialization, and Sky-Blue Plotly figures. |
| `src/ui_styles.py` | Implements the custom White + Sky Blue SaaS design system. |

## Database Schema

### `leads` Table
- `id`: Auto-increment primary key (`SERIAL` in PostgreSQL / `INTEGER AUTOINCREMENT` in SQLite)
- `lead_id`: Unique reference ID (`LD-YYYYMMDD-XXXXXX`)
- `full_name`, `email`, `phone`, `interested_course`, `experience_level`, `message`
- `status`: Lifecycle stage (`New`, `Contacted`, `Qualified`, `Enrolled`, `Archived`)
- `email_status`: Automation state (`pending`, `sent`, `not_configured`, `failed`)
- `email_error`: Diagnostic message if SMTP failed
- `consent_given`, `consent_timestamp`: Explicit privacy consent audit fields
- `created_at`, `updated_at`: UTC ISO-8601 timestamps

### `chat_logs` Table (Opt-In Only)
- `id`, `session_id` (anonymized random token), `user_query` (PII redacted), `assistant_reply` (PII redacted), `model_used`, `consent_given`, `created_at`
