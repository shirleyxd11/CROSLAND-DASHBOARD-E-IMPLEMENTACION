"""CROSLAND Insight 360 · Pro V10.11 visual studio; T3 calculations unchanged."""
from __future__ import annotations

import io
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from analytics import GOALS, SCENARIOS, financial_metrics, goal_improved, goal_reached, goal_status, monte_carlo_van, simulate_scenario
from design import BLUE, GREEN, RED, bar_chart, chart_layout, comparison_chart, footer, hero, line_chart, models_strip, note, section, setup
from engine import MONTHS, PROBLEMS, available_years, ensure_seed, export_data, ingest_excel, kpis, read_frame, template_bytes
from insight_ui import COLORS, advice, area_visual, assembly_line_panel, enhanced_css, explain_simulator, gauge, goals_data, metric_strip, photo_panel, process_rail, render_goal_cards, status_chips
from plan_ui import roadmap
from visual_v4 import apply_visuals, model_explorer, overview_gallery, problem_story, technical_blueprint, visual_triptych
from amfe_impl import render_amfe_implementation
from mrp_impl import render_mrp_implementation
from p3_impl import render_p3_implementation


setup("CROSLAND | INSIGHT 360 PRO V10.11", "INSIGHT 360 PRO V10.11")
enhanced_css()
apply_visuals()
ensure_seed()


def sync_inbox():
    inbox=Path(__file__).resolve().parent/"inbox"
    inbox.mkdir(exist_ok=True)
    for p in sorted(inbox.glob("*.xlsx")):
        if p.name.startswith("~$") or p.stat().st_size>35*1024*1024:continue
        try:ingest_excel(p.read_bytes(),p.name)
        except (ValueError,OSError):pass



def sync_bundled_finance():
    """Importa de manera idempotente los tres libros económicos del T3 incluidos en el repositorio."""
    reference_dir = Path(__file__).resolve().parent / "data" / "referencias"
    books = {
        "P1": "CROSLAND_P1_1_11_Evaluacion_Economica (1)(3).xlsx",
        "P2": "CROSLAND_P2_2_11_Evaluacion_Economica_MRP (1)(1).xlsx",
        "P3": "CROSLAND_P3_3_11_Evaluacion_Economica_5S_Gestion_Visual.xlsx",
    }
    for problem, filename in books.items():
        path = reference_dir / filename
        if not path.is_file():
            st.warning(f"Falta el libro económico {problem}: {filename}")
            continue
        try:
            ingest_excel(path.read_bytes(), path.name)
        except (ValueError, OSError) as exc:
            st.warning(f"Error importando la evaluación económica de {problem}: {exc}")


sync_bundled_finance()
sync_inbox()
st.sidebar.markdown("### WORKSPACE EJECUTIVO")
pages=["◈  Executive Overview","◉  Semáforos y metas","⚙  P1 · AMFE","▥  P2 · MRP","✓  P3 · 5S / PDI","⌁  Simulador de decisiones","↗  Evaluación económica","◫  Flujos de caja 3 escenarios","⇄  Excel y SQL"]
page=st.sidebar.radio("Navegación",pages,label_visibility="collapsed")
year=st.sidebar.selectbox("Periodo de datos operativos",available_years())
st.sidebar.caption("CROSLAND · Bajaj / Capstone 2026")
st.sidebar.markdown("<div style='font-size:.7rem;line-height:1.6;color:#BCD5FF!important'>AS IS: registro o base modelada 2025.<br>TO BE: resultado simulado del T3.<br>El cumplimiento simulado no equivale a implementación validada.</div>",unsafe_allow_html=True)

data=kpis(year)
finance=read_frame("finance").set_index("problem")
projections=read_frame("projections")
cashflows=read_frame("cashflows")


def money(value):return "—" if value is None else f"S/ {value:,.2f}"
def pval(problem,metric,key="projected"):
    rows=projections[(projections.problem==problem)&(projections.metric==metric)]
    return float(rows.iloc[0][key]) if not rows.empty else None
def p2(x):return "—" if x is None else f"{float(x):.2f} %"
def event_series(problem,field="downtime"):
    e=data["events"]
    e=e[e.problem==problem] if not e.empty else e
    g=e.groupby("month")[field].sum() if not e.empty else pd.Series(dtype=float)
    return [float(g.get(m,0)) for m in range(1,13)]
def t3_note():
    note("Las metas se califican sobre los resultados TO BE simulados del T3. Si aún no existe información real posterior, el cumplimiento operativo sigue PENDIENTE DE VALIDACIÓN.")
def status_summary(p):
    rows=goals_data(projections,p)
    reached=sum(x["met"] for x in rows)
    improved=sum(x["improved"] for x in rows)
    return reached,improved,len(rows)
def sorted_finance():return finance.reindex(["P1","P2","P3"])


def model_card(p):
    themes={"P1":("AMFE","Confiabilidad"),"P2":("MRP","Planeamiento de materiales"),"P3":("5S + Gestión Visual","Inspección de calidad")}
    reached,improved,total=status_summary(p)
    with st.container(border=True):
        st.markdown(f"<div class='precision-tag'>{p} · {themes[p][0]}</div>",unsafe_allow_html=True)
        st.markdown(f"### {themes[p][1]}")
        a,b=st.columns(2)
        a.metric("Metas TO BE",f"{reached}/{total}")
        b.metric("Mejoraron",f"{improved}/{total}")
        st.caption("🟢 Meta cumplida · 🟡 Mejoró sin alcanzar meta")


