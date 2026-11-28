"""V10.8: visualizaciones vivas de checklist PDI y programación PHVA.

No modifica bases, resultados del T3 ni genera registros de planta.
Los indicadores de esta interfaz proceden exclusivamente de los DataFrames editables.
"""
from __future__ import annotations

from datetime import datetime, timedelta
from html import escape
import math

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

CHECKS=['Frenos','Luces','Batería','Espejos','Suspensión','Torque','Limpieza final']
PHASES=['Planificar','Hacer','Verificar','Actuar']
PHASE_C={"Planificar":"#246AC8","Hacer":"#08A7BE","Verificar":"#E7A322","Actuar":"#8557CE"}
SC={
  'Conforme':('#147D52','#DBF5E7','✓'),
  'Observación':('#9A6307','#FFF0C7','!'),
  'No conforme':('#B62C43','#FFE1E7','×'),
  'Pendiente':('#67819B','#EFF4FA','·'),
  'No aplica':('#275D9A','#DCECFB','—'),
  'Sin registro':('#6D8197','#EDF2F8','·'),
}
TASK_SC={'Completada':('#16835D','#E0F8EA'),'En proceso':('#976008','#FFF0CE'),'Pendiente':('#6B8098','#ECF2F9'),'Bloqueada':('#AF3147','#FFE5EA'),'Reprogramada':('#6751A8','#EDE7FF')}

