"""Visual system for the two standalone Streamlit applications."""
from __future__ import annotations

import base64
import html
from pathlib import Path

import plotly.graph_objects as go
import streamlit as st

BASE=Path(__file__).resolve().parent
NAVY="#081E49"
BLUE="#0738A6"
RED="#F21E31"
INK="#162745"
MUTED="#66748B"
GREEN="#0B946F"


def safe(v):
    return html.escape(str(v))


def img_uri(name):
    path=BASE/"assets"/name
    if not path.exists():
        return ""
    suffix="jpeg" if path.suffix.lower() in {".jpg",".jpeg"} else "png"
    return f"data:image/{suffix};base64,{base64.b64encode(path.read_bytes()).decode()}"


def setup(title, mode):
    st.set_page_config(page_title=title,page_icon="🏍️",layout="wide",initial_sidebar_state="expanded")
    st.markdown("""<style>
    @import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800&family=Manrope:wght@500;600;700;800&display=swap');
    html,body,[class*='css'],[data-testid='stApp']{font-family:'DM Sans','Segoe UI',sans-serif;color:#162745}
    .stApp {background:radial-gradient(circle at 90% 0%,#E8F1FF 0%,transparent 42%),linear-gradient(150deg,#F4F7FD 0%,#FBFCFE 47%,#EDF3FB 100%)}
    [data-testid='stSidebar']{background:linear-gradient(165deg,#07142E 0%,#0B2254 58%,#153F80 100%);border-right:1px solid #315BA0}
    [data-testid='stSidebar'] *{color:#E6EEFF!important}
    [data-testid='stSidebar'] [data-baseweb='select'] *, [data-testid='stSidebar'] input{color:#162745!important}
    [data-testid='stSidebar'] .stRadio div[role='radiogroup']{gap:5px}
    [data-testid='stSidebar'] .stRadio div[role='radiogroup'] label{border-radius:11px;padding:10px 13px;transition:all .2s ease;border:1px solid transparent;background:rgba(255,255,255,.025);cursor:pointer}
    [data-testid='stSidebar'] .stRadio div[role='radiogroup'] label>div:first-child:has(input[type='radio']){display:none!important}
    [data-testid='stSidebar'] .stRadio div[role='radiogroup'] label:hover{background:#204A8B;transform:translateX(2px)}
    [data-testid='stSidebar'] .stRadio div[role='radiogroup'] label:has(input:checked){background:linear-gradient(100deg,#194CA4,#102D70);border-color:#416FBB;box-shadow:inset 3px 0 0 #FF253F,0 5px 14px rgba(0,0,0,.12)}
    [data-testid='stSidebar'] .stRadio div[role='radiogroup'] label [data-testid='stMarkdownContainer'] p{font-size:.81rem;font-weight:700;letter-spacing:.015em}
    .block-container{max-width:1680px;padding:1.7rem 2.7rem 3rem}
    #MainMenu,footer,[data-testid='stDecoration'],[data-testid='stStatusWidget']{visibility:hidden}
    h1,h2,h3{font-family:'Manrope','Segoe UI',sans-serif;letter-spacing:-.03em;color:#10234B}
    h2{font-size:1.55rem!important}h3{font-size:1.1rem!important}
    p,li{font-size:.94rem;line-height:1.6}
    div[data-testid='stMetric']{background:#FFF;border:1px solid #E3EAF4;padding:17px 20px;border-radius:17px;box-shadow:0 12px 34px rgba(17,48,92,.045);transition:transform .2s,box-shadow .2s}
    div[data-testid='stMetric']:hover{transform:translateY(-2px);box-shadow:0 15px 36px rgba(20,55,103,.12)}
    div[data-testid='stMetricLabel']{font-weight:700;color:#5C6E86}
    div[data-testid='stMetricValue']{font-family:'Manrope',sans-serif;font-size:1.7rem;color:#0B2859}
    div[data-testid='stPlotlyChart']{background:rgba(255,255,255,.9);padding:12px;border:1px solid #E4EAF5;border-radius:16px;box-shadow:0 10px 30px rgba(17,48,92,.04)}
    div[data-testid='stDataFrame']{border:1px solid #E4EAF5;border-radius:12px;overflow:hidden}
    button[data-testid='stBaseButton-primary']{background:#F21E31;border-radius:10px;border:none;font-weight:800}
    button[data-testid='stBaseButton-primary']:hover{background:#D7162D}
    .hero{position:relative;overflow:hidden;min-height:218px;border-radius:24px;margin:0 0 23px;padding:31px 36px;background-color:#0C275D;border:1px solid #304B81;box-shadow:0 20px 38px rgba(14,45,90,.17)}
    .hero:after{content:'';position:absolute;left:-70px;bottom:-135px;width:330px;height:330px;border:1px solid rgba(255,255,255,.17);border-radius:50%}
    .hero-label{color:#9FC6FF;font-size:.7rem;font-weight:800;letter-spacing:.22em;text-transform:uppercase;margin-bottom:10px}
    .hero-title{font-family:'Manrope',sans-serif;font-size:2.28rem;line-height:1.15;font-weight:800;color:#fff;letter-spacing:-.045em;max-width:730px;position:relative;z-index:2;text-shadow:0 3px 20px rgba(0,0,0,.18)}
    .hero-sub{margin-top:11px;max-width:680px;color:#C7D5F1;font-size:.91rem;position:relative;z-index:2}
    .hero-line{margin-top:14px;background:#F21E31;width:70px;height:4px;border-radius:10px}
    .section-label{font-size:.74rem;font-weight:800;letter-spacing:.17em;color:#7585A2;text-transform:uppercase;margin:18px 0 9px}
    .glass-card{border:1px solid #E2E8F4;border-radius:16px;padding:18px 19px;background:#FFF;min-height:115px;box-shadow:0 10px 28px rgba(13,45,87,.035)}
    .card-kicker{font-size:.66rem;letter-spacing:.1em;font-weight:800;text-transform:uppercase;color:#8391AA}
    .card-title{font-family:'Manrope',sans-serif;font-size:1.18rem;color:#092756;font-weight:800;margin-top:8px}
    .card-meta{font-size:.80rem;color:#60728C;margin-top:7px}
    .pill{border-radius:99px;font-weight:800;font-size:.72rem;padding:5px 10px;display:inline-block}
    .pill-red{background:#FFE8EB;color:#A71C2E}.pill-green{background:#E0F6EF;color:#087757}.pill-blue{background:#E8F0FE;color:#194DA6}
    .mini-note{background:#ECF2FF;border-left:4px solid #0D48A3;border-radius:9px;padding:11px 15px;color:#27446D;font-size:.84rem;margin-bottom:12px}
    .action-card{background:#fff;border:1px solid #E2E9F5;border-left:4px solid #0C3D99;border-radius:12px;padding:13px;margin:10px 0;min-height:133px;box-shadow:0 4px 14px rgba(10,28,54,.04)}
    .action-title{font-weight:800;color:#13284D;font-size:.88rem;line-height:1.45;margin-top:7px}
    .action-sub{font-size:.73rem;color:#72809B;line-height:1.6;margin-top:8px}
    .footer-brand{color:#7D8BA1;font-size:.72rem;border-top:1px solid #DDE6F3;margin-top:35px;padding-top:16px}
    [data-testid='stVerticalBlockBorderWrapper']:has(>div .stPlotlyChart){border-radius:18px}
    [data-testid='stExpander']{border-radius:14px!important;border:1px solid #DCE6F5!important;background:rgba(255,255,255,.8)}
    .stTabs [data-baseweb='tab']{font-weight:800;font-size:.85rem;border-radius:9px 9px 0 0;transition:background .2s}
    .stTabs [data-baseweb='tab']:hover{background:#EEF4FE}
    .stButton>button{border-radius:10px;transition:transform .17s,box-shadow .17s}
    .stButton>button:hover{transform:translateY(-1px);box-shadow:0 6px 16px rgba(8,38,94,.11)}
    [data-testid='stFileUploader']{border:1px dashed #A6B7D4;border-radius:14px;padding:10px;background:#FFF}
    .stTabs [data-baseweb='tab-list']{gap:14px}.stTabs [data-baseweb='tab']{font-weight:800}
    @media(max-width:800px){.block-container{padding:1rem}.hero{padding:20px}.hero-title{font-size:1.6rem}}
    </style>""",unsafe_allow_html=True)
    st.sidebar.image(str(BASE/"assets"/"logo.png"),width=86)
    st.sidebar.markdown(f"<div style='font-size:1.28rem;font-weight:800;letter-spacing:-.035em;margin:8px 0 0'>{safe(mode)}</div><div style='font-size:.72rem;color:#9EBDFF!important;margin-bottom:18px'>CROSLAND · PERFORMANCE SUITE</div>",unsafe_allow_html=True)