def individual_gauges():
    vals=[("P1","Tasa de inactividad","down"),("P2","Sobrestock","down"),("P3","Tasa de no conformidad","down")]
    cols=st.columns(3)
    for col,(p,metric,direction) in zip(cols,vals):
        with col:
            val=pval(p,metric);ref=pval(p,metric,"reference")
            if val is not None and ref is not None:
                st.plotly_chart(gauge(val,ref,direction,f"{p} · {metric}"),width="stretch",config={"displayModeBar":False}, key=f"app_executive_gauge_{p}")
                state=goal_status(val,ref,direction,actual=pval(p,metric,'actual'))
                desc='META CUMPLIDA' if state=='Verde' else 'MEJORA ALCANZADA' if state=='Amarillo' else 'REVISAR INDICADOR'
                st.markdown(f"<div style='text-align:center;font-size:.77rem;color:{COLORS[state]};font-weight:900'>● {desc} · meta {'≤' if direction=='down' else '≥'} {ref:.2f}</div>",unsafe_allow_html=True)


def suggestions(problem):
    recommendations={
       "P1":[
           ("01 · Programa preventivo y checklist por turno","Priorizar red neumática, compresora y herramientas de torque. Registrar responsable, fecha, frecuencia y evidencia de inspección antes del arranque."),
           ("02 · Monitoreo de fugas y lubricación","Aplicar una ruta de detección de pérdidas de estanqueidad y estandarizar la lubricación. Medir fallas, MTTR y disponibilidad contra las 5 008 horas de referencia."),
           ("03 · Cierre AMFE con responsables","Revisar S/O/D de las cuatro causas prioritarias, auditar las acciones PHVA y actualizar los IPR con datos posteriores, no con supuestos.")],
       "P2":[
           ("01 · MPS y MRP semanal por modelo","Actualizar demanda de NS200, N125 y NS160, inventario disponible, tiempos de reposición y necesidades de materiales por lista BOM."),
           ("02 · Seguridad y precisión de datos","Validar niveles de stock objetivo y registrar fecha prometida vs. real de cada recepción: hoy la puntualidad proviene de un escenario modelado."),
           ("03 · Consolidar avance y cerrar brechas","Quiebres ya alcanza la meta de 4 eventos. Sobrestock (6,21 %) y recepciones oportunas (84,17 %) mejoraron; ajustar lotes y calendario de compras para llegar a 5,93 % y 94,53 %.")],
       "P3":[
           ("01 · 5S con auditorías y responsables","Delimitar zonas, controlar herramientas, mantener orden de estaciones y aplicar listas de verificación con evidencias semanales."),
           ("02 · Gestión visual en operaciones críticas","Señalizar torque, conexiones eléctricas, acabado y puntos PDI; establecer estándares accesibles y validación por doble chequeo."),
           ("03 · Pareto de defectos y FPY","Registrar motocicletas únicas no conformes, causa y reproceso. Contrastar la tasa proyectada 2,57 % con nuevas inspecciones reales.")],
    }
    for title,desc in recommendations[problem]:advice(title,desc)


if page.startswith("◈"):
    hero("CROSLAND PERFORMANCE SUITE · NUEVA EXPERIENCIA",f"Command Center · {year}","Operaciones, calidad y rentabilidad en una sola plataforma. Seguimiento visual de avances, metas, simulación y decisiones para motocicletas Bajaj.")
    status_chips(year)
    intro=[
       ("Incidencias P1 + P2 + P3",f"{sum(data[p.lower()]['count'] for p in PROBLEMS):,}","Eventos del año seleccionado"),
       ("Impacto base T3",money(float(finance.baseline.sum())),"Estimación económica de 2025"),
       ("Tasa de inactividad",p2(data["p1"]["rate"]),"P1 · horas inactivas / programadas"),
       ("Sobrestock",p2(data["p2"]["rate"]),"P2 · exceso de compras / demanda"),
       ("No conformidad",p2(data["p3"]["rate"]),"P3 · unidades NC / inspeccionadas"),
    ]
    metric_strip(intro)
    overview_gallery()
    report_all=[r for p in PROBLEMS for r in goals_data(projections,p)]
    successes=sum(r['met'] for r in report_all)
    improved=sum(r['improved'] for r in report_all)
    section("Balance integral · resultados de la simulación")
    a,b,c=st.columns(3)
    a.metric("Indicadores que mejoraron",f"{improved} / {len(report_all)}",help="Cambios favorables entre AS IS y TO BE, aun sin alcanzar la referencia")
    b.metric("Metas cumplidas en TO BE",f"{successes} / {len(report_all)}",help="Comparación estricta con la meta según el sentido de mejora")
    c.metric("Brechas por seguir trabajando",f"{len(report_all)-successes}",help="Mejoras que no alcanzaron la meta")
    process_rail()
    assembly_line_panel()
    technical_blueprint()
    section("Meta por iniciativa · cumplimiento proyectado")
    for col,p in zip(st.columns(3),PROBLEMS):
        with col:model_card(p)
    section("Semáforos · TO BE versus referencia")
    individual_gauges()
    t3_note()
    st.info("**P2: los tres indicadores sí mejoraron.** Quiebres de stock bajó de 12 a 4 y **alcanzó su meta de 4**. Sobrestock y recepciones oportunas avanzaron, aunque todavía no alcanzan sus respectivas referencias.")
    left,right=st.columns([1.15,1])
    with left:
        section("Tendencia de fallas por mes")
        st.plotly_chart(line_chart(MONTHS,{"Fallas P1":event_series("P1","downtime")}),width="stretch",config={"displayModeBar":False}, key="app_main_147")
        st.caption("Horas de inactividad P1 por mes, según los eventos importados.")
    with right:
        section("Impacto económico 2025")
        st.plotly_chart(bar_chart(["P1","P2","P3"],[float(finance.loc[p,"baseline"]) for p in PROBLEMS],RED),width="stretch",config={"displayModeBar":False}, key="app_main_151")
        st.caption("El impacto anual de P2 y P3 se obtiene de la evaluación consolidada, no solo de eventos individuales.")
    models_strip()
    model_explorer("overview")

