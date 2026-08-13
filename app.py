from __future__ import annotations

import re
import time
import math
import difflib
import base64
import platform
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
import plotly.express as px

try:
    import pytesseract
    from PIL import Image, ImageOps, ImageEnhance
    OCR_AVAILABLE = True
except ImportError:
    OCR_AVAILABLE = False

TESSERACT_READY = False
if OCR_AVAILABLE:
    try:
        pytesseract.get_tesseract_version()
        TESSERACT_READY = True
    except Exception:
        TESSERACT_READY = False

try:
    import anthropic
    ANTHROPIC_AVAILABLE = True
except ImportError:
    ANTHROPIC_AVAILABLE = False

# Common Screen Time app-name variants that don't match the subscription's
# billing name exactly (e.g. the app icon says "Prime Video" but you
# subscribe to "Amazon Prime").
APP_NAME_ALIASES = {
    "prime video": "Amazon Prime",
    "amazon prime video": "Amazon Prime",
    "disney hotstar": "Hotstar",
    "disney plus hotstar": "Hotstar",
    "youtube": "YouTube",
}

# ============================================================
# Brand
# ============================================================
APP_NAME = "WorthWatching"
TAGLINE = "Is your subscription actually worth watching?"

PALETTE = {
    "accent": "#30D158",   # Apple system green — the one accent, used sparingly
    "blue": "#0A84FF",
    "orange": "#FF9F0A",
    "red": "#FF453A",      # reserved for idle/cut warnings only
    "purple": "#BF5AF2",
    "text": "#FFFFFF",
    "muted": "#98989D",
    "bg": "#000000",
    "card": "#1C1C1E",
    "card2": "#2C2C2E",
    "hairline": "rgba(255,255,255,0.12)",
}
COLOR_SEQUENCE = [PALETTE["accent"], PALETTE["blue"], PALETTE["orange"], PALETTE["purple"], PALETTE["muted"]]

st.set_page_config(
    page_title=f"{APP_NAME} — Subscription Worth Tracker",
    page_icon="logo_favicon.png",
    layout="wide",
)


def img_to_base64(path: str) -> str:
    with open(path, "rb") as f:
        return base64.b64encode(f.read()).decode()