def hero(kicker,title,subtitle,photo="moto_banner.jpg"):
    uri=img_uri(photo)
    background=f"linear-gradient(90deg,rgba(7,24,59,.98) 0%,rgba(8,28,66,.96) 52%,rgba(8,22,52,.34) 100%),url('{uri}')" if uri else "linear-gradient(110deg,#07183B,#124DA4)"
    st.markdown(f"<section class='hero' style=\"background-image:{background};background-position:center, right 42%;background-size:cover, 40% auto;background-repeat:no-repeat\"><div class='hero-label'>{safe(kicker)}</div><div class='hero-title'>{safe(title)}</div><div class='hero-sub'>{safe(subtitle)}</div><div class='hero-line'></div></section>",unsafe_allow_html=True)


def section(name):
    st.markdown(f"<div class='section-label'>{safe(name)}</div>",unsafe_allow_html=True)


def note(msg):
    st.markdown(f"<div class='mini-note'>{safe(msg)}</div>",unsafe_allow_html=True)


def box(kicker,title,detail,color="blue"):
    st.markdown(f"<div class='glass-card'><div class='card-kicker'>{safe(kicker)}</div><div class='card-title'>{safe(title)}</div><div class='card-meta'>{safe(detail)}</div><div style='height:4px;width:35px;background:{RED if color=='red' else GREEN if color=='green' else BLUE};border-radius:7px;margin-top:13px'></div></div>",unsafe_allow_html=True)


