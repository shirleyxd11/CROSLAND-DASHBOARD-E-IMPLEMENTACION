"""Actionable PHVA roadmaps: owner, date window, outcome, persistent checklist."""
from __future__ import annotations

import io
from datetime import date, timedelta

import pandas as pd
import plotly.express as px
import streamlit as st

from design import BLUE, GREEN, RED, safe, section
from engine import read_frame, set_plan_progress


PHASES={"Planear":"#0B4CA9","Hacer":"#F21E31","Verificar":"#F5A524","Actuar":"#0E9A74"}
PLANS={
 "P1":[
  ("P1-A01","Planear",1,1,"Alta","Supervisor de mantenimiento","Actualizar AMFE de equipos críticos","Validar 60 fallas, 216,25 h e IPR; definir responsables y orden de intervención.","AMFE revisado y causas priorizadas"),
  ("P1-A02","Hacer",2,2,"Alta","Mantenimiento + producción","Programar preventivo semanal","Fijar calendario de inspección del compresor, pistolas, torquímetros y neumática con checklist por turno.","Plan firmado y lista de verificación"),
  ("P1-A03","Hacer",3,4,"Alta","Técnicos de mantenimiento","Corregir fugas y rutinas de lubricación","Revisar mangueras, acoples y estanqueidad; registrar fallas evitadas y tiempos de intervención.","Evidencia de inspección y mantenimiento"),
  ("P1-A04","Verificar",5,6,"Media","Calidad + mantenimiento","Monitorear MTTR y calibración","Comparar horas de parada, tiempos de reparación, torque y cumplimiento del cronograma.","Tablero semanal de MTTR y disponibilidad"),
  ("P1-A05","Actuar",7,7,"Alta","Jefe de planta","Cerrar PHVA y revalorar AMFE","Contrastación con metas 0,87 %, 31,20 fallas y 1,40 h/falla, normalizadas por periodo comparable.","IPR actualizado y acta de revisión"),
 ],
 "P2":[
  ("P2-A01","Planear",1,1,"Alta","Logística + almacén","Auditar inventarios y BOM","Validar registros, stock inicial/final, piezas críticas y tiempos de reposición por modelo.","Base maestra MRP validada"),
  ("P2-A02","Planear",2,2,"Alta","Planeamiento de compras","Aprobar MPS y políticas de stock","Programar necesidades según NS200, N125 y NS160 y diferenciar seguridad de sobrestock.","MPS semanal y parámetros aprobados"),
  ("P2-A03","Hacer",3,4,"Alta","Compras + almacén","Ejecutar piloto MRP por modelo","Registrar órdenes planeadas, recepciones prometidas/reales, faltantes y exceso de compra.","Tablero de recepciones y excepciones"),
  ("P2-A04","Verificar",5,6,"Alta","Analista de inventarios","Revisar quiebres y exceso","Evaluar la meta de 4 quiebres (sí se cumple en TO BE), la reducción a 6,21 % y la puntualidad a 84,17 %.","Reporte AS IS vs. TO BE y brechas"),
  ("P2-A05","Actuar",7,7,"Media","Jefatura logística","Ajustar lotes y seguimiento de proveedores","Reprogramar lotes y coordinar capacidad de recepción para acercar el sobrestock a 5,93 % y puntualidad a 94,53 %.","Plan de mejora continua del MRP"),
 ],
 "P3":[
  ("P3-A01","Planear",1,1,"Alta","Supervisor PDI","Diagnosticar estaciones con 5S","Clasificar fuentes de defecto, zonas de riesgo y puntos de inspección con indicadores actuales.","Auditoría inicial 5S y mapa de fallas"),
  ("P3-A02","Hacer",2,3,"Alta","Producción + almacén","Ordenar y señalizar herramientas","Implementar clasificación, orden, limpieza, sombra de herramientas y señalización en armado.","Estaciones estandarizadas y fotografías"),
  ("P3-A03","Hacer",3,4,"Alta","Inspector PDI + calidad","Aplicar checklists visuales","Incluir puntos de torque, cableado, fijaciones, pintura y acabado con instrucciones claras.","Checklist PDI verificado por turno"),
  ("P3-A04","Verificar",5,6,"Alta","Calidad + formación","Auditar adherencia y reprocesos","Medir ejecución 5S, tasa NC y FPY por modelo; revisar los puntos de mayor reincidencia.","Indicadores semanales y Pareto de defectos"),
  ("P3-A05","Actuar",7,7,"Media","Jefe de planta","Mantener controles visuales","Comparar tasa con 2,67 % de referencia y aspiración interna 2,55 %; actualizar estándares.","Plan de seguimiento PDI y mejoras aprobadas"),
 ],
}


