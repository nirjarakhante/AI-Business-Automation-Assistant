"""Custom SaaS UI design system, CSS styles, and reusable HTML card components.

Implements the White + Sky Blue + Light Blue palette (`#38BDF8`, `#E0F2FE`,
`#FFFFFF`, `#F5FAFF`, `#0F172A`, `#2563EB`, `#DBEAFE`) with zero dark backgrounds.
"""

from __future__ import annotations

import html
import streamlit as st

from src.config import THEME, VERIFIED_ORG_INFO


def inject_global_styles() -> None:
    """Inject modern typography and Sky-Blue SaaS styling across Streamlit widgets."""
    st.markdown(
        f"""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');

        html, body, [class*="css"] {{
            font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif;
            color: {THEME["dark_text"]};
        }}

        .stApp {{
            background-color: {THEME["page_background"]};
        }}

        [data-testid="stHeader"] {{
            background: rgba(245, 250, 255, 0.85);
            backdrop-filter: blur(8px);
        }}

        /* Sidebar SaaS Styling */
        [data-testid="stSidebar"] {{
            background: linear-gradient(180deg, #FFFFFF 0%, #F0F9FF 100%);
            border-right: 1px solid {THEME["border"]};
        }}

        [data-testid="stSidebar"] * {{
            color: {THEME["dark_text"]};
        }}

        /* Main container spacing */
        .block-container {{
            padding-top: 2rem;
            padding-bottom: 3rem;
            max-width: 1180px;
        }}

        /* SaaS Buttons */
        .stButton > button, .stDownloadButton > button, .stFormSubmitButton > button {{
            border-radius: 12px !important;
            font-weight: 600 !important;
            padding: 0.58rem 1.2rem !important;
            transition: all 0.2s ease !important;
            border: 1px solid {THEME["border"]} !important;
        }}

        .stButton > button[kind="primary"],
        .stFormSubmitButton > button[kind="primary"],
        .stDownloadButton > button[kind="primary"] {{
            background: linear-gradient(135deg, {THEME["primary"]} 0%, {THEME["accent"]} 100%) !important;
            color: #FFFFFF !important;
            border: none !important;
            box-shadow: 0 6px 18px rgba(37, 99, 235, 0.22) !important;
        }}

        .stButton > button[kind="primary"]:hover,
        .stFormSubmitButton > button[kind="primary"]:hover {{
            transform: translateY(-1px);
            box-shadow: 0 10px 24px rgba(37, 99, 235, 0.28) !important;
        }}

        .stButton > button[kind="secondary"] {{
            background: #FFFFFF !important;
            color: {THEME["accent"]} !important;
            border: 1px solid {THEME["border"]} !important;
        }}

        .stButton > button[kind="secondary"]:hover {{
            background: {THEME["secondary"]} !important;
            border-color: {THEME["primary"]} !important;
        }}

        /* Form Inputs & Cards */
        .stTextInput > div > div > input,
        .stTextArea > div > div > textarea,
        .stSelectbox > div > div {{
            background-color: #FFFFFF !important;
            border-radius: 12px !important;
            border: 1px solid {THEME["border"]} !important;
            color: {THEME["dark_text"]} !important;
        }}

        [data-testid="stForm"] {{
            background: #FFFFFF;
            border: 1px solid {THEME["border"]};
            border-radius: 18px;
            padding: 1.5rem;
            box-shadow: 0 10px 30px rgba(15, 23, 42, 0.04);
        }}

        /* Chat Messages */
        [data-testid="stChatMessage"] {{
            background: #FFFFFF;
            border: 1px solid {THEME["border"]};
            border-radius: 16px;
            padding: 1rem 1.2rem;
            box-shadow: 0 4px 14px rgba(15, 23, 42, 0.03);
        }}

        /* Custom Reusable SaaS Components */
        .saas-hero {{
            background: linear-gradient(135deg, #FFFFFF 0%, #E0F2FE 55%, #BAE6FD 100%);
            border: 1px solid {THEME["border"]};
            border-radius: 22px;
            padding: 2.6rem 2.4rem;
            box-shadow: 0 14px 36px rgba(56, 189, 248, 0.14);
            margin-bottom: 1.5rem;
        }}

        .saas-pill {{
            display: inline-block;
            background: #FFFFFF;
            color: {THEME["accent"]};
            border: 1px solid {THEME["border"]};
            padding: 0.3rem 0.85rem;
            border-radius: 999px;
            font-size: 0.8rem;
            font-weight: 700;
            letter-spacing: 0.02em;
            margin-bottom: 0.9rem;
        }}

        .saas-hero h1 {{
            font-size: 2.35rem;
            font-weight: 800;
            line-height: 1.18;
            margin: 0 0 0.8rem 0;
            color: {THEME["dark_text"]};
        }}

        .saas-hero p {{
            font-size: 1.05rem;
            line-height: 1.65;
            color: {THEME["muted_text"]};
            max-width: 720px;
            margin: 0;
        }}

        .saas-card {{
            background: #FFFFFF;
            border: 1px solid {THEME["border"]};
            border-radius: 16px;
            padding: 1.35rem 1.35rem;
            box-shadow: 0 8px 24px rgba(15, 23, 42, 0.04);
            transition: transform 0.2s ease, box-shadow 0.2s ease, border-color 0.2s ease;
            height: 100%;
        }}

        .saas-card:hover {{
            transform: translateY(-3px);
            border-color: {THEME["primary"]};
            box-shadow: 0 14px 30px rgba(56, 189, 248, 0.16);
        }}

        .saas-icon-box {{
            width: 44px;
            height: 44px;
            border-radius: 12px;
            background: linear-gradient(135deg, {THEME["secondary"]} 0%, #BAE6FD 100%);
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 1.3rem;
            margin-bottom: 0.85rem;
            border: 1px solid {THEME["border"]};
        }}

        .saas-card h3 {{
            font-size: 1.08rem;
            font-weight: 700;
            margin: 0 0 0.45rem 0;
            color: {THEME["dark_text"]};
        }}

        .saas-card p {{
            font-size: 0.92rem;
            line-height: 1.55;
            color: {THEME["muted_text"]};
            margin: 0;
        }}

        .saas-kpi-card {{
            background: linear-gradient(180deg, #FFFFFF 0%, #F8FCFF 100%);
            border: 1px solid {THEME["border"]};
            border-top: 4px solid {THEME["primary"]};
            border-radius: 16px;
            padding: 1.15rem 1.25rem;
            box-shadow: 0 6px 20px rgba(15, 23, 42, 0.04);
        }}

        .saas-kpi-label {{
            font-size: 0.82rem;
            font-weight: 600;
            color: {THEME["muted_text"]};
            text-transform: uppercase;
            letter-spacing: 0.04em;
            margin-bottom: 0.35rem;
        }}

        .saas-kpi-value {{
            font-size: 1.75rem;
            font-weight: 800;
            color: {THEME["dark_text"]};
            line-height: 1.2;
        }}

        .saas-kpi-sub {{
            font-size: 0.8rem;
            color: {THEME["accent"]};
            margin-top: 0.3rem;
            font-weight: 500;
        }}

        .saas-banner {{
            background: #FFFFFF;
            border: 1px solid {THEME["border"]};
            border-left: 4px solid {THEME["accent"]};
            border-radius: 12px;
            padding: 0.9rem 1.15rem;
            font-size: 0.9rem;
            color: {THEME["dark_text"]};
            margin-bottom: 1rem;
        }}

        .saas-badge-verified {{
            display: inline-block;
            background: #DCFCE7;
            color: #166534;
            font-size: 0.74rem;
            font-weight: 700;
            padding: 0.2rem 0.65rem;
            border-radius: 999px;
            margin-bottom: 0.6rem;
        }}

        .saas-badge-placeholder {{
            display: inline-block;
            background: {THEME["secondary"]};
            color: {THEME["accent"]};
            font-size: 0.74rem;
            font-weight: 700;
            padding: 0.2rem 0.65rem;
            border-radius: 999px;
            margin-bottom: 0.6rem;
        }}

        .saas-footer {{
            margin-top: 2.5rem;
            padding: 1.4rem 1.6rem;
            background: #FFFFFF;
            border: 1px solid {THEME["border"]};
            border-radius: 16px;
            display: flex;
            flex-wrap: wrap;
            justify-content: space-between;
            align-items: center;
            gap: 0.8rem;
            font-size: 0.86rem;
            color: {THEME["muted_text"]};
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_page_header(badge: str, title: str, subtitle: str) -> None:
    """Render a clean sky-blue section header on inner pages."""
    st.markdown(
        f"""
        <div class="saas-hero" style="padding: 1.7rem 2rem;">
            <div class="saas-pill">{html.escape(badge)}</div>
            <h1 style="font-size: 1.85rem; margin-bottom: 0.45rem;">{html.escape(title)}</h1>
            <p style="font-size: 0.98rem;">{html.escape(subtitle)}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_feature_card(icon: str, title: str, description: str) -> None:
    """Render a SaaS feature card."""
    st.markdown(
        f"""
        <div class="saas-card">
            <div class="saas-icon-box">{icon}</div>
            <h3>{html.escape(title)}</h3>
            <p>{html.escape(description)}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_card(label: str, value: str | int, subtitle: str = "") -> None:
    """Render a sky-blue KPI metric card."""
    sub_html = (
        f'<div class="saas-kpi-sub">{html.escape(subtitle)}</div>' if subtitle else ""
    )
    st.markdown(
        f"""
        <div class="saas-kpi-card">
            <div class="saas-kpi-label">{html.escape(label)}</div>
            <div class="saas-kpi-value">{html.escape(str(value))}</div>
            {sub_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_footer() -> None:
    """Render the consistent SaaS footer."""
    org = html.escape(VERIFIED_ORG_INFO["organization"])
    loc = html.escape(VERIFIED_ORG_INFO["location"])
    web = html.escape(VERIFIED_ORG_INFO["website"])
    st.markdown(
        f"""
        <div class="saas-footer">
            <div><strong>{org}</strong> &middot; {loc} &middot; <a href="{web}" target="_blank" style="color: #2563EB; text-decoration: none;">www.codenixia.com</a></div>
            <div>AI-Powered Business Automation Assistant &middot; Built with Python, Streamlit &amp; Groq</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