# ============================================================
# Global styling
# ============================================================
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Poppins:wght@600;700;800&family=Inter:wght@400;500;600;700&display=swap');
    * { transition: background-color 0.18s ease, border-color 0.18s ease, box-shadow 0.18s ease, transform 0.18s ease, color 0.18s ease; }
    html, body, [class*="css"] { font-family: 'Inter', sans-serif; }
    #MainMenu, footer { visibility: hidden; }
    .stAppDeployButton, button[kind="header"][data-testid="stBaseButton-header"], div[data-testid="stToolbarActions"] { display: none !important; }
    div[data-testid="stStatusWidget"] { visibility: hidden !important; }

    /* Plotly hover toolbar — centered instead of pinned top-right. The
       container Plotly draws (.modebar-container) is already full-width,
       so centering *it* is a no-op; the icon cluster that actually needs
       moving is the nested .modebar, which Plotly right-aligns via its own
       inline `right: 2px`. */
    .modebar-container .modebar { left: 50% !important; right: auto !important; transform: translateX(-50%) !important; }

    /* Chat panel expand — a smooth entrance instead of an instant snap */
    .chat-panel-enter { animation: fadeSlideUp 0.32s ease-out both; }
    section[data-testid="stSidebar"] div[data-testid="stChatMessage"] { animation: fadeSlideUp 0.32s ease-out both; }
    section[data-testid="stSidebar"] .stButton > button { animation: fadeSlideUp 0.3s ease-out both; }
    section[data-testid="stSidebar"] div[data-testid="stVerticalBlockBorderWrapper"] { animation: fadeSlideUp 0.35s ease-out both; }
    header[data-testid="stHeader"] { background: transparent; }
    div[data-testid="collapsedControl"] { visibility: visible !important; }
    .block-container { padding-top: 1.4rem; padding-bottom: 3rem; max-width: 1100px; }

    .stApp { background: radial-gradient(ellipse 1200px 600px at 50% -10%, #14181f 0%, #000000 55%); }
    /* Wider default sidebar (Streamlit's stock default is 21rem/336px). Using
       min-width rather than width: it sets the floor a fresh session opens
       at without pinning it there — the built-in drag handle still lets
       people size it up (or back down to this floor) after that. */
    section[data-testid="stSidebar"] {
        background: #1C1C1E; border-right: 1px solid rgba(255,255,255,0.08);
        min-width: 440px;
    }

    @media (max-width: 640px) {
        section[data-testid="stSidebar"] {
            min-width: 82vw !important; max-width: 82vw !important;
            box-shadow: 4px 0 24px rgba(0,0,0,0.5);
        }
        section[data-testid="stSidebar"] div[data-testid="stVerticalBlock"] { gap: 0.6rem; }
    }

    /* Custom scrollbar */
    ::-webkit-scrollbar { width: 10px; height: 10px; }
    ::-webkit-scrollbar-track { background: transparent; }
    ::-webkit-scrollbar-thumb { background: rgba(255,255,255,0.15); border-radius: 8px; }
    ::-webkit-scrollbar-thumb:hover { background: rgba(48,209,88,0.35); }

    .hero { display:flex; align-items:center; gap:16px; margin-bottom: 6px; }
    .hero img { width:52px; height:52px; border-radius:13px; box-shadow: 0 6px 20px rgba(48,209,88,0.15); }
    .hero-title {
        font-family: 'Poppins', sans-serif; font-size: 1.35rem; font-weight:700; margin:0;
        color: #FFFFFF; letter-spacing: -0.01em;
    }
    .hero-sub { color:#98989D; font-size:0.85rem; margin-top:2px; }

    /* ---------- Stepper ---------- */
    .stepper { display:flex; align-items:center; gap:0; margin: 28px 0 8px 0; }
    .step-item { display:flex; align-items:center; gap:10px; flex:1; }
    .step-circle {
        width:30px; height:30px; border-radius:50%; display:flex; align-items:center; justify-content:center;
        font-weight:700; font-size:0.85rem; flex-shrink:0; transition: all 0.3s ease;
    }
    .step-circle.done { background:#30D158; color:#000; }
    .step-circle.active {
        background:#30D158; color:#000;
        box-shadow: 0 0 0 4px rgba(48,209,88,0.22), 0 0 16px rgba(48,209,88,0.35);
        animation: pulse-glow 2.2s ease-in-out infinite;
    }
    .step-circle.todo { background:#2C2C2E; color:#98989D; border:1px solid rgba(255,255,255,0.12); }
    @keyframes pulse-glow {
        0%, 100% { box-shadow: 0 0 0 4px rgba(48,209,88,0.22), 0 0 16px rgba(48,209,88,0.35); }
        50% { box-shadow: 0 0 0 6px rgba(48,209,88,0.14), 0 0 22px rgba(48,209,88,0.45); }
    }
    .step-label { font-size:0.9rem; font-weight:600; }
    .step-label.active-label { color:#FFFFFF; }
    .step-label.inactive-label { color:#98989D; }
    .step-line { flex:1; height:1px; background:rgba(255,255,255,0.12); margin: 0 12px; }
    .step-line.done-line { background: linear-gradient(90deg, #30D158, rgba(48,209,88,0.4)); }

    /* ---------- Big numbers ---------- */
    .big-number-card {
        background: #1C1C1E;
        border:1px solid rgba(255,255,255,0.06); border-radius:16px;
        padding:18px 20px; text-align:left;
    }
    .big-number-label { color:#98989D; font-size:0.78rem; font-weight:500; }
    .big-number-value { color:#FFFFFF; font-size:1.9rem; font-weight:700; letter-spacing:-0.02em; line-height:1.15; margin-top:4px; font-family:'Poppins',sans-serif; }
    .big-number-value.accent { color:#30D158; }
    .big-number-value.warn { color:#FF453A; }

    div[data-testid="stMetric"] {
        background: #1C1C1E;
        border: 1px solid rgba(255,255,255,0.08);
        padding: 18px 16px 14px 16px;
        border-radius: 14px;
    }
    div[data-testid="stMetricLabel"] { color:#98989D !important; font-size:0.85rem !important; }
    div[data-testid="stMetricValue"] { color:#FFFFFF !important; font-weight:800 !important; }

    .section-card {
        background: #1C1C1E;
        border: 1px solid rgba(255,255,255,0.06);
        border-radius: 16px;
        padding: 20px 22px 8px 22px;
        margin-bottom: 16px;
    }
    .section-title { font-family:'Inter', sans-serif; font-weight:600; font-size:1.02rem; margin-bottom:2px; color:#FFFFFF; letter-spacing:-0.005em; }
    .section-hint { color:#98989D; font-size:0.85rem; margin-bottom:14px; line-height:1.5; }

    .cutlist-row {
        background: #232326;
        border-left: 3px solid #30D158;
        border-radius: 10px;
        padding: 12px 16px;
        margin-bottom: 7px;
        color:#FFFFFF;
        transition: background 0.18s ease, transform 0.18s ease;
    }
    .cutlist-row:hover { background: #2A2A2D; transform: translateX(2px); }

    .data-row {
        display:flex; align-items:center; justify-content:space-between;
        background:#232326; border-radius: 12px; padding: 14px 16px; margin-bottom: 8px;
        gap: 14px; transition: background 0.18s ease;
    }
    .data-row:hover { background: #2A2A2D; }
    .data-row-left { display:flex; align-items:center; gap: 12px; min-width: 0; }
    .data-row-dot { width: 10px; height: 10px; border-radius: 50%; flex-shrink:0; }
    .data-row-name { color:#FFFFFF; font-weight:600; font-size:0.92rem; }
    .data-row-meta { color:#98989D; font-size:0.76rem; margin-top:1px; }
    .data-row-stats { display:flex; align-items:center; gap: 22px; flex-shrink:0; }
    .data-stat { text-align:right; }
    .data-stat-value { color:#FFFFFF; font-weight:700; font-size:0.9rem; font-family:'Poppins',sans-serif; }
    .data-stat-label { color:#6E6E73; font-size:0.68rem; text-transform:uppercase; letter-spacing:0.04em; margin-top:1px; }
    .data-stat-value.warn { color:#FF9F0A; }
    .data-stat-value.bad { color:#FF453A; }
    .hero-card { text-align:center; padding-top:26px; padding-bottom:22px; }
    .hero-verdict { color:#FFFFFF; font-weight:700; font-size:1.25rem; letter-spacing:-0.01em; margin-bottom:8px; }
    .hero-amount { color:#FFFFFF; font-weight:800; font-size:2.6rem; font-family:'Poppins',sans-serif; letter-spacing:-0.02em; }
    .hero-amount-sub { color:#6E6E73; font-size:1.1rem; font-weight:600; margin-left:2px; }
    .hero-sub { color:#98989D; font-size:0.85rem; margin-top:6px; }

    .score-card { text-align:center; padding:8px 0 4px 0; }
    .score-value { color:#FFFFFF; font-weight:800; font-size:3.2rem; font-family:'Poppins',sans-serif; letter-spacing:-0.02em; line-height:1; }
    .score-card.learning .score-value { color:#6E6E73; }
    .score-label { color:#98989D; font-size:0.82rem; margin-top:4px; }
    .score-status { display:inline-block; margin-top:8px; padding:3px 12px; border-radius:999px; font-size:0.74rem; font-weight:700; }
    .score-status.good { background:rgba(48,209,88,0.15); color:#30D158; }
    .score-status.warn { background:rgba(255,159,10,0.15); color:#FF9F0A; }
    .score-status.bad { background:rgba(255,69,58,0.15); color:#FF453A; }
    .score-sub { color:#6E6E73; font-size:0.8rem; margin-top:4px; }
    .score-hint { color:#98989D; font-size:0.82rem; margin-top:10px; max-width:320px; margin-left:auto; margin-right:auto; line-height:1.5; }
    .score-bars { margin-top:22px; text-align:left; display:flex; flex-direction:column; gap:10px; }
    .score-bar-row { display:flex; align-items:center; gap:10px; }
    .score-bar-name { color:#C7C7CC; font-size:0.8rem; width:100px; flex-shrink:0; }
    .score-bar-track { flex:1; height:6px; border-radius:999px; background:rgba(255,255,255,0.08); overflow:hidden; }
    .score-bar-fill { height:100%; border-radius:999px; }
    .score-bar-pct { color:#98989D; font-size:0.78rem; width:28px; text-align:right; flex-shrink:0; }

    .score-rings-wrap { display:flex; align-items:center; gap:28px; flex-wrap:wrap; padding: 6px 0 4px 0; }
    .score-ring-center { position:relative; width:176px; height:176px; flex-shrink:0; }
    .score-ring-center svg { position:absolute; top:0; left:0; }
    .score-ring-center-text { position:absolute; inset:0; display:flex; flex-direction:column; align-items:center; justify-content:center; text-align:center; }
    .score-ring-center-value { color:#FFFFFF; font-weight:800; font-size:1.8rem; font-family:'Poppins',sans-serif; letter-spacing:-0.02em; line-height:1; }
    .score-ring-center-value.learning { color:#C7C7CC; }
    .score-ring-center-caption { color:#6E6E73; font-size:0.68rem; text-transform:uppercase; letter-spacing:0.04em; margin-top:1px; line-height:1.2; }

    .quiet-card {
        background:#232326; border-radius:14px; padding:18px 18px 14px 18px; margin-bottom:8px;
        transition: background 0.18s ease;
    }
    .quiet-card:hover { background:#28282B; }
    .quiet-card-top { display:flex; align-items:center; justify-content:space-between; margin-bottom:10px; }
    .quiet-card-name { color:#FFFFFF; font-weight:700; font-size:0.98rem; letter-spacing:0.01em; }
    .quiet-card-key { color:#FFFFFF; font-size:1.05rem; margin-bottom:4px; }
    .quiet-card-key b { color:#30D158; }
    .quiet-card-meta { color:#6E6E73; font-size:0.78rem; }

    .rec-header { display:flex; align-items:center; gap:10px; flex-wrap:wrap; margin-bottom:4px; }
    .decision-pill { display:inline-block; padding:3px 11px; border-radius:999px; font-size:0.72rem; font-weight:800; letter-spacing:0.03em; }
    .decision-pill.cancel { background:rgba(255,69,58,0.16); color:#FF453A; }
    .decision-pill.switch { background:rgba(100,210,255,0.16); color:#64D2FF; }
    .decision-pill.keep { background:rgba(48,209,88,0.16); color:#30D158; }
    .decision-pill.learning { background:rgba(152,152,157,0.16); color:#98989D; }
    .rec-saving { color:#98989D; font-size:0.82rem; }
    .rec-saving b { color:#FFFFFF; }
    .rec-confidence { color:#98989D; font-size:0.82rem; }
    .rec-confidence b { color:#FFFFFF; }
    .rec-evidence-list { margin:4px 0 0 0; padding-left:18px; color:#C7C7CC; font-size:0.82rem; line-height:1.65; }
    .rec-evidence-list li { margin-bottom:2px; }

    .scenario-card {
        background:#232326; border-radius:14px; padding:16px 16px 14px 16px;
        border: 1px solid rgba(255,255,255,0.07); height: 100%;
        display:flex; flex-direction:column; gap:6px;
    }
    .scenario-card.recommended { border-color: rgba(48,209,88,0.5); box-shadow: 0 0 0 1px rgba(48,209,88,0.25) inset; }
    .scenario-name { color:#FFFFFF; font-weight:700; font-size:0.92rem; }
    .scenario-badge { display:inline-block; padding:2px 9px; border-radius:999px; font-size:0.65rem; font-weight:700; background:rgba(48,209,88,0.15); color:#30D158; letter-spacing:0.02em; text-transform:uppercase; width:fit-content; }
    .scenario-desc { color:#98989D; font-size:0.78rem; line-height:1.4; }
    .scenario-savings { color:#30D158; font-weight:800; font-size:1.35rem; font-family:'Poppins',sans-serif; margin-top:2px; }
    .scenario-apps { color:#6E6E73; font-size:0.74rem; }

    .recap-card {
        background: radial-gradient(ellipse 500px 300px at 30% -20%, rgba(48,209,88,0.18) 0%, #1C1C1E 60%);
        border: 1px solid rgba(255,255,255,0.08); border-radius:20px; padding:26px 24px; text-align:center;
    }
    .recap-eyebrow { color:#98989D; font-size:0.75rem; letter-spacing:0.06em; text-transform:uppercase; margin-bottom:6px; }
    .recap-hero { color:#FFFFFF; font-weight:800; font-size:2.4rem; font-family:'Poppins',sans-serif; letter-spacing:-0.02em; }
    .recap-sub { color:#C7C7CC; font-size:0.85rem; margin-top:6px; }
    .recap-row { display:flex; justify-content:center; gap:26px; margin-top:18px; flex-wrap:wrap; }
    .recap-stat-value { color:#FFFFFF; font-weight:700; font-size:1.1rem; font-family:'Poppins',sans-serif; }
    .recap-stat-label { color:#6E6E73; font-size:0.68rem; text-transform:uppercase; letter-spacing:0.04em; }

    .data-header-row {
        display:flex; justify-content:space-between; padding: 0 16px 8px 16px;
        color:#6E6E73; font-size:0.7rem; text-transform:uppercase; letter-spacing:0.04em;
    }
    @media (max-width: 640px) {
        .data-row { flex-wrap: wrap; }
        .data-row-stats { gap: 14px; }
    }

    .stTabs [data-baseweb="tab-list"] { gap: 4px; border-bottom: 1px solid rgba(255,255,255,0.08); }
    .stTabs [data-baseweb="tab"] { background-color: transparent; border-radius: 8px 8px 0 0; padding: 8px 18px; color: #98989D; }
    .stTabs [data-baseweb="tab"]:hover { color: #FFFFFF; }
    .stTabs [aria-selected="true"] {
        background-color: transparent !important; color: #30D158 !important; font-weight: 600;
        border-bottom: 2px solid #30D158;
    }

    .badge { display:inline-block; padding: 3px 12px; border-radius: 999px; font-size: 0.75rem; font-weight:600; background: rgba(255,159,10,0.15); color:#FF9F0A; margin-bottom: 10px; }
    .status-ok { display:inline-block; padding: 3px 12px; border-radius: 999px; font-size: 0.75rem; font-weight:600; background: rgba(48,209,88,0.15); color:#30D158; margin-bottom: 10px; }
    .status-error { display:inline-block; padding: 3px 12px; border-radius: 999px; font-size: 0.75rem; font-weight:600; background: rgba(255,69,58,0.15); color:#FF453A; margin-bottom: 10px; }

    /* ---------- Buttons ---------- */
    .stButton > button {
        border-radius: 12px !important;
        font-weight: 600 !important;
        border: 1px solid rgba(255,255,255,0.1) !important;
        transition: transform 0.35s cubic-bezier(0.22,1,0.36,1),
                    box-shadow 0.35s cubic-bezier(0.22,1,0.36,1),
                    border-color 0.35s ease, background-color 0.35s ease !important;
    }
    .stButton > button:hover {
        transform: translateY(-1px);
        border-color: rgba(48,209,88,0.4) !important;
        box-shadow: 0 4px 14px rgba(48,209,88,0.15);
    }
    .stButton > button:active {
        transform: translateY(0) scale(0.97);
        transition: transform 0.12s ease !important;
    }
    .stButton > button[kind="primary"] {
        box-shadow: 0 4px 16px rgba(48,209,88,0.25) !important;
    }
    .stButton > button[kind="primary"]:hover {
        box-shadow: 0 6px 22px rgba(48,209,88,0.4) !important;
    }
    .stDownloadButton > button {
        transition: transform 0.35s cubic-bezier(0.22,1,0.36,1), box-shadow 0.35s ease !important;
    }
    /* Sparkle on the "Ask WorthWatching" chat trigger keeps gently glowing
       so the entry point reads as alive/AI-powered rather than static. */
    @keyframes sparkleShine {
        0%, 100% { text-shadow: 0 0 2px rgba(48,209,88,0.35); color: #30D158; }
        50% { text-shadow: 0 0 10px rgba(48,209,88,0.95), 0 0 18px rgba(48,209,88,0.5); color: #7CF0AA; }
    }
    .st-key-chat_trigger button p::first-letter {
        animation: sparkleShine 1.8s ease-in-out infinite;
    }
    .stDownloadButton > button:hover { transform: translateY(-1px); }
    .stDownloadButton > button:active { transform: translateY(0) scale(0.97); transition: transform 0.12s ease !important; }

    /* ---------- Inputs / data editor ---------- */
    div[data-testid="stDataFrame"], div[data-testid="stDataEditor"] {
        border-radius: 14px !important; overflow: hidden;
        border: 1px solid rgba(255,255,255,0.08) !important;
    }
    div[data-testid="stFileUploaderDropzone"] {
        border-radius: 14px !important;
        border: 1px dashed rgba(255,255,255,0.18) !important;
        transition: border-color 0.2s ease;
    }
    div[data-testid="stFileUploaderDropzone"]:hover { border-color: rgba(48,209,88,0.5) !important; }

    /* ---------- Option cards (Step 2 source picker) ---------- */
    div[role="radiogroup"] { gap: 6px; }

    /* ---------- Entrance animations ---------- */
    @keyframes fadeSlideUp {
        from { opacity: 0; transform: translateY(10px); }
        to { opacity: 1; transform: translateY(0); }
    }
    .section-card, .big-number-card {
        animation: fadeSlideUp 0.6s cubic-bezier(0.22,1,0.36,1) both;
    }
    div[data-testid="column"]:nth-of-type(1) .big-number-card { animation-delay: 0.02s; }
    div[data-testid="column"]:nth-of-type(2) .big-number-card { animation-delay: 0.08s; }
    div[data-testid="column"]:nth-of-type(3) .big-number-card { animation-delay: 0.14s; }

    /* ---------- Spend bar (Apple Card / Wallet style) ---------- */
    .spend-bar-track {
        display:flex; width:100%; height:14px; border-radius:999px; overflow:hidden;
        background:#000; gap:2px; margin-bottom: 18px;
    }
    .spend-bar-segment {
        height:100%; transform-origin:left center;
        animation: growSegment 0.7s cubic-bezier(0.22,1,0.36,1) both;
    }
    @keyframes growSegment { from { transform: scaleX(0); } to { transform: scaleX(1); } }
    .spend-legend-row {
        display:flex; align-items:center; justify-content:space-between;
        padding:9px 0; border-bottom:1px solid rgba(255,255,255,0.06);
    }
    .spend-legend-row:last-child { border-bottom:none; }
    .spend-legend-left { display:flex; align-items:center; gap:10px; }
    .spend-dot { width:10px; height:10px; border-radius:50%; flex-shrink:0; }
    .spend-cat-name { font-weight:600; color:#FFFFFF; font-size:0.93rem; }
    .spend-cat-amount { color:#98989D; font-size:0.88rem; }
    .spend-cat-pct { font-weight:700; color:#FFFFFF; font-size:0.93rem; font-family:'Poppins',sans-serif; }

    /* ---------- Agent status ---------- */
    div[data-testid="stStatusWidget"] {
        border-radius: 14px !important; border: 1px solid rgba(255,255,255,0.08) !important;
        background: #16171A !important;
    }

    /* ---------- Splash / intro screen ---------- */
    .splash-wrap { display:flex; flex-direction:column; align-items:center; justify-content:center; text-align:center; padding: 100px 20px 50px 20px; }
    .splash-logo { width:120px; height:120px; border-radius:28px; box-shadow:0 24px 70px rgba(48,209,88,0.28); animation: splashPop 0.7s cubic-bezier(0.22,1,0.36,1) both; }
    .splash-title { font-family:'Poppins',sans-serif; font-weight:800; font-size:2.2rem; color:#FFFFFF; margin-top:26px; letter-spacing:-0.02em; animation: fadeSlideUp 0.6s ease-out 0.25s both; }
    .splash-sub { color:#98989D; font-size:1rem; margin-top:8px; animation: fadeSlideUp 0.6s ease-out 0.42s both; }
    @keyframes splashPop {
        0% { opacity:0; transform: scale(0.55) rotate(-10deg); }
        70% { opacity:1; transform: scale(1.06) rotate(2deg); }
        100% { opacity:1; transform: scale(1) rotate(0deg); }
    }

    /* ---------- Conversational entry ---------- */
    .chat-bot-bubble {
        background:#1C1C1E; border:1px solid rgba(255,255,255,0.07);
        border-radius:16px 16px 16px 4px; padding:12px 16px; margin-bottom:12px;
        color:#EDEDED; font-size:0.92rem; max-width:92%;
        animation: fadeSlideUp 0.35s ease-out both;
    }
    .chat-app-card {
        background:#1C1C1E; border:1px solid rgba(255,255,255,0.07);
        border-radius:14px; padding:14px 16px 4px 16px; margin-bottom:10px;
        animation: fadeSlideUp 0.35s ease-out both;
    }
    .chat-app-card .chat-app-name { font-weight:700; color:#FFFFFF; font-size:0.98rem; margin-bottom:6px; }

    /* ---------- View nav pills ---------- */
    .nav-pills { display:flex; gap:8px; margin: 4px 0 18px 0; }

    /* ---------- Highlight / CTA card ---------- */
    .highlight-card {
        background: linear-gradient(135deg, rgba(48,209,88,0.14), rgba(48,209,88,0.03));
        border: 1px solid rgba(48,209,88,0.28);
        border-radius: 16px;
        padding: 18px 20px;
        margin-bottom: 16px;
    }
    .highlight-card .highlight-label { color:#98989D; font-size:0.78rem; margin-bottom:4px; }
    .highlight-card .highlight-app { color:#FFFFFF; font-size:1.15rem; font-weight:700; font-family:'Poppins',sans-serif; }
    .highlight-card .highlight-sub { color:#C7C7CC; font-size:0.85rem; margin-top:2px; }

    .hint-card {
        border: 1px dashed rgba(255,255,255,0.14);
        border-radius: 14px;
        padding: 14px 18px;
        color: #98989D;
        font-size: 0.85rem;
        margin-bottom: 16px;
    }

    /* ---------- Sidebar chat ---------- */
    section[data-testid="stSidebar"] div[data-testid="stChatMessage"] {
        padding: 6px 0;
    }
    section[data-testid="stSidebar"] div[data-testid="stChatMessageAvatarAssistant"],
    section[data-testid="stSidebar"] div[data-testid="stChatMessageAvatarUser"] {
        width: 22px; height: 22px;
    }
    section[data-testid="stSidebar"] .stChatMessage p { font-size: 0.82rem; line-height: 1.4; }
    section[data-testid="stSidebar"] .stButton > button {
        font-size: 0.76rem !important; padding: 5px 10px !important;
        border-radius: 999px !important; min-height: 0 !important;
        background: #1C1C1E !important; border-color: rgba(255,255,255,0.1) !important;
    }
    section[data-testid="stSidebar"] .stButton > button:hover {
        border-color: rgba(48,209,88,0.5) !important; color: #30D158 !important;
    }
    .chip-row-label { color:#6E6E73; font-size:0.7rem; text-transform:uppercase; letter-spacing:0.05em; margin: 10px 0 4px 0; }

    /* ---------- Activity rings (Vitals) ---------- */
    .rings-wrap { display:flex; align-items:center; gap:28px; flex-wrap:wrap; padding: 6px 0 18px 0; }
    .ring-legend { flex:1; min-width:220px; }
    .ring-legend-row { display:flex; align-items:center; gap:12px; padding:9px 0; border-bottom:1px solid rgba(255,255,255,0.06); }
    .ring-legend-row:last-child { border-bottom:none; }
    .ring-legend-dot { width:12px; height:12px; border-radius:50%; flex-shrink:0; }
    .ring-legend-label { font-weight:600; color:#FFFFFF; font-size:0.95rem; }
    .ring-legend-sub { color:#98989D; font-size:0.82rem; }
    .ring-legend-pct { margin-left:auto; font-weight:800; font-family:'Poppins',sans-serif; font-size:1.05rem; color:#FFFFFF; }
    </style>
    """,
    unsafe_allow_html=True,
)


# ============================================================
# OCR helpers (screenshot preprocessing + parsing)
# ============================================================
def preprocess_screenshot(img: "Image.Image") -> "Image.Image":
    """Prep an iPhone Screen Time screenshot for OCR: iOS dark mode text is
    light-on-dark, which Tesseract reads poorly, so invert to dark-on-light,
    boost contrast, and upscale small text."""
    gray = img.convert("L")
    inverted = ImageOps.invert(gray)
    contrasted = ImageEnhance.Contrast(inverted).enhance(2.5)
    w, h = contrasted.size
    return contrasted.resize((w * 3, h * 3), Image.LANCZOS)


_UNIT_PAT = re.compile(r"(\d+)\s*(h|m|s)\b", re.IGNORECASE)


def _clean_label(s: str) -> str:
    s = re.sub(r"[^A-Za-z ]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def _fix_ocr_digits(line: str) -> str:
    line = re.sub(r"\bO(?=[hms]\b)", "0", line, flags=re.IGNORECASE)
    line = re.sub(r"\b[ilIL](?=[hms]\b)", "1", line)
    line = re.sub(r"\bO(\d)", r"0\1", line)
    return line


def _is_duration_only(s: str) -> bool:
    return bool(re.fullmatch(r"\s*(?:\d+\s*h)?\s*(?:\d+\s*m)?\s*(?:\d+\s*s)?\s*", s)) and bool(re.search(r"\d", s))


def _sum_duration(matches) -> float:
    hours = minutes = seconds = 0
    for m in matches:
        value, unit = int(m.group(1)), m.group(2).lower()
        if unit == "h":
            hours = value
        elif unit == "m":
            minutes = value
        elif unit == "s":
            seconds = value
    return round(hours * 60 + minutes + seconds / 60, 1)


def _match_known_app(label: str, known_apps: list[str], cutoff: float = 0.65) -> str | None:
    if not label or len(label) < 2:
        return None
    low = label.lower()
    if low in APP_NAME_ALIASES and APP_NAME_ALIASES[low] in known_apps:
        return APP_NAME_ALIASES[low]
    best = difflib.get_close_matches(label, known_apps, n=1, cutoff=cutoff)
    if best:
        return best[0]
    alias_keys = [k for k, v in APP_NAME_ALIASES.items() if v in known_apps]
    best_alias = difflib.get_close_matches(low, alias_keys, n=1, cutoff=cutoff)
    if best_alias:
        return APP_NAME_ALIASES[best_alias[0]]
    return None


def parse_screentime_text(text: str, known_apps: list[str]) -> list[tuple[str, float]]:
    """Parse OCR'd Screen Time list text into (app, minutes) pairs, keeping
    only apps that match the user's subscriptions list."""
    results = []
    pending_app = None
    for raw_line in text.splitlines():
        line = raw_line.strip().strip(">&").strip()
        if not line:
            continue
        line = _fix_ocr_digits(line)

        if _is_duration_only(line):
            if pending_app:
                matches = list(_UNIT_PAT.finditer(line))
                results.append((pending_app, _sum_duration(matches)))
                pending_app = None
            continue

        matches = list(_UNIT_PAT.finditer(line))
        if matches:
            label = _clean_label(line[: matches[0].start()])
            app = _match_known_app(label, known_apps) if label else None
            if app:
                results.append((app, _sum_duration(matches)))
            pending_app = None
            continue

        label = _clean_label(line)
        app = _match_known_app(label, known_apps)
        if app:
            pending_app = app
    return results


def rule_based_verdict(row, weeks_tracked: int) -> str:
    """A punchy, personalized-feeling one-liner per subscription, built
    entirely from rules — no API key required. Folds in the price-hike
    signal so a recent increase actively pushes the recommendation, not
    just sits in a separate section."""
    app = row["app"]
    annual = row["annual_cost_inr"]
    hours = row["total_hours"]
    idle_weeks = row["zero_usage_weeks"]
    hike = row.get("price_hike_pct")
    has_hike = pd.notna(hike)
    hike_note = f" On top of that, it just got {hike:.0f}% more expensive." if has_hike else ""
    LOW_USAGE_HOURS = 1.0  # barely-used threshold for the tracked window

    if idle_weeks >= weeks_tracked and weeks_tracked > 0:
        base = f"You paid ₹{annual:,.0f} for {app} this year and didn't open it once — this is your clearest cut."
        return base + (f" And it recently rose {hike:.0f}% in price, so cutting it saves even more." if has_hike else "")

    # Low usage + a recent price hike is the strongest signal to actually
    # cancel, not just "reconsider" — make that recommendation explicit.
    if has_hike and hours < LOW_USAGE_HOURS:
        return (
            f"Cancel {app}: you've only used it {hours:.1f} hrs this window and the price just jumped "
            f"{hike:.0f}% (₹{row['previous_cost_inr']:,.0f} → ₹{row['cost_inr']:,.0f}) — you're paying more for something you barely touch."
        )

    if hours >= 0.1 and pd.notna(row["cost_per_hour_inr"]) and row["cost_per_hour_inr"] not in (float("inf"),) and row["cost_per_hour_inr"] > 200:
        return f"{app} is costing you ₹{row['cost_per_hour_inr']:,.0f} per hour watched — that's expensive for how little you're using it.{hike_note}"
    if has_hike and hike >= 20:
        return f"{app} just got {hike:.0f}% more expensive (₹{row['previous_cost_inr']:,.0f} → ₹{row['cost_inr']:,.0f}) — worth checking if it's still worth it at the new price."
    if hours >= LOW_USAGE_HOURS:
        return f"You're getting real use out of {app} ({hours:.1f} hrs tracked) — worth keeping for now.{hike_note}"
    if hours > 0:
        return f"Only {hours:.1f} hrs of {app} tracked so far — too little to call it either way yet, keep watching this one.{hike_note}"
    return f"{app} costs ₹{annual:,.0f}/year with no usage data yet — track a few more weeks to be sure.{hike_note}"


def get_ai_verdicts(rows: list[dict], api_key: str) -> tuple[dict[str, str] | None, str | None]:
    """Try to get short AI-written verdicts for flagged subscriptions.
    Returns (verdicts, None) on success or (None, error_message) on any
    failure, so the caller can fall back to rule-based text *and* tell the
    user why, instead of failing silently."""
    if not ANTHROPIC_AVAILABLE:
        return None, "The 'anthropic' package isn't installed. Run `pip install anthropic` and restart the app."
    if not api_key:
        return None, None

    try:
        client = anthropic.Anthropic(api_key=api_key)

        def _fmt_row(r):
            line = (
                f"- {r['app']}: ₹{r['annual_cost_inr']:,.0f}/yr, {r['total_hours']:.1f} hrs used, "
                f"{r['zero_usage_weeks']}/{r['weeks_tracked']} idle weeks"
            )
            if r.get("price_hike_pct") and r["price_hike_pct"] > 0:
                line += f", price just rose {r['price_hike_pct']:.0f}%"
            return line

        lines = "\n".join(_fmt_row(r) for r in rows)
        prompt = (
            "For each subscription below, write ONE short, punchy sentence (max 20 words) telling the "
            "person whether to keep or cancel it, referencing the numbers. If an app has both low/no usage "
            "AND a recent price increase, explicitly recommend canceling it — that combination is the "
            "strongest possible signal. Reply with one line per app, formatted exactly as "
            "'AppName: <sentence>' and nothing else.\n\n" + lines
        )
        resp = client.messages.create(
            model="claude-3-5-haiku-20241022",
            max_tokens=400,
            messages=[{"role": "user", "content": prompt}],
        )
        text = resp.content[0].text
        verdicts = {}
        for line in text.splitlines():
            if ":" in line:
                name, sentence = line.split(":", 1)
                verdicts[name.strip("- ").strip()] = sentence.strip()
        if not verdicts:
            return None, "The AI response didn't come back in the expected format — try again."
        return verdicts, None
    except Exception as e:
        return None, f"Couldn't reach the Anthropic API: {e}"


@st.cache_data(ttl=3600, show_spinner=False)
def fetch_price_hike_news(app_name: str, max_items: int = 2) -> list[dict]:
    """Pull recent headlines about a subscription's pricing from Google
    News' free RSS search — no API key required. Fails silently (returns
    an empty list) on any network or parsing issue."""
    try:
        query = urllib.parse.quote(f"{app_name} subscription price India")
        url = f"https://news.google.com/rss/search?q={query}&hl=en-IN&gl=IN&ceid=IN:en"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=6) as resp:
            data = resp.read()
        root = ET.fromstring(data)
        items = []
        for item in root.findall(".//item")[:max_items]:
            title = (item.findtext("title") or "").strip()
            link = (item.findtext("link") or "").strip()
            pub_date = (item.findtext("pubDate") or "").strip()
            if title and link:
                items.append({"title": title, "link": link, "pub_date": pub_date})
        return items
    except Exception:
        return []


def build_savings_scenarios(ranked_df: "pd.DataFrame", weeks_tracked: int) -> list[dict]:
    """Agentic scenario simulator: instead of a single flat cut-list, work
    out a few different strategies a user could take and what each would
    actually save, so the recommendation feels reasoned rather than
    one-size-fits-all."""
    if ranked_df.empty:
        return []
    idle = ranked_df[ranked_df["zero_usage_weeks"] >= weeks_tracked]
    non_idle_ranked = ranked_df[ranked_df["zero_usage_weeks"] < weeks_tracked].sort_values("_score", ascending=False)

    scenarios = []
    scenarios.append({
        "name": "Easy wins",
        "desc": "No lifestyle changes. Cancel subscriptions you haven't used.",
        "apps": idle["app"].tolist(),
        "recommended": False,
    })
    balanced_extra = non_idle_ranked.head(1)["app"].tolist() if not non_idle_ranked.empty else []
    scenarios.append({
        "name": "Smart savings",
        "desc": "Cancel unused subscriptions and downgrade poor-value plans.",
        "apps": idle["app"].tolist() + balanced_extra,
        "recommended": True,
    })
    half_n = max(1, len(ranked_df) // 2)
    scenarios.append({
        "name": "Max savings",
        "desc": "Cut everything that isn't delivering strong value.",
        "apps": ranked_df.sort_values("_score", ascending=False).head(half_n)["app"].tolist(),
        "recommended": False,
    })

    for s in scenarios:
        s["apps"] = list(dict.fromkeys(s["apps"]))
        s["savings"] = float(ranked_df[ranked_df["app"].isin(s["apps"])]["annual_cost_inr"].sum())
    return scenarios


def render_count_up(value: float, prefix: str = "₹", suffix: str = "/year", height: int = 70, key: str = "counter") -> None:
    """Animated ticking number, so the running-savings figure feels alive
    as the user checks/unchecks apps instead of just snapping to a new value."""
    components.html(
        f"""
        <div style="font-family:'Poppins',sans-serif;text-align:center;">
            <div id="{key}" style="color:#30D158;font-weight:800;font-size:2.1rem;letter-spacing:-0.02em;">
                {prefix}0{suffix}
            </div>
        </div>
        <script>
        (function() {{
            const target = {value};
            const el = document.getElementById("{key}");
            const start = performance.now();
            const dur = 700;
            function frame(now) {{
                const t = Math.min(1, (now - start) / dur);
                const eased = 1 - Math.pow(1 - t, 3);
                const val = target * eased;
                el.textContent = "{prefix}" + Math.round(val).toLocaleString('en-IN') + "{suffix}";
                if (t < 1) requestAnimationFrame(frame);
            }}
            requestAnimationFrame(frame);
        }})();
        </script>
        """,
        height=height,
    )


def switch_dashboard_view(view: str) -> None:
    """Change which dashboard tab is showing and rerun. Also flags that the
    browser should scroll back to the top: the dashboard is a single long
    page under the hood, so without this a click near the bottom of one tab
    (e.g. 'See action plan') would leave the new tab's content scrolled to
    wherever the old scroll offset happened to land instead of its start."""
    st.session_state.dashboard_view = view
    st.session_state.scroll_to_top = True
    st.rerun()


def render_activity_rings(metrics: list[dict]) -> str:
    """Build an Apple Fitness-style set of concentric progress rings as
    inline SVG. `metrics` is a list of up to 3 dicts: {label, color, pct}."""
    radii = [80, 60, 40]
    width = 13
    cx = cy = 100
    circles = []
    keyframes = []
    for i, (m, r) in enumerate(zip(metrics, radii)):
        pct = max(0.0, min(100.0, m["pct"]))
        circumference = 2 * math.pi * r
        offset_final = circumference * (1 - pct / 100)
        circles.append(
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="#2C2C2E" stroke-width="{width}" />'
        )
        circles.append(
            f'<circle class="ring-prog-{i}" cx="{cx}" cy="{cy}" r="{r}" fill="none" '
            f'stroke="{m["color"]}" stroke-width="{width}" stroke-linecap="round" '
            f'stroke-dasharray="{circumference:.2f}" stroke-dashoffset="{circumference:.2f}" '
            f'transform="rotate(-90 {cx} {cy})" />'
        )
        keyframes.append(
            f'.ring-prog-{i} {{ animation: ringDraw{i} 1.1s cubic-bezier(0.22,1,0.36,1) {0.15 * i:.2f}s forwards; }}'
            f'@keyframes ringDraw{i} {{ to {{ stroke-dashoffset: {offset_final:.2f}; }} }}'
        )
    style = f"<style>{''.join(keyframes)}</style>"
    svg = f'<svg viewBox="0 0 200 200" width="176" height="176">{"".join(circles)}</svg>'
    return style + svg


_PLAN_PRICE_PAT = re.compile(r"(?:₹|Rs\.?|INR)\s*([\d,]{2,6})", re.IGNORECASE)


def find_cheaper_plan_mention(articles: list[dict], monthly_cost_inr: float):
    """Scan fetched news headlines for a rupee amount cheaper than what the
    user currently pays per month — e.g. a new lower-priced or mobile-only
    plan. Returns (price, source_article) for the cheapest mention found,
    or None. This is what lets a low-usage app get a 'switch plans' nudge
    instead of a flat cancel recommendation when the news itself points to
    a cheaper way to stay subscribed."""
    if not monthly_cost_inr or monthly_cost_inr <= 0:
        return None
    candidates = []
    for a in articles:
        for m in _PLAN_PRICE_PAT.finditer(a.get("title", "")):
            try:
                value = float(m.group(1).replace(",", ""))
            except ValueError:
                continue
            if 0 < value < monthly_cost_inr:
                candidates.append((value, a))
    if not candidates:
        return None
    return min(candidates, key=lambda c: c[0])


def _consecutive_decline_weeks(app: str, screen_df: "pd.DataFrame | None") -> int:
    """How many of the most recent tracked weeks show usage strictly lower
    than the week before — the basis of the trend signal below."""
    if screen_df is None or screen_df.empty:
        return 0
    sub = screen_df[screen_df["app"] == app].sort_values("week_start")
    minutes = sub["minutes_used"].tolist()
    if len(minutes) < 2:
        return 0
    streak = 0
    for i in range(len(minutes) - 1, 0, -1):
        if minutes[i] < minutes[i - 1]:
            streak += 1
        else:
            break
    return streak


def evidence_confidence_fraction(weeks_tracked: int) -> float:
    """Shared tiering: how much a given number of tracked weeks is worth
    trusting. Used both by the recommendation engine's scoring and by the
    WorthWatching Score rings, so the two never disagree about how much
    evidence is 'enough'."""
    if weeks_tracked >= 4:
        return 1.0
    elif weeks_tracked >= 2:
        return 0.65
    return 0.35


def compute_recommendation(row: dict, screen_df: "pd.DataFrame | None", weeks_tracked: int, cheaper=None) -> dict:
    """Deterministic, rule-based recommendation engine — the same inputs
    always produce the same decision and confidence, so the numbers can be
    trusted and explained rather than feeling like a black box.

    Five signals are scored 0-1 and combined with fixed weights:
      usage_score          — how idle the app is (zero-usage weeks + low avg hours/week)
      cost_efficiency       — how expensive the app is per hour actually used
      trend                 — consecutive weeks of declining usage
      bundle_value          — always neutral today (no bundle detection yet); kept
                               as an explicit, honest evidence line rather than a
                               fabricated score
      evidence_confidence   — how much tracked data backs the call (more weeks
                               tracked = more confidence in the read)

    cancel_score = 0.35*usage_score + 0.30*cost_efficiency + 0.20*trend + 0.15*evidence_confidence
    """
    app = row["app"]
    annual = row["annual_cost_inr"]
    monthly = row.get("monthly_cost_inr", annual / 12 if annual else 0)
    hours = row.get("total_hours", 0) or 0
    idle_weeks = row.get("zero_usage_weeks", 0) or 0
    avg_hours_wk = row.get("avg_hours_per_week")
    avg_hours_wk = avg_hours_wk if pd.notna(avg_hours_wk) else (hours / weeks_tracked if weeks_tracked else 0)
    cph = row.get("cost_per_hour_inr")

    idle_ratio = (idle_weeks / weeks_tracked) if weeks_tracked else 0.0
    low_use = max(0.0, 1 - min(1.0, avg_hours_wk / 3.0))
    usage_score = max(idle_ratio, low_use)

    if cph is None or pd.isna(cph) or cph == float("inf"):
        cost_efficiency = 1.0
    else:
        cost_efficiency = max(0.0, min(1.0, cph / 500.0))

    decline_weeks = _consecutive_decline_weeks(app, screen_df)
    trend_score = min(1.0, decline_weeks / 3.0)

    evidence_confidence = evidence_confidence_fraction(weeks_tracked)

    cancel_score = (
        0.35 * usage_score + 0.30 * cost_efficiency + 0.20 * trend_score + 0.15 * evidence_confidence
    )

    renewal_days = row.get("days_until_renewal")
    has_upcoming_renewal = pd.notna(renewal_days) and 0 <= renewal_days <= 7

    if cheaper and usage_score > 0.5:
        price_val, src = cheaper
        decision = "SWITCH"
        savings = max(0.0, annual - price_val * 12)
        confidence = round(100 * cancel_score)
    elif cancel_score >= 0.55:
        decision = "CANCEL"
        savings = annual
        confidence = round(100 * cancel_score)
    else:
        decision = "KEEP"
        savings = 0.0
        confidence = round(100 * (1 - cancel_score))
    confidence = max(35, min(96, confidence))

    total_minutes = int(round(hours * 60))
    days_span = weeks_tracked * 7
    evidence = [
        f"Used {total_minutes} minute(s) in the last {days_span} day(s) tracked",
        f"₹{monthly:,.0f}/month equivalent cost",
    ]
    if decline_weeks >= 2:
        evidence.append(f"Usage declined for {decline_weeks} consecutive weeks")
    elif weeks_tracked >= 2:
        evidence.append("No sustained decline in usage detected")
    else:
        evidence.append("Not enough weeks tracked yet to call a trend")
    evidence.append(
        f"Renews in {int(renewal_days)} day(s) — decide before then" if has_upcoming_renewal
        else "No upcoming renewal benefit detected"
    )
    evidence.append("No other bundled benefits reported")
    if decision == "SWITCH" and cheaper:
        price_val, src = cheaper
        evidence.append(f"Cheaper ₹{price_val:,.0f}/mo plan mentioned in recent coverage")

    return {
        "decision": decision, "savings": savings, "confidence": confidence,
        "evidence": evidence, "cancel_score": cancel_score,
    }


MIN_CONFIDENT_WEEKS = 4  # weeks of tracked usage before the engine treats a call as well-evidenced


def compute_all_recommendations(paid_df: "pd.DataFrame", screen_df: "pd.DataFrame | None", weeks_tracked: int) -> dict:
    """One deterministic recommendation per paid app, without the per-app
    news fetch (that's only worth the network call inside the Action Plan
    itself) — cheap enough to run on every chat render so the chatbot's
    state always matches the engine's current read."""
    return {
        row["app"]: compute_recommendation(row, screen_df, weeks_tracked, cheaper=None)
        for _, row in paid_df.iterrows()
    }


def get_chat_state(paid_df: "pd.DataFrame", recs: dict, weeks_tracked: int) -> str:
    """Which conversational mode the sidebar chat should be in, driven
    entirely by the same evidence the engine itself uses — never by a
    separate, looser guess."""
    if paid_df.empty:
        return "empty"
    if weeks_tracked < MIN_CONFIDENT_WEEKS:
        return "insufficient"
    if any(r["decision"] in ("CANCEL", "SWITCH") for r in recs.values()):
        return "candidate"
    return "steady"


def build_proactive_greeting(paid_df: "pd.DataFrame", recs: dict, weeks_tracked: int, state: str) -> str:
    n = len(paid_df)
    plural = "subscription" if n == 1 else "subscriptions"
    if state == "empty":
        return "Add a subscription and I'll start analysing it."
    intro = f"I've analysed your {n} {plural}."
    if state == "insufficient":
        days = weeks_tracked * 7
        return (
            f"{intro} It's too early to confidently recommend cancelling anything — I only have "
            f"{days} day(s) of usage. Ask me about what's happening so far, or what I'd need to be sure."
        )
    if state == "candidate":
        top_app = max(recs, key=lambda a: recs[a]["cancel_score"])
        rec = recs[top_app]
        verb = "switching" if rec["decision"] == "SWITCH" else "cancelling"
        return (
            f"{intro} **{top_app}** stands out — {rec['confidence']}% confidence toward {verb}, "
            f"worth about ₹{rec['savings']:,.0f}/year. Ask me why, or what your other options are."
        )
    best_app = min(recs, key=lambda a: recs[a]["cancel_score"]) if recs else None
    if best_app:
        return f"{intro} Nothing needs cutting right now — **{best_app}** is your strongest performer. Ask me anything about your spending."
    return f"{intro} Ask me anything about your spending or usage."


def get_dynamic_quick_questions(paid_df: "pd.DataFrame", recs: dict, weeks_tracked: int) -> list[str]:
    """The quick-question chips change with the engine's current state, so
    they never nudge the user toward a conclusion the evidence doesn't
    support yet."""
    state = get_chat_state(paid_df, recs, weeks_tracked)
    if state == "empty":
        return []
    if state == "insufficient":
        concern_app = max(recs, key=lambda a: recs[a]["cancel_score"]) if recs else None
        qs = ["Why can't you decide yet?", "Which subscription looks most concerning?", "How much data do you need?"]
        if concern_app:
            qs.append(f"What would make {concern_app} worth keeping?")
        return qs
    if state == "candidate":
        top_app = max(recs, key=lambda a: recs[a]["cancel_score"])
        rec = recs[top_app]
        verb = "cancel" if rec["decision"] == "CANCEL" else "switch"
        qs = [f"Why should I {verb} {top_app}?", "What would I save?", f"Could I downgrade {top_app} instead?"]
        others = [a for a in recs if a != top_app]
        if others:
            qs.append(f"Compare {top_app} vs {others[0]}")
        return qs
    # steady — everything looks fine, still keep it grounded rather than generic
    qs = ["Which app gives me the best value?", "How much could I save this year?"]
    if len(recs) >= 2:
        apps = list(recs.keys())
        qs.append(f"Compare {apps[0]} vs {apps[1]}")
    qs.append("Should I be worried about any price increases?")
    return qs


QUICK_QUESTIONS = [
    "Which app should I cancel first?",
    "Which app gives me the best value?",
    "How much could I save this year?",
    "Should I be worried about any price increases?",
    "What's coming up in the next week?",
]


def detect_mentioned_app(text: str, known_apps: list[str]) -> str | None:
    """Find which subscription (if any) a free-text question is about."""
    low = text.lower()
    for app in known_apps:
        if app.lower() in low:
            return app
    lookup = {a.lower(): a for a in known_apps}
    match = difflib.get_close_matches(low, list(lookup.keys()), n=1, cutoff=0.45)
    return lookup[match[0]] if match else None


def build_subscription_summary(paid_df, weeks_tracked: int) -> str:
    lines = []
    for _, r in paid_df.iterrows():
        line = (
            f"- {r['app']}: ₹{r['annual_cost_inr']:,.0f}/yr, {r['total_hours']:.1f} hrs used, "
            f"{int(r['zero_usage_weeks'])}/{weeks_tracked} idle weeks"
        )
        if pd.notna(r.get("price_hike_pct")):
            line += f", price hike {r['price_hike_pct']:.0f}%"
        lines.append(line)
    return "\n".join(lines)


def ai_answer_question(question: str, summary: str, api_key: str) -> tuple[str | None, str | None]:
    """Free-form fallback for questions the rule-based engine can't handle,
    using the user's own Anthropic key. Returns (answer, error)."""
    if not ANTHROPIC_AVAILABLE:
        return None, "the 'anthropic' package isn't installed"
    try:
        client = anthropic.Anthropic(api_key=api_key)
        prompt = (
            "You are a subscription-cost assistant. Here is the person's subscription data:\n\n"
            f"{summary}\n\nAnswer their question in 2-3 short sentences, referencing the numbers "
            f"where relevant. Question: {question}"
        )
        resp = client.messages.create(
            model="claude-3-5-haiku-20241022", max_tokens=250,
            messages=[{"role": "user", "content": prompt}],
        )
        return resp.content[0].text.strip(), None
    except Exception as e:
        return None, str(e)


def answer_subscription_question(
    question: str, paid_df, idle_apps, price_hikes, upcoming_renewals,
    weeks_tracked: int, known_apps: list[str], api_key: str, recs: dict | None = None,
) -> str:
    """Single answer engine for both the tap-a-chip quick questions and
    free-text questions typed into chat. When a specific app is named, it
    fetches real price-hike news for that app and folds any cheaper-plan
    mention straight into the answer, instead of just a canned line.

    `recs` (app -> compute_recommendation() output) is the deterministic
    engine's current read. Every answer about a specific app is grounded in
    that dict — the chatbot explains and explores the decision, it never
    invents a different one."""
    q = question.strip()
    recs = recs or {}

    # ---------- State-aware questions (depend on evidence, not just facts) ----------
    ql = q.lower()
    state = get_chat_state(paid_df, recs, weeks_tracked)

    if ql == "why can't you decide yet?":
        days = weeks_tracked * 7
        remaining = max(0, MIN_CONFIDENT_WEEKS - weeks_tracked)
        return (
            f"I've only got {days} day(s) of tracked usage across your subscriptions — {weeks_tracked}/"
            f"{MIN_CONFIDENT_WEEKS} week(s) I'd want before calling a cancellation with confidence. "
            f"Usage habits fluctuate week to week, so a short window can be misleading. "
            f"{'Check back in about ' + str(remaining) + ' more week(s).' if remaining else ''}"
        )

    if ql == "which subscription looks most concerning?":
        if not recs:
            return "Add a subscription first and I'll be able to flag one."
        top_app = max(recs, key=lambda a: recs[a]["cancel_score"])
        rec = recs[top_app]
        return (
            f"**{top_app}** — leaning {rec['decision'].lower()} at {rec['confidence']}% confidence right now. "
            f"{rec['evidence'][0]}. {rec['evidence'][1]}. That's still provisional with only {weeks_tracked} "
            f"week(s) tracked, so treat it as an early signal, not a verdict."
        )

    if ql == "how much data do you need?":
        remaining = max(0, MIN_CONFIDENT_WEEKS - weeks_tracked)
        if remaining == 0:
            return f"I've got {weeks_tracked} week(s) tracked — that's enough for a confident read on usage-based decisions."
        return (
            f"I aim for {MIN_CONFIDENT_WEEKS} weeks of tracked usage before I'm confident in a cancel/switch call. "
            f"You're at {weeks_tracked} — about {remaining} more week(s) to go."
        )

    if "worth keeping" in ql:
        mentioned = detect_mentioned_app(q, known_apps)
        if mentioned and mentioned in recs:
            row_match = paid_df[paid_df["app"] == mentioned]
            row = row_match.iloc[0] if not row_match.empty else None
            avg_hrs = row["avg_hours_per_week"] if row is not None and pd.notna(row.get("avg_hours_per_week")) else 0
            return (
                f"For **{mentioned}** to flip to a clear keep, usage would need to pick up — you're averaging "
                f"{avg_hrs:.1f} hrs/week now. Sustained, regular use over the next few weeks (or a price drop) "
                f"would shift the recommendation. Right now: {recs[mentioned]['evidence'][0].lower()}."
            )

    if ql.startswith("why should i cancel") or ql.startswith("why should i switch") or "why is" in ql and "flagged" in ql:
        mentioned = detect_mentioned_app(q, known_apps)
        if mentioned and mentioned in recs:
            rec = recs[mentioned]
            bullets = "  \n".join(f"- {e}" for e in rec["evidence"])
            return (
                f"My read on **{mentioned}**: **{rec['decision']}** at {rec['confidence']}% confidence, "
                f"~₹{rec['savings']:,.0f}/year on the table.  \nWhy:  \n{bullets}"
            )

    if ql.startswith("could i downgrade") or "downgrade" in ql:
        mentioned = detect_mentioned_app(q, known_apps)
        if mentioned:
            match = paid_df[paid_df["app"] == mentioned]
            row = match.iloc[0] if not match.empty else None
            if row is not None:
                articles = fetch_price_hike_news(mentioned)
                cheaper = find_cheaper_plan_mention(articles, row["monthly_cost_inr"]) if articles else None
                if cheaper:
                    price_val, src = cheaper
                    new_annual = price_val * 12
                    saved = max(0.0, row["annual_cost_inr"] - new_annual)
                    return (
                        f"Possibly — recent coverage mentions a ₹{price_val:,.0f}/mo plan for **{mentioned}** "
                        f"(you're currently on ₹{row['monthly_cost_inr']:,.0f}/mo). Switching would save about "
                        f"₹{saved:,.0f}/year while keeping access. Source: [{src['title']}]({src['link']})"
                    )
                return (
                    f"I don't have a confirmed cheaper plan for **{mentioned}** in recent coverage — check the "
                    f"app's own plan settings directly. Based on current evidence, {recs.get(mentioned, {}).get('decision', 'my read')} "
                    f"still stands."
                )

    if ql.startswith("what would i save"):
        if recs:
            top_app = max(recs, key=lambda a: recs[a]["cancel_score"])
            rec = recs[top_app]
            if rec["decision"] in ("CANCEL", "SWITCH") and rec["savings"] > 0:
                return f"Acting on **{top_app}** ({rec['decision'].lower()}) would save about ₹{rec['savings']:,.0f}/year."
        total_possible = sum(r["savings"] for r in recs.values())
        if total_possible > 0:
            return f"Across everything currently flagged, you're looking at roughly ₹{total_possible:,.0f}/year in potential savings."
        return "Nothing is confidently flagged for savings right now — ask me again once there's more usage data."

    if ql.startswith("compare "):
        parts_q = ql.replace("compare ", "").split(" vs ")
        if len(parts_q) == 2:
            a1 = detect_mentioned_app(parts_q[0], known_apps)
            a2 = detect_mentioned_app(parts_q[1], known_apps)
            if a1 and a2 and a1 in recs and a2 in recs:
                r1, r2 = recs[a1], recs[a2]
                row1 = paid_df[paid_df["app"] == a1].iloc[0]
                row2 = paid_df[paid_df["app"] == a2].iloc[0]
                return (
                    f"**{a1}**: ₹{row1['annual_cost_inr']:,.0f}/yr, {row1['total_hours']:.1f} hrs used, "
                    f"{r1['decision']} at {r1['confidence']}%.  \n"
                    f"**{a2}**: ₹{row2['annual_cost_inr']:,.0f}/yr, {row2['total_hours']:.1f} hrs used, "
                    f"{r2['decision']} at {r2['confidence']}%.  \n"
                    f"{'**' + a1 + '**' if r1['cancel_score'] > r2['cancel_score'] else '**' + a2 + '**'} "
                    f"looks like the weaker performer of the two right now."
                )

    if "what if i cancel both" in ql or ("what if" in ql and "cancel" in ql and "both" in ql):
        total = paid_df["annual_cost_inr"].sum()
        note = (
            f" I wouldn't recommend doing that yet — only {weeks_tracked} week(s) of usage evidence so far."
            if state == "insufficient" else ""
        )
        return f"You'd save ₹{total:,.0f}/year.{note}"

    canon = {c.lower(): c for c in QUICK_QUESTIONS}
    if q.lower() in canon:
        q = canon[q.lower()]
        if q == "Which app should I cancel first?":
            LOW_USAGE_HOURS = 1.0
            hiked_and_low = paid_df[paid_df["price_hike_pct"].notna() & (paid_df["total_hours"] < LOW_USAGE_HOURS)]
            if not idle_apps.empty or not hiked_and_low.empty:
                candidates = pd.concat([idle_apps, hiked_and_low]).drop_duplicates(subset="app").copy()
                candidates["_score"] = candidates["annual_cost_inr"] * (1 + candidates["price_hike_pct"].fillna(0) / 100)
                pick = candidates.sort_values("_score", ascending=False).iloc[0]
                if pick["zero_usage_weeks"] >= weeks_tracked:
                    answer = f"**{pick['app']}** — you're paying ₹{pick['annual_cost_inr']:,.0f}/yr with zero usage tracked."
                else:
                    answer = f"**{pick['app']}** — only {pick['total_hours']:.1f} hrs of usage tracked."
                if pd.notna(pick["price_hike_pct"]):
                    answer += f" It also just got {pick['price_hike_pct']:.0f}% more expensive, so this is your clearest cancel."
                return answer
            rated_local = paid_df[paid_df["cost_per_hour_inr"].notna() & (paid_df["cost_per_hour_inr"] != float("inf"))]
            if not rated_local.empty:
                pick = rated_local.sort_values("cost_per_hour_inr", ascending=False).iloc[0]
                return f"**{pick['app']}** — highest cost per hour watched at ₹{pick['cost_per_hour_inr']:,.0f}/hr."
            return "Not enough usage data yet to make a confident call — track a bit longer."

        if q == "Which app gives me the best value?":
            used = paid_df[paid_df["cost_per_hour_inr"].notna() & (paid_df["cost_per_hour_inr"] != float("inf"))]
            if not used.empty:
                pick = used.sort_values("cost_per_hour_inr", ascending=True).iloc[0]
                return f"**{pick['app']}** — only ₹{pick['cost_per_hour_inr']:,.0f} per hour watched."
            return "Not enough usage data yet to tell."

        if q == "How much could I save this year?":
            return f"Canceling every fully-idle subscription would save **₹{idle_apps['annual_cost_inr'].sum():,.0f}/year**."

        if q == "Should I be worried about any price increases?":
            if not price_hikes.empty:
                worst = price_hikes.sort_values("price_hike_pct", ascending=False).iloc[0]
                return (
                    f"Yes — **{worst['app']}** rose {worst['price_hike_pct']:.0f}% "
                    f"(₹{worst['previous_cost_inr']:,.0f} → ₹{worst['cost_inr']:,.0f}). "
                    f"{len(price_hikes)} subscription(s) got more expensive recently — worth deciding if they're "
                    f"still worth it at the new price, especially any you're barely using."
                )
            return "No price increases detected in what you've entered so far."

        if not upcoming_renewals.empty:
            lines = []
            for _, r in upcoming_renewals.sort_values("days_until_renewal").iterrows():
                when = "today" if r["days_until_renewal"] == 0 else f"in {int(r['days_until_renewal'])} day(s)"
                lines.append(f"**{r['app']}** renews {when} — ₹{r['cost_inr']:,.0f}")
            return "  \n".join(lines)
        return "Nothing renewing in the next 7 days (or no billing dates entered yet)."

    # Free-text: if a specific subscription is named, pull real news for it
    # and fold any cheaper-plan mention directly into the analysis.
    mentioned_app = detect_mentioned_app(q, known_apps)
    if mentioned_app:
        match = paid_df[paid_df["app"] == mentioned_app]
        row = match.iloc[0] if not match.empty else None
        articles = fetch_price_hike_news(mentioned_app)
        cheaper = find_cheaper_plan_mention(articles, row["monthly_cost_inr"]) if (row is not None and articles) else None

        parts = []
        if row is not None:
            parts.append(
                f"**{mentioned_app}** costs ₹{row['annual_cost_inr']:,.0f}/yr — "
                f"{row['total_hours']:.1f} hrs tracked, {int(row['zero_usage_weeks'])}/{weeks_tracked} idle weeks."
            )
        if cheaper:
            price_val, src = cheaper
            parts.append(
                f"Recent coverage mentions a ₹{price_val:,.0f}/mo plan — [{src['title']}]({src['link']}). "
                f"Switching to that could be worth it instead of canceling outright."
            )
        elif articles:
            a = articles[0]
            parts.append(f"Most relevant recent coverage: [{a['title']}]({a['link']}).")
        else:
            parts.append("No recent news coverage found for it right now.")
        if mentioned_app in recs:
            rec = recs[mentioned_app]
            parts.append(f"My read: **{rec['decision']}** at {rec['confidence']}% confidence.")
        elif row is not None:
            parts.append(rule_based_verdict(row, weeks_tracked))
        return "  \n".join(parts)

    # No specific app named, but the question is clearly about pricing/plans —
    # actually go check the news for every paid app rather than punting.
    PRICE_KEYWORDS = ("price", "plan", "cheaper", "cheap", "expensive", "hike", "increase", "change", "news", "cost")
    if any(k in q.lower() for k in PRICE_KEYWORDS):
        findings = []
        for _, r in paid_df.iterrows():
            articles = fetch_price_hike_news(r["app"])
            if not articles:
                continue
            cheaper = find_cheaper_plan_mention(articles, r["monthly_cost_inr"])
            if cheaper:
                price_val, src = cheaper
                findings.append(f"**{r['app']}** — a ₹{price_val:,.0f}/mo plan was mentioned: [{src['title']}]({src['link']})")
            else:
                a = articles[0]
                findings.append(f"**{r['app']}** — [{a['title']}]({a['link']})")
        if findings:
            return "Here's what recent coverage shows:  \n" + "  \n".join(findings[:5])
        return "No recent pricing news found for any of your subscriptions right now."

    if api_key:
        summary = build_subscription_summary(paid_df, weeks_tracked)
        answer, error = ai_answer_question(q, summary, api_key)
        if answer:
            return answer
        return f"Couldn't get an AI answer ({error}). Try naming a specific app, or tap one of the quick questions."

    return (
        "I can answer questions about a specific app's cost, usage, or recent pricing news — "
        "try naming an app, or tap one of the quick questions above."
    )


def style_fig(fig):
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, sans-serif", color=PALETTE["text"], size=13),
        legend=dict(bgcolor="rgba(0,0,0,0)"),
        margin=dict(t=20, l=10, r=10, b=10),
    )
    fig.update_xaxes(gridcolor="rgba(255,255,255,0.07)", zerolinecolor="rgba(255,255,255,0.1)")
    fig.update_yaxes(gridcolor="rgba(255,255,255,0.07)", zerolinecolor="rgba(255,255,255,0.1)")
    return fig


# Pared-down hover toolbar: just the two zoom buttons (Streamlit's own
# "view fullscreen" expand button sits separately, top-right on hover, and
# isn't part of this — it stays regardless). Everything else (download,
# box zoom, pan, autoscale, reset axes, box/lasso select) is clutter for a
# simple trend line.
PLOTLY_CONFIG = {
    "displaylogo": False,
    "modeBarButtonsToRemove": [
        "toImage", "zoom2d", "pan2d", "select2d", "lasso2d",
        "autoScale2d", "resetScale2d",
    ],
}


# ============================================================
# Session state
# ============================================================
if "step" not in st.session_state:
    st.session_state.step = 1
if "subs_editor_default" not in st.session_state:
    st.session_state.subs_editor_default = pd.DataFrame(
        [
            {"app": "Netflix", "category": "Streaming", "cost_inr": 0, "billing_cycle": "Monthly",
             "last_billed_date": None, "previous_cost_inr": None},
            {"app": "Amazon Prime", "category": "Streaming", "cost_inr": 0, "billing_cycle": "Yearly",
             "last_billed_date": None, "previous_cost_inr": None},
            {"app": "Hotstar", "category": "Streaming", "cost_inr": 0, "billing_cycle": "Monthly",
             "last_billed_date": None, "previous_cost_inr": None},
        ]
    )
if "subs_df" not in st.session_state:
    st.session_state.subs_df = None
if "using_sample_subs" not in st.session_state:
    st.session_state.using_sample_subs = False
if "screen_df" not in st.session_state:
    st.session_state.screen_df = None
if "using_sample_screen" not in st.session_state:
    st.session_state.using_sample_screen = False
if "data_status_messages" not in st.session_state:
    st.session_state.data_status_messages = []
if "smart_audit_ran" not in st.session_state:
    st.session_state.smart_audit_ran = False
if "chat_history" not in st.session_state:
    st.session_state.chat_history = []
if "show_quick_questions" not in st.session_state:
    st.session_state.show_quick_questions = True
if "chat_expanded" not in st.session_state:
    st.session_state.chat_expanded = False
if "ai_verdicts" not in st.session_state:
    st.session_state.ai_verdicts = None
if "ai_verdicts_error" not in st.session_state:
    st.session_state.ai_verdicts_error = None
if "dashboard_view" not in st.session_state:
    st.session_state.dashboard_view = "vitals"
if "intro_seen" not in st.session_state:
    st.session_state.intro_seen = False
if "entry_mode" not in st.session_state:
    st.session_state.entry_mode = "chat"
if "user_name" not in st.session_state:
    st.session_state.user_name = ""


def go_to_dashboard_with_sample():
    st.session_state.subs_df = pd.read_csv("subscriptions.csv")
    st.session_state.using_sample_subs = True
    st.session_state.screen_df = pd.read_csv("screen_time.csv")
    st.session_state.using_sample_screen = True
    st.session_state.data_status_messages = []
    st.session_state.smart_audit_ran = False
    st.session_state.chat_history = []
    st.session_state.ai_verdicts = None
    st.session_state.ai_verdicts_error = None
    st.session_state.dashboard_view = "vitals"
    st.session_state.step = 3


# ============================================================
# Header (always visible)
# ============================================================
logo_b64 = img_to_base64("logo.png")
st.markdown(
    f"""
    <div class="hero">
        <img src="data:image/png;base64,{logo_b64}" />
        <div>
            <p class="hero-title">{APP_NAME}</p>
            <p class="hero-sub">{TAGLINE}</p>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# ============================================================
# Sidebar — minimal, just orientation + reset
# ============================================================
with st.sidebar:
    st.markdown(
        f"""
        <div style="display:flex;align-items:center;gap:10px;margin-bottom:14px;">
            <img src="data:image/png;base64,{logo_b64}" style="width:34px;height:34px;border-radius:9px;">
            <span style="font-family:'Poppins',sans-serif;font-weight:600;color:#FFFFFF;">{APP_NAME}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )
    display_name = (st.session_state.get("user_name") or "").strip()
    if st.session_state.intro_seen and display_name:
        st.markdown(
            f'<div style="color:#FFFFFF;font-size:1rem;font-weight:600;margin-bottom:10px;">Welcome, {display_name}</div>',
            unsafe_allow_html=True,
        )
    if st.session_state.intro_seen:
        if st.button("Edit my data", use_container_width=True):
            st.session_state.step = 1
            st.rerun()


def render_stepper(current: int):
    labels = ["Subscriptions", "Usage", "Results"]
    parts = ['<div class="stepper">']
    for i, label in enumerate(labels, start=1):
        if i < current:
            circle, lbl = "done", "active-label"
            content = "✓"
        elif i == current:
            circle, lbl = "active", "active-label"
            content = str(i)
        else:
            circle, lbl = "todo", "inactive-label"
            content = str(i)
        parts.append(
            f'<div class="step-item"><div class="step-circle {circle}">{content}</div>'
            f'<span class="step-label {lbl}">{label}</span></div>'
        )
        if i < len(labels):
            line_class = "done-line" if i < current else ""
            parts.append(f'<div class="step-line {line_class}"></div>')
    parts.append("</div>")
    st.markdown("".join(parts), unsafe_allow_html=True)


# ============================================================
# SPLASH — one-time animated intro
# ============================================================
if st.session_state.step == 1 and not st.session_state.intro_seen:
    st.markdown(
        f"""
        <div class="splash-wrap">
            <img class="splash-logo" src="data:image/png;base64,{logo_b64}" />
            <div class="splash-title">{APP_NAME}</div>
            <div class="splash-sub">{TAGLINE}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    sp1, sp2, sp3 = st.columns([1, 1.4, 1])
    with sp2:
        st.text_input("Your name (optional)", key="user_name_input", placeholder="What should I call you?", label_visibility="collapsed")
        if st.button("Get started", type="primary", use_container_width=True):
            # Save into a plain (non-widget-tied) key — widget-linked session_state
            # entries are cleared once their widget stops being rendered, so this
            # is what keeps the name available on every screen after the splash.
            st.session_state.user_name = st.session_state.get("user_name_input", "")
            st.session_state.intro_seen = True
            st.rerun()

# ============================================================
# STEP 1 — Subscriptions
# ============================================================
elif st.session_state.step == 1:
    render_stepper(1)

    COMMON_APPS = ["Netflix", "Amazon Prime", "Hotstar", "Zee5", "YouTube", "Spotify", "Apple TV+", "SonyLIV"]
    MUSIC_APPS = {"Spotify", "Apple Music", "YouTube Music", "Gaana", "Wynk"}

    entry_mode = st.session_state.entry_mode
    if "chat_apps_locked" not in st.session_state:
        st.session_state.chat_apps_locked = None
    if "chat_intake_index" not in st.session_state:
        st.session_state.chat_intake_index = 0
    if "chat_intake_answers" not in st.session_state:
        st.session_state.chat_intake_answers = {}

    csv_upload = None
    chat_ready = False  # becomes True once every app has been answered, in chat mode

    st.markdown('<div class="section-card">', unsafe_allow_html=True)
    st.markdown('<div class="section-title">What do you subscribe to?</div>', unsafe_allow_html=True)

    if entry_mode == "chat":
        if st.session_state.chat_apps_locked is None:
            # ---- Phase 1: which apps? one question, answered once ----
            st.markdown(
                '<div class="chat-bot-bubble">Which subscriptions do you want to track? Pick the common ones, '
                'or add your own below.</div>',
                unsafe_allow_html=True,
            )
            selected_common = st.multiselect("Common subscriptions", COMMON_APPS, key="chat_common_apps", label_visibility="collapsed")
            other_raw = st.text_input(
                "Other subscriptions", key="chat_other_apps", label_visibility="collapsed",
                placeholder="Other subscriptions, comma-separated (e.g. Apple Music, Audible)",
            )
            other_apps = [a.strip() for a in other_raw.split(",") if a.strip()]
            selected_apps = list(dict.fromkeys(selected_common + other_apps))

            if selected_apps and st.button(f"Continue with {len(selected_apps)} app(s) →", type="primary"):
                st.session_state.chat_apps_locked = selected_apps
                st.session_state.chat_intake_index = 0
                st.session_state.chat_intake_answers = {}
                st.rerun()

            with st.expander("Prefer a spreadsheet, or have a CSV ready?"):
                st.caption("Switch to a table view, or upload a CSV with columns: app, category, cost_inr, billing_cycle (Monthly/Yearly), last_billed_date (optional), previous_cost_inr (optional)")
                csv_upload = st.file_uploader("Subscriptions CSV", type="csv", label_visibility="collapsed", key="chat_csv_upload")
                if st.button("Switch to table view"):
                    st.session_state.entry_mode = "table"
                    st.rerun()
        else:
            # ---- Phase 2: one app at a time, chat-style ----
            apps_locked = st.session_state.chat_apps_locked
            idx = st.session_state.chat_intake_index

            for done_app in apps_locked[:idx]:
                ans = st.session_state.chat_intake_answers[done_app]
                unit = "yr" if ans["billing_cycle"] == "Yearly" else "mo"
                st.markdown(
                    f'<div class="chat-bot-bubble">✓ {done_app} — ₹{ans["cost_inr"]:,.0f}/{unit}, {ans["category"]}</div>',
                    unsafe_allow_html=True,
                )

            if idx < len(apps_locked):
                app = apps_locked[idx]
                st.markdown(
                    f'<div class="chat-bot-bubble">How much do you pay for <b>{app}</b>, and how is it billed?</div>',
                    unsafe_allow_html=True,
                )
                c1, c2, c3 = st.columns(3)
                with c1:
                    cost = st.number_input("Cost (₹)", min_value=0, step=10, key=f"intake_cost_{idx}")
                with c2:
                    billing = st.selectbox("Billed", ["Monthly", "Yearly"], key=f"intake_billing_{idx}")
                with c3:
                    default_cat = "Music" if app in MUSIC_APPS else "Streaming"
                    cat_options = ["Streaming", "Music", "Software", "Fitness", "News", "Cloud", "Other"]
                    category = st.selectbox("Category", cat_options, index=cat_options.index(default_cat), key=f"intake_cat_{idx}")
                with st.expander("Renewal date & price history (optional)"):
                    last_billed = st.date_input("Last billed", key=f"intake_lastbilled_{idx}", value=None)
                    prev_cost = st.number_input("Previous cost (₹)", min_value=0, step=10, key=f"intake_prevcost_{idx}")

                nav1, nav2 = st.columns([1, 1])
                with nav1:
                    if idx > 0 and st.button("← Back", use_container_width=True):
                        st.session_state.chat_intake_index -= 1
                        st.rerun()
                with nav2:
                    next_label = "Next →" if idx < len(apps_locked) - 1 else "Done →"
                    if st.button(next_label, type="primary", use_container_width=True):
                        st.session_state.chat_intake_answers[app] = {
                            "cost_inr": cost, "billing_cycle": billing, "category": category,
                            "last_billed_date": last_billed, "previous_cost_inr": prev_cost or None,
                        }
                        st.session_state.chat_intake_index += 1
                        st.rerun()
            else:
                st.markdown(
                    '<div class="chat-bot-bubble">All set — that\'s everything I need. Continue below when ready.</div>',
                    unsafe_allow_html=True,
                )
                chat_ready = True
                if st.button("Start over"):
                    st.session_state.chat_apps_locked = None
                    st.rerun()
    else:
        st.markdown(
            '<div class="section-hint">Add each subscription, what it costs, and whether it\'s billed '
            'monthly or yearly (e.g. Amazon Prime is usually a yearly charge in India). '
            'The last two columns are optional but unlock renewal reminders and price-hike alerts. '
            'Add or remove rows as needed.</div>',
            unsafe_allow_html=True,
        )
        edited = st.data_editor(
            st.session_state.subs_editor_default,
            num_rows="dynamic",
            use_container_width=True,
            hide_index=True,
            column_config={
                "app": st.column_config.TextColumn("App", required=True),
                "category": st.column_config.SelectboxColumn(
                    "Category",
                    options=["Streaming", "Music", "Software", "Fitness", "News", "Cloud", "Other"],
                    default="Streaming",
                ),
                "cost_inr": st.column_config.NumberColumn("Cost (₹)", min_value=0, step=10),
                "billing_cycle": st.column_config.SelectboxColumn(
                    "Billed",
                    options=["Monthly", "Yearly"],
                    default="Monthly",
                    required=True,
                ),
                "last_billed_date": st.column_config.DateColumn(
                    "Last billed (optional)", format="YYYY-MM-DD", help="Used to predict your next renewal date"
                ),
                "previous_cost_inr": st.column_config.NumberColumn(
                    "Previous cost (optional)", min_value=0, step=10, help="Leave blank if the price hasn't changed"
                ),
            },
            key="subs_editor",
        )
        with st.expander("Or upload a CSV instead"):
            st.caption("Columns: app, category, cost_inr, billing_cycle (Monthly/Yearly), last_billed_date (optional), previous_cost_inr (optional)")
            csv_upload = st.file_uploader("Subscriptions CSV", type="csv", label_visibility="collapsed", key="table_csv_upload")
        if st.button("Switch to conversational view"):
            st.session_state.entry_mode = "chat"
            st.rerun()

    st.markdown("</div>", unsafe_allow_html=True)

    show_continue = entry_mode != "chat" or chat_ready
    col1, col2, col3 = st.columns([1, 1, 2])
    with col1:
        if show_continue and st.button("Continue →", type="primary", use_container_width=True):
            if csv_upload is not None:
                subs_final = pd.read_csv(csv_upload)
            elif entry_mode == "chat":
                rows = []
                for app, ans in st.session_state.chat_intake_answers.items():
                    rows.append({
                        "app": app,
                        "category": ans["category"],
                        "cost_inr": ans["cost_inr"] or 0,
                        "billing_cycle": ans["billing_cycle"],
                        "last_billed_date": ans["last_billed_date"],
                        "previous_cost_inr": ans["previous_cost_inr"],
                    })
                subs_final = pd.DataFrame(rows)
            else:
                subs_final = edited.dropna(subset=["app"])
                subs_final = subs_final[subs_final["app"].str.strip() != ""]
            if subs_final.empty:
                st.warning("Add at least one subscription first.")
            else:
                subs_final["app"] = subs_final["app"].astype(str).str.strip()
                subs_final["cost_inr"] = subs_final["cost_inr"].fillna(0)
                if "billing_cycle" not in subs_final.columns:
                    subs_final["billing_cycle"] = "Monthly"
                subs_final["billing_cycle"] = subs_final["billing_cycle"].fillna("Monthly")
                if "last_billed_date" not in subs_final.columns:
                    subs_final["last_billed_date"] = None
                if "previous_cost_inr" not in subs_final.columns:
                    subs_final["previous_cost_inr"] = None
                st.session_state.subs_df = subs_final
                st.session_state.using_sample_subs = False
                st.session_state.chat_apps_locked = None
                st.session_state.chat_intake_index = 0
                st.session_state.chat_intake_answers = {}
                st.session_state.step = 2
                st.rerun()

# ============================================================
# STEP 2 — Usage
# ============================================================
elif st.session_state.step == 2:
    render_stepper(2)
    subs = st.session_state.subs_df
    known_apps = subs["app"].tolist()

    st.markdown('<div class="section-card">', unsafe_allow_html=True)
    st.markdown('<div class="section-title">How much do you actually use them?</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="section-hint">Pick how you\'d like to provide usage data for: '
        + ", ".join(known_apps) + '</div>',
        unsafe_allow_html=True,
    )

    source = st.radio(
        "Usage data source",
        ["Screenshot upload (OCR)", "CSV upload"],
        label_visibility="collapsed",
    )

    screen_df = None
    status_messages = []

    if source == "CSV upload":
        st.caption("Columns: week_start, app, minutes_used")
        screen_file = st.file_uploader("Usage CSV", type="csv", label_visibility="collapsed")
        if screen_file is not None:
            screen_df = pd.read_csv(screen_file)
        else:
            st.info("Upload a CSV to continue.")

    else:
        if not OCR_AVAILABLE or not TESSERACT_READY:
            _os_name = platform.system()
            if _os_name == "Darwin":
                _install_hint = "Mac: run `brew install tesseract` in Terminal, then restart the app."
            elif _os_name == "Windows":
                _install_hint = (
                    "Windows: install Tesseract from https://github.com/UB-Mannheim/tesseract/wiki, "
                    "then restart the app."
                )
            elif _os_name == "Linux":
                _install_hint = (
                    "Linux: run `sudo apt-get install tesseract-ocr` (or your distro's equivalent), "
                    "then restart the app. If this is deployed on Streamlit Community Cloud, add a "
                    "`packages.txt` file with `tesseract-ocr` in it to the repo root and reboot the app."
                )
            else:
                _install_hint = "Install the Tesseract OCR engine for your platform, then restart the app."
            st.error(
                "Tesseract OCR engine not found on this machine.\n\n"
                f"{_install_hint} Or switch to CSV upload above."
            )
        else:
            st.caption("Settings → Screen Time → See All Activity (list view). One screenshot per week.")
            screenshot_files = st.file_uploader(
                "Usage screenshots", type=["png", "jpg", "jpeg"],
                accept_multiple_files=True, label_visibility="collapsed",
            )
            if not screenshot_files:
                st.info("Upload at least one screenshot to continue.")
            else:
                rows = []
                per_file_status = []
                for i, f in enumerate(screenshot_files):
                    week_label = st.date_input(f"Week start — {f.name}", key=f"week_{i}")
                    try:
                        img = Image.open(f)
                        processed = preprocess_screenshot(img)
                        text = pytesseract.image_to_string(processed, config="--psm 11")
                        found = parse_screentime_text(text, known_apps)
                        for app, minutes in found:
                            rows.append({"week_start": str(week_label), "app": app, "minutes_used": minutes})
                        per_file_status.append((f.name, len(found)))
                    except Exception as e:
                        per_file_status.append((f.name, f"error: {e}"))

                if rows:
                    screen_df = pd.DataFrame(rows)
                    summary = ", ".join(f"{name}: {n} apps" for name, n in per_file_status)
                    status_messages.append(("ok", f"Parsed {len(rows)} app/usage entries ({summary})."))
                else:
                    summary = ", ".join(f"{name}: {n}" for name, n in per_file_status)
                    status_messages.append((
                        "error",
                        f"Couldn't match any subscribed apps in your screenshot(s). ({summary}) "
                        f"Make sure it's the 'Most Used' list view, and app names roughly match "
                        f"what you entered in Step 1.",
                    ))

    st.markdown("</div>", unsafe_allow_html=True)

    for kind, msg in status_messages:
        css_class = {"ok": "status-ok", "warn": "badge", "error": "status-error"}[kind]
        st.markdown(f'<span class="{css_class}">{msg}</span>', unsafe_allow_html=True)

    have_data = screen_df is not None and not screen_df.empty
    col1, col2, col3 = st.columns([1, 1, 2])
    with col1:
        if st.button("← Back", use_container_width=True):
            st.session_state.step = 1
            st.rerun()
    with col2:
        if st.button("See my results →", type="primary", use_container_width=True, disabled=not have_data):
            screen_df["app"] = screen_df["app"].str.strip()
            st.session_state.screen_df = screen_df
            st.session_state.using_sample_screen = False
            st.session_state.data_status_messages = status_messages
            st.session_state.smart_audit_ran = False
            st.session_state.chat_history = []
            st.session_state.ai_verdicts = None
            st.session_state.ai_verdicts_error = None
            st.session_state.dashboard_view = "vitals"
            st.session_state.step = 3
            st.rerun()
    if not have_data:
        st.caption("Provide usage data above to continue.")

# ============================================================
# STEP 3 — Dashboard
# ============================================================
else:
    render_stepper(3)
    subs = st.session_state.subs_df.copy()
    screen = st.session_state.screen_df.copy()
    subs["app"] = subs["app"].str.strip()
    screen["app"] = screen["app"].str.strip()

    # Normalize monthly vs yearly billing into a single monthly-equivalent
    # rate, so the rest of the math (which is all per-month) stays simple.
    if "billing_cycle" not in subs.columns:
        subs["billing_cycle"] = "Monthly"
    subs["billing_cycle"] = subs["billing_cycle"].fillna("Monthly")

    if "cost_inr" in subs.columns:
        subs["annual_cost_inr_base"] = subs.apply(
            lambda r: r["cost_inr"] if str(r["billing_cycle"]).strip().lower() == "yearly" else r["cost_inr"] * 12,
            axis=1,
        )
    elif "monthly_cost_inr" in subs.columns:
        # backward compatibility with older-format subscriptions files
        subs["annual_cost_inr_base"] = subs["monthly_cost_inr"] * 12
        subs["cost_inr"] = subs["monthly_cost_inr"]
    else:
        subs["annual_cost_inr_base"] = 0
        subs["cost_inr"] = 0

    subs["monthly_cost_inr"] = subs["annual_cost_inr_base"] / 12

    # ---------- Renewal dates ----------
    if "last_billed_date" not in subs.columns:
        subs["last_billed_date"] = None
    if "previous_cost_inr" not in subs.columns:
        subs["previous_cost_inr"] = None
    subs["last_billed_date"] = pd.to_datetime(subs["last_billed_date"], errors="coerce")
    subs["previous_cost_inr"] = pd.to_numeric(subs["previous_cost_inr"], errors="coerce")

    _today = pd.Timestamp.today().normalize()

    def _next_renewal(row):
        if pd.isna(row["last_billed_date"]):
            return pd.NaT
        step = pd.DateOffset(years=1) if str(row["billing_cycle"]).strip().lower() == "yearly" else pd.DateOffset(months=1)
        nxt = row["last_billed_date"]
        for _ in range(600):  # guard against runaway loops on bad data
            if nxt >= _today:
                break
            nxt = nxt + step
        return nxt

    subs["next_renewal_date"] = subs.apply(_next_renewal, axis=1)
    subs["days_until_renewal"] = (subs["next_renewal_date"] - _today).dt.days

    # ---------- Price hikes ----------
    subs["price_hike_pct"] = subs.apply(
        lambda r: ((r["cost_inr"] - r["previous_cost_inr"]) / r["previous_cost_inr"] * 100)
        if pd.notna(r["previous_cost_inr"]) and r["previous_cost_inr"] > 0 and r["cost_inr"] > r["previous_cost_inr"]
        else None,
        axis=1,
    )

    if st.session_state.using_sample_subs:
        st.markdown('<span class="badge">Using sample subscriptions</span>', unsafe_allow_html=True)
    for kind, msg in st.session_state.data_status_messages:
        css_class = {"ok": "status-ok", "warn": "badge", "error": "status-error"}[kind]
        st.markdown(f'<span class="{css_class}">{msg}</span>', unsafe_allow_html=True)

    # ---------- Compute ----------
    weeks_tracked = max(screen["week_start"].nunique(), 1)
    usage = (
        screen.groupby("app", as_index=False)["minutes_used"]
        .sum()
        .rename(columns={"minutes_used": "total_minutes"})
    )
    usage["avg_hours_per_week"] = (usage["total_minutes"] / weeks_tracked) / 60
    usage["total_hours"] = usage["total_minutes"] / 60

    zero_weeks = (
        screen.assign(is_zero=screen["minutes_used"] == 0)
        .groupby("app")["is_zero"]
        .sum()
        .reset_index()
        .rename(columns={"is_zero": "zero_usage_weeks"})
    )

    df = subs.merge(usage, on="app", how="left").merge(zero_weeks, on="app", how="left")
    df["total_minutes"] = df["total_minutes"].fillna(0)
    df["total_hours"] = df["total_hours"].fillna(0)
    df["avg_hours_per_week"] = df["avg_hours_per_week"].fillna(0)
    df["zero_usage_weeks"] = df["zero_usage_weeks"].fillna(weeks_tracked)

    months_tracked = weeks_tracked / 4.345
    df["cost_over_window_inr"] = df["monthly_cost_inr"] * months_tracked

    # Cost-per-hour is only meaningful once there's a few minutes of real
    # usage to divide by — a couple of seconds of tracked usage would
    # otherwise produce a wildly inflated, misleading number (e.g. ₹9,200/hr
    # from 11 seconds of watch time). Apps genuinely untouched (0 hours)
    # are marked infinite; apps with too little data to trust are marked NaN.
    MIN_HOURS_FOR_RATE = 0.1  # 6 minutes

    def _cost_per_hour(r):
        if r["total_hours"] <= 0:
            return float("inf")
        if r["total_hours"] < MIN_HOURS_FOR_RATE:
            return float("nan")
        return r["cost_over_window_inr"] / r["total_hours"]

    df["cost_per_hour_inr"] = df.apply(_cost_per_hour, axis=1)
    df["annual_cost_inr"] = df["monthly_cost_inr"] * 12

    paid_df = df[df["monthly_cost_inr"] > 0]
    total_annual = paid_df["annual_cost_inr"].sum()
    idle_apps = paid_df[paid_df["zero_usage_weeks"] >= weeks_tracked]

    # ---------- Upcoming renewals & price hikes ----------
    upcoming_renewals = paid_df[paid_df["days_until_renewal"].notna() & (paid_df["days_until_renewal"] <= 7) & (paid_df["days_until_renewal"] >= 0)]
    price_hikes = paid_df[paid_df["price_hike_pct"].notna()]

    known_apps = df["app"].tolist()

    # ---------- Chat lives in the sidebar only, not the main page ----------
    # It's the conversational interface to the deterministic engine above —
    # it explains and explores the CANCEL/SWITCH/KEEP calls, it never makes
    # a different one. Both the greeting and the quick-question chips are
    # derived from the same recs dict the Action Plan cards use.
    recs = compute_all_recommendations(paid_df, screen, weeks_tracked)
    chat_state = get_chat_state(paid_df, recs, weeks_tracked)

    def _ask(question: str):
        api_key = st.session_state.get("anthropic_api_key", "")
        answer = answer_subscription_question(
            question, paid_df, idle_apps, price_hikes, upcoming_renewals, weeks_tracked, known_apps, api_key, recs,
        )
        st.session_state.chat_history.append({"role": "user", "content": question})
        st.session_state.chat_history.append({"role": "assistant", "content": answer})
        st.session_state.show_quick_questions = False
        st.rerun()

    dynamic_questions = get_dynamic_quick_questions(paid_df, recs, weeks_tracked)

    with st.sidebar:
        st.divider()
        if not st.session_state.chat_expanded:
            # Compact by default — a smarter chatbot shouldn't dominate the
            # screen. It's available on demand, not staring back at you.
            if st.button("✦ Ask WorthWatching", key="chat_trigger", use_container_width=True):
                st.session_state.chat_expanded = True
                st.rerun()
        else:
            top_row = st.columns([0.8, 0.2])
            with top_row[0]:
                st.markdown(
                    '<div class="chat-panel-enter" style="font-weight:700;color:#FFFFFF;font-size:0.95rem;">Ask WorthWatching</div>',
                    unsafe_allow_html=True,
                )
            with top_row[1]:
                if st.button("✕", key="chat_collapse", use_container_width=True):
                    st.session_state.chat_expanded = False
                    st.rerun()
            st.markdown(
                '<div class="chat-panel-enter" style="color:#98989D;font-size:0.78rem;margin-bottom:8px;animation-delay:0.05s;">'
                'Ask about your spending, usage or recommendations.</div>',
                unsafe_allow_html=True,
            )

            chat_box = st.container(height=340)
            with chat_box:
                if not st.session_state.chat_history:
                    with st.chat_message("assistant"):
                        st.markdown(build_proactive_greeting(paid_df, recs, weeks_tracked, chat_state))
                else:
                    for msg in st.session_state.chat_history:
                        with st.chat_message(msg["role"]):
                            st.markdown(msg["content"])

            show_chips = (not st.session_state.chat_history) or st.session_state.show_quick_questions
            if show_chips and dynamic_questions:
                st.markdown('<div class="chip-row-label">Quick questions</div>', unsafe_allow_html=True)
                for i, q in enumerate(dynamic_questions):
                    if st.button(q, key=f"quick_q_{i}", use_container_width=True):
                        _ask(q)
            elif st.session_state.chat_history:
                if st.button("+ Ask another question", key="show_chips_btn", use_container_width=True):
                    st.session_state.show_quick_questions = True
                    st.rerun()

            free_q = st.chat_input("Ask about a plan or price...")
            if free_q:
                _ask(free_q)

    NAV_VIEWS = [("vitals", "Overview"), ("plan", "Action Plan"), ("data", "Insights")]
    view = st.session_state.dashboard_view
    nav_cols = st.columns(len(NAV_VIEWS))
    for (key, label), col in zip(NAV_VIEWS, nav_cols):
        with col:
            if st.button(label, key=f"nav_{key}", use_container_width=True, type=("primary" if view == key else "secondary")):
                switch_dashboard_view(key)

    if st.session_state.get("scroll_to_top"):
        # A tab switch just happened. The dashboard is one continuous page
        # under the hood, so the browser keeps whatever scroll offset it
        # had on the previous tab — which can drop you mid-page or at the
        # bottom of the new one. Force it back to the top. This runs inside
        # a component iframe, so it has to reach up via window.parent to
        # scroll the actual app window.
        components.html(
            """
            <script>
            (function() {
                const target = window.parent;
                const doc = target.document;
                target.scrollTo({top: 0, behavior: "smooth"});
                const main = doc.querySelector('section[data-testid="stMain"]')
                    || doc.querySelector('.main');
                if (main) main.scrollTo({top: 0, behavior: "smooth"});
            })();
            </script>
            """,
            height=0,
        )
        st.session_state.scroll_to_top = False

    if view == "vitals":
        # The moment the user lands here (right after "See my results"),
        # the audit runs once with a visible status animation, so this
        # first screen feels like it's actively building itself rather
        # than a static dump of numbers.
        if not st.session_state.get("smart_audit_ran", False):
            with st.status("Analyzing your subscriptions...", expanded=True) as status:
                st.write("Checking usage patterns across all subscriptions...")
                time.sleep(0.5)
                st.write(f"{len(idle_apps)} fully idle subscription(s) found.")
                time.sleep(0.35)

                st.write("Checking for recent price hikes...")
                time.sleep(0.5)
                st.write(f"{len(price_hikes)} price increase(s) found.")
                time.sleep(0.35)

                st.write("Checking upcoming renewal dates...")
                time.sleep(0.5)
                st.write(f"{len(upcoming_renewals)} renewal(s) coming up within 7 days.")
                time.sleep(0.35)

                st.write("Scoring every subscription and building your plan...")
                time.sleep(0.6)

                status.update(label="Done", state="complete", expanded=False)
            st.session_state.smart_audit_ran = True

        # ---------- Hero verdict — the answer, before the analytics ----------
        paid_count = len(paid_df)
        active_count = paid_count - len(idle_apps)
        usage_pct = (active_count / paid_count * 100) if paid_count else 0.0

        rated = paid_df[paid_df["cost_per_hour_inr"].notna() & (paid_df["cost_per_hour_inr"] != float("inf"))]
        good_value_count = int((rated["cost_per_hour_inr"] <= 200).sum()) if not rated.empty else 0
        value_pct = (good_value_count / len(rated) * 100) if not rated.empty else 100.0

        stable_count = paid_count - len(price_hikes)
        stability_pct = (stable_count / paid_count * 100) if paid_count else 0.0

        is_learning = weeks_tracked < MIN_CONFIDENT_WEEKS
        total_wasted = sum(r["savings"] for r in recs.values() if r["decision"] in ("CANCEL", "SWITCH"))
        n_flagged = sum(1 for r in recs.values() if r["decision"] in ("CANCEL", "SWITCH"))

        if paid_count == 0:
            verdict_text, sub_line, show_cta = "Add a subscription to get started.", "", False
        elif is_learning:
            verdict_text = "We're still learning your usage."
            sub_line = f"{weeks_tracked * 7} of {MIN_CONFIDENT_WEEKS * 7} days analysed"
            show_cta = False
        elif total_wasted > 0:
            verdict_text = f"You're wasting about ₹{total_wasted:,.0f}/year."
            sub_line = f"We found {n_flagged} subscription{'s' if n_flagged != 1 else ''} worth reviewing."
            show_cta = True
        else:
            verdict_text = "Your subscriptions look healthy."
            sub_line = "No changes recommended right now."
            show_cta = False

        st.markdown('<div class="section-card hero-card">', unsafe_allow_html=True)
        st.markdown(f'<div class="hero-verdict">{verdict_text}</div>', unsafe_allow_html=True)
        st.markdown(
            f'<div class="hero-amount">₹{total_annual:,.0f}<span class="hero-amount-sub">/year</span></div>',
            unsafe_allow_html=True,
        )
        if sub_line:
            st.markdown(f'<div class="hero-sub">{sub_line}</div>', unsafe_allow_html=True)
        st.markdown("</div>", unsafe_allow_html=True)
        if show_cta:
            if st.button("Review my subscriptions →", type="primary", use_container_width=True, key="hero_cta"):
                switch_dashboard_view("plan")

        # ---------- WorthWatching Score — rings as evidence, not a fake number ----------
        # Same three rings throughout the product (they're the brand motif),
        # but what they *mean* changes: while evidence is still coming in,
        # they track how much we know, not a score we don't have yet.
        st.markdown('<div class="section-card">', unsafe_allow_html=True)
        st.markdown('<div class="section-title">WorthWatching Score</div>', unsafe_allow_html=True)
        if paid_count == 0:
            st.markdown('<div class="section-hint">Add a subscription to see your score.</div>', unsafe_allow_html=True)
        elif is_learning:
            days_collected = weeks_tracked * 7
            target_days = MIN_CONFIDENT_WEEKS * 7
            usage_evidence_pct = min(100.0, days_collected / target_days * 100)
            cost_confidence_pct = 100.0 if paid_count > 0 else 0.0
            decision_confidence_pct = evidence_confidence_fraction(weeks_tracked) * 100

            ring_metrics = [
                {"label": "Usage evidence", "sub": f"{days_collected}/{target_days} days collected", "color": "#FF375F", "pct": usage_evidence_pct},
                {"label": "Cost confidence", "sub": "Subscription price and billing known", "color": "#30D158", "pct": cost_confidence_pct},
                {"label": "Decision confidence", "sub": "Not enough evidence yet", "color": "#64D2FF", "pct": decision_confidence_pct},
            ]
            legend_rows = "".join(
                f'<div class="ring-legend-row">'
                f'<div class="ring-legend-dot" style="background:{m["color"]};"></div>'
                f'<div><div class="ring-legend-label">{m["label"]}</div>'
                f'<div class="ring-legend-sub">{m["sub"]}</div></div>'
                f'<div class="ring-legend-pct">{m["pct"]:.0f}%</div>'
                f'</div>'
                for m in ring_metrics
            )
            st.markdown(
                f'<div class="score-rings-wrap">'
                f'<div class="score-ring-center">{render_activity_rings(ring_metrics)}'
                f'<div class="score-ring-center-text">'
                f'<div class="score-ring-center-value learning">{days_collected}</div>'
                f'<div class="score-ring-center-caption">days</div>'
                f'</div></div>'
                f'<div class="ring-legend">{legend_rows}</div>'
                f'</div>'
                f'<div class="score-hint" style="text-align:left;max-width:none;">'
                f'We\'ll calculate your WorthWatching Score once we have enough evidence.</div>',
                unsafe_allow_html=True,
            )
        else:
            overall_score = round((usage_pct + value_pct + stability_pct) / 3)
            if overall_score >= 75:
                status_label, status_cls = "Healthy", "good"
            elif overall_score >= 50:
                status_label, status_cls = "Needs review", "warn"
            else:
                status_label, status_cls = "Wasting money", "bad"

            ring_metrics = [
                {"label": "Usage", "sub": f"{active_count}/{paid_count} apps actively used", "color": "#FF375F", "pct": usage_pct},
                {"label": "Value", "sub": f"{good_value_count}/{len(rated)} apps worth the price" if not rated.empty else "Not enough usage data yet", "color": "#30D158", "pct": value_pct},
                {"label": "Price stability", "sub": f"{stable_count}/{paid_count} steady, no recent hikes", "color": "#64D2FF", "pct": stability_pct},
            ]
            legend_rows = "".join(
                f'<div class="ring-legend-row">'
                f'<div class="ring-legend-dot" style="background:{m["color"]};"></div>'
                f'<div><div class="ring-legend-label">{m["label"]}</div>'
                f'<div class="ring-legend-sub">{m["sub"]}</div></div>'
                f'<div class="ring-legend-pct">{m["pct"]:.0f}%</div>'
                f'</div>'
                for m in ring_metrics
            )
            st.markdown(
                f'<div class="score-rings-wrap">'
                f'<div class="score-ring-center">{render_activity_rings(ring_metrics)}'
                f'<div class="score-ring-center-text">'
                f'<div class="score-ring-center-value">{overall_score}</div>'
                f'<div class="score-ring-center-caption">WorthWatching</div>'
                f'</div></div>'
                f'<div class="ring-legend">{legend_rows}</div>'
                f'</div>'
                f'<div class="score-status {status_cls}">{status_label}</div>',
                unsafe_allow_html=True,
            )
        st.markdown("</div>", unsafe_allow_html=True)

        st.markdown('<div class="section-card">', unsafe_allow_html=True)
        st.markdown('<div class="section-title">Spend by category</div>', unsafe_allow_html=True)
        st.markdown('<div class="section-hint">Where your subscription money is going</div>', unsafe_allow_html=True)
        if not paid_df.empty:
            cat_totals = (
                paid_df.groupby("category", as_index=False)["annual_cost_inr"]
                .sum()
                .sort_values("annual_cost_inr", ascending=False)
            )
            cat_total_sum = cat_totals["annual_cost_inr"].sum()
            cat_totals["pct"] = cat_totals["annual_cost_inr"] / cat_total_sum * 100
            cat_colors = {cat: COLOR_SEQUENCE[i % len(COLOR_SEQUENCE)] for i, cat in enumerate(cat_totals["category"])}

            segments_html = "".join(
                f'<div class="spend-bar-segment" style="width:{row.pct:.2f}%;background:{cat_colors[row.category]};'
                f'animation-delay:{i*0.05:.2f}s;"></div>'
                for i, row in enumerate(cat_totals.itertuples())
            )
            st.markdown(f'<div class="spend-bar-track">{segments_html}</div>', unsafe_allow_html=True)

            rows_html = "".join(
                f'<div class="spend-legend-row">'
                f'<div class="spend-legend-left">'
                f'<div class="spend-dot" style="background:{cat_colors[row.category]};"></div>'
                f'<div><div class="spend-cat-name">{row.category}</div>'
                f'<div class="spend-cat-amount">₹{row.annual_cost_inr:,.0f}/yr</div></div></div>'
                f'<div class="spend-cat-pct">{row.pct:.0f}%</div>'
                f'</div>'
                for row in cat_totals.itertuples()
            )
            st.markdown(rows_html, unsafe_allow_html=True)
        else:
            st.write("No paid subscriptions to break down yet.")
        st.markdown("</div>", unsafe_allow_html=True)

        st.markdown('<div class="section-card">', unsafe_allow_html=True)
        st.markdown('<div class="section-title">Weekly usage trend</div>', unsafe_allow_html=True)
        # Only plot usage rows for apps the user actually added — the usage
        # source (sample fallback, OCR, or CSV) can contain other app names
        # that were never part of this person's subscriptions and shouldn't
        # show up here.
        screen_own_apps = screen[screen["app"].isin(known_apps)]
        if not screen_own_apps.empty:
            fig2 = px.line(
                screen_own_apps, x="week_start", y="minutes_used", color="app", markers=True,
                color_discrete_sequence=COLOR_SEQUENCE,
                labels={"minutes_used": "Minutes used", "week_start": "Week"},
            )
            fig2 = style_fig(fig2)
            st.plotly_chart(fig2, use_container_width=True, config=PLOTLY_CONFIG)
        else:
            st.write("No usage data tracked yet for your subscriptions.")
        st.markdown("</div>", unsafe_allow_html=True)

        # ---------- Least-used app: the natural next step ----------
        if not idle_apps.empty:
            least_used = idle_apps.sort_values("annual_cost_inr", ascending=False).iloc[0]
            sub_line = f"₹{least_used['annual_cost_inr']:,.0f}/yr with zero usage across all {weeks_tracked} tracked weeks"
        elif not paid_df.empty:
            least_used = paid_df.sort_values("total_hours", ascending=True).iloc[0]
            sub_line = f"Only {least_used['total_hours']:.1f} hrs tracked, at ₹{least_used['annual_cost_inr']:,.0f}/yr"
        else:
            least_used = None
            sub_line = ""

        if least_used is not None:
            st.markdown(
                f'<div class="highlight-card">'
                f'<div class="highlight-label">You\'re using this the least</div>'
                f'<div class="highlight-app">{least_used["app"]}</div>'
                f'<div class="highlight-sub">{sub_line}</div>'
                f'</div>',
                unsafe_allow_html=True,
            )
            if st.button(f"See action plan for {least_used['app']} →", type="primary", use_container_width=True):
                switch_dashboard_view("plan")

    elif view == "plan":
        st.markdown('<div class="section-card">', unsafe_allow_html=True)
        st.markdown('<div class="section-title">Action Plan</div>', unsafe_allow_html=True)
        st.markdown('<div class="section-hint">Ranked by urgency — check the ones you\'d actually cancel</div>', unsafe_allow_html=True)
        with st.expander("Sharper, AI-written verdicts? (optional, bring your own key)"):
            st.caption(
                "Not required — the plan below already works without this. Paste your own Anthropic "
                "API key here, then click Generate. Nothing is sent anywhere unless you provide a key, "
                "and it's never stored beyond this session."
            )
            key_col, btn_col = st.columns([3, 1])
            with key_col:
                st.text_input("Anthropic API key", type="password", key="anthropic_api_key", label_visibility="collapsed")
            with btn_col:
                generate_clicked = st.button("Generate", use_container_width=True)
            if st.session_state.get("ai_verdicts_error"):
                st.error(st.session_state.ai_verdicts_error)
            elif st.session_state.get("ai_verdicts"):
                st.success("Using AI-written verdicts below.")
        st.markdown("</div>", unsafe_allow_html=True)

        api_key = st.session_state.get("anthropic_api_key", "")
        if generate_clicked:
            if not api_key:
                st.session_state.ai_verdicts = None
                st.session_state.ai_verdicts_error = "Paste an API key first."
            else:
                verdict_rows = [
                    {
                        "app": r["app"], "annual_cost_inr": r["annual_cost_inr"], "total_hours": r["total_hours"],
                        "zero_usage_weeks": r["zero_usage_weeks"], "weeks_tracked": weeks_tracked,
                        "price_hike_pct": r["price_hike_pct"] if pd.notna(r["price_hike_pct"]) else None,
                    }
                    for _, r in paid_df.iterrows()
                ]
                with st.spinner("Asking Claude for sharper verdicts..."):
                    verdicts, error = get_ai_verdicts(verdict_rows, api_key)
                st.session_state.ai_verdicts = verdicts
                st.session_state.ai_verdicts_error = error
            st.rerun()

        ai_verdicts = st.session_state.get("ai_verdicts")

        scored = paid_df.copy()
        scored["_score"] = (
            scored["annual_cost_inr"]
            * (1 + scored["price_hike_pct"].fillna(0) / 100)
            * scored["zero_usage_weeks"].apply(lambda w: 1.5 if w >= weeks_tracked else 1.0)
        )
        ranked = scored.sort_values("_score", ascending=False)

        # ---------- Scenario simulator (agentic reasoning) ----------
        scenarios = build_savings_scenarios(ranked, weeks_tracked)
        if scenarios and any(s["apps"] for s in scenarios):
            st.markdown('<div class="section-card">', unsafe_allow_html=True)
            st.markdown('<div class="section-title">Pick a strategy</div>', unsafe_allow_html=True)
            st.markdown(
                '<div class="section-hint">A few different ways to cut back, worked out from your usage — apply one to pre-check the apps below.</div>',
                unsafe_allow_html=True,
            )
            cols = st.columns(len(scenarios))
            for idx, (col, s) in enumerate(zip(cols, scenarios)):
                with col:
                    is_best = s.get("recommended", False) and bool(s["apps"])
                    apps_txt = ", ".join(s["apps"]) if s["apps"] else "No changes needed"
                    badge_html = '<div class="scenario-badge">★ Our recommendation</div>' if is_best else ""
                    st.markdown(
                        f'<div class="scenario-card {"recommended" if is_best else ""}">'
                        f'{badge_html}'
                        f'<div class="scenario-name">{s["name"]}</div>'
                        f'<div class="scenario-desc">{s["desc"]}</div>'
                        f'<div class="scenario-savings">₹{s["savings"]:,.0f}/yr saved</div>'
                        f'<div class="scenario-apps">{apps_txt}</div>'
                        f'</div>',
                        unsafe_allow_html=True,
                    )
                    if st.button(f"Apply {s['name']}", key=f"apply_scenario_{s['name']}", use_container_width=True, disabled=not s["apps"]):
                        for _, r in ranked.iterrows():
                            st.session_state[f"cut_{r['app']}"] = r["app"] in s["apps"]
                        st.rerun()
            st.markdown("</div>", unsafe_allow_html=True)

        running_savings = 0
        cut_apps = []
        st.markdown('<div class="section-card">', unsafe_allow_html=True)
        if ai_verdicts:
            st.caption("AI-written verdicts")
        is_learning = weeks_tracked < MIN_CONFIDENT_WEEKS
        if ranked.empty:
            st.write("Nothing to act on — no paid subscriptions yet.")
        else:
            for i, (_, row) in enumerate(ranked.iterrows(), start=1):
                verdict = (ai_verdicts or {}).get(row["app"]) or rule_based_verdict(row, weeks_tracked)

                # Real news coverage only fetched for the top few, most
                # urgent items, so it directly informs the decision instead
                # of sitting in a separate, easy-to-skip section. If the
                # coverage itself mentions a cheaper plan and this app is
                # barely used, that's a genuinely better recommendation
                # than a flat cancel — switch down instead of cutting off.
                news_html = ""
                cheaper = None
                if i <= 3:
                    articles = fetch_price_hike_news(row["app"])
                    if articles:
                        is_low_usage = row["zero_usage_weeks"] >= weeks_tracked or row["total_hours"] < 1.0
                        cheaper = find_cheaper_plan_mention(articles, row["monthly_cost_inr"]) if is_low_usage else None
                        if not cheaper:
                            a = articles[0]
                            news_html = (
                                f'<a href="{a["link"]}" target="_blank" '
                                f'style="color:#64D2FF;font-size:0.82rem;text-decoration:none;">{a["title"]}</a>'
                            )

                # ---------- Deterministic recommendation confidence ----------
                rec = compute_recommendation(row, screen, weeks_tracked, cheaper)

                # Consumer-friendly badge — the raw CANCEL/SWITCH/KEEP decision
                # stays the ground truth (used for the checkbox + savings math
                # + Why? panel), but the visible label is softer, and "learning"
                # overrides everything when the evidence itself isn't there yet.
                if is_learning:
                    badge_txt, badge_cls = "LEARNING", "learning"
                elif rec["decision"] in ("CANCEL", "SWITCH"):
                    badge_txt, badge_cls = "REVIEW", "cancel"
                else:
                    badge_txt, badge_cls = "GOOD FIT", "keep"

                key_line = (
                    f'Potential saving <b>₹{rec["savings"]:,.0f}/year</b>' if rec["savings"] > 0
                    else "No savings identified yet"
                )

                col_a, col_b = st.columns([0.85, 0.15])
                with col_a:
                    st.markdown(
                        f'<div class="quiet-card">'
                        f'<div class="quiet-card-top">'
                        f'<span class="quiet-card-name">{row["app"]}</span>'
                        f'<span class="decision-pill {badge_cls}">{badge_txt}</span>'
                        f'</div>'
                        f'<div class="quiet-card-key">{key_line}</div>'
                        f'<div class="quiet-card-meta">₹{row["monthly_cost_inr"]:,.0f}/month · {row.get("category", "")}</div>'
                        f'</div>',
                        unsafe_allow_html=True,
                    )
                    with st.expander("Why?"):
                        st.markdown(f'<span style="color:#C7C7CC;">{verdict}</span>', unsafe_allow_html=True)
                        st.markdown(
                            '<ul class="rec-evidence-list">' + "".join(f"<li>{e}</li>" for e in rec["evidence"]) + '</ul>',
                            unsafe_allow_html=True,
                        )
                        st.markdown(
                            f'<div class="rec-confidence">Engine confidence: <b>{rec["confidence"]}%</b></div>',
                            unsafe_allow_html=True,
                        )
                        if news_html:
                            st.markdown(news_html, unsafe_allow_html=True)
                        if rec["decision"] == "SWITCH" and cheaper:
                            _, src = cheaper
                            st.markdown(
                                f'<a href="{src["link"]}" target="_blank" '
                                f'style="color:#64D2FF;font-size:0.8rem;">Source: {src["title"]}</a>',
                                unsafe_allow_html=True,
                            )
                with col_b:
                    checked = st.checkbox("Cancel", key=f"cut_{row['app']}", label_visibility="collapsed")
                if checked:
                    running_savings += row["annual_cost_inr"]
                    cut_apps.append(row["app"])

            st.markdown('<div class="section-hint" style="margin-top:14px;margin-bottom:0;">Selected cancellations would save</div>', unsafe_allow_html=True)
            render_count_up(running_savings, key="plan_savings_counter")
        st.markdown("</div>", unsafe_allow_html=True)

        # ---------- Shareable recap card ----------
        used_apps = paid_df[paid_df["total_hours"] > 0]
        best_value = used_apps.loc[used_apps["cost_per_hour_inr"].idxmin()] if not used_apps.empty and used_apps["cost_per_hour_inr"].notna().any() else None

        st.markdown('<div class="section-card">', unsafe_allow_html=True)
        st.markdown('<div class="section-title">Your recap</div>', unsafe_allow_html=True)
        st.markdown(
            '<div class="section-hint">A shareable snapshot of where your subscription money is going.</div>',
            unsafe_allow_html=True,
        )
        best_value_html = (
            f'<div class="recap-stat-value">{best_value["app"]}</div><div class="recap-stat-label">Best value</div>'
            if best_value is not None else
            '<div class="recap-stat-value">—</div><div class="recap-stat-label">Best value</div>'
        )
        recap_html_inline = f"""
        <div class="recap-card">
            <div class="recap-eyebrow">{APP_NAME} · {weeks_tracked}-week snapshot</div>
            <div class="recap-hero" id="recap-hero-value" data-target="{total_annual:.0f}">₹{total_annual:,.0f}</div>
            <div class="recap-sub">spent per year across {len(paid_df)} subscriptions</div>
            <div class="recap-row">
                <div><div class="recap-stat-value">{len(idle_apps)}</div><div class="recap-stat-label">Fully idle</div></div>
                <div>{best_value_html}</div>
                <div><div class="recap-stat-value">₹{running_savings:,.0f}</div><div class="recap-stat-label">Could save</div></div>
            </div>
        </div>
        """
        st.markdown(recap_html_inline, unsafe_allow_html=True)
        # The recap card sits low on the page — count the headline number up
        # from zero the moment it actually scrolls into view (rather than on
        # page load, when it's still off-screen) so re-arriving at a value
        # the user has already seen still feels like a small reveal. Runs in
        # a component iframe, so it reaches into the parent doc for both the
        # element and the IntersectionObserver.
        components.html(
            """
            <script>
            (function() {
                function setup(attempt) {
                    const doc = window.parent.document;
                    const el = doc.getElementById("recap-hero-value");
                    if (!el) {
                        if (attempt < 20) setTimeout(() => setup(attempt + 1), 100);
                        return;
                    }
                    if (el.dataset.countUpBound) return;
                    el.dataset.countUpBound = "1";
                    const target = parseFloat(el.dataset.target || "0");
                    const obs = new window.parent.IntersectionObserver((entries) => {
                        entries.forEach((entry) => {
                            if (!entry.isIntersecting) return;
                            obs.unobserve(el);
                            const start = performance.now();
                            const dur = 900;
                            function frame(now) {
                                const t = Math.min(1, (now - start) / dur);
                                const eased = 1 - Math.pow(1 - t, 3);
                                el.textContent = "\\u20b9" + Math.round(target * eased).toLocaleString('en-IN');
                                if (t < 1) requestAnimationFrame(frame);
                            }
                            requestAnimationFrame(frame);
                        });
                    }, { threshold: 0.4 });
                    obs.observe(el);
                }
                setup(0);
            })();
            </script>
            """,
            height=0,
        )

        recap_export_html = f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>{APP_NAME} recap</title>
<style>
body {{ margin:0; padding:40px; background:#000; font-family:'Poppins',Arial,sans-serif; display:flex; justify-content:center; }}
.recap-card {{ background: radial-gradient(ellipse 500px 300px at 30% -20%, rgba(48,209,88,0.18) 0%, #1C1C1E 60%);
    border: 1px solid rgba(255,255,255,0.08); border-radius:20px; padding:34px 30px; text-align:center; width:420px; }}
.recap-eyebrow {{ color:#98989D; font-size:0.8rem; letter-spacing:0.06em; text-transform:uppercase; margin-bottom:8px; }}
.recap-hero {{ color:#FFFFFF; font-weight:800; font-size:3rem; letter-spacing:-0.02em; }}
.recap-sub {{ color:#C7C7CC; font-size:0.95rem; margin-top:8px; }}
.recap-row {{ display:flex; justify-content:center; gap:30px; margin-top:24px; flex-wrap:wrap; }}
.recap-stat-value {{ color:#FFFFFF; font-weight:700; font-size:1.3rem; }}
.recap-stat-label {{ color:#6E6E73; font-size:0.75rem; text-transform:uppercase; letter-spacing:0.04em; margin-top:2px; }}
</style></head>
<body>{recap_html_inline}</body></html>"""
        st.download_button(
            "Download recap (HTML, shareable)",
            data=recap_export_html,
            file_name="worthwatching_recap.html",
            mime="text/html",
            use_container_width=True,
        )
        st.markdown("</div>", unsafe_allow_html=True)

        # ---------- Export ----------
        st.markdown('<div class="section-card">', unsafe_allow_html=True)
        st.markdown('<div class="section-title">Share your results</div>', unsafe_allow_html=True)
        summary_lines = [
            f"# {APP_NAME} — Subscription Report",
            "",
            f"**Annual spend:** ₹{total_annual:,.0f}",
            f"**Weeks analyzed:** {weeks_tracked}",
            f"**Fully idle paid apps:** {len(idle_apps)}",
            "",
            "## Action plan",
        ]
        for _, row in ranked.iterrows():
            summary_lines.append(f"- {row['app']}: ₹{row['annual_cost_inr']:,.0f}/yr")
        if not upcoming_renewals.empty:
            summary_lines.append("\n## Upcoming renewals")
            for _, row in upcoming_renewals.iterrows():
                summary_lines.append(f"- {row['app']}: renews in {int(row['days_until_renewal'])} day(s)")
        if not price_hikes.empty:
            summary_lines.append("\n## Price increases")
            for _, row in price_hikes.iterrows():
                summary_lines.append(f"- {row['app']}: +{row['price_hike_pct']:.0f}%")
        summary_text = "\n".join(summary_lines)
        st.download_button(
            "Download summary (Markdown)",
            data=summary_text,
            file_name="worthwatching_summary.md",
            mime="text/markdown",
            use_container_width=True,
        )
        st.markdown("</div>", unsafe_allow_html=True)

    elif view == "data":
        st.markdown('<div class="section-card">', unsafe_allow_html=True)
        st.markdown('<div class="section-title">Full breakdown</div>', unsafe_allow_html=True)
        st.markdown(
            '<div class="section-hint">Every subscription you added, with cost and usage side by side.</div>',
            unsafe_allow_html=True,
        )
        st.markdown(
            '<div class="data-header-row"><span>App</span><span>Cost · Usage</span></div>',
            unsafe_allow_html=True,
        )
        rows_html = ""
        for i, row in df.reset_index(drop=True).iterrows():
            dot_color = COLOR_SEQUENCE[i % len(COLOR_SEQUENCE)]
            cph = row["cost_per_hour_inr"]
            if cph == float("inf"):
                cph_txt, cph_cls = "No usage", "bad"
            elif pd.isna(cph):
                cph_txt, cph_cls = "—", ""
            else:
                cph_txt, cph_cls = f"₹{cph:,.0f}/hr", ""
            avg_hrs = row["avg_hours_per_week"]
            avg_hrs_txt = f"{avg_hrs:.1f} hrs/wk" if pd.notna(avg_hrs) else "—"
            idle_cls = "bad" if row["zero_usage_weeks"] >= weeks_tracked else ""
            rows_html += f"""
            <div class="data-row">
                <div class="data-row-left">
                    <div class="data-row-dot" style="background:{dot_color};"></div>
                    <div>
                        <div class="data-row-name">{row['app']}</div>
                        <div class="data-row-meta">{row['category']} · {row['billing_cycle']}</div>
                    </div>
                </div>
                <div class="data-row-stats">
                    <div class="data-stat">
                        <div class="data-stat-value">₹{row['cost_inr']:,.0f}</div>
                        <div class="data-stat-label">per cycle</div>
                    </div>
                    <div class="data-stat">
                        <div class="data-stat-value {idle_cls}">{avg_hrs_txt}</div>
                        <div class="data-stat-label">usage</div>
                    </div>
                    <div class="data-stat">
                        <div class="data-stat-value {cph_cls}">{cph_txt}</div>
                        <div class="data-stat-label">value</div>
                    </div>
                    <div class="data-stat">
                        <div class="data-stat-value">₹{row['annual_cost_inr']:,.0f}</div>
                        <div class="data-stat-label">per year</div>
                    </div>
                </div>
            </div>
            """
        st.markdown(rows_html, unsafe_allow_html=True)
        st.markdown("</div>", unsafe_allow_html=True)
