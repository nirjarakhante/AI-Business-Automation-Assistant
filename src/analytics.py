"""Pandas analytics, KPI computation, date/course/search filtering, CSV export, and Plotly charts."""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from src.config import THEME

SKY_PALETTE = ["#2563EB", "#38BDF8", "#0EA5E9", "#60A5FA", "#93C5FD", "#0284C7"]

EXPECTED_COLUMNS = [
    "id",
    "lead_id",
    "full_name",
    "email",
    "phone",
    "interested_course",
    "experience_level",
    "message",
    "status",
    "email_status",
    "student_email_status",
    "admin_email_status",
    "email_error",
    "consent_given",
    "consent_timestamp",
    "created_at",
    "updated_at",
]


def leads_to_dataframe(leads: list[dict[str, Any]]) -> pd.DataFrame:
    """Convert raw database lead dictionaries into a clean, latest-first DataFrame."""
    if not leads:
        return pd.DataFrame(columns=EXPECTED_COLUMNS)

    df = pd.DataFrame(leads)
    for col in EXPECTED_COLUMNS:
        if col not in df.columns:
            df[col] = ""

    df["created_dt"] = pd.to_datetime(df["created_at"], utc=True, errors="coerce")
    df["created_date"] = df["created_dt"].dt.strftime("%Y-%m-%d").fillna("")
    df = df.sort_values(by=["created_at", "id"], ascending=[False, False], kind="mergesort").reset_index(drop=True)
    return df


def compute_kpis(df: pd.DataFrame) -> dict[str, Any]:
    """Compute real KPI metrics from submitted registrations (returns zeros when empty)."""
    if df.empty:
        return {
            "total_leads": 0,
            "total_registrations": 0,
            "unique_students": 0,
            "todays_leads": 0,
            "top_course": "No registrations yet",
            "email_success_rate": "0.0%",
            "sent_count": 0,
        }

    today_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    todays_leads = int((df["created_date"] == today_utc).sum()) if "created_date" in df else 0

    unique_students = int(
        df["email"]
        .astype(str)
        .str.strip()
        .str.lower()
        .replace("", pd.NA)
        .dropna()
        .nunique()
    )

    course_counts = df["interested_course"].value_counts()
    top_course = str(course_counts.index[0]) if not course_counts.empty else "N/A"
    if len(top_course) > 34:
        top_course = top_course[:31] + "..."

    total = len(df)
    sent_mask = (df["email_status"].isin(["sent", "partial"])) | (
        df["student_email_status"] == "sent"
    )
    sent_count = int(sent_mask.sum())
    rate = (sent_count / total) * 100.0 if total > 0 else 0.0

    return {
        "total_leads": total,
        "total_registrations": total,
        "unique_students": unique_students,
        "todays_leads": todays_leads,
        "top_course": top_course,
        "email_success_rate": f"{rate:.1f}%",
        "sent_count": sent_count,
    }


def filter_leads_df(
    df: pd.DataFrame,
    *,
    search_text: str = "",
    course_filter: str = "All",
    experience_filter: str = "All",
    status_filter: str = "All",
    email_status_filter: str = "All",
    date_from: date | None = None,
    date_to: date | None = None,
) -> pd.DataFrame:
    """Apply search, course, registration date, and status filters (latest first)."""
    if df.empty:
        return df

    filtered = df.copy()
    if search_text.strip():
        q = search_text.strip().lower()
        mask = (
            filtered["lead_id"].astype(str).str.lower().str.contains(q, regex=False)
            | filtered["full_name"].astype(str).str.lower().str.contains(q, regex=False)
            | filtered["email"].astype(str).str.lower().str.contains(q, regex=False)
            | filtered["message"].astype(str).str.lower().str.contains(q, regex=False)
        )
        filtered = filtered[mask]

    if course_filter != "All":
        filtered = filtered[filtered["interested_course"] == course_filter]
    if experience_filter != "All":
        filtered = filtered[filtered["experience_level"] == experience_filter]
    if status_filter != "All":
        filtered = filtered[filtered["status"] == status_filter]
    if email_status_filter != "All":
        filtered = filtered[
            (filtered["email_status"] == email_status_filter)
            | (filtered["student_email_status"] == email_status_filter)
        ]

    if (date_from is not None or date_to is not None) and "created_dt" in filtered.columns:
        created_dates = filtered["created_dt"].dt.date
        if date_from is not None:
            filtered = filtered[created_dates.notna() & (created_dates >= date_from)]
            created_dates = filtered["created_dt"].dt.date
        if date_to is not None:
            filtered = filtered[created_dates.notna() & (created_dates <= date_to)]

    return filtered.sort_values(
        by=["created_at", "id"], ascending=[False, False], kind="mergesort"
    ).reset_index(drop=True)


