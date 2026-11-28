"""P3 · 5S + Gestión Visual / PDI. Módulo operativo V10.8.

Los resultados oficiales 2025/T3 permanecen inmutables; el registro editable
se guarda por sesión y se exporta a XLSX. Los ejemplos de demostración NO son
registros de planta. El Gantt reproduce las 28 actividades del informe y la
gestión visual V10.8 agrega tablero por estación, responsables y gráficos.
"""
from __future__ import annotations

import io
import json
from datetime import date, timedelta
from html import escape
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
import p3_visual_control as vc
import p3_layout_unificado as layout
import p3_quality_planning_ui as premium

ROOT = Path(__file__).resolve().parent
ASSETS = ROOT / 'assets'
PHVA_SOURCE = ROOT / 'data' / 'p3_phva_t3.json'
NAVY = '#102B56'
BLUE = '#1F5EAF'
RED = '#E14E5D'
AMBER = '#E5A128'
GREEN = '#11966F'
TEAL = '#1BABB8'
PURPLE = '#775AC8'
GRAY = '#7A8DA7'
MODELS = ['NS200', 'NS160', 'N125']
BAYS = [f'E{i}' for i in range(1, 8)]
PHASES = ['Planificar', 'Hacer', 'Verificar', 'Actuar']
PHASE_COLORS = {'Planificar':BLUE, 'Hacer':TEAL, 'Verificar':AMBER, 'Actuar':PURPLE}
STATUSES = ['Pendiente', 'En proceso', 'Cerrada', 'Bloqueada']
TOOL_STATUSES = ['Sin verificar', 'Disponible', 'Observación', 'Faltante']
PDI_STATES = ['Conforme', 'Observación', 'No conforme', 'Pendiente', 'No aplica']
PDI_CHECKS = ['Frenos', 'Luces', 'Batería', 'Espejos', 'Suspensión', 'Torque', 'Limpieza final']
FIVE_S = ['Seiri', 'Seiton', 'Seiso', 'Seiketsu', 'Shitsuke']
AUDIT_FIELDS = ['Fecha', 'Bahía', 'Auditor', 'Seiri', 'Seiton', 'Seiso', 'Seiketsu', 'Shitsuke', 'Evidencia']
STATION_FIELDS = ['Bahía', 'Modelo', 'Responsable', 'Zona', 'Observación']
TOOL_FIELDS = ['Bahía', 'Elemento', 'Ubicación estándar', 'Estado', 'Última revisión', 'Responsable', 'Observación']
ACTION_FIELDS = ['ID', 'Bahía', 'Acción', 'Origen', 'Prioridad', 'Responsable', 'Fecha objetivo', 'Estado', 'Cierre', 'Evidencia']
PDI_FIELDS = ['Registro', 'Fecha', 'Bahía', 'Modelo', 'Inspector'] + PDI_CHECKS + ['Hallazgo', 'Evidencia']
PHVA_FIELDS = ['ID', 'Fase', 'Actividad', 'Responsable', 'Horas previstas', 'Inicio programado', 'Fin programado', 'Inicio real', 'Fin real', 'Avance (%)', 'Horas ejecutadas', 'Estado', 'Evidencia']
PDI_OFFICIAL = {
    'inspected': 113331, 'defective_asis': 4384, 'defective_tobe': 2915,
    'tnc_asis': 3.87, 'tnc_tobe': 2.57, 'tnc_goal': 2.67,
    'fpy_asis': 96.13, 'fpy_tobe': 97.43, 'fpy_goal': 97.33,
    'inc_asis': 80, 'inc_tobe': 49.70, 'inc_goal': 55,
    'cost_asis': 205185.0, 'cost_tobe': 162225.29,
}

CSS = '''
<style>
.p3-hero {border-radius:20px; padding:25px 28px 24px; background:linear-gradient(120deg,#071B3E,#0F3674 66%,#086B92);border:1px solid #2D71B9;color:#F9FCFF;box-shadow:0 18px 40px rgba(12,48,105,.18);position:relative;overflow:hidden;margin:8px 0 14px}
.p3-hero:after {content:'5S • PDI';position:absolute;right:20px;bottom:-13px;font-size:62px;letter-spacing:8px;font-weight:950;color:rgba(255,255,255,.045)}
.p3-hero small{display:block;letter-spacing:2px;text-transform:uppercase;color:#94DFFA;font-weight:900;margin-bottom:7px}
.p3-hero h2{color:white!important;letter-spacing:-.5px;font-size:clamp(23px,2.7vw,34px)!important;margin:0 0 7px!important}
.p3-hero p{color:#D6E9F9!important;font-size:13px;max-width:800px;line-height:1.8;margin:0!important}
.p3-mode{border:1px solid #95B9E5;background:#EAF4FF;border-radius:10px;padding:10px 14px;margin:12px 0 20px;font-size:12px;color:#174D85}
.p3-section{color:#24568D;font-weight:950;text-transform:uppercase;letter-spacing:1.4px;font-size:11px;margin:20px 0 12px}
.p3-kpi{background:#fff;border:1px solid #D7E3F2;border-top:4px solid var(--accent);border-radius:14px;padding:13px 15px;min-height:100px;box-shadow:0 4px 18px rgba(7,33,78,.045)}
.p3-kpi .label{color:#557293;font-size:10px;letter-spacing:.7px;font-weight:900;text-transform:uppercase}
.p3-kpi .number{color:#0A2B58;font-size:26px;font-weight:950;margin:5px 0 3px}
.p3-kpi .sub{font-size:10px;color:#6A7F96}
.p3-bays{display:grid;grid-template-columns:repeat(7,minmax(0,1fr));gap:8px;margin:12px 0 16px}
.p3-bay{border:1px solid var(--border);background:var(--bg);border-radius:14px;overflow:hidden;min-height:146px;position:relative;box-shadow:0 6px 14px rgba(24,49,84,.05);transition:transform .25s,box-shadow .25s}
.p3-bay:hover{transform:translateY(-3px);box-shadow:0 10px 22px rgba(24,49,84,.14)}
.p3-bay .head{background:var(--border);font-size:14px;font-weight:950;color:white;padding:8px 9px}
.p3-bay .body{padding:12px 8px;font-size:10px;color:#1F405E;text-align:center}
.p3-bay .status{font-weight:900;font-size:11px;color:var(--ink);margin-bottom:9px}
.p3-bay .bike{font-size:27px;line-height:1.2}
.p3-bay .model{font-weight:900;margin-top:6px}
.p3-bay.red:before{content:'';position:absolute;inset:0;border:2px solid #E54C57;border-radius:14px;animation:p3-pulse 2.6s infinite;pointer-events:none}
@keyframes p3-pulse{0%,100%{opacity:.3}50%{opacity:.95}}
.p3-tooltip{padding:9px 12px;border-radius:10px;background:#F0F5FC;color:#4B6585;font-size:11px;margin:7px 0}
.p3-kanban{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}
.p3-kcol{background:#F1F5FA;border:1px solid #DCE5F2;border-radius:13px;padding:12px}
.p3-kcol h4{font-size:12px;color:#17385D;margin:0 0 11px!important}
.p3-task{padding:10px;background:#fff;border-left:4px solid var(--bar);border-radius:8px;margin:7px 0;box-shadow:0 2px 7px rgba(18,60,116,.05)}
.p3-task strong{display:block;font-size:11px;color:#1E365A;line-height:1.5}
.p3-task span{display:block;font-size:10px;color:#6E8096;margin-top:3px}
.p3-shadow{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:10px}
.p3-tool{border:1px solid #D5E3F1;border-top:4px solid var(--edge);border-radius:13px;background:#fff;padding:14px 8px;min-height:125px;text-align:center}
.p3-tool .icon{font-size:29px}.p3-tool b{display:block;color:#203E6C;font-size:11px;margin:4px 0}.p3-tool small{color:#69809C;font-size:10px}
.p3-note{background:#ECF5FF;border-left:4px solid #2586C9;color:#2A557A;padding:12px 15px;font-size:12px;border-radius:0 8px 8px 0;margin:12px 0}
.p3-risk{color:#A3451C;background:#FFF4E3;border:1px solid #F4D1A0;padding:10px 13px;border-radius:10px;font-size:12px}
.p3-sgrid{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:10px;margin:10px 0 14px}
.p3-scard{background:#fff;border:1px solid #DBE7F4;border-top:4px solid var(--edge);border-radius:14px;padding:12px 12px 10px;min-height:190px;box-shadow:0 4px 16px rgba(16,43,86,.05)}
.p3-scard h4{margin:0 0 5px!important;font-size:14px;color:#183A66!important}.p3-scard ul{padding-left:18px;margin:8px 0 0}.p3-scard li{font-size:11px;color:#4F6989;margin-bottom:5px;line-height:1.45}
.p3-scard .tag{display:inline-block;padding:3px 8px;border-radius:999px;background:var(--edge);color:#fff;font-size:10px;font-weight:900;letter-spacing:.4px;margin-bottom:8px}
.p3-board{background:#fff;border:1px solid #D8E5F3;border-radius:14px;padding:10px 12px;box-shadow:0 4px 16px rgba(16,43,86,.05);margin-top:8px}
.p3-board-title{font-size:12px;font-weight:950;color:#17385D;margin:0 0 9px;text-transform:uppercase;letter-spacing:.8px}
.p3-legend{display:flex;flex-wrap:wrap;gap:8px;margin:8px 0 12px}.p3-legend span{display:inline-flex;align-items:center;gap:6px;font-size:11px;color:#45637F;background:#F5F9FD;border:1px solid #DDE8F3;border-radius:999px;padding:4px 9px}
.p3-dot{width:9px;height:9px;border-radius:50%;display:inline-block}
.p3-mini{font-size:10px;color:#6B809C}.p3-result-grid{display:grid;grid-template-columns:1.25fr .95fr;gap:12px}.p3-table-note{font-size:11px;color:#617B99;margin-top:6px}
@media(max-width:1100px){.p3-sgrid{grid-template-columns:repeat(2,minmax(0,1fr))}.p3-result-grid{grid-template-columns:1fr}}
@media(max-width:1000px){.p3-bays{grid-template-columns:repeat(4,minmax(0,1fr))}.p3-shadow{grid-template-columns:repeat(3,minmax(0,1fr))}}
@media(max-width:640px){.p3-bays{grid-template-columns:repeat(2,minmax(0,1fr))}.p3-shadow{grid-template-columns:repeat(2,minmax(0,1fr))}.p3-kanban{grid-template-columns:1fr}.p3-sgrid{grid-template-columns:1fr}}

.p3-legend-5s{display:flex;flex-wrap:wrap;gap:8px;margin:8px 0 14px}
.p3-legend-5s span{display:inline-flex;align-items:center;gap:7px;background:#FFF;border:1px solid #DFE8F5;border-radius:22px;padding:5px 10px;color:#385776;font-size:11px;font-weight:750}
.p3-legend-5s i{width:8px;height:8px;display:block;background:var(--tint);border-radius:50%}
.p3-image-ref{border-left:4px solid #2A68B0;background:#EFF6FF;border-radius:0 8px 8px 0;padding:9px 12px;margin:8px 0;font-size:11px;color:#28517F}
</style>
'''


