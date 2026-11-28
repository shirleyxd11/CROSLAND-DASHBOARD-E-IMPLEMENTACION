"""Premium scenario visuals, status cards, gauges and manufacturing process."""
from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from analytics import GOALS, goal_improved, goal_reached, goal_status
from design import BASE, BLUE, GREEN, RED, chart_layout, img_uri, safe, section

COLORS={"Verde":"#11986F","Amarillo":"#F3B21D","Rojo":"#E9364A","Sin datos":"#8293A9"}
STATUS_TEXT={"Verde":"META CUMPLIDA · TO BE","Amarillo":"MEJORÓ · META PENDIENTE","Rojo":"SIN MEJORA · ACTUAR","Sin datos":"SIN REGISTROS"}


def enhanced_css():
    st.markdown("""<style>
    .precision-tag{background:linear-gradient(90deg,#122A60,#1648AB);padding:7px 12px;border-radius:8px;color:#ECF4FF;font-size:.7rem;font-weight:800;letter-spacing:.14em;display:inline-block}
    .goal-card{background:#FFFFFF;border:1px solid #E2EBF6;border-radius:16px;box-shadow:0 10px 20px rgba(11,43,87,.055);padding:16px 18px 14px;margin-bottom:10px;min-height:178px;position:relative;overflow:hidden}
    .goal-card:before{content:'';position:absolute;top:0;left:0;right:0;height:4px;background:var(--signal)}
    .goal-title{font-weight:800;font-size:.95rem;color:#132B53;line-height:1.4;margin-bottom:12px}
    .goal-line{display:flex;justify-content:space-between;align-items:baseline;gap:12px;border-bottom:1px solid #EDF1F7;padding:6px 0}
    .goal-key{font-size:.71rem;font-weight:700;letter-spacing:.04em;color:#7A8AA4;text-transform:uppercase}
    .goal-value{font-size:1.1rem;font-weight:900;color:#11264D;font-family:Manrope,Arial,sans-serif}
    .goal-value.goal-future{color:var(--signal)}
    .status-label{margin-top:11px;background:color-mix(in srgb,var(--signal) 10%,#fff);color:var(--signal);font-size:.68rem;font-weight:900;border-radius:99px;display:inline-block;padding:5px 10px;letter-spacing:.06em}
    .kpi-stat{background:#fff;border-radius:18px;border:1px solid #E0E8F6;padding:14px 16px;box-shadow:0 10px 25px rgba(22,52,92,.04);min-height:130px}
    .kpi-stat span{font-size:.69rem;text-transform:uppercase;color:#7A8CA5;font-weight:800;letter-spacing:.08em}
    .kpi-stat strong{display:block;font-size:1.47rem;color:#0C2C69;letter-spacing:-.04em;margin:8px 0 4px;font-family:Manrope,sans-serif}
    .kpi-stat small{font-size:.73rem;color:#6B7E9C}
    .process-wrap{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:11px;margin:10px 0 24px}
    .process-step{background:#FFFFFF;border:1px solid #DCE7F7;border-radius:14px;padding:15px 10px;text-align:center;box-shadow:0 9px 25px rgba(15,42,77,.035);position:relative}
    .process-icon{font-size:1.55rem;background:#EAF1FD;width:45px;height:45px;border-radius:50%;margin:auto auto 9px;display:grid;place-items:center}
    .process-step h4{font-family:Manrope,sans-serif;font-size:.83rem;margin:0;color:#112C5D;font-weight:800}
    .process-step p{font-size:.7rem;color:#71819B;margin:6px 0 0;line-height:1.35}
    .photo-banner{height:180px;position:relative;border-radius:20px;background-size:cover;background-position:center;overflow:hidden;box-shadow:0 15px 25px rgba(0,32,90,.09);margin:12px 0 24px}
    .photo-caption{position:absolute;bottom:0;left:0;right:0;background:linear-gradient(0deg,rgba(3,20,52,.94),transparent);padding:40px 22px 16px;color:white;font-weight:800;font-size:1.05rem}
    .fact-block{border-radius:14px;border:1px solid #DCE8F5;padding:14px;background:#fff;margin:6px 0 14px;color:#344C71;font-size:.83rem}
    .decision-stage{display:flex;align-items:flex-start;gap:8px;padding:13px 10px;background:#F3F7FC;border-radius:12px;margin-bottom:10px;border:1px solid #E1E9F7}
    .decision-num{flex:0 0 28px;display:grid;place-items:center;border-radius:50%;background:#0F4BB1;color:#fff;font-weight:900;font-size:.8rem;width:28px;height:28px}
    .decision-text{font-size:.75rem;color:#425878;line-height:1.5}
    .decision-text b{display:block;color:#102C60;font-size:.76rem}
    .advice-card{background:#fff;border:1px solid #DEE7F5;border-left:4px solid #0B4BB7;border-radius:12px;padding:15px;margin:9px 0 13px;box-shadow:0 7px 18px rgba(11,47,93,.04)}
    .advice-title{font-weight:900;color:#132D5A;font-size:.9rem;margin-bottom:5px}
    .advice-copy{font-size:.8rem;color:#5C7190;line-height:1.55}
    .media-mosaic{display:grid;grid-template-columns:1.8fr 1fr;gap:14px;margin:11px 0 22px}
    .media-main{min-height:220px;border-radius:20px;background-size:cover;background-position:center;position:relative;overflow:hidden;border:1px solid #D8E5F4;box-shadow:0 15px 28px rgba(8,32,77,.11);transition:transform .3s,box-shadow .3s}
    .media-main:hover{transform:translateY(-2px);box-shadow:0 19px 33px rgba(8,32,77,.17)}
    .media-copy{position:absolute;bottom:0;left:0;right:0;padding:26px 24px 20px;background:linear-gradient(0deg,rgba(4,20,51,.94),transparent);color:white}
    .media-eyebrow{font-size:.63rem;letter-spacing:.14em;text-transform:uppercase;color:#ADD5FF;font-weight:800}
    .media-title{font-family:Manrope,sans-serif;font-weight:900;font-size:1.35rem;margin-top:4px}
    .media-detail{font-size:.77rem;color:#CFDDF2;margin-top:5px}
    .media-side{min-height:220px;border-radius:20px;background:linear-gradient(145deg,#091F4A,#123D87);padding:19px 22px;display:flex;flex-direction:column;justify-content:space-between;box-shadow:0 15px 28px rgba(8,32,77,.09)}
    .media-side .giant{font-family:Manrope,sans-serif;color:#fff;font-size:2rem;font-weight:900;letter-spacing:-.04em}
    .media-side .descriptor{color:#B5CDED;font-weight:700;font-size:.83rem;line-height:1.6}
    .media-side .badge{display:inline-block;background:#FA273E;color:white;font-size:.65rem;font-weight:900;padding:7px 11px;border-radius:50px;letter-spacing:.1em;align-self:flex-start}
    .v3-hero-chips{display:flex;flex-wrap:wrap;gap:9px;margin:6px 0 18px}
    .v3-hero-chip{display:inline-flex;align-items:center;gap:7px;border-radius:99px;background:#FFFFFF;padding:8px 13px;border:1px solid #DDE8F6;color:#31547F;font-size:.7rem;font-weight:800;box-shadow:0 3px 12px rgba(22,46,83,.035)}
    .v3-hero-dot{width:6px;height:6px;border-radius:50%;background:#F22640}
    @media(max-width:950px){.process-wrap{grid-template-columns:repeat(2,1fr)}}
    @media(max-width:760px){.media-mosaic{grid-template-columns:1fr}.media-main{min-height:180px}.media-side{min-height:130px}}
    </style>""",unsafe_allow_html=True)