CSS=r'''<style>
/* CROS PDI + PHVA 10.8 */
.px-hd{background:linear-gradient(116deg,#09274D 3%,#144D82 72%,#047A92 120%);border-radius:17px;padding:18px 21px;color:#fff;margin:14px 0 15px;border:1px solid #26719D;box-shadow:0 12px 26px #0D35621D;position:relative;overflow:hidden}
.px-hd:before{content:"";position:absolute;right:-50px;top:-110px;width:235px;height:235px;border:1px solid #ffffff3b;border-radius:50%;box-shadow:0 0 0 25px #ffffff0a,0 0 0 65px #ffffff08}
.px-hd h3{color:#fff!important;font-size:clamp(20px,2.3vw,27px)!important;margin:1px 0 5px!important;letter-spacing:-.5px}.px-hd p{font-size:12px;color:#DAEFFF!important;margin:0!important;max-width:840px;line-height:1.55}
.px-overline{font-size:10px;letter-spacing:1.7px;text-transform:uppercase;font-weight:900;color:#9FDFFF}
.px-kpis{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:10px;margin:12px 0 18px}
.px-k{background:white;border-radius:14px;border:1px solid #D6E3F0;border-top:4px solid var(--c);padding:12px 13px 14px;box-shadow:0 5px 13px #2349760a;min-height:102px}
.px-k small{display:block;font-weight:800;color:#64809E;font-size:10px;letter-spacing:.2px}.px-k b{display:block;color:#11345F;font-size:26px;letter-spacing:-.6px;line-height:1.25;margin:7px 0 4px}.px-k em{color:#7187A2;font-style:normal;font-size:10px;line-height:1.4;display:block}
.px-panel{background:#fff;border:1px solid #D7E4F1;border-radius:17px;padding:15px 16px 17px;margin:12px 0;box-shadow:0 6px 19px #244E7C0C;min-width:0}
.px-panel h4{font-size:14px;color:#113964!important;margin:0 0 5px!important;font-weight:850}.px-muted{font-size:10.5px;color:#71859E;margin-bottom:12px;line-height:1.55}
.px-matrix-scroll{overflow-x:auto;border:1px solid #D9E5F1;border-radius:12px}.px-matrix{width:100%;border-collapse:separate;border-spacing:0;min-width:850px;font-size:11px}
.px-matrix th{background:#153E6E;color:#E5F5FF;text-align:center;padding:13px 7px;font-size:10px;letter-spacing:.15px;border-right:1px solid #ffffff22;white-space:nowrap}
.px-matrix th:first-child{text-align:left;padding-left:14px;min-width:145px}.px-matrix td{padding:12px 8px;text-align:center;border-bottom:1px solid #E6EEF6;background:#fff}.px-matrix tr:nth-child(even) td{background:#F8FAFE}
.px-matrix td:first-child{text-align:left;padding-left:14px;min-width:145px}.px-matrix tr:last-child td{border-bottom:0}.px-matrix .unit-title{color:#123964;font-weight:900;font-size:12px}.px-matrix .unit-sub{color:#6C829B;font-size:9.5px;line-height:1.5;margin-top:3px}
.px-state{display:inline-flex;align-items:center;justify-content:center;width:27px;height:27px;font-weight:900;font-size:16px;border-radius:9px;background:var(--bg);color:var(--c);border:1px solid color-mix(in srgb,var(--c) 22%,white);font-family:Segoe UI,Arial,sans-serif}
.px-chip{display:inline-flex;align-items:center;padding:5px 9px;border-radius:999px;border:1px solid color-mix(in srgb,var(--c) 25%,white);color:var(--c);background:var(--bg);font-weight:850;font-size:10px;white-space:nowrap}
.px-legend{display:flex;gap:8px;flex-wrap:wrap;margin:12px 0 4px}.px-legend i{display:inline-block;width:9px;height:9px;border-radius:50%;background:var(--c);margin-right:5px}.px-legend span{border:1px solid #DDE6F1;background:#F6F9FD;border-radius:99px;color:#4D6989;font-size:10px;padding:5px 9px;display:flex;align-items:center}
.px-inspect{display:grid;grid-template-columns:repeat(7,minmax(0,1fr));gap:8px;margin-top:8px}.px-check{border-radius:11px;border:1px solid #DCE7F1;border-left:4px solid var(--c);background:#FAFCFF;padding:11px 7px;text-align:center;min-height:85px}
.px-check b{display:block;color:#294A6C;font-size:10.5px;margin-top:7px}.px-check small{display:block;color:#6C839B;font-size:9px;margin-top:2px}.px-check .px-state{width:29px;height:29px}
.px-footnote{color:#69809B;font-size:10.5px;line-height:1.55;margin-top:8px}.px-inline{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:9px;margin:12px 0}
.px-p{background:var(--bg);border-radius:13px;padding:12px 12px;border:1px solid var(--edge);border-left:5px solid var(--c)}.px-p .head{color:var(--c);font-weight:900;font-size:11px}.px-p b{display:block;color:#1D3656;font-size:21px;margin:7px 0 3px}.px-p .desc{font-size:10px;color:#59738D;line-height:1.4}.px-mini-progress{height:7px;border-radius:8px;background:#FFFFFFEE;overflow:hidden;margin:8px 0 0;border:1px solid #B9CDDE}.px-mini-progress>i{height:100%;width:var(--pct);background:var(--c);display:block;border-radius:8px}
.px-gantt-wrap{overflow-x:auto;border:1px solid #DCE7F3;border-radius:12px;background:#FFFFFF}.px-gantt{min-width:930px}
.px-g-head,.px-g-row{display:grid;grid-template-columns:265px minmax(580px,1fr) 98px;align-items:center}.px-g-head{background:#153F70;color:#E5F3FF;min-height:44px;font-size:10px;font-weight:900}.px-g-head>div:first-child{padding:0 12px}
.px-week-head{display:grid;grid-template-columns:repeat(var(--weeks),1fr);height:44px}.px-week-head>span{display:flex;align-items:center;justify-content:center;border-left:1px solid #ffffff26;font-size:10px}
.px-g-row{min-height:38px;border-top:1px solid #E3ECF5}.px-g-row:nth-child(2n){background:#F8FBFF}.px-g-name{display:flex;align-items:center;gap:8px;padding:5px 10px;min-width:0}
.px-g-id{display:inline-block;border-radius:5px;padding:3px 5px;color:var(--c);background:var(--bg);font-size:9px;font-weight:900;flex-shrink:0}.px-g-text{display:block;font-size:10px;color:#314D6D;line-height:1.25;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:205px}
.px-g-track{position:relative;height:38px;background:repeating-linear-gradient(to right,transparent, transparent calc(100%/var(--weeks) - 1px),#E0E9F2 calc(100%/var(--weeks) - 1px),#E0E9F2 calc(100%/var(--weeks)))}
.px-g-bar{position:absolute;top:10px;height:18px;border-radius:5px;background:var(--c);left:var(--left);width:var(--width);min-width:2px;box-shadow:0 2px 5px #1A426021;overflow:hidden}.px-g-bar:after{content:"";position:absolute;inset:0 auto 0 0;width:var(--progress);background:#ffffff6b}
.px-g-status{font-size:9px;color:#56718F;text-align:center;padding:4px 3px;line-height:1.35}.px-g-status .px-chip{font-size:9px;padding:4px 7px}
.px-row-phase{border-top:2px solid #D7E5F4;background:linear-gradient(90deg,var(--bg),#fff)!important}.px-row-phase .phase-label{font-weight:900;color:var(--c);font-size:11px;letter-spacing:.4px;padding:9px 12px}
.px-ganttle{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:12px}.px-ganttle span{font-size:10px;color:#445F7D;border-radius:100px;background:#F3F7FC;border:1px solid #D8E4F0;padding:5px 9px}
.px-inspect-desc{background:#F2F8FF;border-left:4px solid #3279C4;padding:10px 13px;margin:10px 0;border-radius:0 9px 9px 0;color:#426484;font-size:11px;line-height:1.55}
@media(max-width:1200px){.px-kpis{grid-template-columns:repeat(3,1fr)}.px-inline{grid-template-columns:repeat(2,1fr)}}
@media(max-width:800px){.px-inspect{grid-template-columns:repeat(4,1fr)}.px-kpis{grid-template-columns:repeat(2,1fr)}}
@media(max-width:480px){.px-inspect{grid-template-columns:repeat(2,1fr)}.px-kpis{grid-template-columns:1fr}.px-inline{grid-template-columns:1fr}}
</style>'''


