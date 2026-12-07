"""Home landing page with Hero section, CTAs, Feature Cards, and Verified Overview."""

from __future__ import annotations

import html
import streamlit as st

from src.config import INQUIRY_TRACK_CATALOG, VERIFIED_ORG_INFO
from src.ui_styles import render_feature_card, render_footer


def render_home_page() -> None:
    """Render the SaaS landing page."""
    st.markdown(
        f"""
        <div class="saas-hero">
            <div class="saas-pill">Codenixia &middot; AI / LLM / Automation Internship Assessment</div>
            <h1>AI-Powered Business Automation Assistant</h1>
            <p>
                Welcome to the intelligent assistant platform for <strong>{html.escape(VERIFIED_ORG_INFO['organization'])}</strong>
                ({html.escape(VERIFIED_ORG_INFO['location'])}). Ask questions about the
                <strong>{html.escape(VERIFIED_ORG_INFO['verified_program'])}</strong>, submit validated inquiries
                with automatic email workflows, and monitor real-time analytics in the Admin Dashboard.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    cta_col1, cta_col2, _ = st.columns([1.2, 1.2, 2.6])
    with cta_col1:
        if st.button("💬 Start Chatting", type="primary", use_container_width=True):
            st.session_state["active_page"] = "AI Chatbot"
            st.rerun()
    with cta_col2:
        if st.button("📝 Register Now", type="secondary", use_container_width=True):
            st.session_state["active_page"] = "Lead Registration"
            st.rerun()

    st.markdown("### Platform Capabilities")
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        render_feature_card(
            "🤖",
            "Groq AI Assistant",
            "Answers questions grounded in Codenixia's verified program details using Groq.",
        )
    with col2:
        render_feature_card(
            "📋",
            "Validated Lead Capture",
            "Collects inquiries with strict input validation, unique Lead IDs, and mandatory privacy consent.",
        )
    with col3:
        render_feature_card(
            "⚡",
            "Automated Email Alerts",
            "Persists data safely first, then triggers automatic SMTP email notifications to the admin.",
        )
    with col4:
        render_feature_card(
            "📊",
            "Cloud Admin Analytics",
            "PBKDF2-secured dashboard with Supabase PostgreSQL persistence, Plotly charts, and CSV export.",
        )

    st.markdown("### Programs & Inquiry Categories")
    st.caption(
        "Verified information from the Codenixia Assessment PDF is clearly separated from placeholder inquiry categories. "
        "Official fees, batch schedules, and outcomes are never fabricated and are confirmed by Codenixia upon inquiry."
    )

    track_cols = st.columns(2)
    for idx, item in enumerate(INQUIRY_TRACK_CATALOG):
        badge_cls = (
            "saas-badge-placeholder"
            if item["is_placeholder"] == "true"
            else "saas-badge-verified"
        )
        with track_cols[idx % 2]:
            st.markdown(
                f"""
                <div class="saas-card" style="margin-bottom: 1rem;">
                    <span class="{badge_cls}">{html.escape(item['badge'])}</span>
                    <h3>{html.escape(item['title'])}</h3>
                    <p>{html.escape(item['summary'])}</p>
                    <p style="margin-top: 0.65rem; font-size: 0.82rem; color: #2563EB; font-weight: 600;">
                        {html.escape(item['details_note'])}
                    </p>
                </div>
                """,
                unsafe_allow_html=True,
            )

    render_footer()
