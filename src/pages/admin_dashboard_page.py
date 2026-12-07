"""PBKDF2-authenticated Admin Dashboard querying live centralized database records."""

from __future__ import annotations

import html
import time
from datetime import date, datetime, timedelta, timezone

import streamlit as st

from src.analytics import (
    build_course_distribution_chart,
    build_daily_trend_chart,
    build_experience_breakdown_chart,
    compute_kpis,
    dataframe_to_csv_bytes,
    filter_leads_df,
    leads_to_dataframe,
)
from src.auth import is_valid_hash_format, verify_password
from src.config import (
    AppSettings,
    INQUIRY_OPTIONS,
    LEAD_STATUSES,
    diagnose_email_config,
)
from src.database import DatabaseRepository
from src.ui_styles import render_footer, render_kpi_card, render_page_header

MAX_FAILED_ATTEMPTS = 5
COOLDOWN_SECONDS = 30

ADMIN_TABLE_COLUMN_LABELS = {
    "lead_id": "Reference ID",
    "full_name": "Student Name",
    "email": "Email Address",
    "phone": "Phone Number",
    "interested_course": "Selected Course",
    "created_at": "Registration Date (UTC)",
    "status": "Registration Status",
    "student_email_status": "Student Email Status",
    "admin_email_status": "Admin Email Status",
}


def _render_login_gate(settings: AppSettings) -> bool:
    """Authenticate admin using salted PBKDF2-SHA256 hash; never plaintext."""
    if st.session_state.get("admin_authenticated"):
        return True

    if not settings.admin_auth_configured or not is_valid_hash_format(
        settings.admin_password_hash
    ):
        st.error(
            "**Admin Authentication Is Not Configured.** "
            "For security, plaintext passwords are never accepted or hardcoded."
        )
        st.code(
            "# Generate a salted PBKDF2-SHA256 hash in your terminal:\n"
            "python -m src.auth\n\n"
            "# Then paste the generated ADMIN_PASSWORD_HASH=... line into .env or Streamlit Secrets.",
            language="bash",
        )
        return False

    locked_until = st.session_state.get("admin_locked_until", 0.0)
    remaining = int(locked_until - time.time())
    if remaining > 0:
        st.error(f"Too many failed login attempts. Please wait {remaining} seconds before retrying.")
        return False

    col_left, col_mid, col_right = st.columns([1, 1.6, 1])
    with col_mid:
        with st.form("admin_login_form"):
            st.markdown("#### 🔐 Admin Sign In")
            st.caption(
                "Only authenticated admins can view student registrations. "
                "Verified against salted PBKDF2-HMAC-SHA256 hash."
            )
            password_input = st.text_input("Admin Password", type="password")
            submit_login = st.form_submit_button(
                "Unlock Dashboard", type="primary", use_container_width=True
            )

        if submit_login:
            if verify_password(password_input, settings.admin_password_hash):
                st.session_state["admin_authenticated"] = True
                st.session_state["admin_failed_attempts"] = 0
                st.rerun()
            else:
                attempts = st.session_state.get("admin_failed_attempts", 0) + 1
                st.session_state["admin_failed_attempts"] = attempts
                if attempts >= MAX_FAILED_ATTEMPTS:
                    st.session_state["admin_locked_until"] = time.time() + COOLDOWN_SECONDS
                    st.session_state["admin_failed_attempts"] = 0
                    st.error(
                        f"Incorrect password. Login locked for {COOLDOWN_SECONDS} seconds."
                    )
                else:
                    st.error(
                        f"Incorrect password. ({MAX_FAILED_ATTEMPTS - attempts} attempts remaining)"
                    )
    return False


def _resolve_date_bounds(date_preset: str) -> tuple[date | None, date | None]:
    """Convert preset registration date selector into (date_from, date_to)."""
    today = datetime.now(timezone.utc).date()
    if date_preset == "Today":
        return today, today
    if date_preset == "Last 7 Days":
        return today - timedelta(days=6), today
    if date_preset == "Last 30 Days":
        return today - timedelta(days=29), today
    return None, None


