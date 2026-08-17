"""Global cyber theme for CyberIntelX.

Single source of truth for the app's visual identity. All component classes
used by `ui_components` are styled here, alongside global app chrome
(sidebar, buttons, inputs, tables, charts, scrollbars).
"""
import streamlit as st

CSS = """
<style>
/* ============================================================
   Design tokens
   ============================================================ */
:root {
    --bg0: #04060f;
    --bg1: #080d1a;
    --bg2: #0d1526;
    --panel: rgba(15, 23, 42, 0.72);
    --cyan: #00e5ff;
    --cyan-dim: rgba(0, 229, 255, 0.16);
    --purple: #8a2be2;
    --green: #00ff88;
    --amber: #ffb020;
    --red: #ff3860;
    --text: #e6f1ff;
    --muted: #8fa3bf;
    --border: rgba(0, 229, 255, 0.22);
    --radius: 16px;
    --font-main: 'Inter', 'Segoe UI', system-ui, sans-serif;
    --font-mono: 'JetBrains Mono', 'Cascadia Code', Consolas, monospace;
}

/* ============================================================
   App shell
   ============================================================ */
.stApp {
    background:
        radial-gradient(1200px 600px at 15% -10%, rgba(0,229,255,0.08), transparent 60%),
        radial-gradient(1000px 700px at 110% 10%, rgba(138,43,226,0.08), transparent 55%),
        linear-gradient(135deg, var(--bg0) 0%, var(--bg1) 50%, var(--bg0) 100%);
}

html, body, [class*="css"] {
    font-family: var(--font-main);
    color: var(--text);
}

/* ============================================================
   Sidebar
   ============================================================ */
section[data-testid="stSidebar"] {
    background:
        linear-gradient(180deg, #070d1a 0%, #0b1424 100%);
    border-right: 1px solid var(--border);
}

section[data-testid="stSidebar"] .stMarkdown p,
section[data-testid="stSidebar"] label,
section[data-testid="stSidebar"] span {
    color: var(--text);
}

/* ============================================================
   Typography
   ============================================================ */
h1, h2, h3 {
    font-family: var(--font-main);
    letter-spacing: 0.3px;
}

h1 {
    color: var(--cyan);
    text-shadow: 0 0 18px rgba(0,229,255,0.45);
}

h2, h3 {
    color: #cfe8ff;
}

p, li {
    color: var(--text);
}

/* ============================================================
   Metric cards (native + custom)
   ============================================================ */
div[data-testid="metric-container"] {
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    padding: 16px;
    backdrop-filter: blur(12px);
    box-shadow: 0 0 22px rgba(0,229,255,0.08);
    transition: transform 0.25s ease, box-shadow 0.25s ease;
}

div[data-testid="metric-container"]:hover {
    transform: translateY(-3px);
    box-shadow: 0 0 34px rgba(0,229,255,0.22);
}

div[data-testid="metric-container"] label,
div[data-testid="metric-container"] [data-testid="stMetricLabel"] {
    color: var(--muted);
}

div[data-testid="metric-container"] [data-testid="stMetricValue"] {
    color: var(--cyan);
    font-weight: 700;
}

.ui-metric-card {
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    padding: 18px 16px;
    backdrop-filter: blur(12px);
    box-shadow: 0 0 22px color-mix(in srgb, var(--glow) 12%, transparent);
    transition: transform 0.25s ease, box-shadow 0.25s ease;
    position: relative;
    overflow: hidden;
}

.ui-metric-card::before {
    content: "";
    position: absolute;
    inset: 0 auto auto 0;
    width: 4px;
    height: 100%;
    background: var(--glow);
    opacity: 0.7;
}

.ui-metric-card:hover {
    transform: translateY(-4px);
    box-shadow: 0 0 34px color-mix(in srgb, var(--glow) 30%, transparent);
}

.ui-metric-label {
    font-size: 0.78rem;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: var(--muted);
    margin-bottom: 6px;
}

.ui-metric-value {
    font-family: var(--font-mono);
    font-size: 1.9rem;
    font-weight: 800;
    line-height: 1.1;
    text-shadow: 0 0 14px color-mix(in srgb, var(--glow) 55%, transparent);
}

.ui-metric-delta {
    font-size: 0.8rem;
    margin-top: 6px;
}

/* ============================================================
   Page header / section headers
   ============================================================ */
.ui-page-header {
    display: flex;
    align-items: center;
    gap: 18px;
    padding: 18px 22px;
    margin-bottom: 22px;
    border: 1px solid var(--border);
    border-radius: var(--radius);
    background:
        linear-gradient(90deg, rgba(0,229,255,0.10), rgba(138,43,226,0.08)),
        var(--panel);
    backdrop-filter: blur(12px);
    box-shadow: 0 0 30px rgba(0,229,255,0.08);
}

.ui-page-icon {
    font-size: 2.4rem;
    filter: drop-shadow(0 0 12px rgba(0,229,255,0.5));
}

.ui-page-title {
    font-size: 1.7rem;
    font-weight: 800;
    margin: 0;
    color: var(--cyan);
    text-shadow: 0 0 16px rgba(0,229,255,0.4);
}

.ui-page-subtitle {
    margin: 4px 0 0 0;
    color: var(--muted);
    font-size: 0.95rem;
}

.ui-section-header {
    display: flex;
    align-items: center;
    gap: 8px;
    font-size: 1.25rem;
    font-weight: 700;
    color: #cfe8ff;
    margin-bottom: 6px;
}

.ui-section-icon {
    filter: drop-shadow(0 0 8px rgba(0,229,255,0.5));
}

.ui-divider {
    border: 0;
    height: 1px;
    background: linear-gradient(90deg, rgba(0,229,255,0.5), rgba(0,229,255,0.03), transparent);
    margin: 14px 0 20px 0;
}

/* ============================================================
   Badges, info cards, banners, empty states, footer
   ============================================================ */
.ui-badge {
    display: inline-block;
    padding: 3px 12px;
    border-radius: 999px;
    font-size: 0.78rem;
    font-weight: 700;
    letter-spacing: 0.04em;
    text-transform: uppercase;
    border: 1px solid currentColor;
}

.ui-info-card {
    background: var(--panel);
    border-radius: var(--radius);
    padding: 14px 16px;
    backdrop-filter: blur(10px);
    margin-bottom: 10px;
}

.ui-info-card-head {
    font-weight: 700;
    color: var(--text);
    margin-bottom: 6px;
}

.ui-info-card-body {
    color: var(--muted);
    font-size: 0.9rem;
    white-space: pre-line;
    line-height: 1.6;
}

.ui-status-banner {
    display: flex;
    align-items: center;
    gap: 14px;
    border: 1px solid;
    border-radius: var(--radius);
    padding: 12px 18px;
    background: var(--panel);
    backdrop-filter: blur(12px);
    margin-bottom: 12px;
}

.ui-empty-state {
    text-align: center;
    padding: 40px 10px;
    border: 1px dashed var(--border);
    border-radius: var(--radius);
    color: var(--muted);
    background: rgba(13, 21, 38, 0.4);
}

.ui-footer {
    text-align: center;
    color: var(--muted);
    font-size: 0.85rem;
    padding: 6px 0 20px 0;
}

/* ============================================================
   Buttons
   ============================================================ */
.stButton button {
    width: 100%;
    height: 48px;
    border-radius: 12px;
    border: 1px solid var(--border);
    background: var(--panel);
    color: var(--text);
    font-weight: 600;
    transition: all 0.25s ease;
}

.stButton button:hover {
    border-color: var(--cyan);
    background: var(--cyan-dim);
    color: var(--cyan);
    box-shadow: 0 0 20px rgba(0,229,255,0.25);
}

.stDownloadButton button,
.stFormSubmitButton button {
    border-radius: 12px;
}

/* ============================================================
   Inputs / widgets
   ============================================================ */
.stTextInput input,
.stNumberInput input,
.stTextArea textarea,
.stDateInput input,
.stTimeInput input,
div[data-baseweb="select"] > div {
    background-color: rgba(10, 16, 30, 0.9);
    color: var(--text);
    border-radius: 10px;
    border-color: var(--border);
}

.stTextInput input:focus,
.stNumberInput input:focus,
.stTextArea textarea:focus {
    border-color: var(--cyan);
    box-shadow: 0 0 0 1px rgba(0,229,255,0.3);
}

.stFileUploader section {
    background-color: rgba(10, 16, 30, 0.7);
    border: 1px dashed var(--border);
    border-radius: 12px;
}

div[data-baseweb="tag"] {
    background-color: var(--cyan-dim);
    color: var(--cyan);
    border-radius: 8px;
}

/* ============================================================
   Radio / selectbox option styling
   ============================================================ */
div[data-testid="stRadio"] label {
    color: var(--text);
}

div[role="radiogroup"] label:hover {
    color: var(--cyan);
}

/* ============================================================
   Tabs
   ============================================================ */
.stTabs [data-baseweb="tab-list"] {
    gap: 6px;
    border-bottom: 1px solid var(--border);
}

.stTabs [data-baseweb="tab"] {
    background-color: rgba(10, 16, 30, 0.7);
    border-radius: 10px 10px 0 0;
    padding: 8px 18px;
    color: var(--muted);
}

.stTabs [aria-selected="true"] {
    background-color: var(--cyan-dim);
    color: var(--cyan);
}

/* ============================================================
   Alert / notification boxes
   ============================================================ */
div.stAlert {
    border-radius: 14px;
    background: var(--panel);
    border: 1px solid var(--border);
}

/* ============================================================
   DataFrames
   ============================================================ */
[data-testid="stDataFrame"] {
    border-radius: var(--radius);
    overflow: hidden;
    border: 1px solid var(--border);
    background: rgba(10, 16, 30, 0.6);
}

[data-testid="stDataFrame"] [data-testid="stDataFrameColumn"] {
    color: var(--text);
}

/* ============================================================
   Progress & expanders
   ============================================================ */
.stProgress > div > div > div > div {
    background-image: linear-gradient(90deg, var(--cyan), var(--purple));
}

div[data-testid="stExpander"] {
    background: rgba(10, 16, 30, 0.6);
    border: 1px solid var(--border);
    border-radius: var(--radius);
}

/* ============================================================
   Scrollbar
   ============================================================ */
::-webkit-scrollbar { width: 10px; height: 10px; }
::-webkit-scrollbar-track { background: var(--bg1); }
::-webkit-scrollbar-thumb {
    background: linear-gradient(180deg, var(--cyan), var(--purple));
    border-radius: 20px;
}
::-webkit-scrollbar-thumb:hover { background: var(--cyan); }

/* ============================================================
   Login page polish
   ============================================================ */
.ui-login-card {
    max-width: 480px;
    margin: 5vh auto;
    padding: 34px 40px;
    border: 1px solid var(--border);
    border-radius: 20px;
    background:
        radial-gradient(600px 300px at 50% 0%, rgba(0,229,255,0.10), transparent 70%),
        var(--panel);
    backdrop-filter: blur(14px);
    box-shadow: 0 0 50px rgba(0,229,255,0.10);
}

.ui-login-title {
    text-align: center;
    font-size: 1.6rem;
    font-weight: 800;
    color: var(--cyan);
    text-shadow: 0 0 18px rgba(0,229,255,0.5);
    margin-bottom: 4px;
}

.ui-login-subtitle {
    text-align: center;
    color: var(--muted);
    margin-bottom: 24px;
    font-size: 0.92rem;
}

.ui-login-icon {
    text-align: center;
    font-size: 3rem;
    margin-bottom: 8px;
    filter: drop-shadow(0 0 16px rgba(0,229,255,0.6));
}

</style>
"""


def apply_cyber_theme():
    """Inject the global cyber theme CSS into the Streamlit app."""
    st.markdown(CSS, unsafe_allow_html=True)