def default_stations():
    defaults = [
        ('E1','NS200','Supervisor de ensamble','Bahía 1 · Ensamblaje final','Estación base'),
        ('E2','NS160','Inspector PDI','Bahía 2 · Verificación de torque','Control de calidad'),
        ('E3','N125','Técnico de línea','Bahía 3 · Ajuste y validación','Operación estándar'),
        ('E4','NS200','Auditor 5S','Bahía 4 · Seguimiento correctivo','Punto crítico de seguimiento'),
        ('E5','NS160','Líder de estación','Bahía 5 · Ensamble / inspección','Apoyo a calidad'),
        ('E6','N125','Técnico metrólogo','Bahía 6 · Medición y limpieza','Control instrumental'),
        ('E7','NS200','Supervisor PDI','Bahía 7 · Liberación final','Salida de unidad'),
    ]
    return pd.DataFrame([{'Bahía':b,'Modelo':m,'Responsable':r,'Zona':z,'Observación':o} for b,m,r,z,o in defaults], columns=STATION_FIELDS)


def default_phva():
    return pd.DataFrame(json.loads(PHVA_SOURCE.read_text(encoding='utf-8')), columns=PHVA_FIELDS)


def demo_seed():
    tools=[]
    names=[('Torquímetro','Panel TQ'),('Manual de torque','Puesto de trabajo'),('Herramientas críticas','Tablero sombra'),('Checklist PDI','Punto de inspección'),('Instrumentos de medición','Panel IM')]
    for bay in BAYS:
        for name,loc in names:
            status = ('Faltante' if bay=='E4' and name=='Torquímetro' else
                      'Observación' if bay=='E2' and name=='Manual de torque' else
                      'Observación' if bay=='E6' and name=='Instrumentos de medición' else 'Disponible')
            tools.append([bay,name,loc,status,'2026-10-28','Operador responsable','Solo demostración'])
    audits=[['2026-10-28',bay,'Ing. Valeria Cárdenas Paredes · Auditora 5S (ficticia)', *([5,4,5,4,5] if bay not in ('E4','E2') else [3,3,2,3,3] if bay=='E4' else [4,4,3,4,4]), 'DEMO – No evidencia'] for bay in BAYS]
    actions=[
        ['GV01','E4','Reponer y señalizar torquímetro','Tablero sombra','Alta','Supervisión','2026-10-30','Pendiente','','DEMO'],
        ['GV02','E2','Actualizar manual de torque','Estándar visual','Media','Calidad','2026-10-30','En proceso','','DEMO'],
        ['GV03','E6','Verificar instrumento de medición','Shadow board','Media','Mantenimiento','2026-10-31','Pendiente','','DEMO'],
        ['GV04','E1','Estandarizar ubicación de útiles','5S / Seiton','Baja','Operaciones','2026-10-26','Cerrada','2026-10-27','DEMO'],
    ]
    pdi=[
        ['PDI-DEMO-001','2026-10-28','E1','NS200','Tec. Luis Fernando Quispe Rojas · Inspector PDI (ficticio)', *(['Conforme']*7), '', 'DEMO'],
        ['PDI-DEMO-002','2026-10-28','E2','NS160','Tec. Luis Fernando Quispe Rojas · Inspector PDI (ficticio)', *(['Conforme']*5+['Observación','Conforme']), 'Torque pendiente','DEMO'],
        ['PDI-DEMO-003','2026-10-28','E4','NS200','Tec. Luis Fernando Quispe Rojas · Inspector PDI (ficticio)', *(['Conforme']*5+['No conforme','Conforme']), 'Falta torquímetro','DEMO'],
    ]
    return {
        'stations':default_stations(), 'tools':pd.DataFrame(tools,columns=TOOL_FIELDS),
        'audits':pd.DataFrame(audits,columns=AUDIT_FIELDS),
        'actions':pd.DataFrame(actions,columns=ACTION_FIELDS),
        'pdi':pd.DataFrame(pdi,columns=PDI_FIELDS), 'phva':default_phva(),
        'controls':vc.seed_controls(True),
    }


def live_seed():
    tools=[]
    for bay in BAYS:
        for name,loc in [('Torquímetro','Panel TQ'),('Manual de torque','Puesto de trabajo'),('Herramientas críticas','Tablero sombra'),('Checklist PDI','Punto de inspección'),('Instrumentos de medición','Panel IM')]:
            tools.append([bay,name,loc,'Sin verificar','','',''])
    return {
        'stations':default_stations(), 'tools':pd.DataFrame(tools,columns=TOOL_FIELDS),
        'audits':pd.DataFrame(columns=AUDIT_FIELDS), 'actions':pd.DataFrame(columns=ACTION_FIELDS),
        'pdi':pd.DataFrame(columns=PDI_FIELDS), 'phva':default_phva(),
        'controls':vc.seed_controls(False),
    }