elif page.startswith("◉"):
    hero("METAS T3 · LECTURA DIRECTIVA","Semáforos, metas y progreso","Verde significa meta lograda; amarillo significa que el indicador mejoró aunque aún no llegó a la referencia. Rojo se reserva para ausencia de mejora.")
    status_chips(year)
    t3_note()
    st.success("**Corrección incorporada:** la meta de quiebres es **4 eventos**, no cero ni tres. El escenario TO BE consigue **4**: se cumple.")
    for p in PROBLEMS:
        section(f"{p} · {PROBLEMS[p]}")
        render_goal_cards(projections,p)
    section("Matriz de cumplimiento proyectado")
    rows=[r for p in PROBLEMS for r in goals_data(projections,p)]
    report=pd.DataFrame([{
       "Problema":r["problem"],"Indicador":r["title"],"Sentido":"Bajar ↓" if r["direction"]=="down" else "Subir ↑",
       "AS IS 2025":round(r["actual"],2),"Meta":round(r["reference"],2),
       "TO BE T3":round(r["projected"],2),"Unidad":r["unit"],"Semáforo":r["status"],
       "¿Mejoró vs. AS IS?":"Sí" if r["improved"] else "No",
       "¿Cumplió la meta?":"Sí" if r["met"] else "Pendiente"
    } for r in rows])
    st.dataframe(report,width="stretch",hide_index=True)
    st.download_button("⬇ Descargar matriz de cumplimiento",report.to_csv(index=False).encode('utf-8-sig'),file_name="CROSLAND_MATRIZ_METAS_T3.csv",mime="text/csv",width="stretch")
    st.info("**P2:** Sobrestock 8,87→6,21 % (mejoró, meta 5,93 % pendiente); quiebres 12→4 (**mejoró y cumplió meta 4**); recepciones oportunas 78,33→84,17 % (mejoró, meta 94,53 % pendiente). La aspiración interna de P3 (2,55 %) también queda pendiente frente al TO BE 2,57 %.")
    visual_triptych()
    models_strip()

elif page.startswith("⚙"):
    hero("PROBLEMA 01 · CONTROL DE ACTIVOS","AMFE · Confiabilidad industrial","Evaluación de los equipos de ensamblaje, de los modos de falla y del efecto proyectado de las medidas preventivas.","moto_street.jpg")
    t3_current, t3_impl = st.tabs(["📊 Resultados T3 (conservados)", "🛠 Implementación AMFE (nuevo)"])
    with t3_current:
        area_visual("P1")
        problem_story("P1")
        metric_strip([("Fallas AS IS",str(data['p1']['count']),"60 en 2025"),("Horas perdidas",f"{data['p1']['hours']:.2f} h","216,25 h en 2025"),("MTTR AS IS","—" if data['p1']['mttr'] is None else f"{data['p1']['mttr']:.2f} h","3,60 h/falla en 2025"),("Inactividad TO BE",p2(pval('P1','Tasa de inactividad')),"Resultado de simulación")])
        section("AS IS · META · TO BE proyectado")
        render_goal_cards(projections,"P1")
        left,right=st.columns([1.4,1])
        with left:
            section("Horas y frecuencia · comparativa")
            st.plotly_chart(comparison_chart(["Horas de inactividad","Fallas anuales"],[216.25,60],[43.80,31.20]),width="stretch", key="app_main_191")
        with right:
            section("Semáforo · tasa de inactividad")
            st.plotly_chart(gauge(pval('P1','Tasa de inactividad'),pval('P1','Tasa de inactividad','reference'),"down","Objetivo PHVA"),width="stretch", key="app_main_194")
            st.caption("Se cumple la meta simulada de 2,50 %. Aún falta validación en planta.")
        events=data["events"]
        events=events[events.problem=="P1"] if not events.empty else events
        selected_equipment=st.selectbox("🔎 Explorar por equipo",["Todos"]+sorted(events.equipment.dropna().unique().tolist()) if not events.empty else ["Todos"],key="p1_equipment_filter")
        filtered_events=events if selected_equipment=="Todos" else events[events.equipment==selected_equipment]
        left,right=st.columns([1,1])
        with left:
            section("Tendencia de downtime AS IS · filtro interactivo")
            gg=filtered_events.groupby("month").downtime.sum() if not filtered_events.empty else pd.Series(dtype=float)
            st.plotly_chart(line_chart(MONTHS,{"Horas inactivas":[float(gg.get(m,0)) for m in range(1,13)]}),width="stretch", key="app_main_204")
        with right:
            section("Equipos con mayor incidencia")
            if not filtered_events.empty:
                g=filtered_events.groupby("equipment").downtime.sum().nlargest(7)
                st.plotly_chart(bar_chart(g.index.tolist(),g.values.tolist(),RED),width="stretch", key="app_main_209")
        section("Acciones recomendadas por criticidad")
        suggestions("P1")
        roadmap("P1")
        with st.expander("Trazabilidad · eventos y fuentes"):
            if not filtered_events.empty:st.dataframe(filtered_events[["day","event_id","equipment","cause","downtime","cost"]],width="stretch",hide_index=True)

    with t3_impl:
        render_amfe_implementation()

