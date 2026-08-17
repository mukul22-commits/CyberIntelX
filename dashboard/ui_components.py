"""Shared UI component library for the CyberIntelX platform.

Provides consistent, reusable Streamlit components so every page in the
application renders with the same polished, cyber-themed look. All dashboard
pages should import from this module instead of hand-rolling HTML/CSS.

Usage:
    from ui_components import page_header, kpi_row, section_header, footer
"""
import streamlit as st

# ---------------------------------------------------------------------------
# Colour palette (mirrors cyber_theme.py CSS variables)
# ---------------------------------------------------------------------------
CYAN = "#00e5ff"
PURPLE = "#8a2be2"
GREEN = "#00ff88"
AMBER = "#ffb020"
RED = "#ff3860"
TEXT = "#e6f1ff"
MUTED = "#8fa3bf"


def page_header(title, subtitle=None, icon="🛡️"):
    """Render a consistent page hero header with title + subtitle."""
    st.markdown(
        f"""
        <div class="ui-page-header">
            <div class="ui-page-icon">{icon}</div>
            <div>
                <h1 class="ui-page-title">{title}</h1>
                {f'<p class="ui-page-subtitle">{subtitle}</p>' if subtitle else ""}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def section_header(title, icon=None, divider=True):
    """Render a section heading with an optional icon and divider."""
    icon_html = f"<span class='ui-section-icon'>{icon}</span>" if icon else ""
    st.markdown(
        f"<h2 class='ui-section-header'>{icon_html}{title}</h2>",
        unsafe_allow_html=True,
    )
    if divider:
        st.markdown("<hr class='ui-divider'>", unsafe_allow_html=True)


def badge(text, tone="info"):
    """Render a small coloured badge/pill. tone: info|success|warn|danger|muted."""
    tones = {
        "info": ("rgba(0,229,255,0.15)", CYAN),
        "success": ("rgba(0,255,136,0.15)", GREEN),
        "warn": ("rgba(255,176,32,0.15)", AMBER),
        "danger": ("rgba(255,56,96,0.15)", RED),
        "muted": ("rgba(143,163,191,0.15)", MUTED),
    }
    bg, color = tones.get(tone, tones["info"])
    st.markdown(
        f"<span class='ui-badge' style='background:{bg};color:{color};'>{text}</span>",
        unsafe_allow_html=True,
    )


def metric_card(label, value, delta=None, tone="info", suffix=""):
    """Render an animated glassmorphism KPI card.

    tone: info|success|warn|danger|purple
    """
    glow = {
        "info": CYAN,
        "success": GREEN,
        "warn": AMBER,
        "danger": RED,
        "purple": PURPLE,
    }.get(tone, CYAN)

    delta_html = (
        f"<div class='ui-metric-delta' style='color:{glow};'>▲ {delta}</div>"
        if delta is not None
        else ""
    )

    st.markdown(
        f"""
        <div class="ui-metric-card" style="--glow:{glow};">
            <div class="ui-metric-label">{label}</div>
            <div class="ui-metric-value" style="color:{glow};">{value}{suffix}</div>
            {delta_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def kpi_row(stats, cols=4):
    """Render a row of metric cards from a list of dicts.

    Each dict: {"label": str, "value": any, "tone": str, "delta": optional}
    """
    n = max(1, min(cols, len(stats)))
    for i in range(0, len(stats), n):
        batch = stats[i:i + n]
        columns = st.columns(n)
        for col, stat in zip(columns, batch):
            with col:
                metric_card(
                    label=stat.get("label", ""),
                    value=stat.get("value", ""),
                    delta=stat.get("delta"),
                    tone=stat.get("tone", "info"),
                    suffix=stat.get("suffix", ""),
                )


def info_card(title, body, icon="ℹ️", tone="info"):
    """Render a card with an icon, title and body text."""
    border = {
        "info": "rgba(0,229,255,0.4)",
        "success": "rgba(0,255,136,0.4)",
        "warn": "rgba(255,176,32,0.4)",
        "danger": "rgba(255,56,96,0.4)",
    }.get(tone, "rgba(0,229,255,0.4)")
    st.markdown(
        f"""
        <div class="ui-info-card" style="border-left:4px solid {border};">
            <div class="ui-info-card-head">{icon} {title}</div>
            <div class="ui-info-card-body">{body}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def status_banner(level, title, detail=""):
    """Render a full-width status banner (e.g. national threat level).

    level: critical|high|elevated|normal
    """
    config = {
        "critical": (RED, "🔴 CRITICAL"),
        "high": (AMBER, "🟠 HIGH"),
        "elevated": (CYAN, "🟡 ELEVATED"),
        "normal": (GREEN, "🟢 NORMAL"),
    }
    color, label = config.get(level, config["normal"])
    st.markdown(
        f"""
        <div class="ui-status-banner" style="border-color:{color};box-shadow:0 0 30px {color}40;">
            <span style="color:{color};font-weight:800;font-size:1.15rem;">{label}</span>
            <span style="color:{TEXT};">{title}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if detail:
        st.caption(detail)


def empty_state(message, icon="🗂️"):
    """Render a friendly empty state when a dataset has no rows."""
    st.markdown(
        f"""
        <div class="ui-empty-state">
            <div style="font-size:2.5rem;">{icon}</div>
            <div style="color:{MUTED};">{message}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def data_table(df, use_index=False):
    """Render a DataFrame with the stretch width flag consistently applied."""
    if df is None or df.empty:
        empty_state("No data available for this view.")
        return
    st.dataframe(df, width="stretch", hide_index=not use_index)


def chart(fig, height=420):
    """Render a Plotly figure with consistent styling."""
    if fig is None:
        empty_state("Chart data not available.")
        return
    fig.update_layout(
        height=height,
        margin=dict(l=10, r=10, t=40, b=10),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#cfe0ff"),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )
    st.plotly_chart(fig, width="stretch")


def footer():
    """Render the app footer."""
    st.markdown(
        """
        <hr class="ui-divider">
        <div class="ui-footer">
            🛡️ CyberIntelX — Cyber Crime Intelligence &amp; Investigation Platform
        </div>
        """,
        unsafe_allow_html=True,
    )


def safe_metric(value, default="—"):
    """Return value or a placeholder if None/NaN."""
    try:
        if value is None:
            return default
        import math
        if isinstance(value, float) and math.isnan(value):
            return default
    except Exception:
        pass
    return value