def init_state():
    for mode, seed in (('demo',demo_seed),('live',live_seed)):
        if f'p3v10_{mode}' not in st.session_state:
            st.session_state[f'p3v10_{mode}'] = seed()
        st.session_state.setdefault(f'p3v10_editor_version_{mode}',0)
    st.session_state.setdefault('p3v10_mode','Demostración')


def data_key():
    return 'p3v10_demo' if st.session_state['p3v10_mode']=='Demostración' else 'p3v10_live'


def data():
    return st.session_state[data_key()]


def safe_frame(df:pd.DataFrame,cols:list[str]):
    frame=df.copy() if isinstance(df,pd.DataFrame) else pd.DataFrame(columns=cols)
    for k in cols:
        if k not in frame:frame[k]=''
    return frame.loc[:,cols].reset_index(drop=True)


def to_number(x,default=0):
    try:
        v=float(x)
        return v if np.isfinite(v) else default
    except (ValueError,TypeError):return default


def audit_scores(audits:pd.DataFrame):
    base_cols=['Fecha','Bahía','Auditor','Evidencia','Cumplimiento (%)']
    if audits.empty:return pd.DataFrame(columns=base_cols)
    a=audits.copy()
    for s in FIVE_S:
        a[s]=pd.to_numeric(a[s],errors='coerce')
    valid=a[a[FIVE_S].notna().all(axis=1) & a[FIVE_S].ge(0).all(axis=1) & a[FIVE_S].le(5).all(axis=1)].copy()
    valid=valid[valid['Bahía'].isin(BAYS)]
    if valid.empty:return pd.DataFrame(columns=base_cols)
    valid['Cumplimiento (%)']=(valid[FIVE_S].sum(axis=1)/25*100).round(2)
    if 'Evidencia' not in valid.columns:
        valid['Evidencia']=''
    return valid.loc[:,base_cols]


def pdi_result(row):
    vals=[str(row.get(x,'Pendiente')).strip() for x in PDI_CHECKS]
    if 'No conforme' in vals:return 'No conforme'
    if 'Observación' in vals:return 'Observación'
    if all(v in ('Conforme','No aplica') for v in vals):return 'Conforme'
    return 'Pendiente'


def pdi_evaluated(pdi:pd.DataFrame):
    if pdi.empty:return pd.DataFrame(columns=PDI_FIELDS+['Resultado'])
    x=pdi.copy()
    x=x[x['Registro'].fillna('').astype(str).str.strip().ne('') & x['Bahía'].isin(BAYS)]
    if x.empty:return pd.DataFrame(columns=PDI_FIELDS+['Resultado'])
    x['Resultado']=x.apply(pdi_result,axis=1)
    return x


def latest_station_scores(audits):
    a=audit_scores(audits)
    if a.empty:return {}
    a=a.sort_values('Fecha',kind='stable').groupby('Bahía',sort=False).tail(1)
    return dict(zip(a['Bahía'],a['Cumplimiento (%)']))


def station_statuses(d):
    """States derived from recorded checklist, tools, open high-priority actions and audit."""
    evaluations=pdi_evaluated(d['pdi'])
    latest={}
    if not evaluations.empty:
        for _,r in evaluations.sort_values('Fecha',kind='stable').groupby('Bahía',sort=False).tail(1).iterrows():
            latest[r['Bahía']]=r['Resultado']
    audit=latest_station_scores(d['audits'])
    out={}
    for bay in BAYS:
        tools=d['tools'][d['tools']['Bahía']==bay] if not d['tools'].empty else pd.DataFrame()
        acts=d['actions'][d['actions']['Bahía']==bay] if not d['actions'].empty else pd.DataFrame()
        pending=acts[(acts['Estado']!='Cerrada') | (acts['Cierre'].fillna('').astype(str).str.strip()=='') | (acts['Evidencia'].fillna('').astype(str).str.strip()=='')] if not acts.empty else acts
        flags=[]
        if not tools.empty:
            if tools['Estado'].eq('Faltante').any():flags.append('Falta herramienta')
            elif tools['Estado'].eq('Observación').any():flags.append('Herramienta observada')
        if latest.get(bay)=='No conforme':flags.append('PDI no conforme')
        elif latest.get(bay) in ['Observación','Pendiente']:flags.append('PDI con observación')
        if len(pending) and pending['Prioridad'].eq('Alta').any():flags.append('Acción alta pendiente')
        extra_flags,has_controls=vc.bay_flags(d,bay)
        flags.extend(extra_flags)
        if bay in audit:
            if audit[bay]<70:flags.append('Auditoría crítica')
            elif audit[bay]<90:flags.append('Auditoría bajo objetivo')
        has_records=has_controls or bay in audit or bay in latest or (not tools.empty and tools['Estado'].isin(['Disponible','Observación','Faltante']).any()) or not pending.empty
        if not has_records:status='Sin evaluar'
        elif 'PDI no conforme' in flags or 'Falta herramienta' in flags or 'Auditoría crítica' in flags or 'Acción alta pendiente' in flags or 'Control visual no conforme' in flags:status='Crítico'
        elif flags:status='Atención'
        else:status='Conforme'
        out[bay]={'status':status,'flags':flags,'audit':audit.get(bay,None),'pdi':latest.get(bay,'Sin registro')}
    return out


def operational_indicators(d):
    audits=audit_scores(d['audits'])
    scores=latest_station_scores(d['audits'])
    evaluated=pdi_evaluated(d['pdi'])
    # A pending or incomplete inspection is not treated as a failure or as passing.
    finished=evaluated[evaluated['Resultado'].isin(['Conforme','No conforme','Observación'])]
    clear=int(finished['Resultado'].eq('Conforme').sum())
    nc=int(finished['Resultado'].eq('No conforme').sum())
    n=len(finished)
    actions=d['actions']
    close=int((actions['Estado'].eq('Cerrada') & actions['Cierre'].fillna('').astype(str).str.strip().ne('') & actions['Evidencia'].fillna('').astype(str).str.strip().ne('')).sum()) if not actions.empty else 0
    stations=station_statuses(d)
    return {
        'compliance':round(float(np.mean(list(scores.values()))),2) if scores else None,
        'audit_bays':len(scores), 'fpy':100*clear/n if n else None,
        'pdi_completed':n, 'pdi_conforme':clear,'pdi_nc':nc,
        'actions_closed':close,'actions_total':len(actions),
        'bays_alert':sum(v['status'] in ['Crítico','Atención'] for v in stations.values()),
        'bays_unknown':sum(v['status']=='Sin evaluar' for v in stations.values()),
    }


def what_if(efficacy):
    """An explicit sensitivity interpolation, not a validated 5S causal model."""
    f=max(0,min(1.5,float(efficacy)/100.0))
    b=PDI_OFFICIAL
    return {key:b[f'{key}_asis']+(b[f'{key}_tobe']-b[f'{key}_asis'])*f for key in ('tnc','fpy','inc','cost')}


def pill(text,color='#2568AF'):
    return f"<span style='display:inline-block;padding:4px 9px;border-radius:50px;background:{color}18;color:{color};border:1px solid {color}44;font-weight:850;font-size:11px'>{escape(str(text))}</span>"


def section(kicker,title):
    st.markdown(f"<div class='p3-section'>{escape(kicker)}</div>",unsafe_allow_html=True)
    st.markdown(f"#### {title}")


def kpi(label,value,note,color):
    return f"<div class='p3-kpi' style='--accent:{color}'><div class='label'>{escape(label)}</div><div class='number'>{escape(str(value))}</div><div class='sub'>{escape(note)}</div></div>"


def metric_cards(d):
    o=operational_indicators(d)
    cards=[
      ('Cumplimiento 5S',f"{o['compliance']:.1f} %" if o['compliance'] is not None else '—','Media del último registro por bahía',GREEN),
      ('FPY observado',f"{o['fpy']:.1f} %" if o['fpy'] is not None else '—',f"{o['pdi_completed']} PDI evaluadas",TEAL),
      ('No conformes',str(o['pdi_nc']),'Inspecciones registradas, no anualizadas',RED),
      ('Bahías en alerta',f"{o['bays_alert']}/7",f"{o['bays_unknown']} sin registros",AMBER),
      ('Acciones cerradas',str(o['actions_closed']),f"de {o['actions_total']} registradas",GREEN),
    ]
    cols=st.columns(5)
    for col,row in zip(cols,cards):
        with col:st.markdown(kpi(*row),unsafe_allow_html=True)