def plan_frame(problem,kickoff,progress=None):
    progress=progress or {}
    rows=[]
    for ident,phase,begin,end,priority,owner,title,detail,evidence in PLANS[problem]:
        start=kickoff+timedelta(days=(begin-1)*7)
        finish=kickoff+timedelta(days=end*7-1)
        rows.append({"ID":ident,"Fase PHVA":phase,"Semana":f"{begin}" if begin==end else f"{begin}–{end}","Inicio":start,"Fin":finish,"Prioridad":priority,"Responsable sugerido":owner,"Acción":title,"Cómo ejecutarla":detail,"Evidencia de cierre":evidence,"Completada":bool(progress.get(ident,False))})
    return pd.DataFrame(rows)


def roadmap(problem,key_suffix=""):
    """Interactive timeline with persistent checklist; all dates are illustrative."""
    st.markdown("<div class='precision-tag'>PHVA · CALENDARIO DE EJECUCIÓN</div>",unsafe_allow_html=True)
    st.markdown("### Qué hacer, quién lo ejecuta y cuándo")
    st.caption("Cronograma referencial de 7 semanas desde la fecha de inicio que selecciones. No corresponde a actividades ya ejecutadas ni a fechas aprobadas por CROSLAND.")
    kickoff=st.date_input("Fecha estimada de inicio",value=date.today(),key=f"roadmap_date_{problem}_{key_suffix}")
    saved=read_frame("plan_progress")
    progress=dict(zip(saved.task_id,saved.completed.astype(bool))) if not saved.empty else {}
    frame=plan_frame(problem,kickoff,progress)
    done=int(frame.Completada.sum())
    st.progress(done/len(frame),text=f"Seguimiento local: {done}/{len(frame)} acciones marcadas como completadas")
    tabs=st.tabs(["🗓 Cronograma de implementación","✅ Checklist y evidencias","⬇ Exportar plan"])
    with tabs[0]:
        fig=px.timeline(frame,x_start="Inicio",x_end="Fin",y="Acción",color="Fase PHVA",color_discrete_map=PHASES,hover_data=["Semana","Responsable sugerido","Evidencia de cierre"],category_orders={"Fase PHVA":list(PHASES)})
        fig.update_yaxes(autorange="reversed",title=None)
        fig.update_xaxes(title="Semanas desde la fecha seleccionada",showgrid=True,gridcolor="#E7EDF6")
        fig.update_layout(height=310,margin=dict(l=15,r=16,t=10,b=16),legend=dict(orientation="h",y=1.15),paper_bgcolor="rgba(0,0,0,0)",plot_bgcolor="rgba(0,0,0,0)",font=dict(family="Manrope,Arial,sans-serif",size=11,color="#1F365E"))
        st.plotly_chart(fig,width="stretch",config={"displayModeBar":False}, key=f"roadmap_timeline_{problem}_{key_suffix}")
        st.dataframe(frame[["Semana","Inicio","Fin","Acción","Responsable sugerido","Prioridad"]],hide_index=True,width="stretch")
    with tabs[1]:
        for _,r in frame.iterrows():
            with st.container(border=True):
                a,b=st.columns([3,1])
                with a:
                    st.markdown(f"**{r['ID']} · {r['Acción']}**")
                    st.caption(f"{r['Fase PHVA']} · Semana {r['Semana']} · {r['Inicio'].strftime('%d/%m/%Y')}–{r['Fin'].strftime('%d/%m/%Y')}")
                    st.write(r["Cómo ejecutarla"])
                    st.markdown(f"**Responsable sugerido:** {r['Responsable sugerido']}  ")
                    st.markdown(f"**Evidencia esperada:** {r['Evidencia de cierre']}")
                with b:
                    new=st.checkbox("Completada",value=r["Completada"],key=f"roadmap_{r['ID']}_{key_suffix}")
                    if new!=r["Completada"]:
                        set_plan_progress(r["ID"],new)
                        st.rerun()
                    st.caption(f"Prioridad: {r['Prioridad']}")
    with tabs[2]:
        st.markdown("La descarga incluye responsables, ventanas de implementación, indicadores de seguimiento y estado registrado en el sistema.")
        output=io.BytesIO()
        with pd.ExcelWriter(output,engine="openpyxl") as writer:
            frame.to_excel(writer,index=False,sheet_name="Plan PHVA")
            ws=writer.book.active
            ws.freeze_panes="A2"
            for c in ws[1]:
                from openpyxl.styles import Font,PatternFill
                c.font=Font(bold=True,color="FFFFFF")
                c.fill=PatternFill("solid",fgColor="0B2A62")
            ws.auto_filter.ref=ws.dimensions
            for col in ws.columns:
                ws.column_dimensions[col[0].column_letter].width=min(42,max(16,len(str(col[0].value))+3))
        st.download_button("⬇ Descargar cronograma PHVA a Excel",output.getvalue(),file_name=f"CROSLAND_{problem}_PLAN_PHVA.xlsx",mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",width="stretch")