elif page.startswith("▥"):
    hero("PROBLEMA 02 · PLANEAMIENTO DE MATERIALES","MRP · Flujo de inventarios","Simulación de recepciones, demanda por modelo, sobrestock, quiebres y puntualidad de abastecimiento.")
    p2_legacy, p2_implementation = st.tabs(["📊 Resultados T3 (conservados)", "🛠 Implementación MRP · Control Tower (nuevo)"])
    with p2_legacy:
        area_visual("P2")
        problem_story("P2")
        metric_strip([("Demanda 2025",f"{data['p2']['demand']:,.0f}","Unidades del año seleccionado"),("Sobrestock actual",p2(data['p2']['rate']),"AS IS por exceso de compra"),("TO BE MRP",p2(pval('P2','Sobrestock')),"Simulación del Excel 2.10"),("Quiebres To Be",f"{pval('P2','Quiebres'):.0f}","De 12 a 4 proyectados")])
        section("AS IS · META · TO BE proyectado")
        render_goal_cards(projections,"P2")
        st.success("**Quiebres de stock:** 12 → 4 eventos. **Meta: 4. Se cumple.** Sobrestock y puntualidad también mejoran, aunque deben seguir reduciendo sus brechas.")
        st.caption("La meta de sobrestock es 5,93 %, pero el resultado simulado es 6,21 %; la reducción es positiva aunque la referencia queda pendiente.")
        inv=data["inventory"]
        if not inv.empty:
            model=st.selectbox("🏍️ Explorar inventario AS IS por modelo",["Todos"]+sorted(inv.model.dropna().unique().tolist()))
            segment=inv if model=="Todos" else inv[inv.model==model]
            by_month=segment.groupby("month")[["receipts","demand"]].sum()
            st.plotly_chart(line_chart(MONTHS,{"Recepciones AS IS":[float(by_month.receipts.get(m,0)) for m in range(1,13)],"Demanda AS IS":[float(by_month.demand.get(m,0)) for m in range(1,13)]}),width="stretch", key="app_main_233")
            st.caption("Filtro de inventario histórico. La simulación MRP mensual presentada a continuación utiliza el consolidado de todos los modelos.")
        mrp=read_frame("mrp_monthly",where="WHERE year=?",params=(2025,))
        if not mrp.empty:
            mrp=mrp.sort_values("month")
            section("Recepciones: AS IS vs MRP simulado · datos Excel 2.10")
            f=go.Figure()
            f.add_trace(go.Bar(x=MONTHS,y=mrp.receipts_asis,name="Recepciones AS IS",marker_color="#8CA7D0"))
            f.add_trace(go.Bar(x=MONTHS,y=mrp.receipts_tobe,name="Recepciones TO BE MRP",marker_color=RED))
            f.add_trace(go.Scatter(x=MONTHS,y=mrp.demand,mode="lines+markers",name="Demanda",line=dict(color=GREEN,width=3)))
            f.update_layout(barmode="group")
            st.plotly_chart(chart_layout(f,365),width="stretch", key="app_main_244")
            left,right=st.columns([1.25,1])
            with left:
                section("Exceso por mes · 2025 vs MRP")
                st.plotly_chart(comparison_chart(MONTHS,mrp.excess_asis.tolist(),mrp.excess_tobe.tolist()),width="stretch", key="app_main_248")
            with right:
                section("Semáforo · sobrestock")
                st.plotly_chart(gauge(pval('P2','Sobrestock'),pval('P2','Sobrestock','reference'),"down","6,21% versus 5,93%"),width="stretch", key="app_main_251")
                st.warning("**AMARILLO:** se proyecta mejora, pero la meta todavía no se alcanza.")
            with st.expander("Ver cifras mensuales del Excel MRP"):
                st.dataframe(mrp[["month","demand","receipts_asis","receipts_tobe","excess_asis","excess_tobe","holding_asis","holding_tobe"]],width="stretch",hide_index=True)
        else:st.info("Importa `CROSLAND_P2_2_10_Simulacion_MRP_Ejecutable.xlsx` para incorporar la comparación mensual MRP.")
        section("Acciones recomendadas por prioridad")
        suggestions("P2")
        roadmap("P2")
        note("La puntualidad de las recepciones se obtuvo de un escenario, no de guías de recepción verificadas. No debe presentarse como cumplimiento operativo observado.")

    with p2_implementation:
        render_mrp_implementation()