def _safe(x):
    return escape(str(x),quote=True)


def _card(title,value,desc,color):
    return f"<div class='px-k' style='--c:{color}'><small>{_safe(title)}</small><b>{_safe(value)}</b><em>{_safe(desc)}</em></div>"


def _pill(state):
    color,bg,_=SC.get(state,SC['Sin registro'])
    return f"<span class='px-chip' style='--c:{color};--bg:{bg}'>{_safe(state)}</span>"


def _square(state):
    color,bg,icon=SC.get(state,SC['Sin registro'])
    return f"<span class='px-state' title='{_safe(state)}' style='--c:{color};--bg:{bg}'>{_safe(icon)}</span>"


def _evaluated(frame):
    f=frame.copy()
    if f.empty:return f
    for col in CHECKS:
        if col not in f:f[col]='Pendiente'
    if 'Resultado' not in f:
        def result(r):
            values=[str(r.get(k,'Pendiente')) for k in CHECKS]
            if 'No conforme' in values:return 'No conforme'
            if 'Observación' in values:return 'Observación'
            return 'Conforme' if all(v in ('Conforme','No aplica') for v in values) else 'Pendiente'
        f['Resultado']=f.apply(result,axis=1)
    return f


def model_summary(frame, models=('NS200','NS160','N125')):
    """Last inspection by model; no inference that a model passed if uninspected."""
    f=_evaluated(frame)
    if not f.empty:
        f=f.assign(_order=range(len(f)),_day=pd.to_datetime(f['Fecha'],errors='coerce'))
        f=f.sort_values(['_day','_order'],kind='stable',na_position='first')
    rows=[]
    for model in models:
        sub=f[f['Modelo'].eq(model)] if not f.empty else f
        if sub.empty:
            rows.append({'Modelo':model,'Registro':'—','Bahía':'—','Fecha':'—','Inspector':'—','Resultado':'Sin registro',**{c:'Sin registro' for c in CHECKS}})
        else:
            r=sub.iloc[-1]
            rows.append({col:str(r.get(col,'—')) for col in ['Modelo','Registro','Bahía','Fecha','Inspector','Resultado']+CHECKS})
    return pd.DataFrame(rows)