def map_html(d, selected='E1'):
    states=station_statuses(d)
    station=d['stations'].set_index('Bahía')
    styles={'Conforme':('#18A46B','#E6F8ED','#136B48','green'),
            'Atención':('#F0AD27','#FFF6DA','#875500','yellow'),
            'Crítico':('#E34A58','#FFE8EB','#A61F34','red'),
            'Sin evaluar':('#8B9DB5','#EEF3F8','#526982','unknown')}
    boxes=[]
    for bay in BAYS:
        state=states[bay]['status']; edge,bg,ink,klass=styles[state]
        row=station.loc[bay] if bay in station.index else None
        model=row['Modelo'] if row is not None else 'Sin asignar'
        flags=states[bay]['flags']
        msg=flags[0] if flags else 'Sin hallazgos' if state=='Conforme' else 'Pendiente de evaluar'
        chosen='outline:2px solid #2B6CD4;outline-offset:2px;' if bay==selected else ''
        boxes.append(f"""<div class='p3-bay {klass}' style='--border:{edge};--bg:{bg};--ink:{ink};{chosen}'>
            <div class='head'>{escape(bay)}</div><div class='body'><div class='status'>{escape(state.upper())}</div>
            <div class='bike'>🏍️</div><div class='model'>{escape(str(model))}</div><div style='margin-top:7px'>{escape(msg)}</div></div></div>""")
    return "<div class='p3-bays'>"+''.join(boxes)+"</div>"


def editor(name, label, cols, *, height=300, add=True, disabled=(), column_config=None):
    d=data();mode=st.session_state['p3v10_mode'];v=st.session_state[f'p3v10_editor_version_{"demo" if mode=="Demostración" else "live"}']
    source=safe_frame(d[name],cols)
    st.markdown('**'+label+'**')
    args=dict(key=f'p3v10_{name}_{mode}_{v}',height=height,hide_index=True,num_rows='dynamic' if add else 'fixed',width='stretch')
    if disabled:args['disabled']=list(disabled)
    if column_config:args['column_config']=column_config
    updated=st.data_editor(source,**args)
    if isinstance(updated,pd.DataFrame):d[name]=safe_frame(updated,cols)
    return d[name]


def st_chart(fig,key,height=330):
    fig.update_layout(height=height,margin=dict(l=18,r=16,t=40,b=18),paper_bgcolor='rgba(0,0,0,0)',plot_bgcolor='rgba(0,0,0,0)',font=dict(color='#23466D',size=11),legend=dict(orientation='h',y=1.15))
    st.plotly_chart(fig,width='stretch',key=f'p3v10_{key}',config={'displayModeBar':False})




def badge_text(value):
    value=str(value).strip()
    mapping={
        'Conforme':'🟢 Conforme', 'Observación':'🟡 Observación', 'No conforme':'🔴 No conforme', 'Pendiente':'⚪ Pendiente', 'No aplica':'🔵 No aplica',
        'Disponible':'🟢 Disponible', 'Observación herramienta':'🟡 Observación', 'Faltante':'🔴 Faltante', 'Sin verificar':'⚪ Sin verificar',
        'Pendiente':'🔴 Pendiente', 'En proceso':'🟡 En proceso', 'Cerrada':'🟢 Cerrada', 'Bloqueada':'🟣 Bloqueada',
        'Completada':'🟢 Completada', 'Reprogramada':'🟠 Reprogramada'
    }
    return mapping.get(value, value)


def score_band(value):
    v=to_number(value,None)
    if v is None:return '⚪ Sin dato'
    if v>=90:return '🟢 Alto'
    if v>=70:return '🟡 Medio'
    return '🔴 Bajo'


def style_status_columns(df, columns):
    out=df.copy()
    for col in columns:
        if col in out.columns:
            out[col]=out[col].map(badge_text)
    return out


def render_5s_blueprint():
    items=[
        ('Seiri', BLUE, 'Clasificar', ['Separar herramientas útiles e innecesarias', 'Retirar repuestos obsoletos y material sin uso', 'Aplicar tarjeta roja a elementos fuera de estándar'], 'Tarjetas rojas, áreas marcadas y lista de descarte visible'),
        ('Seiton', TEAL, 'Ordenar', ['Ubicar cada herramienta por estación y silueta', 'Codificar por color los puestos y materiales', 'Definir rutas visuales de flujo y zonas de tránsito'], 'Shadow boards, etiquetas, pintura de piso y códigos visuales'),
        ('Seiso', GREEN, 'Limpiar', ['Rutina diaria de limpieza al cierre de turno', 'Inspección visual de fugas, polvo y derrames', 'Checklist rápido de limpieza y condición'], 'Checklist visible, señales de limpieza y puntos críticos identificados'),
        ('Seiketsu', PURPLE, 'Estandarizar', ['Estandarizar fotos de puesto ideal por bahía', 'Mantener instructivos, torque y secuencia visibles', 'Unificar formatos de auditoría e inspección'], 'Estándares visuales laminados y panel de instrucciones'),
        ('Shitsuke', AMBER, 'Disciplinar', ['Auditoría semanal y seguimiento por responsable', 'Capacitación breve y refuerzo conductual', 'Cierre de hallazgos con evidencia y fecha'], 'Tablero de cumplimiento, cronograma y semáforos de disciplina'),
    ]
    cards=[]
    for name,color,verb,actions,evidence in items:
        bullets=''.join(f'<li>{escape(a)}</li>' for a in actions)
        cards.append(f"<div class='p3-scard' style='--edge:{color}'><div class='tag'>{escape(name)}</div><h4>{escape(verb)}</h4><div class='p3-mini'>{escape(evidence)}</div><ul>{bullets}</ul></div>")
    st.markdown("<div class='p3-board'><div class='p3-board-title'>Plan de acciones 5S y evidencia visual esperada</div><div class='p3-sgrid'>"+''.join(cards)+"</div></div>",unsafe_allow_html=True)


def render_colored_result_table(df):
    if df.empty:
        st.info('No hay registros para mostrar.')
        return
    cfg={}
    if 'Avance (%)' in df.columns:
        cfg['Avance (%)']=st.column_config.ProgressColumn('Avance (%)', min_value=0, max_value=100, format='%d %%')
    st.dataframe(df, hide_index=True, width='stretch', column_config=cfg if cfg else None)

def official_section():
    section('Referencia T3 · No editable','Comparativa AS IS 2025 / TO BE simulado 2026')
    s=pd.DataFrame([
        ['Tasa de no conformidad',3.87,2.57,'≤ 2,67 %','Mejora y alcanza meta'],
        ['FPY a la primera',96.13,97.43,'≥ 97,33 %','Mejora y alcanza meta'],
        ['Incidencias operativas',80,49.70,'≤ 55','Mejora y alcanza meta'],
        ['Costo de no calidad (S/)',205185,162225.29,'—','Ahorro estimado S/ 42 959,71'],
    ],columns=['Indicador','AS IS 2025','TO BE simulado 2026','Meta','Lectura'])
    s_show=s.copy();
    for col in ['AS IS 2025','TO BE simulado 2026']:
        s_show[col]=s_show[col].map(lambda x: f'{x:,.2f}')
    st.dataframe(s_show,hide_index=True,width='stretch')
    fig=go.Figure()
    fig.add_bar(x=['TNC (%)','FPY (%)'],y=[3.87,96.13],name='AS IS 2025',marker_color='#91A7C4')
    fig.add_bar(x=['TNC (%)','FPY (%)'],y=[2.57,97.43],name='TO BE T3',marker_color='#158C7B')
    fig.update_layout(barmode='group',title='Indicadores de calidad (%)')
    st_chart(fig,'official_chart',height=300)
    st.markdown("<div class='p3-note'>El TO BE del T3 es resultado simulado, no evidencia observada. El seguimiento 5S/PDI que aparece en otras pestañas se calcula únicamente con los registros de la sesión.</div>",unsafe_allow_html=True)