elif page.startswith("✓"):
    hero("PROBLEMA 03 · CALIDAD EN ENSAMBLAJE","5S + Gestión Visual · Inspección PDI","Reducción de defectos, reprocesos y operaciones fuera de estándar; revisión por modelos NS200, Pulsar N125 y NS160.","moto_street.jpg")
    p3_legacy,p3_implementation=st.tabs(["📊 Resultados T3 (conservados)","🛠 Implementación 5S + Gestión Visual (nuevo)"])
    with p3_legacy:
        area_visual("P3")
        problem_story("P3")
        metric_strip([("Inspeccionadas 2025",f"{data['p3']['inspected']:,.0f}","Base agregada por modelo"),("NC AS IS",f"{data['p3']['defective']:,.0f}","Motocicletas únicas NC"),("TNC TO BE",p2(pval('P3','Tasa de no conformidad')),"Simulación T3"),("FPY TO BE",p2(pval('P3','First Pass Yield')),"Simulación T3")])
        section("AS IS · META · TO BE proyectado")
        render_goal_cards(projections,"P3")
        left,right=st.columns([1.3,1])
        with left:
            section("Tasa de no conformidad · AS IS / TO BE")
            st.plotly_chart(comparison_chart(["Tasa NC (%)","FPY (%)"],[3.87,96.13],[2.57,97.43]),width="stretch", key="app_main_271")
            st.caption("Misma unidad (%); el FPY es complementario a la TNC. Interpretar según el sentido de cada indicador.")
        with right:
            section("Semáforo · no conformidad")
            st.plotly_chart(gauge(pval('P3','Tasa de no conformidad'),pval('P3','Tasa de no conformidad','reference'),"down","Meta 2,67%"),width="stretch", key="app_main_275")
            st.info("El diseño cumple la referencia de **2,67 %**, pero queda por encima de la aspiración interna **2,55 %**.")
        q=data["quality"]
        if not q.empty:
            model=st.selectbox("🏍️ Analizar tasa histórica por modelo",["Todos"]+sorted(q.model.dropna().unique().tolist()),key="p3_model_filter")
            filtered_q=q if model=="Todos" else q[q.model==model]
            agg=filtered_q.groupby("month")[["inspected","defective"]].sum()
            tr=[100*agg.defective.get(m,0)/agg.inspected.get(m,1) if agg.inspected.get(m,0) else 0 for m in range(1,13)]
            section("TNC histórica por mes · sin inferir TO BE mensual")
            st.plotly_chart(line_chart(MONTHS,{"TNC AS IS":tr},percent=True),width="stretch", key="app_main_284")
        ev=data["events"]
        ev=ev[ev.problem=="P3"] if not ev.empty else ev
        if not ev.empty:
            section("No conformidades por tipo de defecto")
            a=ev.groupby("kind").size().nlargest(8)
            st.plotly_chart(bar_chart(a.index.tolist(),a.values.tolist(),RED),width="stretch", key="app_main_290")
        section("Acciones de mejora 5S + Gestión Visual")
        suggestions("P3")
        roadmap("P3")
        note("Las 80 incidencias PDI son eventos operativos, distintos de las 4 384 motocicletas no conformes. El Excel P3 3.10 adjunto contiene una corrida anterior (2,55 %); este panel se alinea con el T3 actual: 2,57 %.")
    with p3_implementation:
        render_p3_implementation()

elif page.startswith("⌁"):
    hero("SIMULADOR EJECUTIVO · INTERACTIVO","Decisiones y sensibilidad operacional","Cambia las palancas de mejora de cada problema, observa la brecha frente a la meta y el semáforo resultante. El punto inicial reproduce los valores T3.")
    explain_simulator()
    domain=st.radio("Área del proceso",["P1","P2","P3"],horizontal=True,format_func=lambda x:f"{x} · {PROBLEMS[x]}")
    area_visual(domain)
    section("Palancas de decisión")
    if domain=="P1":
        a,b=st.columns(2)
        preventive=a.slider("Ejecución de medidas preventivas AMFE (%)",0,150,100,5,help="100% aplica el cambio de frecuencia del escenario objetivo T3.")/100
        repair=b.slider("Eficacia de reducción del tiempo de reparación (%)",0,150,100,5)/100
        failures=60+(31.2-60)*preventive
        mttr_start=216.25/60
        mttr_target=43.8/31.2
        mttr=max(.2,mttr_start+(mttr_target-mttr_start)*repair)
        hours=failures*mttr
        rate=100*hours/5008
        benefit_scale=max(0,min(1.7,(216.25-hours)/(216.25-43.8)))
        results=[("Fallas anuales",60,33,failures,"down","eventos"),("MTTR",3.60,1.55,mttr,"down","h"),("Tasa inactividad",4.32,2.50,rate,"down","%")]
        saving=19610.233446*benefit_scale
    elif domain=="P2":
        a,b=st.columns(2)
        planning=a.slider("Eficacia de programación MRP (%)",0,150,100,5)/100
        stock_ctrl=b.slider("Gestión de quiebres y puntualidad (%)",0,150,100,5)/100
        base_o=pval('P2','Sobrestock','actual');goal_o=pval('P2','Sobrestock')
        sob=max(0,base_o+(goal_o-base_o)*planning)
        rupt=max(0,12+(4-12)*stock_ctrl)
        ontime=min(100,78.3333333+(84.1666667-78.3333333)*stock_ctrl)
        results=[("Sobrestock",base_o,5.93,sob,"down","%"),("Quiebres",12,4,rupt,"down","eventos"),("Recepciones oportunas",78.333333,94.53,ontime,"up","%")]
        saving=74587.766667*(.5*planning+.5*stock_ctrl)
    else:
        a,b=st.columns(2)
        adhesion=a.slider("Adhesión operativa a 5S (%)",40,100,90,5)/90
        visual=b.slider("Ejecución de controles visuales (%)",0,150,100,5)/100
        factor=max(0,min(1.55,adhesion*visual))
        units=max(0,4384+(2915-4384)*factor)
        nc=100*units/113331
        fpy=100-nc
        events=max(0,80+(49.70-80)*factor)
        results=[("Tasa de no conformidad",3.8683,2.67,nc,"down","%"),("First Pass Yield",96.1317,97.33,fpy,"up","%"),("Incidencias operativas",80,55,events,"down","eventos")]
        saving=42959.711466*factor
    section("Comparativa de decisión · AS IS → nuevo escenario")
    names,old,new=[],[],[]
    out=[]
    for label,asis,reference,future,direction,unit in results:
        state=goal_status(future,reference,direction,actual=asis)
        out.append({"Indicador":label,"AS IS":round(asis,2),"Referencia":round(reference,2),"Escenario calculado":round(future,2),"Unidad":unit,"Estado":state,"¿Mejoró?":"Sí" if goal_improved(asis,future,direction) else "No","¿Cumple meta?":"Sí" if goal_reached(future,reference,direction) else "Pendiente"})
        names.append(label);old.append(asis);new.append(future)
    left,right=st.columns([1.25,1])
    with left:
        st.dataframe(pd.DataFrame(out),width="stretch",hide_index=True)
        st.plotly_chart(comparison_chart(names,old,new),width="stretch", key="app_main_346")
        st.caption("Las barras ilustran los cambios por indicador; las unidades y la dirección correcta se revisan en la tabla.")
    with right:
        st.plotly_chart(gauge(results[0][3],results[0][2],results[0][4],results[0][0]),width="stretch", key="app_main_349")
        state=goal_status(results[0][3],results[0][2],results[0][4],actual=results[0][1])
        st.markdown(f"**Estado:** :{'green' if state=='Verde' else 'orange' if state=='Amarillo' else 'red'}[{state.upper()}]",unsafe_allow_html=False)
        st.metric("Ahorro bruto anual estimado",money(saving))
        st.caption("Sensibilidad matemática; no vuelve a ejecutar los modelos Monte Carlo/Excel del T3.")
    if domain=="P1":st.info("Con ambas palancas en **100 %** se obtienen 31,20 fallas, MTTR 1,40 h y 43,80 horas de inactividad (0,87 %).")
    elif domain=="P2":st.success("Con ambas palancas en **100 %** se reproducen 6,21 % de sobrestock, **4 quiebres (meta cumplida)** y 84,17 % de recepciones oportunas. Los otros dos indicadores mejoraron y requieren seguimiento para cerrar sus brechas.")
    else:st.info("Con adhesión del **90 %** y control visual del **100 %** se reproduce la proyección T3: cerca de 2 915 motos NC, 2,57 % de TNC y 97,43 % de FPY.")
    section("Recomendaciones que apoyan las decisiones")
    suggestions(domain)
    technical_blueprint()
    with st.expander("🗓 Ver cuándo implementar cada recomendación y responsable",expanded=False):
        roadmap(domain,key_suffix="sim")

