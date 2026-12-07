"""Main Streamlit entry point for the AI-Powered Business Automation Assistant."""

from __future__ import annotations

from pathlib import Path

import streamlit as st

from src.config import PROJECT_ROOT, load_settings
from src.database import DatabaseRepository
from src.pages.admin_dashboard_page import render_admin_dashboard_page
from src.pages.chatbot_page import render_chatbot_page
from src.pages.home import render_home_page
from src.pages.lead_form_page import render_lead_form_page
from src.ui_styles import inject_global_styles

PAGES = [
    ("Home", "🏠"),
    ("AI Chatbot", "🤖"),
    ("Lead Registration", "📝"),
    ("Admin Dashboard", "📊"),
]


def _render_sidebar(active_page: str, backend_label: str) -> str:
    """Render the custom SaaS navigation sidebar."""
    with st.sidebar:
        logo_path = Path(PROJECT_ROOT) / "assets" / "logo.svg"
        if logo_path.exists():
            st.markdown(logo_path.read_text(encoding="utf-8"), unsafe_allow_html=True)

        st.markdown(
            """
            <div style="margin: 0.4rem 0 1.2rem 0;">
                <div style="font-size: 1.05rem; font-weight: 800; color: #0F172A;">Codenixia Assistant</div>
                <div style="font-size: 0.78rem; color: #475569;">AI &amp; Business Automation Hub</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        for page_name, icon in PAGES:
            btn_type = "primary" if active_page == page_name else "secondary"
            if st.button(
                f"{icon}  {page_name}",
                key=f"nav_{page_name}",
                type=btn_type,
                use_container_width=True,
            ):
                if page_name != "Lead Registration":
                    st.session_state.pop("last_registration_result", None)
                st.session_state["active_page"] = page_name
                st.rerun()

        st.markdown("---")
        st.caption(f"**Database:** {backend_label}")
        st.caption("Theme: Sky Blue SaaS (Light)")

    return st.session_state.get("active_page", "Home")


def main() -> None:
    """Configure Streamlit, initialize services, and dispatch to the active page."""
    st.set_page_config(
        page_title="Codenixia AI Business Automation Assistant",
        page_icon="🤖",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    inject_global_styles()
    settings = load_settings()

    try:
        repository = DatabaseRepository.from_settings(settings)
    except Exception as exc:
        st.error(
            "Unable to initialize database connection. Please verify `DATABASE_URL` "
            "(Supabase PostgreSQL) or `DB_BACKEND` settings."
        )
        st.caption(f"Details: {exc}")
        return

    if "active_page" not in st.session_state:
        st.session_state["active_page"] = "Home"

    active_page = _render_sidebar(
        st.session_state["active_page"],
        repository.backend_label,
    )

    if active_page == "Home":
        render_home_page()
    elif active_page == "AI Chatbot":
        render_chatbot_page(settings=settings, repository=repository)
    elif active_page == "Lead Registration":
        render_lead_form_page(settings=settings, repository=repository)
    elif active_page == "Admin Dashboard":
        render_admin_dashboard_page(settings=settings, repository=repository)
    else:
        render_home_page()


if __name__ == "__main__":
    main()