def overview_section():
    d=data();metric_cards(d)
    section('01 · Centro operativo','Mapa inteligente de siete bahías')
    layout.render(d,st.session_state['p3v10_mode'],station_statuses,operational_indicators,
                  vc.photo_store(st.session_state['p3v10_mode']),section='resumen',height=950)
    st.caption('Plano interactivo SVG: selecciona cualquier bahía para consultar su responsable, último resultado de auditoría 5S, checklist PDI, herramientas, alertas y acciones. El plano es referencial, no levantamiento técnico a escala.')
    left,right=st.columns([1.2,.8])
    with left:
        scores=latest_station_scores(d['audits'])
        if scores:
            f=go.Figure(go.Bar(x=list(scores.keys()),y=list(scores.values()),marker_color=[GREEN if x>=90 else AMBER if x>=70 else RED for x in scores.values()],text=[f'{x:.0f}%' for x in scores.values()],textposition='outside'))
            f.update_layout(title='Último cumplimiento 5S por bahía',yaxis=dict(range=[0,110],title='Cumplimiento (%)'))
            st_chart(f,'overview_5s')
        else:st.info('No hay auditorías registradas en este modo.')
    with right:
        pdi=pdi_evaluated(d['pdi'])
        if not pdi.empty:
            x=pdi['Resultado'].value_counts()
            fig=go.Figure(go.Pie(labels=x.index,values=x.values,hole=.62,marker_colors=[{'Conforme':GREEN,'No conforme':RED,'Observación':AMBER,'Pendiente':GRAY}.get(v,GRAY) for v in x.index],textinfo='label+percent'))
            fig.update_layout(title='Estado de checklist PDI')
            st_chart(fig,'overview_pdi')
        else:st.info('Sin checklists PDI registrados.')
    with st.expander('Comparativa visual propuesta · Antes y después de aplicar 5S',expanded=True):
        st.markdown("<div class='p3-image-ref'><b>Imagen ilustrativa de mejora 5S</b> elaborada a partir de referencias visuales de la planta. El escenario DESPUÉS es conceptual y no prueba una aplicación real; las fotografías verificadas se adjuntan por bahía en el Centro de control visual.</div>",unsafe_allow_html=True)
        ref=ASSETS/'p3_5s_antes_despues_referencia.png'
        if ref.exists():st.image(str(ref),caption='Antes / Después 5S · Referencia visual no probatoria',use_container_width=True)
    official_section()


def audit_section():
    d=data();section('02 · Aplicación de la metodología','Auditorías 5S · evaluación editable')
    st.markdown('**Seiri • Seiton • Seiso • Seiketsu • Shitsuke** · escala interna de 0 a 5 por criterio (máximo 25 puntos). La columna de auditor usa nombre y cargo para reforzar la trazabilidad.')
    with st.expander('Plano de auditorías 5S · estaciones y último nivel registrado',expanded=True):
        layout.render(d,st.session_state['p3v10_mode'],station_statuses,operational_indicators,
                      vc.photo_store(st.session_state['p3v10_mode']),section='auditoria',height=925)

    s=st.columns(5)
    for col,(label,subtitle,color) in zip(s,[('Seiri','Clasificación',BLUE),('Seiton','Orden',TEAL),('Seiso','Limpieza',GREEN),('Seiketsu','Estandarización',PURPLE),('Shitsuke','Disciplina',AMBER)]):
        with col:st.markdown(kpi(label,'5 pts',subtitle,color),unsafe_allow_html=True)
    with st.form('p3v10_audit_add',clear_on_submit=True):
        c1,c2,c3=st.columns([1,1,1.3]);day=c1.date_input('Fecha de auditoría',value=date(2026,10,28),key='p3v10_audit_day');bay=c2.selectbox('Bahía',BAYS,key='p3v10_audit_bay');auditor=c3.text_input('Auditor / cargo',key='p3v10_audit_owner',placeholder='Ej.: Ing. Valeria Cárdenas Paredes · Auditora 5S (ficticia)')
        score_cols=st.columns(5)
        scores=[c.number_input(label,min_value=0,max_value=5,value=3,step=1,key=f'p3v10_audit_score_{label}') for c,label in zip(score_cols,FIVE_S)]
        note=st.text_input('Evidencia / acta / hallazgo',key='p3v10_audit_note')
        if st.form_submit_button('Registrar auditoría 5S',type='primary'):
            if not auditor.strip():st.error('Indica el nombre y cargo del responsable de la evaluación.')
            else:
                record=[day.isoformat(),bay,auditor.strip(),*scores,note.strip()]
                d['audits']=pd.concat([d['audits'],pd.DataFrame([record],columns=AUDIT_FIELDS)],ignore_index=True)
                st.rerun()
    editor('audits','Historial editable de auditorías',AUDIT_FIELDS,height=290,column_config={**{s:st.column_config.NumberColumn(s,min_value=0,max_value=5,step=1) for s in FIVE_S},'Auditor':st.column_config.TextColumn('Auditor / cargo')})
    render_5s_blueprint()
    sc=audit_scores(d['audits'])
    if not sc.empty:
        view=sc[['Fecha','Bahía','Auditor','Cumplimiento (%)','Evidencia']].sort_values(['Fecha','Bahía'],ascending=[False,True]).copy()
        view['Nivel visual']=view['Cumplimiento (%)'].map(score_band)
        st.markdown("<div class='p3-board-title'>Resultado de auditorías con semáforo y trazabilidad</div>",unsafe_allow_html=True)
        st.dataframe(view,hide_index=True,width='stretch',column_config={'Cumplimiento (%)':st.column_config.ProgressColumn('Cumplimiento (%)',min_value=0,max_value=100,format='%.1f %%')})
        c1,c2=st.columns([1.2,.8])
        with c1:
            latest=view.sort_values('Fecha').groupby('Bahía',sort=False).tail(1)
            fig=go.Figure()
            fig.add_bar(x=latest['Bahía'],y=latest['Cumplimiento (%)'],text=latest['Cumplimiento (%)'].map(lambda x:f'{x:.0f}%'),textposition='outside',marker_color=[GREEN if x>=90 else AMBER if x>=70 else RED for x in latest['Cumplimiento (%)']])
            fig.update_layout(title='Última auditoría 5S por bahía',yaxis=dict(range=[0,110],title='Cumplimiento (%)'))
            st_chart(fig,'audit_station_chart',height=310)
        with c2:
            avg = []
            raw = safe_frame(d['audits'],AUDIT_FIELDS)
            for s_name in FIVE_S:
                vals = pd.to_numeric(raw[s_name], errors='coerce')
                avg.append(round(vals.mean()*20,2) if vals.notna().any() else 0)
            fig=go.Figure(go.Bar(x=FIVE_S,y=avg,marker_color=[BLUE,TEAL,GREEN,PURPLE,AMBER],text=[f'{v:.0f}%' for v in avg],textposition='outside'))
            fig.update_layout(title='Promedio por S (escala convertida a %)',yaxis=dict(range=[0,100],title='Cumplimiento (%)'))
            st_chart(fig,'audit_5s_avg_chart',height=310)
        st.markdown("<div class='p3-table-note'>Tabla con banda de cumplimiento: verde ≥ 90 %, amarillo 70–89 % y rojo &lt; 70 %. El nombre del auditor puede incluir cargo para usarlo como firma visual.</div>",unsafe_allow_html=True)
    else:
        st.info('Aún no hay auditorías registradas en este modo.')
    st.caption('Semáforo interno configurable para la demostración: verde ≥ 90 %, amarillo 70–89 %, rojo < 70 %. No es un umbral obligatorio de ISO.')

def kanban_html(actions):
    specs=[('Pendiente',RED),('En proceso',AMBER),('Cerrada',GREEN)]
    columns=[]
    for label,color in specs:
        subset=actions[actions['Estado']==label] if not actions.empty else actions
        cards=[]
        for _,r in subset.iterrows():
            title=str(r.get('Acción','')).strip() or 'Sin acción'
            cards.append(f"<div class='p3-task' style='--bar:{color}'><strong>{escape(title)}</strong><span>{escape(str(r.get('Bahía','')))} · {escape(str(r.get('Responsable','')))}</span><span>Prevista: {escape(str(r.get('Fecha objetivo','')))}</span></div>")
        columns.append(f"<div class='p3-kcol'><h4 style='color:{color}!important'>{label.upper()} · {len(subset)}</h4>"+(''.join(cards) or '<div style="font-size:11px;color:#8192AA">Sin registros</div>')+'</div>')
    return '<div class="p3-kanban">'+''.join(columns)+'</div>'