def quality_kpis(pdi):
    f=_evaluated(pdi)
    valid=f[f['Resultado'].isin(['Conforme','Observación','No conforme'])] if not f.empty else f
    good=int(valid['Resultado'].eq('Conforme').sum()) if not valid.empty else 0
    total=len(valid)
    return dict(total=len(f),evaluated=total,good=good,observations=int(valid['Resultado'].eq('Observación').sum()) if total else 0,
                nc=int(valid['Resultado'].eq('No conforme').sum()) if total else 0,
                pending=int(f['Resultado'].eq('Pendiente').sum()) if not f.empty else 0,
                fpy=round(good*100/total,2) if total else None)


def pdi_header(pdi):
    k=quality_kpis(pdi)
    cards=[('Inspecciones registradas',k['total'],'Registros de la sesión','#246AC8'),
           ('PDI evaluadas',k['evaluated'],f"{k['pending']} pendientes",'#08A6BA'),
           ('Conformes',k['good'],'Todos los puntos aplicables aprobados','#168A63'),
           ('Con observación',k['observations'],'Requieren seguimiento','#D79517'),
           ('No conformes',k['nc'],'Requieren corrección y reinspección','#D84458')]
    return "<div class='px-hd'><div class='px-overline'>Control de calidad final · inspección por unidad</div><h3>Checklist PDI · Centro de verificación</h3><p>Estado de frenos, luces, batería, espejos, suspensión, torque y limpieza; semáforos por modelo y evidencia trazable.</p></div>"+"<div class='px-kpis'>"+''.join(_card(*c) for c in cards)+"</div>"


def pdi_matrix_html(pdi):
    rows=model_summary(pdi)
    heading=''.join(f'<th>{_safe(x)}</th>' for x in CHECKS)
    body=[]
    for _,r in rows.iterrows():
        model=str(r['Modelo'])
        left=f"<div class='unit-title'>{_safe(model)}</div><div class='unit-sub'>{_safe(r['Bahía'])} · {_safe(r['Fecha'])}<br>{_safe(r['Registro'])}</div>"
        cells=''.join('<td>'+_square(str(r[c]))+'</td>' for c in CHECKS)
        body.append(f"<tr><td>{left}</td>{cells}<td>{_pill(str(r['Resultado']))}</td></tr>")
    legend="".join(f"<span><i style='--c:{color}'></i>{_safe(status)}</span>" for status,(color,_,_) in SC.items() if status!='Sin registro')
    return ("<div class='px-panel'><h4>Verificación de los 7 controles por modelo</h4>"
          "<div class='px-muted'>Se muestra la última inspección registrada por modelo, no una certificación de todas las unidades. Los registros incompletos permanecen pendientes.</div>"
          "<div class='px-matrix-scroll'><table class='px-matrix'><thead><tr><th>Modelo / registro</th>"+heading+"<th>Resultado</th></tr></thead><tbody>"+''.join(body)+"</tbody></table></div>"
          "<div class='px-legend'>"+legend+"</div></div>")


def pdi_inspection_html(record):
    if record is None:
        return "<div class='px-panel'><h4>Ficha de inspección individual</h4><div class='px-muted'>Registra un checklist PDI para inspeccionar sus siete puntos y detectar hallazgos.</div></div>"
    stages=''.join(f"<div class='px-check' style='--c:{SC.get(str(record.get(c,'')),SC['Pendiente'])[0]}'>{_square(str(record.get(c,'Pendiente')))}<b>{_safe(c)}</b><small>{_safe(record.get(c,'Pendiente'))}</small></div>" for c in CHECKS)
    title=_safe(str(record.get('Registro','—')))
    return ("<div class='px-panel'><h4>Ficha de inspección · "+title+"</h4>"
        +"<div class='px-muted'>"+_safe(record.get('Modelo',''))+" · "+_safe(record.get('Bahía',''))+" · Inspector: "+_safe(record.get('Inspector',''))+" · Fecha: "+_safe(record.get('Fecha',''))+"</div>"
        +"<div class='px-inspect'>"+stages+"</div><div class='px-inspect-desc'><b>Resultado automático: </b>"+_pill(str(record.get('Resultado','Pendiente')))+"<br>Hallazgo: "+_safe(record.get('Hallazgo','') or 'Sin hallazgos registrados')+"<br>Evidencia: "+_safe(record.get('Evidencia','') or 'No adjuntada')+"</div></div>")