def compact_value(v,unit):
    if v is None:return "—"
    return (f"{v:,.0f}" if unit in ("fallas","eventos","unidades") else f"{v:,.2f}")+ (" %" if unit=="%" else "")


def goals_data(projections,problem):
    rows=[]
    for g in GOALS:
        if g["problem"]!=problem:continue
        subset=projections[(projections.problem==problem)&(projections.metric==g["metric"])]
        if subset.empty:continue
        p=subset.iloc[0]
        actual,ref,to_be=float(p.actual),float(p.reference),float(p.projected)
        rows.append(dict(**g,actual=actual,reference=ref,projected=to_be,
           status=goal_status(to_be,ref,g["direction"],actual=actual),met=goal_reached(to_be,ref,g["direction"]),
           improved=goal_improved(actual,to_be,g["direction"]),source=str(p.source)))
    return rows


def render_goal_cards(projections,problem):
    rows=goals_data(projections,problem)
    if not rows:
        st.info("Carga un archivo de proyecciones para visualizar las metas.")
        return []
    cols=st.columns(min(3,len(rows)))
    for i,row in enumerate(rows):
        with cols[i%len(cols)]:
            color=COLORS[row["status"]]
            arrow="≤" if row["direction"]=="down" else "≥"
            st.markdown(f"""<div class='goal-card' style='--signal:{color}'>
             <div class='goal-title'>{safe(row['title'])}</div>
             <div class='goal-line'><span class='goal-key'>AS IS · 2025</span><span class='goal-value'>{compact_value(row['actual'],row['unit'])}</span></div>
             <div class='goal-line'><span class='goal-key'>META {arrow}</span><span class='goal-value'>{compact_value(row['reference'],row['unit'])}</span></div>
             <div class='goal-line'><span class='goal-key'>TO BE · Simulado</span><span class='goal-value goal-future'>{compact_value(row['projected'],row['unit'])}</span></div>
             <span class='status-label'>{STATUS_TEXT[row['status']]}</span>
             <div style='font-size:.72rem;color:#64748B;margin-top:9px'>Progreso: {'↓' if row['direction']=='down' else '↑'} {abs(row['projected']-row['actual']):.2f} {safe(row['unit'])} frente al AS IS.</div>
            </div>""",unsafe_allow_html=True)
    return rows