elif page.startswith("↗"):
    hero("ESTUDIO ECONÓMICO T3 · EVALUACIÓN EX ANTE","Rentabilidad y retornos por problema","Indicadores extraídos de los libros económicos 1.11, 2.11 y 3.11. Las cifras son proyectadas y mantienen su trazabilidad.")
    photo_panel("moto_n160.png","Rendimiento económico de la operación","AMFE · MRP · 5S y Gestión Visual")
    order=sorted_finance()
    metric_strip([("Inversión consolidada",money(order.investment.sum()),"Desembolso de tres proyectos"),("Ahorros anuales",money(order.savings.sum()),"Brutos, condicionados a supuestos"),("VAN agregado",money(order.van.sum()),"Suma indicativa, sin sinergias"),("Proyectos VAN positivo",f"{int((order.van>0).sum())}/3","Según evaluación económica T3")])
    section("Comparación económica · As Is vs To Be")
    fig=go.Figure()
    fig.add_trace(go.Bar(x=["AMFE","MRP","5S+GV"],y=order.baseline,marker_color="#8FA7CE",name="Costo AS IS"))
    fig.add_trace(go.Bar(x=["AMFE","MRP","5S+GV"],y=order.projected,marker_color=RED,name="Costo TO BE"))
    fig.update_layout(barmode="group")
    st.plotly_chart(chart_layout(fig,340),width="stretch", key="app_main_373")
    report=pd.DataFrame({"Problema":order.index,"Inversión S/":order.investment,"As Is S/":order.baseline,"To Be S/":order.projected,"Ahorro anual S/":order.savings,"VAN S/":order.van,"TIR mensual %":order.irr_month*100,"B/C":order.bc,"PRC descontado (meses)":order.payback})
    st.dataframe(report.style.format({c:"{:,.2f}" for c in report.columns if c!="Problema"}),width="stretch",hide_index=True)
    section("Coherencia con los flujos mensuales del Excel")
    if not cashflows.empty:
        for p in PROBLEMS:
            sub=cashflows[cashflows.problem==p]
            if len(sub)==15:
                f=financial_metrics(simulate_scenario(sub,"Moderado"),finance.loc[p,"cok_year"])
                error=abs(f["VAN"]-float(finance.loc[p,"van"]))
                st.success(f"{p}: VAN moderado calculado {money(f['VAN'])} · VAN en T3 {money(finance.loc[p,'van'])} · diferencia {money(error)}")
    note("El B/C y la TIR anual equivalente pueden variar por convención de cálculo; se muestran los indicadores textuales del T3 y se usan los flujos mensuales originales para el nuevo análisis de escenarios.")
    visual_triptych()