def _render_individual_student_details(row: dict) -> None:
    """Render a detailed, HTML-escaped card for a single selected student registration."""
    st.markdown(
        f"""
        <div class="saas-card" style="margin: 0.75rem 0 1.25rem 0;">
            <div style="display:flex; flex-wrap:wrap; justify-content:space-between; align-items:center; gap:0.5rem; margin-bottom:0.8rem;">
                <div>
                    <span class="saas-pill" style="margin-bottom:0.25rem;">Reference ID: {html.escape(str(row.get('lead_id', '')))}</span>
                    <h3 style="margin:0.2rem 0 0 0;">{html.escape(str(row.get('full_name', '')))}</h3>
                </div>
                <span class="saas-badge-verified">Status: {html.escape(str(row.get('status', 'New')))}</span>
            </div>
            <div style="display:grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 0.7rem; font-size:0.9rem; color:#334155;">
                <div><strong>Email:</strong> {html.escape(str(row.get('email', '')))}</div>
                <div><strong>Phone:</strong> {html.escape(str(row.get('phone', 'N/A')))}</div>
                <div><strong>Selected Course:</strong> {html.escape(str(row.get('interested_course', '')))}</div>
                <div><strong>Experience Level:</strong> {html.escape(str(row.get('experience_level', '')))}</div>
                <div><strong>Registered (UTC):</strong> {html.escape(str(row.get('created_at', '')))}</div>
                <div><strong>Last Updated (UTC):</strong> {html.escape(str(row.get('updated_at', '')))}</div>
                <div><strong>Student Email:</strong> {html.escape(str(row.get('student_email_status', '')))}</div>
                <div><strong>Admin Email:</strong> {html.escape(str(row.get('admin_email_status', '')))}</div>
                <div><strong>Consent Given:</strong> {html.escape(str(row.get('consent_given', True)))} ({html.escape(str(row.get('consent_timestamp', '')))})</div>
            </div>
            <div style="margin-top:0.9rem; padding:0.9rem 1rem; background:#F5FAFF; border:1px solid #DBEAFE; border-radius:10px;">
                <div style="font-size:0.75rem; font-weight:700; color:#2563EB; text-transform:uppercase; margin-bottom:0.3rem;">Student Message</div>
                <div style="font-size:0.9rem; color:#0F172A; white-space:pre-wrap;">{html.escape(str(row.get('message', '')))}</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if row.get("email_error"):
        st.caption(f"Last email diagnostic: {row['email_error']}")


def _render_dashboard_body(repository: DatabaseRepository) -> None:
    """Query live records directly from the database and render KPIs, charts, table & details."""
    leads = repository.list_leads()
    df = leads_to_dataframe(leads)
    kpis = compute_kpis(df)
    chat_opt_in_count = repository.count_chat_logs()
    last_polled = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    st.caption(f"Live database query executed at `{last_polled}` · Source: `{repository.backend_label}`")

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        render_kpi_card(
            "Total Registrations",
            kpis["total_registrations"],
            "Fetched live from database",
        )
    with k2:
        render_kpi_card(
            "Registered Students",
            kpis["unique_students"],
            f"Unique emails ({chat_opt_in_count} opt-in chats)",
        )
    with k3:
        render_kpi_card(
            "Today's Registrations",
            kpis["todays_leads"],
            "UTC date submissions",
        )
    with k4:
        render_kpi_card(
            "Email Delivery Rate",
            kpis["email_success_rate"],
            f"{kpis['sent_count']} of {kpis['total_registrations']} confirmed",
        )

    st.markdown("<div style='height: 1rem;'></div>", unsafe_allow_html=True)

    if df.empty:
        st.info(
            "No student registrations found in the database yet. Submit a registration on the "
            "**Lead Registration** page to see live records here—no dummy data is injected."
        )
        return

    chart_c1, chart_c2 = st.columns(2)
    with chart_c1:
        st.plotly_chart(build_course_distribution_chart(df), use_container_width=True)
    with chart_c2:
        st.plotly_chart(build_daily_trend_chart(df), use_container_width=True)

    st.plotly_chart(build_experience_breakdown_chart(df), use_container_width=True)

    st.markdown("### Registered Students Database (Latest First)")
    f1, f2, f3, f4, f5 = st.columns([1.8, 1.3, 1.1, 1.0, 1.0])
    with f1:
        search_text = st.text_input(
            "Search Student / Email / Ref ID",
            placeholder="Search by student name, email, or Reference ID...",
        )
    with f2:
        course_options = [
            "All",
            *sorted(set(INQUIRY_OPTIONS) | set(df["interested_course"].dropna().unique())),
        ]
        course_filter = st.selectbox("Filter by Course", course_options)
    with f3:
        date_preset = st.selectbox(
            "Registration Date",
            ["All Dates", "Today", "Last 7 Days", "Last 30 Days", "Custom Range"],
        )
    with f4:
        status_filter = st.selectbox("Registration Status", ["All", *LEAD_STATUSES])
    with f5:
        email_filter = st.selectbox(
            "Email Status",
            ["All", "sent", "partial", "not_configured", "failed", "pending"],
        )

    date_from, date_to = _resolve_date_bounds(date_preset)
    if date_preset == "Custom Range":
        d_col1, d_col2, _ = st.columns([1, 1, 2])
        valid_dates = df["created_dt"].dropna().dt.date
        min_date = valid_dates.min() if not valid_dates.empty else datetime.now(timezone.utc).date()
        max_date = valid_dates.max() if not valid_dates.empty else datetime.now(timezone.utc).date()
        with d_col1:
            date_from = st.date_input("From Date (UTC)", value=min_date)
        with d_col2:
            date_to = st.date_input("To Date (UTC)", value=max_date)

    filtered_df = filter_leads_df(
        df,
        search_text=search_text,
        course_filter=course_filter,
        status_filter=status_filter,
        email_status_filter=email_filter,
        date_from=date_from,
        date_to=date_to,
    )

    exp_left, exp_right = st.columns([3, 1])
    with exp_left:
        st.caption(
            f"Showing **{len(filtered_df)}** of **{len(df)}** total registrations "
            f"(**{kpis['unique_students']}** unique students)."
        )
    with exp_right:
        st.download_button(
            label="⬇️ Export Filtered CSV",
            data=dataframe_to_csv_bytes(filtered_df),
            file_name="codenixia_registered_students.csv",
            mime="text/csv",
            type="primary",
            use_container_width=True,
        )

    table_cols = [c for c in ADMIN_TABLE_COLUMN_LABELS if c in filtered_df.columns]
    table_df = filtered_df[table_cols].rename(columns=ADMIN_TABLE_COLUMN_LABELS)
    st.dataframe(table_df, use_container_width=True, hide_index=True)

    if not filtered_df.empty:
        st.markdown("### Individual Student Details & Lifecycle Actions")
        selected_lead_id = st.selectbox(
            "Select Registration Reference ID",
            options=filtered_df["lead_id"].tolist(),
        )
        selected_row = filtered_df[filtered_df["lead_id"] == selected_lead_id].iloc[0].to_dict()
        _render_individual_student_details(selected_row)

        act_c1, act_c2, act_c3 = st.columns([1.4, 1.0, 1.2])
        with act_c1:
            current_idx = (
                LEAD_STATUSES.index(selected_row["status"])
                if selected_row["status"] in LEAD_STATUSES
                else 0
            )
            new_status = st.selectbox(
                "Update Registration Status",
                options=LEAD_STATUSES,
                index=current_idx,
            )
        with act_c2:
            st.markdown("<div style='height: 1.7rem;'></div>", unsafe_allow_html=True)
            if st.button("💾 Save Status", type="primary", use_container_width=True):
                if repository.update_lead_status(selected_lead_id, new_status):
                    st.success(f"Updated {selected_lead_id} status to {new_status}.")
                    st.rerun()
        with act_c3:
            st.markdown("<div style='height: 1.7rem;'></div>", unsafe_allow_html=True)
            confirm_delete = st.checkbox(
                "Confirm permanent delete",
                key=f"confirm_del_{selected_lead_id}",
            )
            if st.button("🗑️ Delete Record", type="secondary", use_container_width=True):
                if not confirm_delete:
                    st.warning("Check 'Confirm permanent delete' first.")
                elif repository.delete_lead(selected_lead_id):
                    st.success(f"Permanently deleted {selected_lead_id}.")
                    st.rerun()


@st.fragment(run_every=30)
def _render_auto_refresh_fragment(repository: DatabaseRepository) -> None:
    """Periodically poll live database records every 30s when auto-refresh is enabled."""
    _render_dashboard_body(repository)


def render_admin_dashboard_page(
    settings: AppSettings,
    repository: DatabaseRepository,
) -> None:
    """Render the authenticated Admin Dashboard fetching live database records."""
    render_page_header(
        "Admin Analytics & Student Database",
        "Registered Students Dashboard",
        "Authenticated admin view connected directly to the database with live search, filters, individual student details, and CSV export.",
    )

    if not _render_login_gate(settings):
        render_footer()
        return

    db_ok, db_msg = repository.health_check()
    email_diag = diagnose_email_config()

    top_left, top_mid, top_auto, top_right = st.columns([2.2, 0.7, 0.9, 0.7])
    with top_left:
        if repository.is_production_persistent:
            st.success(
                f"☁️ **Database:** {db_msg} · **Email:** `{email_diag['active_provider']}`"
            )
        else:
            st.warning(
                f"💻 **Database:** {db_msg}. Local SQLite is NOT suitable for multi-user cloud production—"
                f"set `DATABASE_URL` to Supabase PostgreSQL. · **Email:** `{email_diag['active_provider']}`"
            )
        if not db_ok:
            st.error("Database health check failed. Verify connection credentials.")
            render_footer()
            return
    with top_mid:
        if st.button("🔄 Refresh", type="secondary", use_container_width=True):
            st.rerun()
    with top_auto:
        auto_refresh = st.checkbox("Live 30s", value=False, key="admin_auto_refresh")
    with top_right:
        if st.button("🚪 Sign Out", type="secondary", use_container_width=True):
            st.session_state["admin_authenticated"] = False
            st.rerun()

    if auto_refresh:
        _render_auto_refresh_fragment(repository)
    else:
        _render_dashboard_body(repository)

    render_footer()