def visual_section():
    """V10.6 - gestión visual operativa y referencia ilustrativa separada."""
    d=data()
    vc.render_control_center(d, st.session_state['p3v10_mode'],station_statuses,operational_indicators)
    with st.expander('Referencia conceptual · Antes y después de 5S (imagen incorporada)',expanded=False):
        st.markdown("<div class='p3-image-ref'><b>Referencia ilustrativa generada.</b> La escena ‘después’ representa una propuesta visual y no constituye evidencia fotográfica de cambios ejecutados. Para sustentar una implementación se deben cargar fotografías de cada bahía con fecha y responsable.</div>",unsafe_allow_html=True)
        ref=Path(__file__).resolve().parent/'assets'/'p3_5s_antes_despues_referencia.png'
        if ref.exists(): st.image(str(ref),caption='CROSLAND · Comparación ilustrativa 5S basada en las fotos de referencia compartidas',use_container_width=True)


def shadow_section():
    d=data();section('04 · Señalización y estandarización','Tableros sombra, instrumentos y controles visuales')
    st.caption('Basado en la Tabla 117 del informe: torquímetros, manuales de torque, herramientas críticas, checklists PDI e instrumentos de medición.')
    with st.expander('Plano 5S · tablero sombra y disponibilidad de herramientas',expanded=True):
        layout.render(d,st.session_state['p3v10_mode'],station_statuses,operational_indicators,
                      vc.photo_store(st.session_state['p3v10_mode']),section='herramientas',height=925)

    bay=st.selectbox('Bahía a inspeccionar',BAYS,key='p3v10_shadow_bay')
    subset=d['tools'][d['tools']['Bahía']==bay]
    tool_icons={'Torquímetro':'🔧','Manual de torque':'📘','Herramientas críticas':'🧰','Checklist PDI':'📋','Instrumentos de medición':'📏'}
    styles={'Disponible':GREEN,'Observación':AMBER,'Faltante':RED,'Sin verificar':GRAY}
    html=[]
    for _,r in subset.iterrows():
        status=str(r['Estado']);color=styles.get(status,GRAY)
        html.append(f"<div class='p3-tool' style='--edge:{color}'><span class='icon'>{tool_icons.get(str(r['Elemento']),'🛠️')}</span><b>{escape(str(r['Elemento']))}</b><small>{escape(str(r['Ubicación estándar']))}</small><div style='margin-top:8px'>{pill(status,color)}</div></div>")
    st.markdown('<div class="p3-shadow">'+''.join(html)+'</div>',unsafe_allow_html=True)
    legend = "<div class='p3-legend'><span><i class='p3-dot' style='background:%s'></i>Disponible</span><span><i class='p3-dot' style='background:%s'></i>Observación</span><span><i class='p3-dot' style='background:%s'></i>Faltante</span><span><i class='p3-dot' style='background:%s'></i>Sin verificar</span></div>" % (GREEN, AMBER, RED, GRAY)
    st.markdown(legend, unsafe_allow_html=True)
    editor('tools','Registro editable de tableros sombra y control de instrumentos',TOOL_FIELDS,height=400,column_config={
        'Bahía':st.column_config.SelectboxColumn(options=BAYS),
        'Estado':st.column_config.SelectboxColumn(options=TOOL_STATUSES),
    })
    tools_view=style_status_columns(safe_frame(d['tools'],TOOL_FIELDS), ['Estado'])
    st.markdown("<div class='p3-board-title'>Tabla visual de herramientas por estado</div>",unsafe_allow_html=True)
    st.dataframe(tools_view,hide_index=True,width='stretch')
    st.info('El sistema no establece torques mecánicos. Los valores técnicos de ajuste deben provenir de la ficha aprobada para cada modelo de motocicleta.')


def pdi_section():
    d=data();section('05 · Verificación final','Checklist digital de inspección PDI')
    st.caption('Un registro se considera conforme solo si todos sus puntos aplicables cumplen. Las inspecciones pendientes no se contabilizan como aprobadas.')
    with st.expander('Plano PDI · últimas inspecciones y zonas de liberación',expanded=False):
        layout.render(d,st.session_state['p3v10_mode'],station_statuses,operational_indicators,
                      vc.photo_store(st.session_state['p3v10_mode']),section='pdi',height=925)

    # El tablero premium se construye solo desde los registros editables de la sesión.
    premium.render_pdi(pdi_evaluated(d['pdi']),st.session_state['p3v10_mode'])

    st.markdown('#### Registrar nueva inspección PDI')
    st.caption('Los resultados del cuadro visual se actualizan al guardar registros nuevos o modificar la tabla editable.')
    with st.form('p3v10_pdi_form',clear_on_submit=True):
        x,y,z=st.columns(3)
        registration=x.text_input('Código de registro o unidad',placeholder='PDI-000001',key='p3v10_pdi_id')
        day=y.date_input('Fecha de inspección',date.today(),key='p3v10_pdi_date')
        owner=z.text_input('Inspector',key='p3v10_pdi_owner')
        x,y=st.columns(2)
        bay=x.selectbox('Bahía',BAYS,key='p3v10_pdi_bay')
        model=y.selectbox('Modelo',MODELS,key='p3v10_pdi_model')
        checks=st.columns(4)
        scores=[]
        for i,label in enumerate(PDI_CHECKS):
            scores.append(checks[i%4].selectbox(label,PDI_STATES,key=f'p3v10_new_pdi_{i}'))
        obs=st.text_input('Defecto / observación',key='p3v10_pdi_observation')
        evidence=st.text_input('Evidencia / documento',key='p3v10_pdi_evidence')
        if st.form_submit_button('Guardar inspección PDI',type='primary'):
            if not registration.strip() or not owner.strip():st.error('Completa código e inspector para registrar.')
            elif not d['pdi'].empty and d['pdi']['Registro'].astype(str).eq(registration.strip()).any():st.error('Ya existe este código PDI. Modifica el registro existente.')
            else:
                row=[registration.strip(),day.isoformat(),bay,model,owner,*scores,obs,evidence]
                d['pdi']=pd.concat([d['pdi'],pd.DataFrame([row],columns=PDI_FIELDS)],ignore_index=True)
                st.rerun()
    editor('pdi','Matriz de inspecciones PDI totalmente editable',PDI_FIELDS,height=350,column_config={**{name:st.column_config.SelectboxColumn(name,options=PDI_STATES) for name in PDI_CHECKS},'Modelo':st.column_config.SelectboxColumn(options=MODELS),'Bahía':st.column_config.SelectboxColumn(options=BAYS)})
    with st.expander('Detalle tabular de resultados calculados',expanded=False):
        evaluated=pdi_evaluated(d['pdi'])
        if evaluated.empty:
            st.info('Todavía no hay inspecciones PDI en este modo.')
        else:
            result_view=evaluated[['Registro','Fecha','Bahía','Modelo','Inspector','Resultado','Hallazgo','Evidencia']].copy()
            result_view['Resultado']=result_view['Resultado'].map(badge_text)
            st.dataframe(result_view,hide_index=True,width='stretch')
            k=premium.quality_kpis(evaluated)
            st.metric('FPY de inspecciones terminadas',f"{k['fpy']:.2f} %" if k['fpy'] is not None else '—')
            st.caption('El FPY de la sesión se basa en inspecciones PDI ingresadas, no en el universo anual de 113 331 motocicletas del AS IS 2025.')


