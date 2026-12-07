
"""Interactive Groq AI chatbot page with privacy-first logging controls."""

from __future__ import annotations

import uuid

import streamlit as st

from src.chatbot import GroqAssistant, redact_pii_for_logging
from src.config import AppSettings, SUGGESTED_QUESTIONS
from src.database import DatabaseRepository
from src.ui_styles import render_footer, render_page_header


def _init_chat_state() -> None:
    if "chat_messages" not in st.session_state:
        st.session_state["chat_messages"] = [
            {
                "role": "assistant",
                "content": (
                    "Hello! I am the **Codenixia AI Business Automation Assistant**. "
                    "Ask me about the **Codenixia AI / LLM / Automation Internship Program**, "
                    "the assessment modules, or how to submit an official inquiry."
                ),
            }
        ]
    if "chat_session_token" not in st.session_state:
        st.session_state["chat_session_token"] = f"anon-{uuid.uuid4().hex[:12]}"


def _handle_user_prompt(
    prompt: str,
    assistant: GroqAssistant,
    repository: DatabaseRepository,
    settings: AppSettings,
    consent_to_log: bool,
) -> None:
    st.session_state["chat_messages"].append({"role": "user", "content": prompt})

    with st.spinner("Generating response with Groq..."):
        response = assistant.ask(
            user_message=prompt,
            history_fallback=st.session_state["chat_messages"],
        )

    st.session_state["chat_messages"].append(
        {"role": "assistant", "content": response.reply_text}
    )

    # Privacy-first: ONLY persist anonymized chat logs when user explicitly opted in
    if response.success and consent_to_log:
        try:
            repository.log_chat_interaction(
                session_id=st.session_state["chat_session_token"],
                user_query=redact_pii_for_logging(prompt),
                assistant_reply=redact_pii_for_logging(response.reply_text),
                model_used=settings.groq_model,
                consent_given=True,
            )
        except Exception:
            # Never disrupt live chat UX if optional logging fails
            pass


def render_chatbot_page(settings: AppSettings, repository: DatabaseRepository) -> None:
    """Render the interactive AI Assistant page."""
    _init_chat_state()

    render_page_header(
        "Groq AI Assistant",
        "Ask About Programs & Business Automation",
        "Powered by Groq with verified Codenixia knowledge grounding.",
    )

    st.markdown(
        """
        <div class="saas-banner">
            <strong>Privacy Notice:</strong> Please do not share sensitive personal details, passwords, or payment
            information in chat. Conversation history stays in your current browser session unless you opt in below.
        </div>
        """,
        unsafe_allow_html=True,
    )

    if not settings.groq_configured:
        st.warning(
            "**GROQ_API_KEY is not configured (or still uses a template placeholder).** "
            "Add your real Groq API key to `.env` (local) or Streamlit Secrets (cloud) "
            "to enable live AI responses. No simulated or fake AI answers will be shown."
        )

    ctrl_col1, ctrl_col2, ctrl_col3 = st.columns([2.2, 1.0, 1.0])

    with ctrl_col1:
        consent_to_log = st.checkbox(
            "Opt-in: Save anonymized chat summaries (emails/phones redacted) for quality analytics",
            value=False,
            key="chat_log_opt_in",
        )

    with ctrl_col2:
        if st.button("🧹 Clear Chat", type="secondary", use_container_width=True):
            st.session_state.pop("chat_messages", None)
            st.session_state["chat_session_token"] = f"anon-{uuid.uuid4().hex[:12]}"
            st.rerun()

    with ctrl_col3:
        if st.button("📝 Register Inquiry", type="secondary", use_container_width=True):
            st.session_state["active_page"] = "Lead Registration"
            st.rerun()

    st.markdown("**Suggested Questions:**")
    q_cols = st.columns(2)
    selected_suggestion: str | None = None

    for idx, question in enumerate(SUGGESTED_QUESTIONS):
        with q_cols[idx % 2]:
            if st.button(question, key=f"suggested_q_{idx}", use_container_width=True):
                selected_suggestion = question

    for msg in st.session_state["chat_messages"]:
        avatar = "🤖" if msg["role"] == "assistant" else "👤"
        with st.chat_message(msg["role"], avatar=avatar):
            st.markdown(msg["content"])

    typed_prompt = st.chat_input(
        "Ask a question about Codenixia or AI automation..."
    )
    active_prompt = selected_suggestion or typed_prompt

    if active_prompt:
        assistant = GroqAssistant(
            api_key=settings.groq_api_key,
            model_name=settings.groq_model,
        )
        _handle_user_prompt(
            prompt=active_prompt,
            assistant=assistant,
            repository=repository,
            settings=settings,
            consent_to_log=consent_to_log,
        )
        st.rerun()

    render_footer()
