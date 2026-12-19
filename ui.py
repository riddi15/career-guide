"""Design system for CareerGuide: deep navy sidebar, white surfaces, indigo accent, Lucide-style SVG icons."""
import html
from urllib.parse import quote
import pandas as pd
import streamlit as st

ICONS = {
    "dashboard": '<rect width="7" height="9" x="3" y="3" rx="1"/><rect width="7" height="5" x="14" y="3" rx="1"/><rect width="7" height="9" x="14" y="12" rx="1"/><rect width="7" height="5" x="3" y="16" rx="1"/>',
    "user": '<path d="M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/>',
    "layers": '<path d="m12.83 2.18a2 2 0 0 0-1.66 0L2.6 6.08a1 1 0 0 0 0 1.83l8.58 3.91a2 2 0 0 0 1.66 0l8.58-3.9a1 1 0 0 0 0-1.83Z"/><path d="m22 17.65-9.17 4.16a2 2 0 0 1-1.66 0L2 17.65"/><path d="m22 12.65-9.17 4.16a2 2 0 0 1-1.66 0L2 12.65"/>',
    "compass": '<circle cx="12" cy="12" r="10"/><polygon points="16.24 7.76 14.12 14.12 7.76 16.24 9.88 9.88 16.24 7.76"/>',
    "chart": '<path d="M3 3v18h18"/><path d="M18 17V9"/><path d="M13 17V5"/><path d="M8 17v-3"/>',
    "route": '<circle cx="6" cy="19" r="3"/><path d="M9 19h8.5a3.5 3.5 0 0 0 0-7h-11a3.5 3.5 0 0 1 0-7H15"/><circle cx="18" cy="5" r="3"/>',
    "check": '<path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><path d="m9 11 3 3L22 4"/>',
    "flask": '<path d="M10 2v7.527a2 2 0 0 1-.211.896L4.72 20.55a1 1 0 0 0 .9 1.45h12.76a1 1 0 0 0 .9-1.45l-5.069-10.127A2 2 0 0 1 14 9.527V2"/><path d="M8.5 2h7"/><path d="M7 16h10"/>',
    "clock": '<circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/>',
    "target": '<circle cx="12" cy="12" r="10"/><circle cx="12" cy="12" r="6"/><circle cx="12" cy="12" r="2"/>',
    "trend": '<path d="M22 7 13.5 15.5 8.5 10.5 2 17"/><path d="M16 7h6v6"/>',
}
NAV = [("Dashboard", "dashboard"), ("My Profile", "user"), ("My Skills", "layers"),
       ("Career Recommendations", "compass"), ("Skill Gap Analysis", "chart"),
       ("Learning Roadmap", "route"), ("Progress Tracker", "check"), ("Career Comparison", "flask")]
STATUS = {"Completed": ("#E7F2ED", "#416F5B"), "Existing": ("#E7F2ED", "#416F5B"), "Proficient": ("#E7F2ED", "#416F5B"),
          "In Progress": ("#F6EAF0", "#965B73"), "Partial": ("#F6EAF0", "#965B73"), "Partially proficient": ("#F6EAF0", "#965B73"),
          "Not Started": ("#F1E8E4", "#475569"), "Missing": ("#F9E3E8", "#A94C61")}
BAR = {"Completed": "#9CC4B2", "In Progress": "#C98CA7", "Not Started": "#D5BBB1"}


def _svg(name, size=18, color="currentColor"):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" '
            f'stroke="{color}" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round">{ICONS[name]}</svg>')


def icon(name, size=18):
    return f'<span class="ic">{_svg(name, size)}</span>'


def _nav_css():
    rules = []
    for n, (_, ic) in enumerate(NAV, 1):
        uri = "data:image/svg+xml," + quote(_svg(ic, 24, "black"))
        rules.append(f'section[data-testid="stSidebar"] div[role="radiogroup"] > label:nth-of-type({n})::before'
                     f'{{-webkit-mask:url("{uri}") center/contain no-repeat;mask:url("{uri}") center/contain no-repeat;}}')
    return "\n".join(rules)


CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
:root{--navy:#393D3F;--navy2:#393D3F;--ink:#393D3F;--muted:#666D6D;--line:#D5BBB1;--bg:#F8F3F0;--accent:#E76D83;--accent-soft:#F9E9ED;}
html,body,[class*="css"],.stApp,button,input,textarea{font-family:'Inter',system-ui,-apple-system,'Segoe UI',sans-serif !important;color:var(--ink);}
.stApp{background:var(--bg);}
#MainMenu,footer{visibility:hidden;}
header[data-testid="stHeader"]{background:transparent;}
.block-container{padding-top:2rem;padding-bottom:3rem;max-width:1160px;}
.ic{display:inline-flex;vertical-align:middle;}

/* ---------- sidebar ---------- */
section[data-testid="stSidebar"]{background:var(--navy);border-right:1px solid #393D3F;}
section[data-testid="stSidebar"] *{color:#D5BBB1;}
section[data-testid="stSidebar"] .block-container,section[data-testid="stSidebar"] [data-testid="stSidebarUserContent"]{padding-top:1.4rem;}
.brand{display:flex;align-items:center;gap:.65rem;padding:0 .4rem 1.3rem;}
.brand .mark{width:34px;height:34px;border-radius:9px;background:var(--accent);display:grid;place-items:center;}
.brand .mark svg{stroke:#fff;}
.brand b{color:#fff !important;font-size:1.05rem;font-weight:650;letter-spacing:-.01em;line-height:1.1;}
.brand small{display:block;color:#BDA9A2 !important;font-size:.7rem;font-weight:500;margin-top:2px;}
section[data-testid="stSidebar"] .stRadio > label{display:none;}
section[data-testid="stSidebar"] div[role="radiogroup"]{gap:.15rem;}
section[data-testid="stSidebar"] div[role="radiogroup"] > label{
  display:flex;align-items:center;gap:.7rem;width:100%;padding:.55rem .75rem;border-radius:8px;cursor:pointer;
  border-left:2px solid transparent;transition:background .15s,color .15s;}
/* Streamlit radio DOM compatibility: preserve label text. */
section[data-testid="stSidebar"] div[role="radiogroup"] > label input[type="radio"]{display:none !important;}
section[data-testid="stSidebar"] div[role="radiogroup"] > label::before{content:"";width:18px;height:18px;flex:none;background:#BDA9A2;transition:background .15s;}
section[data-testid="stSidebar"] div[role="radiogroup"] > label p{font-size:.875rem;font-weight:500;color:#D5BBB1 !important;margin:0;}
section[data-testid="stSidebar"] div[role="radiogroup"] > label:hover{background:rgba(255,255,255,.05);}
section[data-testid="stSidebar"] div[role="radiogroup"] > label:hover p{color:#fff !important;}
section[data-testid="stSidebar"] div[role="radiogroup"] > label:has(input:checked){background:rgba(99,102,241,.18);border-left-color:#C98CA7;}
section[data-testid="stSidebar"] div[role="radiogroup"] > label:has(input:checked)::before{background:#D5BBB1;}
section[data-testid="stSidebar"] div[role="radiogroup"] > label:has(input:checked) p{color:#fff !important;font-weight:600;}
section[data-testid="stSidebar"] div[role="radiogroup"] > label:nth-of-type(4),
section[data-testid="stSidebar"] div[role="radiogroup"] > label:nth-of-type(7){margin-top:1rem;}
.who{display:flex;align-items:center;gap:.65rem;padding:.7rem;border:1px solid #565C5D;border-radius:10px;background:var(--navy2);margin:1.4rem 0 .6rem;}
.who .av{width:34px;height:34px;border-radius:50%;background:#C98CA7;color:#fff !important;display:grid;place-items:center;font-weight:600;font-size:.85rem;flex:none;}
.who b{color:#fff !important;font-size:.85rem;font-weight:600;display:block;}
.who span{font-size:.74rem;color:#D5BBB1 !important;}
section[data-testid="stSidebar"] .stButton > button{width:100%;background:transparent;border:1px solid #565C5D;color:#D5BBB1;border-radius:8px;font-weight:500;font-size:.85rem;}
section[data-testid="stSidebar"] .stButton > button:hover{background:rgba(255,255,255,.06);border-color:#C98CA7;color:#fff;}

/* ---------- page header ---------- */
.ph{margin-bottom:1.5rem;padding-bottom:1.1rem;border-bottom:1px solid var(--line);}
.ph h1{font-size:1.5rem;font-weight:650;letter-spacing:-.02em;margin:0;padding:0;line-height:1.25;}
.ph p{color:var(--muted);font-size:.9rem;margin:.3rem 0 0;max-width:60ch;}
h2,h3{letter-spacing:-.01em;font-weight:600;}
.sec{font-size:.95rem;font-weight:600;margin:1.6rem 0 .7rem;}

/* ---------- surfaces ---------- */
.card,div[data-testid="stVerticalBlockBorderWrapper"]{background:#fff;}
.card{border:1px solid var(--line);border-radius:10px;padding:1.1rem 1.25rem;margin-bottom:.8rem;box-shadow:0 1px 2px rgba(15,23,42,.04);}
div[data-testid="stVerticalBlockBorderWrapper"]{border-radius:10px;border-color:var(--line);}
.card.hover{transition:border-color .15s,box-shadow .15s;}
.card.hover:hover{border-color:#E7B5C1;box-shadow:0 4px 14px -6px rgba(15,23,42,.14);}
.card h4{margin:0 0 .15rem;font-size:.95rem;font-weight:600;}
.kpis{display:grid;grid-template-columns:repeat(4,1fr);gap:.8rem;margin-bottom:1rem;}
@media (max-width:900px){.kpis{grid-template-columns:repeat(2,1fr);}}
.kpi{background:#fff;border:1px solid var(--line);border-radius:10px;padding:1rem 1.1rem;box-shadow:0 1px 2px rgba(15,23,42,.04);}
.kpi .top{display:flex;justify-content:space-between;align-items:center;color:var(--muted);font-size:.8rem;font-weight:500;}
.kpi .top .ic{color:var(--accent);}
.kpi .v{font-size:1.5rem;font-weight:650;letter-spacing:-.02em;margin-top:.5rem;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}
.kpi .s{color:var(--muted);font-size:.76rem;margin-top:.1rem;}
.row{display:flex;align-items:center;gap:1rem;}
.grow{flex:1;min-width:0;}
.tile{width:40px;height:40px;border-radius:9px;background:var(--accent-soft);color:var(--accent);display:flex;align-items:center;justify-content:center;font-weight:600;font-size:.85rem;flex:none;}
.title{font-weight:600;font-size:.95rem;}
.sub{color:var(--muted);font-size:.84rem;margin-top:.15rem;line-height:1.45;}
.chip{display:inline-block;padding:.15rem .55rem;border-radius:6px;font-size:.74rem;font-weight:600;margin:.15rem .3rem .15rem 0;}
.score{text-align:right;min-width:78px;}
.score b{font-size:1.15rem;font-weight:650;letter-spacing:-.01em;}
.bar{height:6px;border-radius:99px;background:#F1E8E4;overflow:hidden;margin-top:.35rem;}
.bar i{display:block;height:100%;background:var(--accent);border-radius:99px;}
.seg{display:flex;height:10px;border-radius:99px;overflow:hidden;background:#F1E8E4;gap:2px;}
.seg i{display:block;height:100%;}
.legend{display:flex;gap:1.3rem;flex-wrap:wrap;margin-top:.8rem;font-size:.82rem;color:var(--muted);}
.legend b{color:var(--ink);font-weight:600;margin-right:.2rem;}
.legend span::before{content:"";display:inline-block;width:8px;height:8px;border-radius:2px;background:var(--c);margin-right:.4rem;}
.big{font-size:2.4rem;font-weight:650;letter-spacing:-.03em;line-height:1;}
.next{display:flex;gap:.8rem;padding:.7rem 0;border-top:1px solid #F1E8E4;align-items:center;}
.next:first-of-type{border-top:none;}
.next .wk{font-size:.76rem;color:var(--muted);min-width:74px;font-weight:500;}
.empty{text-align:center;padding:2.4rem 1rem;background:#fff;border:1px dashed #D5BBB1;border-radius:10px;margin-bottom:1rem;}
.empty .ic{color:var(--accent);}
.empty h4{margin:.6rem 0 .2rem;font-size:1rem;font-weight:600;}
.empty p{color:var(--muted);font-size:.88rem;margin:0 auto;max-width:44ch;}
.auth{margin:2.5rem 0 1rem;text-align:center;}
.auth .mark{width:44px;height:44px;border-radius:11px;background:var(--accent);display:inline-grid;place-items:center;}
.auth .mark svg{stroke:#fff;}
.auth h1{font-size:1.5rem;font-weight:650;letter-spacing:-.02em;margin:1rem 0 .3rem;}
.auth p{color:var(--muted);font-size:.88rem;margin:0;}

/* ---------- controls ---------- */
div[data-baseweb="input"],div[data-baseweb="select"] > div,div[data-baseweb="textarea"]{border-radius:8px !important;background:#fff;border-color:var(--line) !important;}
div[data-baseweb="input"]:focus-within,div[data-baseweb="textarea"]:focus-within{border-color:var(--accent) !important;box-shadow:0 0 0 3px rgba(79,70,229,.15);}
.stButton > button{border-radius:8px;border:1px solid var(--line);background:#fff;font-weight:500;font-size:.875rem;padding:.45rem 1rem;transition:border-color .15s,color .15s,background .15s;}
.stButton > button:hover{border-color:var(--accent);color:var(--accent);}
.stButton > button:focus-visible{outline:2px solid var(--accent);outline-offset:2px;}
.stButton > button[kind="primary"]{background:var(--accent);color:#fff;border-color:var(--accent);}
.stButton > button[kind="primary"]:hover{background:#C65C72;color:#fff;}
details{background:#fff;border:1px solid var(--line) !important;border-radius:10px !important;}
div[data-testid="stExpander"]{border-radius:10px;}
div[data-testid="stAlert"]{border-radius:8px;}
@media (prefers-reduced-motion:reduce){*{transition:none !important;}}

/* Hard override for Streamlit metric DOM variants used on assessment results. */
[data-testid="stMetric"],
[data-testid="stMetric"] *,
[data-testid="stMetricLabel"],
[data-testid="stMetricLabel"] *,
[data-testid="stMetricValue"],
[data-testid="stMetricValue"] *,
[data-testid="stMetricValue"] p,
[data-testid="stMetricValue"] div,
[data-testid="stMetricDelta"],
[data-testid="stMetricDelta"] * {
  color:#252A2B !important;
  -webkit-text-fill-color:#252A2B !important;
  opacity:1 !important;
  text-shadow:none !important;
}
[data-testid="stMetricValue"] {
  font-weight:750 !important;
}
[data-testid="stMetricLabel"] {
  font-weight:600 !important;
}

/* Assessment result metric: force readable dark score and label on pale surface. */
section[data-testid="stMain"] [data-testid="stMetric"],
section[data-testid="stMain"] [data-testid="stMetric"] *,
section[data-testid="stMain"] [data-testid="stMetric"] p,
section[data-testid="stMain"] [data-testid="stMetric"] label,
section[data-testid="stMain"] [data-testid="stMetric"] div {
  color:#393D3F !important;
  -webkit-text-fill-color:#393D3F !important;
  opacity:1 !important;
}
section[data-testid="stMain"] [data-testid="stMetricLabel"],
section[data-testid="stMain"] [data-testid="stMetricLabel"] *,
section[data-testid="stMain"] [data-testid="stMetricValue"],
section[data-testid="stMain"] [data-testid="stMetricValue"] *,
section[data-testid="stMain"] [data-testid="stMetricValue"] div {
  color:#393D3F !important;
  -webkit-text-fill-color:#393D3F !important;
  opacity:1 !important;
}

/* ---------- Global light-surface text contrast ---------- */
section[data-testid="stMain"],
section[data-testid="stMain"] [data-testid="stMarkdownContainer"],
section[data-testid="stMain"] [data-testid="stMarkdownContainer"] *,
section[data-testid="stMain"] .stCaption,
section[data-testid="stMain"] .stCaption *,
section[data-testid="stMain"] [data-testid="stWidgetLabel"],
section[data-testid="stMain"] [data-testid="stWidgetLabel"] *,
section[data-testid="stMain"] label,
section[data-testid="stMain"] label p,
section[data-testid="stMain"] label span,
section[data-testid="stMain"] [data-testid="stMetricLabel"],
section[data-testid="stMain"] [data-testid="stMetricLabel"] *,
section[data-testid="stMain"] [data-testid="stMetricValue"],
section[data-testid="stMain"] [data-testid="stMetricValue"] *,
section[data-testid="stMain"] [data-testid="stMetricDelta"],
section[data-testid="stMain"] [data-testid="stMetricDelta"] *,
section[data-testid="stMain"] [data-testid="stDataFrame"],
section[data-testid="stMain"] [data-testid="stTable"],
section[data-testid="stMain"] [role="radiogroup"] label,
section[data-testid="stMain"] [role="radiogroup"] label *,
section[data-testid="stMain"] [role="checkbox"],
section[data-testid="stMain"] [role="checkbox"] *,
section[data-testid="stMain"] [role="combobox"],
section[data-testid="stMain"] [role="combobox"] *,
section[data-testid="stMain"] [data-baseweb="select"] *,
section[data-testid="stMain"] [data-baseweb="tag"] * {
  color:#393D3F !important;
  -webkit-text-fill-color:#393D3F !important;
}
section[data-testid="stMain"] input,
section[data-testid="stMain"] textarea {
  color:#393D3F !important;
  -webkit-text-fill-color:#393D3F !important;
  caret-color:#393D3F !important;
}
section[data-testid="stMain"] input::placeholder,
section[data-testid="stMain"] textarea::placeholder {
  color:#77716E !important;
  -webkit-text-fill-color:#77716E !important;
  opacity:1 !important;
}
/* Keep intentional accent buttons and sidebar contrast intact. */
section[data-testid="stMain"] .stButton > button[kind="primary"],
section[data-testid="stMain"] .stButton > button[kind="primary"] *,
section[data-testid="stMain"] [data-testid="stFormSubmitButton"] button,
section[data-testid="stMain"] [data-testid="stFormSubmitButton"] button * {
  color:#FFFFFF !important;
  -webkit-text-fill-color:#FFFFFF !important;
}
section[data-testid="stSidebar"],
section[data-testid="stSidebar"] * {
  color:#D5BBB1;
}
section[data-testid="stSidebar"] .brand b,
section[data-testid="stSidebar"] .who b,
section[data-testid="stSidebar"] .who .av {
  color:#FFFFFF !important;
  -webkit-text-fill-color:#FFFFFF !important;
}

/* ---------- Assessment experience: timer and question cards ---------- */
.st-key-assessment_timer {
  background:#FFFCFA !important;
  border:1px solid #D5BBB1 !important;
  border-radius:14px !important;
  padding:16px 20px !important;
  margin:8px 0 22px !important;
  box-shadow:0 3px 12px rgba(57,61,63,.06) !important;
}
.assessment-clock {
  color:#393D3F !important;
  -webkit-text-fill-color:#393D3F !important;
  font-size:2rem !important;
  line-height:1.2 !important;
  font-weight:750 !important;
  letter-spacing:.04em !important;
  text-align:right !important;
  font-variant-numeric:tabular-nums !important;
}
.st-key-assessment_timer [data-testid="stProgress"] > div > div > div > div {
  background:#9CC4B2 !important;
}
.st-key-assessment_q_, .st-key-assessment_written_ {
  background:#FFFCFA !important;
  border:1px solid #E7D8D1 !important;
  border-radius:13px !important;
  padding:16px 18px 10px !important;
  margin:10px 0 14px !important;
  box-shadow:0 2px 8px rgba(57,61,63,.045) !important;
}
.assessment-q-meta {
  color:#A65E75 !important;
  font-size:.7rem !important;
  font-weight:750 !important;
  letter-spacing:.09em !important;
  margin-bottom:9px !important;
}
.assessment-q-meta span {
  float:right;
  background:#F9E9ED;
  color:#965B73;
  padding:3px 8px;
  border-radius:20px;
  letter-spacing:.02em;
}
.assessment-question {
  color:#393D3F !important;
  font-size:1rem !important;
  line-height:1.55 !important;
  font-weight:650 !important;
  margin-bottom:10px !important;
}
.st-key-assessment_q_ [role="radiogroup"] > label {
  background:#F8F3F0 !important;
  border:1px solid #E8DCD6 !important;
  border-radius:9px !important;
  padding:9px 12px !important;
  margin:5px 0 !important;
  transition:all .15s ease !important;
}
.st-key-assessment_q_ [role="radiogroup"] > label:hover {
  border-color:#C98CA7 !important;
  background:#F9E9ED !important;
}
.st-key-assessment_q_ [role="radiogroup"] p,
.st-key-assessment_q_ [role="radiogroup"] span {
  color:#393D3F !important;
  -webkit-text-fill-color:#393D3F !important;
}
.st-key-assessment_q_ [role="radiogroup"] label:has(input:checked) {
  background:#F9E9ED !important;
  border-color:#E76D83 !important;
}
.st-key-assessment_written_ textarea {
  background:#FFFFFF !important;
  border:1px solid #D5BBB1 !important;
  border-radius:9px !important;
  color:#393D3F !important;
}
.st-key-assessment_written_ textarea:focus {
  border-color:#E76D83 !important;
  box-shadow:0 0 0 2px rgba(231,109,131,.14) !important;
}

/* ---------- CareerGuide palette override: CSS colours only ---------- */
:root {
  --navy:#393D3F !important;
  --navy2:#393D3F !important;
  --ink:#393D3F !important;
  --muted:#666D6D !important;
  --line:#D5BBB1 !important;
  --bg:#F8F3F0 !important;
  --accent:#E76D83 !important;
  --accent-soft:#F9E9ED !important;
}
html, body, .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {
  background-color:#F8F3F0 !important;
  color:#393D3F !important;
}
section[data-testid="stSidebar"],
section[data-testid="stSidebar"] > div {
  background-color:#393D3F !important;
}
section[data-testid="stSidebar"] * { color:#D5BBB1; }
section[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) {
  background-color:rgba(201,140,167,.24) !important;
  border-left-color:#E76D83 !important;
}
.card, .kpi, .empty, details,
div[data-testid="stVerticalBlockBorderWrapper"],
div[data-testid="stExpander"] {
  background-color:#FFFCFA !important;
  border-color:#D5BBB1 !important;
}
.ph { border-bottom-color:#D5BBB1 !important; }
.ph p, .sub, .kpi .top, .kpi .s, .empty p, .next .wk {
  color:#666D6D !important;
}
.stButton > button[kind="primary"],
button[kind="primary"],
[data-testid="stFormSubmitButton"] button {
  background-color:#E76D83 !important;
  border-color:#E76D83 !important;
  color:#FFFFFF !important;
}
.stButton > button[kind="primary"]:hover,
button[kind="primary"]:hover,
[data-testid="stFormSubmitButton"] button:hover {
  background-color:#C98CA7 !important;
  border-color:#C98CA7 !important;
  color:#FFFFFF !important;
}
.stButton > button:not([kind="primary"]) {
  border-color:#D5BBB1 !important;
  color:#393D3F !important;
  background-color:#FFFCFA !important;
}
.stButton > button:not([kind="primary"]):hover {
  border-color:#E76D83 !important;
  color:#C65C72 !important;
}
div[data-baseweb="input"], div[data-baseweb="textarea"],
div[data-baseweb="select"] > div {
  background-color:#FFFCFA !important;
  border-color:#D5BBB1 !important;
}
div[data-baseweb="input"] input, div[data-baseweb="textarea"] textarea,
[data-testid="stWidgetLabel"], [data-testid="stWidgetLabel"] p {
  color:#393D3F !important;
  -webkit-text-fill-color:#393D3F !important;
}
div[data-testid="stAlert"] {
  border-color:#D5BBB1 !important;
}
.stProgress > div > div > div > div {
  background-color:#9CC4B2 !important;
}

/* ---------- cross-browser form control normalization ---------- */
.stApp { color-scheme: light !important; }
div[data-baseweb="input"],
div[data-baseweb="input"] > div,
div[data-baseweb="textarea"],
div[data-baseweb="select"] > div {
  background-color: #FFFFFF !important;
  border-color: #D5BBB1 !important;
}
div[data-baseweb="input"] input,
div[data-baseweb="textarea"] textarea {
  background-color: #FFFFFF !important;
  color: #393D3F !important;
  -webkit-text-fill-color: #393D3F !important;
  opacity: 1 !important;
  color-scheme: light !important;
}
.stTextInput label,
.stTextArea label,
.stSelectbox label,
.stRadio > label,
.stTextInput label p,
.stTextArea label p,
.stSelectbox label p {
  color: #393D3F !important;
  opacity: 1 !important;
}
div[data-baseweb="input"] input::placeholder,
div[data-baseweb="textarea"] textarea::placeholder {
  color: #666D6D !important;
  -webkit-text-fill-color: #666D6D !important;
  opacity: 1 !important;
}

/* Strong overrides for Streamlit/BaseWeb controls and browser dark-mode */
html, body, .stApp, [data-testid="stAppViewContainer"] {
  color-scheme: light !important;
  background-color: #F8F3F0 !important;
}
[data-testid="stTextInput"] input,
[data-testid="stTextArea"] textarea,
div[data-baseweb="input"] input,
div[data-baseweb="textarea"] textarea,
input[type="text"], input[type="password"], textarea {
  background: #FFFFFF !important;
  background-color: #FFFFFF !important;
  color: #393D3F !important;
  -webkit-text-fill-color: #393D3F !important;
  opacity: 1 !important;
  color-scheme: light !important;
}
[data-testid="stWidgetLabel"] p,
[data-testid="stWidgetLabel"],
.stTextInput label, .stTextArea label, .stRadio label {
  color: #393D3F !important;
  -webkit-text-fill-color: #393D3F !important;
  opacity: 1 !important;
}
[data-testid="stTextInput"] > div > div,
[data-testid="stTextArea"] > div > div,
div[data-baseweb="input"] > div {
  background: #FFFFFF !important;
  background-color: #FFFFFF !important;
}


/* Robust sidebar radio layout: hide only the radio-control wrapper, keep the label text visible. */
section[data-testid="stSidebar"] [role="radiogroup"] label > div:first-child {
  display: none !important;
}
section[data-testid="stSidebar"] [role="radiogroup"] label [data-testid="stMarkdownContainer"],
section[data-testid="stSidebar"] [role="radiogroup"] label p {
  display: block !important;
  visibility: visible !important;
  opacity: 1 !important;
  color: #D5BBB1 !important;
  -webkit-text-fill-color: #D5BBB1 !important;
}
section[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) [data-testid="stMarkdownContainer"],
section[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) p {
  color: #FFFFFF !important;
  -webkit-text-fill-color: #FFFFFF !important;
}
section[data-testid="stSidebar"] [role="radiogroup"] label::before {
  width: 0 !important;
  height: 0 !important;
  display: none !important;
  content: none !important;
}
section[data-testid="stSidebar"] [role="radiogroup"] label {
  display: flex !important;
  gap: .7rem !important;
  padding: .55rem .75rem !important;
}
/* Sidebar navigation compatibility across Streamlit versions */
section[data-testid="stSidebar"] div[role="radiogroup"] > label {
  min-height: 40px !important;
  align-items: center !important;
}
section[data-testid="stSidebar"] div[role="radiogroup"] > label p,
section[data-testid="stSidebar"] div[role="radiogroup"] > label span {
  color: #D5BBB1 !important;
  -webkit-text-fill-color: #D5BBB1 !important;
  opacity: 1 !important;
  visibility: visible !important;
}
section[data-testid="stSidebar"] div[role="radiogroup"] > label:has(input:checked) p,
section[data-testid="stSidebar"] div[role="radiogroup"] > label:has(input:checked) span {
  color: #FFFFFF !important;
  -webkit-text-fill-color: #FFFFFF !important;
}
\n""" + _nav_css() + "\n</style>"


def inject():
    st.markdown(CSS, unsafe_allow_html=True)


def e(x):
    return html.escape(str(x))


def chip(label, status=None):
    bg, fg = STATUS.get(status or label, ("#F9E9ED", "#C65C72"))
    return f'<span class="chip" style="background:{bg};color:{fg}">{e(label)}</span>'


def card(inner, hover=False):
    st.markdown(f'<div class="card{" hover" if hover else ""}">{inner}</div>', unsafe_allow_html=True)


def brand():
    return (f'<div class="brand"><div class="mark">{_svg("trend", 18)}</div>'
            '<div><b>CareerGuide</b><small>Career planning platform</small></div></div>')


def user_card(name, line):
    return f'<div class="who"><div class="av">{e(name[:1].upper())}</div><div><b>{e(name)}</b><span>{e(line)}</span></div></div>'


def auth_header(title, text):
    st.markdown(f'<div class="auth"><div class="mark">{_svg("trend", 22)}</div><h1>{e(title)}</h1><p>{e(text)}</p></div>',
                unsafe_allow_html=True)


def page_header(title, text):
    st.markdown(f'<div class="ph"><h1>{e(title)}</h1><p>{e(text)}</p></div>', unsafe_allow_html=True)


def section(title):
    st.markdown(f'<div class="sec">{e(title)}</div>', unsafe_allow_html=True)


def kpis(items):
    cells = "".join(f'<div class="kpi"><div class="top">{e(l)}{icon(i, 16)}</div><div class="v" title="{e(v)}">{e(v)}</div>'
                    f'<div class="s">{e(s)}</div></div>' for l, v, s, i in items)
    st.markdown(f'<div class="kpis">{cells}</div>', unsafe_allow_html=True)


def empty(title, text, name="compass"):
    st.markdown(f'<div class="empty">{icon(name, 28)}<h4>{e(title)}</h4><p>{e(text)}</p></div>', unsafe_allow_html=True)


def segbar(counts):
    total = sum(counts.values()) or 1
    segs = "".join(f'<i style="width:{v / total * 100:.2f}%;background:{BAR[k]}"></i>' for k, v in counts.items() if v)
    leg = "".join(f'<span style="--c:{BAR[k]}"><b>{v}</b>{e(k)}</span>' for k, v in counts.items())
    return f'<div class="seg">{segs}</div><div class="legend">{leg}</div>'


def match_card(role, domain, score, why):
    pct = max(0, min(100, round(float(score))))
    card(f'<div class="row"><div class="tile">{e(role[:2].upper())}</div>'
         f'<div class="grow"><div class="title">{e(role)}</div><div class="sub">{e(why)}</div>'
         f'<div style="margin-top:.35rem">{chip(domain)}</div></div>'
         f'<div class="score"><b>{pct}%</b><div class="sub" style="margin:0">match</div>'
         f'<div class="bar"><i style="width:{pct}%"></i></div></div></div>', hover=True)


def explain_panel(d):
    """Explainable-AI panel: plain-language reasons plus the exact numbers behind the score (from recommender.py)."""
    st.markdown("\n".join(f"- {b}" for b in d["summary"]))
    rows = [{"Component": p["label"], "Value (0-1)": round(p["value"], 3), "Weight": f'{p["weight"] * 100:.0f}%',
             "Points": round(p["points"], 1)} for p in d["components"]]
    st.dataframe(pd.DataFrame(rows), hide_index=True)
    st.caption(f'Points add up to {d["base_score"]:.1f}; multiplied by adjustments {d["multiplier"]:.3f} gives the {d["score"]}% match score. '
               "It is a relative ranking score, not a probability.")


def chips(items, status=None, empty_text="None"):
    return "".join(chip(x, status) for x in items) or f'<span class="sub">{e(empty_text)}</span>'