elif page.startswith("◫"):
    hero("LABORATORIO FINANCIERO · 15 PERIODOS","Flujo de caja · tres escenarios","Pesimista, moderado y optimista construidos a partir de los 15 meses (t=0 a t=14) de los tres Excel económicos originales.")
    photo_panel("moto_ns200.png","Escenarios de inversión y recuperación","Análisis económico incremental con base en el flujo mensual del T3")
    if cashflows.empty:
        st.error("Faltan flujos mensuales. Carga los libros de Evaluación 1.11, Resultados 2.11 y Evaluación 3.11 desde Centro de Datos.")
    else:
        project=st.radio("Evaluación",["P1","P2","P3","Portafolio"],horizontal=True,format_func=lambda x:PROBLEMS.get(x,"Portafolio P1+P2+P3"))
        with st.expander("⚙ Ajustar supuestos del análisis · el moderado permanece igual al T3",expanded=False):
            a,b,c=st.columns(3)
            pessimistic=a.slider("Beneficios pesimistas (% base)",40,95,70,5)
            optimistic=b.slider("Beneficios optimistas (% base)",105,150,118,1)
            volatility=c.slider("Variabilidad para 5 000 corridas (%)",5,35,15,5)
            st.caption("Pesimista: inversión +10% y 5% de contingencia sobre beneficios positivos. Optimista: inversión -5%. Moderado = flujo original, sin recalibrar.")
        configs=dict(SCENARIOS)
        configs["Pesimista"]=replace(SCENARIOS["Pesimista"],effectiveness=pessimistic/100)
        configs["Optimista"]=replace(SCENARIOS["Optimista"],effectiveness=optimistic/100)
        projects=[project] if project!="Portafolio" else list(PROBLEMS)
        cok=float(finance.loc[projects[0],"cok_year"])
        base=pd.DataFrame({"period":list(range(15)),"asis_cost":0.,"tobe_cost":0.,"savings":0.,"opex":0.,"investment":0.,"cashflow":0.})
        for p in projects:
            sub=cashflows[cashflows.problem==p].sort_values("period")
            if len(sub)!=15:
                st.error(f"No hay 15 periodos completos para {p}.")
                st.stop()
            for col in ("asis_cost","tobe_cost","savings","opex","investment","cashflow"):
                base[col]+=sub[col].to_numpy(dtype=float)
        outcomes={label:simulate_scenario(base,cfg) for label,cfg in configs.items()}
        stats={label:financial_metrics(df,cok) for label,df in outcomes.items()}
        section("Resultados económicos estimados")
        cols=st.columns(3)
        for col,label in zip(cols,configs):
            with col:
                m=stats[label]
                color=configs[label].color
                st.markdown(f"<div class='precision-tag' style='background:{color}'>{label.upper()}</div>",unsafe_allow_html=True)
                st.metric("VAN",money(m["VAN"]))
                st.metric("PRC descontado",("No recupera en horizonte" if m["PRC descontado"] is None else f"{m['PRC descontado']:.2f} meses"))
                st.caption(configs[label].note)
        section("Flujo neto por mes · inversión t=0")
        f=go.Figure()
        for label,df in outcomes.items():
            f.add_trace(go.Scatter(x=df.Mes,y=df["Flujo neto"],name=label,mode="lines+markers",line=dict(color=configs[label].color,width=3)))
        f.add_hline(y=0,line=dict(color="#9BA9BD",dash="dash"))
        st.plotly_chart(chart_layout(f,350),width="stretch", key="app_main_430")
        section("Recuperación acumulada descontada · S/")
        fig=go.Figure()
        for label,df in outcomes.items():
            rate=stats[label]["COK mensual"]
            cum=(df["Flujo neto"].to_numpy(float)/np.power(1+rate,np.arange(15))).cumsum()
            fig.add_trace(go.Scatter(x=df.Mes,y=cum,name=label,mode="lines+markers",line=dict(color=configs[label].color,width=3)))
        fig.add_hline(y=0,line=dict(color="#E9364A",dash="dash"),annotation_text="Recuperación")
        st.plotly_chart(chart_layout(fig,330),width="stretch", key="app_main_438")
        rows=[]
        for label in configs:
            m=stats[label]
            rows.append({"Escenario":label,"Inversión S/":round(m["Inversión"],2),"Ahorro bruto S/":round(m["Ahorro bruto"],2),"VAN S/":round(m["VAN"],2),"TIR mensual %":round(100*m["TIR mensual"],2) if m["TIR mensual"] is not None else None,"B/C":round(m["B/C calculado"],2) if m["B/C calculado"] is not None else None,"PRC desc. meses":round(m["PRC descontado"],2) if m["PRC descontado"] is not None else None})
        section("Tabla comparativa y trazabilidad")
        st.dataframe(pd.DataFrame(rows),width="stretch",hide_index=True)
        if project!="Portafolio":
            original=finance.loc[project]
            moderation=stats["Moderado"]
            if abs(moderation["VAN"]-original.van)<.01 and abs(moderation["PRC descontado"]-original.payback)<1e-5:
                st.success(f"CONCILIACIÓN EXACTA: escenario moderado {project} = VAN T3 {money(original.van)} y PRC {original.payback:.2f} meses.")
            else:st.warning("Hay una diferencia entre el flujo cargado y los indicadores del informe. Revisa la versión del Excel económico.")
        else:st.info("El portafolio suma flujos por problema como análisis ilustrativo. No incorpora dependencias entre las iniciativas ni sustituye una evaluación consolidada.")
        section("Simulación de incertidumbre financiera · Monte Carlo")
        st.caption("5 000 iteraciones reproducibles por escenario, variación triangular de efectividad mensual. Esta simulación de riesgo se agrega al T3; no sustituye las 10 000 corridas técnicas de AMFE/5S.")
        trials={label:monte_carlo_van(base,cfg,cok,5000,volatility/100,2026) for label,cfg in configs.items()}
        kpi_rows=[]
        for label,res in trials.items():
            kpi_rows.append({"Escenario":label,"VAN P5 S/":res["P05"],"Mediana S/":res["Mediana"],"VAN P95 S/":res["P95"],"Prob. VAN>0":f"{res['Probabilidad VAN positivo']*100:.1f}%"})
        st.dataframe(pd.DataFrame(kpi_rows).style.format({"VAN P5 S/":"{:,.2f}","Mediana S/":"{:,.2f}","VAN P95 S/":"{:,.2f}"}),width="stretch",hide_index=True)
        f=go.Figure()
        for label,vals in trials.items():
            f.add_trace(go.Box(y=vals["samples"],name=label,marker_color=configs[label].color,boxmean=True,showlegend=False))
        f.add_hline(y=0,line=dict(color="#1D3B74",dash="dash"))
        st.plotly_chart(chart_layout(f,350),width="stretch", key="app_main_463")
        left,right=st.columns([1,1])
        with left:
            selected=st.selectbox("Ver tabla mensual del escenario",list(configs),index=1)
            st.dataframe(outcomes[selected].round(2),width="stretch",hide_index=True)
        with right:
            st.markdown("#### Lectura de riesgo")
            st.info("**Pesimista:** menor adopción, contingencias e inversión mayor. **Moderado:** exactamente el flujo del T3. **Optimista:** mayor eficacia y menor inversión. La probabilidad positiva es del modelo de incertidumbre, no una certeza de mercado.")
            xls=io.BytesIO()
            with pd.ExcelWriter(xls,engine="openpyxl") as writer:
                for label,df in outcomes.items():df.round(6).to_excel(writer,sheet_name=label,index=False)
                pd.DataFrame(rows).to_excel(writer,sheet_name="Indicadores",index=False)
                pd.DataFrame(kpi_rows).to_excel(writer,sheet_name="Riesgo MC",index=False)
            st.download_button("⬇ Descargar los tres flujos a Excel",xls.getvalue(),file_name=f"CROSLAND_FLUJOS_{project}_3_ESCENARIOS.xlsx",mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",width="stretch")
        model_explorer("finance")

else:
    hero("DATA OPERATIONS · CONTROL DE FUENTES","Excel / SQL · Actualización inteligente","Importación incremental y trazable de eventos, MRP, calidad, evaluaciones financieras y escenarios desde nuevas hojas Excel.")
    photo_panel("moto_banner.jpg","Información operativa conectada","Bases históricas, escenarios, finanzas y nuevos periodos")
    metric_strip([("Eventos en SQLite",f"{len(read_frame('events')):,}","P1+P2+P3"),("Cortes por modelo",f"{len(read_frame('inventory'))+len(read_frame('quality')):,}","Inventario y PDI"),("Registros de flujo",f"{len(cashflows):,}","15 por problema"),("Archivos importados",f"{len(read_frame('imports')):,}","Sin duplicación por SHA-256")])
    note("Al seleccionar Excel nuevos, el sistema importa, actualiza las filas compatibles y recalcula los KPI automáticamente. Para actualizar VAN, TIR y flujos de caja, carga el nuevo libro de evaluación económica correspondiente.")
    uploaded=st.file_uploader("Añade base maestra / plantilla / P2 MRP / P3 simulación / libros económicos",type=["xlsx"],accept_multiple_files=True)
    if uploaded:
        for f in uploaded:
            try:
                r=ingest_excel(f.getvalue(),f.name)
                if r["duplicate"]:st.info(f"{f.name} ya fue procesado.")
                else:st.success(f"{f.name}: {r['rows']} registros nuevos o actualizados · {r['detail']}")
            except ValueError as ex:st.error(f"{f.name}: {ex}")
    a,b=st.columns(2)
    with a:st.download_button("⬇ Plantilla Excel de nuevos periodos",template_bytes(),file_name="PLANTILLA_CROSLAND_PRO_V4.xlsx",mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",width="stretch")
    with b:st.download_button("⬇ Base SQL consolidada a Excel",export_data(),file_name="CROSLAND_BASE_CONSOLIDADA_V4.xlsx",mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",width="stretch")
    section("Historial de cargas")
    import_log=read_frame("imports")
    if not import_log.empty:st.dataframe(import_log.sort_values("imported_at",ascending=False)[["imported_at","name","rows_inserted","summary"]],width="stretch",hide_index=True)
    section("Alcance de las hojas")
    st.markdown("""- **P1:** `P1_EVENTOS`, `MANTENIMIENTO_EVENTOS`; evaluación 1.11 para flujos.
- **P2:** `P2_EVENTOS`, `P2_INVENTARIO`, `INVENTARIO`, `Panel MRP`; evaluación 2.11 para flujos.
- **P3:** las hojas `P4_CALIDAD` / `P4_EVENTOS` del maestro 2025 se interpretan como P3; también se aceptan las hojas normalizadas `CALIDAD_MENSUAL` y `CALIDAD_EVENTOS`; evaluación 3.11 para flujos.
- **Periodo nuevo:** añadir `Año` en los agregados y fecha/ID único por año en cada evento.
- **Control de versiones:** si importas el Excel anterior de simulación P3 3.10, sus valores proyectados pueden sustituir los del T3 actual (2,57 %). Verifica su fecha y concilia antes de sustentar.
- **Sin traslados internos:** se ignoran las hojas del antiguo problema eliminado.
""")
    st.caption("La carpeta `inbox/` permite una carga local adicional cuando actualizas la interfaz. La información se conserva en `database/crosland.sqlite3`.")
    technical_blueprint()

footer()