def gantt_section():
    d=data();section('06 · Cronograma de implementación','PHVA y Gantt editable · 7 semanas')
    st.caption('Se cargaron las 28 actividades de la tabla detallada PHVA del T3. Las fechas visibles son una planificación de ejemplo desde el 05/10/2026: puedes modificarlas. Ninguna actividad se declara ejecutada por defecto.')
    with st.expander('✎ Editar actividades, responsables, fechas y avances del cronograma',expanded=False):
        plan=editor('phva','Cronograma editable de implementación',PHVA_FIELDS,height=445,column_config={
            'Fase':st.column_config.SelectboxColumn(options=PHASES),
            'Estado':st.column_config.SelectboxColumn(options=['Pendiente','En proceso','Completada','Bloqueada','Reprogramada']),
            'Horas previstas':st.column_config.NumberColumn(min_value=0),
            'Horas ejecutadas':st.column_config.NumberColumn(min_value=0),
            'Avance (%)':st.column_config.NumberColumn(min_value=0,max_value=100,step=5),
        })
    premium.render_gantt(plan)
    st.warning('**Diferencia del informe:** la Tabla 118 (cronograma detallado) suma 188 horas en sus 28 actividades, mientras la Tabla 119 (resumen por fase) reporta 178 horas. En esta vista se respetan las horas de las filas y se calcula automáticamente el total editable; conviene conciliar ambos cuadros en el informe antes de la sustentación.')
    with st.expander('Gantt detallado por día · Comparar programación con fechas reales',expanded=False):
        g=plan.copy()
        g['Ini']=pd.to_datetime(g['Inicio programado'],errors='coerce')
        g['Fin']=pd.to_datetime(g['Fin programado'],errors='coerce')
        invalid=g[g['Ini'].isna()|g['Fin'].isna()|(g['Fin']<g['Ini'])]
        if len(invalid):st.error(f'Hay {len(invalid)} actividad(es) con fechas inválidas o fin anterior a inicio. Usa AAAA-MM-DD.')
        g=g.drop(index=invalid.index).copy()
        if not g.empty:
            g['Fin gráfico']=g['Fin']+pd.Timedelta(days=1)
            g['Etiqueta']=g['ID'].astype(str)+' · '+g['Actividad'].astype(str).str.slice(0,38)
            fig=px.timeline(g,x_start='Ini',x_end='Fin gráfico',y='Etiqueta',color='Fase',hover_data=['Responsable','Avance (%)','Estado','Horas previstas'],color_discrete_map=PHASE_COLORS)
            real=g.copy()
            real['Inicio real dt']=pd.to_datetime(real['Inicio real'],errors='coerce')
            real['Fin real dt']=pd.to_datetime(real['Fin real'],errors='coerce')
            real=real[real['Inicio real dt'].notna() & real['Fin real dt'].notna() & (real['Fin real dt']>=real['Inicio real dt'])]
            if not real.empty:
                real['Fin real gráfico']=real['Fin real dt']+pd.Timedelta(days=1)
                actual=px.timeline(real,x_start='Inicio real dt',x_end='Fin real gráfico',y='Etiqueta',color_discrete_sequence=[RED],hover_data=['Estado','Evidencia'])
                for trace in actual.data:
                    trace.name='Ejecución registrada';trace.marker.opacity=.85;trace.width=.32;trace.showlegend=True
                    fig.add_trace(trace)
            fig.update_yaxes(autorange='reversed');fig.update_xaxes(title='Fechas programadas / reales')
            fig.update_layout(title='Programación PHVA · Gantt detallado por día')
            st_chart(fig,'gantt_v108_detailed',height=max(520,27*len(g)+130))
        else:
            st.info('Añade actividades con fechas válidas para generar el cronograma.')
    with st.expander('Semáforo y trazabilidad por actividad',expanded=False):
        progress_view=plan[['ID','Actividad','Fase','Responsable','Avance (%)','Estado','Inicio real','Fin real','Evidencia']].copy()
        progress_view['Semáforo avance']=pd.to_numeric(progress_view['Avance (%)'],errors='coerce').fillna(0).map(score_band)
        st.dataframe(progress_view,hide_index=True,width='stretch',column_config={'Avance (%)':st.column_config.ProgressColumn('Avance (%)',min_value=0,max_value=100,format='%d %%')})
        st.caption('Un porcentaje alto no acredita por sí solo una implementación. El cierre formal necesita responsable, fecha real de conclusión y evidencia.')


def simulation_section():
    section('07 · Análisis de decisiones','Simulación de sensibilidad 5S y Gestión Visual')
    st.markdown('**Punto central = TO BE del T3**. La eficacia relativa es un ejercicio de sensibilidad lineal ilustrativo, no una repetición de las 10 000 corridas técnicas de Python.')
    efficacy=st.slider('Eficacia relativa de las acciones (% del escenario T3)',0,150,100,5,key='p3v10_efficacy')
    out=what_if(efficacy)
    rows=pd.DataFrame([
        ['Tasa NC (%)',3.87,2.57,out['tnc'],2.67,'↓'],
        ['FPY (%)',96.13,97.43,out['fpy'],97.33,'↑'],
        ['Incidencias',80,49.70,out['inc'],55,'↓'],
        ['Costo de no calidad S/',205185,162225.29,out['cost'],np.nan,'↓'],
    ],columns=['Indicador','AS IS 2025','TO BE T3 fijo','Escenario editable','Meta','Sentido'])
    rows_show=rows.copy();
    for col in ['AS IS 2025','TO BE T3 fijo','Escenario editable','Meta']:
        rows_show[col]=rows_show[col].map(lambda x: '—' if pd.isna(x) else f'{x:,.2f}');
    st.dataframe(rows_show,hide_index=True,width='stretch')
    a,b,c=st.columns(3)
    a.metric('Tasa de no conformidad',f"{out['tnc']:.2f} %",delta=f"{out['tnc']-3.87:+.2f} pp",delta_color='inverse')
    b.metric('FPY proyectado',f"{out['fpy']:.2f} %",delta=f"{out['fpy']-96.13:+.2f} pp")
    c.metric('Ahorro bruto exploratorio',f"S/ {205185-out['cost']:,.2f}")
    st.markdown("<div class='p3-note'>Los resultados del escenario editable no prueban que aumentar el puntaje 5S provoque automáticamente una reducción proporcional de defectos. Solo los registros de inspección y una validación metodológica pueden respaldar esa relación.</div>",unsafe_allow_html=True)


def excel_bytes(d,mode):
    out=io.BytesIO()
    sheets={'Bahias':'stations','Auditorias_5S':'audits','Tablero_sombra':'tools','Acciones':'actions','Checklist_PDI':'pdi','Cronograma_PHVA':'phva','Controles_5S':'controls'}
    with pd.ExcelWriter(out,engine='openpyxl') as writer:
        for sheet,name in sheets.items():
            frame=d[name].copy()
            # Protect opened Excel against spreadsheet-formula injection in text fields.
            for col in frame.select_dtypes(include=['object','string']).columns:
                frame[col]=frame[col].map(lambda s: "'"+s if isinstance(s,str) and s.lstrip().startswith(('=','+','-','@')) else s)
            frame.to_excel(writer,sheet_name=sheet,index=False)
        pd.DataFrame([{'Modo':mode,'Advertencia':'Demostración = ejemplos ilustrativos; Registro = datos introducidos por el usuario','Referencia PHVA detallada':'188 h por suma de filas','Resumen del informe':'178 h (discrepancia por revisar)','Versión':'V10.8'}]).to_excel(writer,sheet_name='Metadatos',index=False)
        from openpyxl.styles import PatternFill, Font, Alignment
        for sheet in writer.book:
            sheet.freeze_panes='A2';sheet.auto_filter.ref=sheet.dimensions
            for cell in sheet[1]:
                cell.fill=PatternFill('solid',fgColor='153C77');cell.font=Font(bold=True,color='FFFFFF')
                cell.alignment=Alignment(wrap_text=True,vertical='center')
            sheet.row_dimensions[1].height=27
            for col in sheet.columns:
                sheet.column_dimensions[col[0].column_letter].width=min(42,max(15,len(str(col[0].value))+4))
    return out.getvalue()


