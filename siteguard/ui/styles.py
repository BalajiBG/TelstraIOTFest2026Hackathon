import streamlit as st

BLUE, TEAL, CHARCOAL = "#0B5CAD", "#0FA3A3", "#2B2F36"

_CSS = f"""
<style>
@import url("https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap");
html, body, .stApp, p, li, label, h1, h2, h3, h4, h5, h6, td, th, button, input, textarea, select,
[data-testid="stMarkdownContainer"], [data-testid="stCaptionContainer"], [data-testid="stMetricValue"],
[data-testid="stMetricLabel"], [data-testid="stChatMessageContent"], .rs-badge, .rs-pill {{
  font-family: "Inter", "Segoe UI", -apple-system, "Helvetica Neue", Arial, sans-serif !important; }}
/* Keep Streamlit's icon font for expander arrows, chat avatars and other icons. */
[data-testid="stIconMaterial"], [data-testid="stExpanderIcon"], .material-symbols-rounded,
span[class*="material-symbols"], [data-testid="stChatMessageAvatarUser"] span,
[data-testid="stChatMessageAvatarAssistant"] span {{ font-family: "Material Symbols Rounded" !important; }}
html, body, .stApp {{ font-size: 18px; line-height: 1.55; }}
[data-testid="stMarkdownContainer"] p, [data-testid="stMarkdownContainer"] li {{ font-size: 1.05rem; line-height: 1.55; }}
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p {{ font-size: .95rem !important; }}
label p, [data-testid="stWidgetLabel"] p {{ font-size: 1rem !important; }}
.stButton button p {{ font-size: 1rem; font-weight: 600; }}
[data-testid="stMetricValue"] {{ font-size: 1.7rem; }}
[data-testid="stTabs"] button p {{ font-size: 1.05rem; }}
.block-container {{ padding-top: 1.6rem; }}
.rs-hero {{ background: linear-gradient(120deg, {BLUE} 0%, #0A3D75 70%, {CHARCOAL} 100%); color: #fff;
  padding: 1.2rem 1.5rem; border-radius: 12px; margin-bottom: .8rem; }}
.rs-hero h1 {{ color: #fff; margin: 0; font-size: 2.4rem; }}
.rs-hero .desc {{ color: #BFE9E9; font-weight: 600; letter-spacing: .04em; text-transform: uppercase; font-size: .95rem; }}
.rs-hero .tag {{ font-size: 1.2rem; margin-top: .3rem; }}
.rs-badge {{ display: inline-block; padding: 2px 10px; border-radius: 999px; font-size: .88rem; font-weight: 700; margin-right: 6px; }}
.rs-b-teal {{ background: {TEAL}; color: #fff; }}
.rs-b-blue {{ background: {BLUE}; color: #fff; }}
.rs-b-charcoal {{ background: {CHARCOAL}; color: #fff; }}
.rs-b-amber {{ background: #F2B134; color: #2B2F36; }}
.rs-b-red {{ background: #C0392B; color: #fff; }}
.rs-b-grey {{ background: #D9DEE3; color: {CHARCOAL}; }}
.rs-card {{ border: 1px solid #D6E0EA; border-top: 4px solid {TEAL}; border-radius: 10px; padding: .7rem .9rem;
  background: #FFFFFF; min-height: 190px; }}
.rs-card h4 {{ margin: 0 0 .4rem 0; color: {BLUE}; font-size: 1.05rem; text-transform: uppercase; letter-spacing: .05em; }}
.rs-card ul {{ padding-left: 1.1rem; margin: 0; font-size: 1rem; }}
.rs-note {{ border-left: 4px solid {TEAL}; background: #EAF7F7; padding: .5rem .8rem; border-radius: 6px; font-size: 1rem; }}
.rs-warn {{ border-left: 4px solid #F2B134; background: #FFF6E0; padding: .5rem .8rem; border-radius: 6px; font-size: 1rem; }}
.rs-status {{ display: flex; flex-wrap: wrap; gap: .5rem; margin: .2rem 0 .8rem 0; }}
.rs-pill {{ display: inline-flex; align-items: baseline; gap: .45rem; border: 1px solid #D6E0EA; border-left: 4px solid {TEAL};
  border-radius: 8px; padding: .3rem .7rem; background: #F7FAFC; font-size: .92rem; }}
.rs-pill .k {{ color: #5A6270; }}
.rs-pill .val {{ color: {CHARCOAL}; font-weight: 700; }}
.rs-kpi {{ border: 1px solid #D6E0EA; border-radius: 10px; padding: .6rem .8rem; background: #F7FAFC; }}
.rs-kpi .v {{ font-size: 1.8rem; font-weight: 700; color: {BLUE}; }}
.rs-kpi .l {{ font-size: .92rem; color: {CHARCOAL}; }}
</style>
"""


def apply_styles() -> None:
    st.markdown(_CSS, unsafe_allow_html=True)