def render_pdi(pdi,mode='Demostración'):
    st.markdown(CSS,unsafe_allow_html=True)
    st.markdown(pdi_header(pdi),unsafe_allow_html=True)
    st.markdown(pdi_matrix_html(pdi),unsafe_allow_html=True)
    f=_evaluated(pdi)
    if f.empty:
        st.info('Modo Registro: aún no hay inspecciones verificadas. Completa el formulario inferior para alimentar la matriz y los gráficos.')
        return
    valid=f[f['Resultado'].isin(['Conforme','No conforme','Observación'])].copy()
    col1,col2=st.columns([1.2,.8])
    with col1:
        scores=[(check, int(valid[check].isin(['Conforme','No aplica']).sum()),len(valid)) for check in CHECKS]
        fig=go.Figure()
        fig.add_bar(x=[x[0] for x in scores],y=[x[1] for x in scores],name='Conformes / No aplica',marker_color='#138E75',text=[str(x[1]) for x in scores],textposition='outside')
        fig.add_bar(x=[x[0] for x in scores],y=[x[2]-x[1] for x in scores],name='Observación / NC / Pendiente',marker_color='#E5A126')
        fig.update_layout(title='Controles conformes en las PDI evaluadas',barmode='stack',height=310,
                          margin=dict(l=12,r=12,t=47,b=35),paper_bgcolor='rgba(0,0,0,0)',plot_bgcolor='rgba(0,0,0,0)',
                          legend=dict(orientation='h',y=1.15),font=dict(size=11,color='#284766'))
        st.plotly_chart(fig,width='stretch',config={'displayModeBar':False},key='p3v108_pdi_checks_chart')
    with col2:
        counts=valid['Resultado'].value_counts()
        if len(counts):
            fig=go.Figure(go.Pie(labels=counts.index,values=counts.values,hole=.65,
                  marker=dict(colors=[SC.get(x,SC['Pendiente'])[0] for x in counts.index]),textinfo='percent',textposition='inside'))
            fig.update_layout(title='Distribución de resultados PDI',height=310,
                  margin=dict(l=10,r=10,t=47,b=12),paper_bgcolor='rgba(0,0,0,0)',font=dict(size=11,color='#284766'),legend=dict(orientation='h',y=0))
            st.plotly_chart(fig,width='stretch',config={'displayModeBar':False},key='p3v108_pdi_donut')
    options=f['Registro'].astype(str).tolist()
    if options:
        selected=st.selectbox('Consultar ficha individual (registro)',range(len(f)),
             format_func=lambda ix:f"{str(f.iloc[ix]['Registro'])} · {str(f.iloc[ix]['Modelo'])} · {str(f.iloc[ix]['Resultado'])}",key=f'p3v108_inspection_select_{mode}')
        st.markdown(pdi_inspection_html(f.iloc[selected]),unsafe_allow_html=True)
    st.caption('Indicadores del módulo de seguimiento, calculados con registros ingresados. No deben confundirse con el FPY anual ni con el TO BE simulado del informe T3.')