def models_strip():
    """Branded visuals provided with the task; decorative, not analytical data."""
    section("Familia de modelos · línea Bajaj")
    specs=[("NS200","moto_ns200.png","Sport / ensamblaje"),("Pulsar N125","moto_n125.png","Línea urbana / PDI"),("NS160","moto_n160.png","Control por modelo")]
    for col,(title,photo,desc) in zip(st.columns(3),specs):
        uri=img_uri(photo)
        if not uri:continue
        with col:
            st.markdown(f"<div style=\"height:138px;background-image:linear-gradient(0deg,rgba(5,20,49,.95),rgba(5,20,49,.15) 70%),url('{uri}');background-position:center 55%;background-size:cover;border:1px solid #DCE6F3;border-radius:17px;overflow:hidden;padding:78px 16px 12px;box-shadow:0 10px 25px rgba(6,34,77,.09)\"><div style='font-family:Manrope,sans-serif;font-weight:800;color:white;font-size:1.03rem'>{safe(title)}</div><div style='font-size:.72rem;color:#CBD7E9'>{safe(desc)}</div></div>",unsafe_allow_html=True)


def chart_layout(fig,height=320,percent=False):
    fig.update_layout(height=height,margin=dict(l=16,r=12,t=28,b=14),paper_bgcolor="rgba(0,0,0,0)",plot_bgcolor="rgba(0,0,0,0)",font=dict(family="DM Sans, sans-serif",color="#284169",size=12),legend=dict(orientation="h",y=-.22),hovermode="x unified")
    fig.update_xaxes(showgrid=False,zeroline=False,linecolor="#D7E0EF")
    fig.update_yaxes(showgrid=True,gridcolor="#EDF2F9",zeroline=False,ticksuffix="%" if percent else "")
    return fig


def line_chart(x,series,height=325,percent=False):
    fig=go.Figure()
    colors=[BLUE,RED,GREEN,"#E8A325"]
    for i,(name,values) in enumerate(series.items()):
        fig.add_trace(go.Scatter(x=x,y=values,mode="lines+markers",name=name,line=dict(color=colors[i%len(colors)],width=3,shape="spline"),marker=dict(size=7),fill="tozeroy" if i==0 else None,fillcolor="rgba(12,67,175,.055)"))
    return chart_layout(fig,height,percent)


def bar_chart(labels,values,color=BLUE,height=335):
    fig=go.Figure(go.Bar(x=labels,y=values,marker=dict(color=color,line=dict(width=0)),text=[f"{v:,.0f}" for v in values],textposition="outside"))
    return chart_layout(fig,height)


def comparison_chart(labels,actual,projected):
    fig=go.Figure()
    fig.add_trace(go.Bar(name="AS IS",x=labels,y=actual,marker_color="#8DA8D2"))
    fig.add_trace(go.Bar(name="TO BE proyectado",x=labels,y=projected,marker_color=RED))
    fig.update_layout(barmode="group")
    return chart_layout(fig,330)


def footer():
    st.markdown("<div class='footer-brand'>CROSLAND PERFORMANCE SUITE · Proyecto académico Capstone 2026 · Datos reales/modelados identificados por su fuente · Aplicación local</div>",unsafe_allow_html=True)