def gauge(value,target,direction,title="",height=220):
    if target is None or target<=0:
        return go.Figure()
    ceiling=max(value,target)*1.42 if direction=="down" else max(100 if target>=50 else target*1.4,value*1.1)
    margin=.15
    if direction=="down":
        ranges=[(0,target,COLORS["Verde"]),(target,min(ceiling,target*(1+margin)),COLORS["Amarillo"]),(min(ceiling,target*(1+margin)),ceiling,COLORS["Rojo"])]
    else:
        lower=target*(1-margin)
        ranges=[(0,lower,COLORS["Rojo"]),(lower,target,COLORS["Amarillo"]),(target,ceiling,COLORS["Verde"])]
    fig=go.Figure(go.Indicator(mode="gauge+number",value=float(value),title=dict(text=title,font=dict(size=13,color="#23416F")),number=dict(valueformat=".2f",font=dict(size=30,color="#0E2E66")),gauge=dict(axis=dict(range=[0,ceiling],tickcolor="#9DAFC8",nticks=4),bar=dict(color="#0B2A69",thickness=.21),bgcolor="white",borderwidth=0,steps=[dict(range=[a,b],color=c) for a,b,c in ranges if b>a],threshold=dict(line=dict(color="#103A92",width=3),thickness=.8,value=target))))
    fig.update_layout(height=height,margin=dict(l=22,r=22,t=50,b=0),paper_bgcolor="rgba(0,0,0,0)",font=dict(family="Manrope,Arial,sans-serif"))
    return fig


def photo_panel(photo,title,subtitle=""):
    uri=img_uri(photo)
    if not uri:return
    st.markdown(f"<div class='photo-banner' style=\"background-image:url('{uri}')\"><div class='photo-caption'>{safe(title)}<div style='font-size:.74rem;font-weight:500;color:#CEDDF1;margin-top:5px'>{safe(subtitle)}</div></div></div>",unsafe_allow_html=True)