def phva_kpis(plan):
    h=pd.to_numeric(plan.get('Horas previstas',pd.Series(dtype=float)),errors='coerce').fillna(0).clip(lower=0)
    executed=pd.to_numeric(plan.get('Horas ejecutadas',pd.Series(dtype=float)),errors='coerce').fillna(0).clip(lower=0)
    progress=pd.to_numeric(plan.get('Avance (%)',pd.Series(dtype=float)),errors='coerce').fillna(0).clip(0,100)
    s=plan.get('Estado',pd.Series(dtype=str)).astype(str)
    return dict(tasks=len(plan),hours=float(h.sum()),executed=float(executed.sum()),
                progress=float((h*progress).sum()/h.sum()) if h.sum()>0 else 0.0,
                completed=int(s.eq('Completada').sum()), blocked=int(s.eq('Bloqueada').sum()),
                verified=int((s.eq('Completada') & plan.get('Fin real',pd.Series('',index=plan.index)).astype(str).str.strip().ne('') & plan.get('Evidencia',pd.Series('',index=plan.index)).astype(str).str.strip().ne('')).sum()))


def phase_cards(plan):
    cards=[]
    for phase in PHASES:
        f=plan[plan['Fase']==phase]
        h=pd.to_numeric(f.get('Horas previstas',pd.Series(dtype=float)),errors='coerce').fillna(0).clip(lower=0)
        p=pd.to_numeric(f.get('Avance (%)',pd.Series(dtype=float)),errors='coerce').fillna(0).clip(0,100)
        pct=float((h*p).sum()/h.sum()) if h.sum() else 0
        color=PHASE_C[phase]
        v=f'{pct:.0f}%'
        cards.append(f"<div class='px-p' style='--c:{color};--bg:{color}0F;--edge:{color}33;--pct:{pct:.1f}%'><div class='head'>{_safe(phase.upper())}</div><b>{v}</b><div class='desc'>{len(f)} actividades · {h.sum():.0f} h previstas</div><div class='px-mini-progress'><i></i></div></div>")
    return "<div class='px-inline'>"+''.join(cards)+"</div>"


def phva_header(plan):
    k=phva_kpis(plan)
    cards=[('Actividades',k['tasks'],'Cronograma operativo','#276AC5'),
           ('Horas previstas',f"{k['hours']:.0f} h",'Suma de filas editables','#13A6BB'),
           ('Avance ponderado',f"{k['progress']:.1f}%",'Por horas programadas','#14956A'),
           ('Horas ejecutadas',f"{k['executed']:.1f} h",'Registro de tiempo real','#8A60CA'),
           ('Cierres verificables',f"{k['verified']}/{k['tasks']}",'Estado, fecha y evidencia','#DCA11B')]
    return ("<div class='px-hd'><div class='px-overline'>Ciclo PHVA · Seguimiento por actividad</div><h3>Cronograma inteligente · Gantt de implementación</h3><p>Planificar, Hacer, Verificar y Actuar en una sola línea de tiempo. Edita responsables, fechas, avance y evidencias para actualizar las barras.</p></div>"
            +"<div class='px-kpis'>"+''.join(_card(*x) for x in cards)+"</div>"+phase_cards(plan))


def _valid_schedule(frame):
    f=frame.copy()
    if f.empty:
        f['ini']=pd.Series(dtype='datetime64[ns]');f['fin']=pd.Series(dtype='datetime64[ns]');return f,0
    f['ini']=pd.to_datetime(f['Inicio programado'],errors='coerce')
    f['fin']=pd.to_datetime(f['Fin programado'],errors='coerce')
    bad=f['ini'].isna()|f['fin'].isna()|(f['fin']<f['ini'])
    return f.loc[~bad].copy(),int(bad.sum())


