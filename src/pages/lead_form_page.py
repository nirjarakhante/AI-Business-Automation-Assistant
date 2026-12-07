"""Lead Registration page implementing the validated DB + Gmail SMTP automation workflow."""

from __future__ import annotations

import html

import streamlit as st

from src.config import AppSettings, EXPERIENCE_LEVELS, INQUIRY_OPTIONS, diagnose_email_config
from src.database import DatabaseRepository
from src.lead_manager import process_lead_submission
from src.ui_styles import render_footer, render_page_header


def render_lead_form_page(
    settings: AppSettings,
    repository: DatabaseRepository,
) -> None:
    """Render the student registration form with privacy consent and email status feedback."""
    render_page_header(
        "Automated Course Registration Workflow",
        "Register for Your Program",
        "Submit your details below. Validated registrations are stored permanently in our centralized database and trigger automatic confirmation & admin notification emails.",
    )

    if settings.active_email_provider == "none":
        st.info(
            "**Email Configuration Note:** No transactional email provider (`RESEND_API_KEY`, "
            "`SENDGRID_API_KEY`, or Gmail `SMTP_*`) is currently configured. Your registration will "
            f"still be safely saved to **{repository.backend_label}**, and email status will be reported honestly."
        )

    left_col, right_col = st.columns([2.1, 1.1], gap="large")

    with left_col:
        with st.form("lead_registration_form", clear_on_submit=False):
            st.markdown("#### Student & Registration Details")
            c1, c2 = st.columns(2)
            with c1:
                full_name = st.text_input(
                    "Full Name *",
                    placeholder="e.g., Aarav Sharma",
                    max_chars=100,
                )
                phone = st.text_input(
                    "Phone Number *",
                    placeholder="e.g., +91 98765 43210",
                    max_chars=25,
                )
            with c2:
                email = st.text_input(
                    "Email Address *",
                    placeholder="e.g., aarav@example.com",
                    max_chars=150,
                )
                experience_level = st.selectbox(
                    "Experience Level *",
                    options=EXPERIENCE_LEVELS,
                )

            interested_course = st.selectbox(
                "Selected Course / Program *",
                options=INQUIRY_OPTIONS,
            )

            message = st.text_area(
                "Your Message / Questions *",
                placeholder="Tell us about your learning goals, questions, or background...",
                height=120,
                max_chars=1500,
            )

            with st.expander("Privacy Notice & Data Handling Policy"):
                st.markdown(
                    f"""
                    - **What we collect:** Your name, email, phone number, selected course, experience level, and message.
                    - **Purpose:** Used strictly to confirm your registration via email, notify our team, and manage course inquiries.
                    - **Storage:** Stored securely in **{repository.backend_label}** with your explicit consent timestamp.
                    - **Your Rights:** You may request deletion of your registration record at any time via the Admin Dashboard.
                    """
                )

            consent_given = st.checkbox(
                "I have read the Privacy Notice and consent to storing my submitted details for registration follow-up and confirmation emails. *",
                value=False,
            )

            submitted = st.form_submit_button(
                "🚀 Submit Registration",
                type="primary",
                use_container_width=True,
            )

        if submitted:
            with st.spinner("Validating registration, saving to database, and sending emails..."):
                result = process_lead_submission(
                    full_name=full_name,
                    email=email,
                    phone=phone,
                    interested_course=interested_course,
                    experience_level=experience_level,
                    message=message,
                    consent_given=consent_given,
                    repository=repository,
                    settings=settings,
                )
            st.session_state["last_registration_result"] = result

        last_result = st.session_state.get("last_registration_result")
        if last_result is not None:
            if not last_result.success:
                st.error("Please fix the following before submitting:")
                for err in last_result.errors:
                    st.markdown(f"- {err}")
            else:
                st.success(
                    f"**Registration Confirmed!** Your unique Lead Reference ID is **`{last_result.lead_id}`**."
                )

                rec = last_result.stored_record or {}
                st.markdown(
                    f"""
                    <div class="saas-banner">
                        <strong>Registration Summary</strong><br/>
                        <strong>Student:</strong> {html.escape(str(rec.get('full_name', full_name)))} &middot;
                        <strong>Email:</strong> {html.escape(str(rec.get('email', email)))}<br/>
                        <strong>Course:</strong> {html.escape(str(rec.get('interested_course', interested_course)))}<br/>
                        <strong>Reference ID:</strong> <code>{html.escape(str(last_result.lead_id))}</code>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

                if last_result.email_result is not None:
                    er = last_result.email_result
                    if er.student_status == "sent":
                        st.success(f"✉️ **Student Confirmation Email:** {er.student_summary}")
                    elif er.student_status == "not_configured":
                        st.warning(f"ℹ️ **Student Confirmation Email:** {er.student_summary}")
                    else:
                        st.error(
                            f"⚠️ **Student Confirmation Email Failed:** {er.student_summary} "
                            "(Your registration remains safely saved in the database.)"
                        )

                    if er.admin_status == "sent":
                        st.success(f"📩 **Admin Notification:** {er.admin_summary}")
                    elif er.admin_status == "not_configured":
                        st.info(f"ℹ️ **Admin Notification:** {er.admin_summary}")
                    else:
                        st.warning(f"⚠️ **Admin Notification Failed:** {er.admin_summary}")

                    if er.error_detail:
                        st.caption(f"Email diagnostic detail: {er.error_detail}")

                if st.button(
                    "📊 View in Admin Dashboard",
                    key="goto_admin_dashboard_btn",
                    type="secondary",
                ):
                    st.session_state.pop("last_registration_result", None)
                    st.session_state["active_page"] = "Admin Dashboard"
                    st.rerun()

    with right_col:
        st.markdown(
            """
            <div class="saas-card" style="height: auto;">
                <div class="saas-icon-box">⚙️</div>
                <h3>Automation Workflow</h3>
                <p style="margin-bottom: 0.7rem;">Every registration runs five verified steps:</p>
                <ol style="padding-left: 1.15rem; margin: 0; color: #475569; font-size: 0.9rem; line-height: 1.75;">
                    <li><strong>Input &amp; Consent Validation</strong></li>
                    <li><strong>Unique Reference ID Generation</strong></li>
                    <li><strong>Database Storage First</strong> (zero data loss)</li>
                    <li><strong>Student &amp; Admin Gmail Alerts</strong></li>
                    <li><strong>Honest Delivery Confirmation</strong></li>
                </ol>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.markdown("<div style='height: 0.9rem;'></div>", unsafe_allow_html=True)
        st.markdown(
            f"""
            <div class="saas-card" style="height: auto;">
                <div class="saas-icon-box">🗄️</div>
                <h3>Active Persistence</h3>
                <p><strong>{repository.backend_label}</strong></p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        with st.expander("✉️ Transactional Email Status (Credentials Safe)"):
            email_diag = diagnose_email_config()
            st.markdown(
                f"""
                - **Active Provider:** `{email_diag['active_provider']}`
                - **Verified Sender Set:** `{email_diag['email_from_configured']}`
                - **Resend API Ready:** `{email_diag['resend_configured']}`
                - **SendGrid API Ready:** `{email_diag['sendgrid_configured']}`
                - **SMTP Ready:** `{email_diag['student_smtp_configured']}` (`{email_diag['smtp_host']}:{email_diag['smtp_port']}`)
                - **Admin Alert Email Set:** `{email_diag['admin_email_configured']}`
                """
            )

    render_footer()