def area_visual(problem):
    specs={
      "P1":("moto_ns200.png","Confiabilidad en cada estación","Equipos, torque y mantenimiento preventivo","AMFE", "60 → 31,20", "fallas anuales · escenario T3"),
      "P2":("moto_n125.png","Disponibilidad de materiales","Planificación de recepciones y control MRP","MRP", "8,87 → 6,21 %", "sobrestock · escenario T3"),
      "P3":("ensamblaje_referencia.png","Del ensamblaje a la inspección","Orden, estandarización y revisión visual PDI","5S + GV", "3,87 → 2,57 %", "no conformidad · escenario T3"),
    }
    photo,title,subtitle,tag,value,details=specs[problem]
    uri=img_uri(photo)
    if not uri:return
    st.markdown(f"""<div class='media-mosaic'>
     <div class='media-main' style=\"background-image:linear-gradient(0deg,rgba(3,17,45,.35),rgba(3,17,45,.05)),url('{uri}')\">
      <div class='media-copy'><div class='media-eyebrow'>CROSLAND · {safe(problem)}</div><div class='media-title'>{safe(title)}</div><div class='media-detail'>{safe(subtitle)}</div></div>
     </div>
     <div class='media-side'><span class='badge'>{safe(tag)}</span><div><div class='giant'>{safe(value)}</div><div class='descriptor'>{safe(details)}</div></div></div>
    </div>""",unsafe_allow_html=True)
    if problem=="P3":st.caption("Fotografía de ensamblaje aportada como referencia visual; no se presenta como imagen verificada de la planta CROSLAND.")


def status_chips(year):
    st.markdown(f"""<div class='v3-hero-chips'>
      <div class='v3-hero-chip'><span class='v3-hero-dot'></span>PLANTA · CROSLAND</div>
      <div class='v3-hero-chip'><span class='v3-hero-dot'></span>PERIODO OPERATIVO {safe(year)}</div>
      <div class='v3-hero-chip'><span class='v3-hero-dot'></span>3 PROBLEMAS VIGENTES</div>
      <div class='v3-hero-chip'><span class='v3-hero-dot'></span>SIMULACIÓN T3 · BASE 2025</div>
    </div>""",unsafe_allow_html=True)


def process_rail():
    section("Cadena de valor visual · motocicletas Bajaj")
    stages=[("📦","Recepción","Plan de materiales / MRP"),("🏗️","Ensamblaje","Estaciones y herramental"),("🛠️","Control AMFE","Confiabilidad y torque"),("🔎","Inspección PDI","Estándares visuales 5S"),("🏍️","Liberación","Calidad y entrega")]
    rendered="".join(f"<div class='process-step'><div class='process-icon'>{ico}</div><h4>{safe(label)}</h4><p>{safe(desc)}</p></div>" for ico,label,desc in stages)
    st.markdown(f"<div class='process-wrap'>{rendered}</div>",unsafe_allow_html=True)


def assembly_line_panel():
    st.image(str(BASE/"assets"/"assembly_line.svg"),width="stretch")
    st.caption("Ilustración conceptual de estaciones industriales; no es una fotografía de la planta CROSLAND.")


def metric_strip(items):
    cols=st.columns(len(items))
    for col,(name,value,explanation) in zip(cols,items):
        with col:
            st.markdown(f"<div class='kpi-stat'><span>{safe(name)}</span><strong>{safe(value)}</strong><small>{safe(explanation)}</small></div>",unsafe_allow_html=True)


def advice(title,description):
    st.markdown(f"<div class='advice-card'><div class='advice-title'>{safe(title)}</div><div class='advice-copy'>{safe(description)}</div></div>",unsafe_allow_html=True)


def explain_simulator():
    steps=[("①","AS IS","Tomamos el indicador base."),("②","Decisión","Aplicamos palancas de mejora."),("③","TO BE","Proyectamos el nuevo valor."),("④","Meta","Comparamos según su orientación."),("⑤","Semáforo","Verde, amarillo o rojo.")]
    cols=st.columns(5)
    for col,(num,title,desc) in zip(cols,steps):
        with col:
            st.markdown(f"<div class='decision-stage'><div class='decision-num'>{safe(num)}</div><div class='decision-text'><b>{safe(title)}</b>{safe(desc)}</div></div>",unsafe_allow_html=True)