def gantt_html(plan):
    f,errors=_valid_schedule(plan)
    if f.empty:
        return "<div class='px-panel'><h4>Gantt PHVA</h4><div class='px-muted'>No hay actividades con fechas programadas válidas.</div></div>"
    start=f['ini'].min().normalize()
    start=start-timedelta(days=start.weekday())
    end=f['fin'].max().normalize()
    n_weeks=max(1,min(16, math.ceil(((end-start).days+1)/7)))
    span=n_weeks*7
    left=f"<span class='phase-label'>Cronograma / actividades</span>"
    weeks=''.join(f'<span>{_safe((start+timedelta(weeks=i)).strftime("%d/%m"))}<br>S{i+1}</span>' for i in range(n_weeks))
    parts=[]
    phases=list(dict.fromkeys([x for x in PHASES if x in set(f['Fase'])]+[str(x) for x in f['Fase'] if x not in PHASES]))
    for phase in phases:
        color=PHASE_C.get(phase,'#647B96')
        subset=f.loc[f['Fase']==phase]
        parts.append(f"<div class='px-g-row px-row-phase' style='--c:{color};--bg:{color}0F'><div class='phase-label'>{_safe(phase.upper())} · {len(subset)} actividades</div><div></div><div></div></div>")
        for _,r in subset.iterrows():
            left_px=max(0,(r['ini']-start).days/span*100)
            until=min(span,(r['fin']-start).days+1)
            width=max(0,until/span*100-left_px)
            progress=float(pd.to_numeric(r.get('Avance (%)',0),errors='coerce'))
            if not math.isfinite(progress):progress=0
            progress=max(0,min(100,progress))
            status=str(r.get('Estado','Pendiente'))
            chip_color,chip_bg=TASK_SC.get(status,TASK_SC['Pendiente'])
            title=f"{r.get('Actividad','')} | {r.get('Responsable','')} | {r['ini'].strftime('%d/%m/%Y')}–{r['fin'].strftime('%d/%m/%Y')} | {progress:.0f}%"
            name=f"<span class='px-g-id' title='{_safe(r.get('ID',''))}'>{_safe(r.get('ID',''))}</span><span class='px-g-text' title='{_safe(title)}'>{_safe(r.get('Actividad',''))}</span>"
            bar=f"<div class='px-g-bar' title='{_safe(title)}' style='--c:{color};--left:{left_px:.3f}%;--width:{width:.3f}%;--progress:{progress:.2f}%'></div>" if width>0 else ''
            stat=f"<span class='px-chip' style='--c:{chip_color};--bg:{chip_bg}'>{_safe(status)}</span>"
            parts.append(f"<div class='px-g-row'><div class='px-g-name' style='--c:{color};--bg:{color}15'>{name}</div><div class='px-g-track' style='--weeks:{n_weeks}'>{bar}</div><div class='px-g-status'>{stat}</div></div>")
    legend=''.join(f"<span><b style='color:{c}'>●</b> {_safe(phase)}</span>" for phase,c in PHASE_C.items())
    if errors:
        legend+=f"<span>⚠ {errors} fecha(s) inválida(s), excluidas del Gantt</span>"
    if (end-start).days>=span:legend+='<span>Horizonte mostrado: primeras 16 semanas (ver Gantt completo)</span>'
    return ("<div class='px-panel'><h4>Calendario operativo por fase</h4><div class='px-muted'>Una fila por actividad. La franja clara dentro de cada barra indica el porcentaje registrado; no equivale a certificación de ejecución.</div>"
            +"<div class='px-ganttle'>"+legend+"</div><div class='px-gantt-wrap'><div class='px-gantt' style='--weeks:"+str(n_weeks)+"'>"
            +"<div class='px-g-head'><div>ACTIVIDAD</div><div class='px-week-head' style='--weeks:"+str(n_weeks)+"'>"+weeks+"</div><div>ESTADO</div></div>"
            +''.join(parts)+"</div></div><div class='px-footnote'>La barra y el porcentaje se actualizan al modificar el cronograma editable. El avance real solo está respaldado por fecha, responsable y evidencia cuando estos se registran.</div></div>")


def render_gantt(plan):
    st.markdown(CSS,unsafe_allow_html=True)
    st.markdown(phva_header(plan),unsafe_allow_html=True)
    st.markdown(gantt_html(plan),unsafe_allow_html=True)
    k=phva_kpis(plan)
    if k['completed']>k['verified']:
        st.warning(f"{k['completed']-k['verified']} actividad(es) marcada(s) Completada sin fecha real y evidencia suficientes; no cuentan como cierres verificables.")