def restore_excel(content,expected_mode):
    if len(content)>18*1024*1024:raise ValueError('El Excel excede 18 MB. Divide el seguimiento por periodos.')
    book=pd.ExcelFile(io.BytesIO(content))
    mapping={'Bahias':('stations',STATION_FIELDS),'Auditorias_5S':('audits',AUDIT_FIELDS),'Tablero_sombra':('tools',TOOL_FIELDS),'Acciones':('actions',ACTION_FIELDS),'Checklist_PDI':('pdi',PDI_FIELDS),'Cronograma_PHVA':('phva',PHVA_FIELDS),'Controles_5S':('controls',vc.FIELDS)}
    required=set(mapping)-{'Controles_5S'}
    if not required.issubset(book.sheet_names):raise ValueError('Este archivo no corresponde al respaldo P3 V10 completo.')
    metadata=pd.read_excel(book,'Metadatos') if 'Metadatos' in book.sheet_names else pd.DataFrame()
    if not metadata.empty and 'Modo' in metadata and str(metadata.iloc[0]['Modo'])!=expected_mode:
        raise ValueError('El respaldo pertenece a otro modo. Cambia el selector Demostración/Registro antes de restaurar.')
    tmp={}
    for sheet,(name,cols) in mapping.items():
        if sheet=='Controles_5S' and sheet not in book.sheet_names:
            tmp[name]=vc.seed_controls(expected_mode=='Demostración');continue
        df=pd.read_excel(book,sheet,dtype=object).fillna('')
        if not set(cols).issubset(df.columns):raise ValueError(f'La hoja {sheet} no tiene las columnas requeridas.')
        if len(df)>30000:raise ValueError(f'La hoja {sheet} supera 30 000 filas.')
        tmp[name]=df.loc[:,cols].copy().reset_index(drop=True)
    if not set(BAYS).issubset(set(tmp['stations']['Bahía'].astype(str))):raise ValueError('La hoja Bahias debe conservar los códigos E1 a E7.')
    if not tmp['actions'].empty and not tmp['actions']['Estado'].isin(STATUSES).all():raise ValueError('Estado de acción no reconocido en el Excel.')
    if not tmp['tools'].empty and not tmp['tools']['Estado'].isin(TOOL_STATUSES).all():raise ValueError('Estado de herramienta no reconocido.')
    for col in FIVE_S:
        v=pd.to_numeric(tmp['audits'][col],errors='coerce')
        if len(v) and (v.isna().any() or not v.between(0,5).all()):raise ValueError(f'Valor inválido en auditoría {col}.')
    for col in PDI_CHECKS:
        if not tmp['pdi'].empty and not tmp['pdi'][col].isin(PDI_STATES).all():raise ValueError(f'Valor PDI inválido: {col}.')
    controls=tmp['controls']
    if not controls.empty:
        if not controls['Bahía'].isin(BAYS).all():raise ValueError('El Excel contiene bahías 5S no reconocidas.')
        if not controls['5S'].isin(vc.NAMES).all():raise ValueError('El Excel contiene etapas 5S no reconocidas.')
        if not controls['Estado'].isin(vc.CONTROL_STATES).all():raise ValueError('El Excel contiene estados de control visual no reconocidos.')
        ids=controls['Código'].astype(str).str.strip()
        if ids.eq('').any() or ids.duplicated().any():raise ValueError('Los códigos de control deben ser únicos y no vacíos.')
    return tmp


def persistence_section():
    d=data();mode=st.session_state['p3v10_mode']
    section('08 · Trazabilidad','Guardar / Restaurar / Reiniciar seguimiento')
    st.info('Los registros del P3 se guardan en la sesión de Streamlit y pueden perderse al reiniciar. Para continuar entre visitas, descarga el Excel y luego restáuralo. Esto no modifica los resultados del T3 ni la base histórica.')
    st.download_button('⬇ Descargar seguimiento P3 completo en Excel',excel_bytes(d,mode),file_name=f'CROSLAND_P3_5S_GV_V10_{"DEMO" if mode=="Demostración" else "REGISTRO"}_{date.today():%Y%m%d}.xlsx',mime='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',type='primary',key='p3v10_download')
    st.download_button('⬇ Descargar respaldo integral (Excel + fotografías)',
        vc.zip_bytes(excel_bytes(d,mode),mode),file_name=f'CROSLAND_P3_GESTION_VISUAL_V10_8_{date.today():%Y%m%d}.zip',
        mime='application/zip',key=f'p3v102_full_backup')
    zipfile_input=st.file_uploader('Restaurar respaldo integral V10.6–V10.8 (.zip)',type=['zip'],key=f'p3v102_restore_zip_{mode}')
    if zipfile_input and st.button('Restaurar ZIP de evidencias',key=f'p3v102_restore_zip_btn_{mode}'):
        try:
            book,photos=vc.restore_photos_from_zip(zipfile_input.getvalue(),mode)
            restored=restore_excel(book,mode)
            st.session_state[data_key()]=restored
            st.session_state[vc._photo_key(mode)]=photos
            st.session_state[f'p3v10_editor_version_{"demo" if mode=="Demostración" else "live"}']+=1
            st.success('Controles, acciones, gráficos y fotografías restaurados.');st.rerun()
        except Exception as exc:st.error(f'No se pudo restaurar el ZIP: {exc}')
    file=st.file_uploader('Restaurar Excel V10 de este mismo modo',type=['xlsx'],key=f'p3v10_import_{mode}')
    if file and st.button('Restaurar seguimiento',key='p3v10_restore'):
        try:
            restored=restore_excel(file.getvalue(),mode)
            st.session_state[data_key()]=restored
            st.session_state[f'p3v10_editor_version_{"demo" if mode=="Demostración" else "live"}']+=1
            st.success('Datos recuperados; se actualizarán en el tablero.');st.rerun()
        except Exception as exc:st.error(f'No se pudo importar: {exc}')
    with st.expander('Reiniciar los registros del modo seleccionado'):
        agree=st.checkbox('He guardado un respaldo si es necesario',key='p3v10_reset_confirm')
        if st.button('Reiniciar seguimiento P3',disabled=not agree,key='p3v10_reset'):
            st.session_state[data_key()]=demo_seed() if mode=='Demostración' else live_seed()
            st.session_state[vc._photo_key(mode)]={}
            st.session_state[f'p3v10_editor_version_{"demo" if mode=="Demostración" else "live"}']+=1
            st.rerun()


def render_p3_implementation():
    init_state()
    st.markdown(CSS,unsafe_allow_html=True)
    st.markdown("""<div class='p3-hero'><small>CROSLAND · PROBLEMA 03 · 2026</small>
      <h2>5S / PDI · Control Tower · Layout interactivo V10.8</h2>
      <p>Sistema de control de bahías, layout visual de planta, auditorías 5S, tableros sombra, inspección PDI, evidencias fotográficas, acciones correctivas y seguimiento PHVA. Los resultados de la simulación académica permanecen protegidos.</p></div>""",unsafe_allow_html=True)
    st.radio('Fuente del tablero de implementación',options=['Demostración','Registro'],horizontal=True,key='p3v10_mode',help='Demostración utiliza ejemplos para probar la interfaz; Registro inicia sin auditorías o inspecciones verificadas.')
    mode=st.session_state['p3v10_mode']
    st.markdown(f"<div class='p3-mode'><b>{'MODO DEMOSTRACIÓN · DATOS ILUSTRATIVOS' if mode=='Demostración' else 'MODO REGISTRO · INFORMACIÓN INTRODUCIDA POR EL USUARIO'}</b><br>Los datos de este módulo NO modifican el AS IS 2025 ni el TO BE simulado del T3.</div>",unsafe_allow_html=True)
    tabs=st.tabs(['◎ Resumen + AS IS/TO BE','◈ Auditoría 5S','◉ Centro de control visual 5S','▥ Shadow boards','☑ Checklist PDI','▦ PHVA / Gantt','↗ Simulador','⇩ Guardar / Restaurar'])
    with tabs[0]:overview_section()
    with tabs[1]:audit_section()
    with tabs[2]:visual_section()
    with tabs[3]:shadow_section()
    with tabs[4]:pdi_section()
    with tabs[5]:gantt_section()
    with tabs[6]:simulation_section()
    with tabs[7]:persistence_section()