def dataframe_to_csv_bytes(df: pd.DataFrame) -> bytes:
    """Serialize exported lead columns to UTF-8 CSV bytes."""
    export_cols = [c for c in EXPECTED_COLUMNS if c in df.columns]
    return df[export_cols].to_csv(index=False).encode("utf-8")


def _apply_sky_layout(fig: go.Figure, title: str) -> go.Figure:
    fig.update_layout(
        title=dict(text=title, font=dict(size=15, color=THEME["dark_text"])),
        paper_bgcolor=THEME["background"],
        plot_bgcolor=THEME["background"],
        font=dict(color=THEME["dark_text"], family="Plus Jakarta Sans, sans-serif"),
        margin=dict(l=20, r=20, t=50, b=25),
        hoverlabel=dict(bgcolor="#FFFFFF", bordercolor=THEME["primary"]),
    )
    return fig


def build_course_distribution_chart(df: pd.DataFrame) -> go.Figure:
    """Build a Sky-Blue horizontal bar chart of registrations per course."""
    if df.empty:
        fig = go.Figure()
        return _apply_sky_layout(fig, "Registrations by Selected Course")

    counts = df["interested_course"].value_counts().reset_index()
    counts.columns = ["Course / Track", "Registrations"]
    fig = px.bar(
        counts,
        x="Registrations",
        y="Course / Track",
        orientation="h",
        color_discrete_sequence=[THEME["accent"]],
        text="Registrations",
    )
    fig.update_traces(marker_line_width=0, textposition="outside")
    fig.update_xaxes(gridcolor=THEME["secondary"], dtick=1)
    fig.update_yaxes(title="")
    return _apply_sky_layout(fig, "Registrations by Selected Course")


def build_daily_trend_chart(df: pd.DataFrame) -> go.Figure:
    """Build a Sky-Blue area/line chart of daily registrations."""
    if df.empty or "created_date" not in df.columns:
        fig = go.Figure()
        return _apply_sky_layout(fig, "Daily Registrations")

    daily = (
        df[df["created_date"] != ""]
        .groupby("created_date")
        .size()
        .reset_index(name="Registrations")
        .sort_values("created_date")
    )
    fig = px.area(
        daily,
        x="created_date",
        y="Registrations",
        markers=True,
        color_discrete_sequence=[THEME["primary"]],
    )
    fig.update_traces(
        line=dict(color=THEME["accent"], width=3),
        fillcolor="rgba(56, 189, 248, 0.22)",
    )
    fig.update_xaxes(title="Date (UTC)", gridcolor=THEME["secondary"])
    fig.update_yaxes(title="Registrations", gridcolor=THEME["secondary"], dtick=1)
    return _apply_sky_layout(fig, "Daily Registrations")


def build_experience_breakdown_chart(df: pd.DataFrame) -> go.Figure:
    """Build a donut chart showing student experience level breakdown."""
    if df.empty:
        fig = go.Figure()
        return _apply_sky_layout(fig, "Experience Level Breakdown")

    counts = df["experience_level"].value_counts().reset_index()
    counts.columns = ["Experience Level", "Registrations"]
    fig = px.pie(
        counts,
        names="Experience Level",
        values="Registrations",
        hole=0.52,
        color_discrete_sequence=SKY_PALETTE,
    )
    fig.update_traces(textinfo="percent+label")
    return _apply_sky_layout(fig, "Experience Level Breakdown")
