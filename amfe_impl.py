"""CROSLAND | AMFE práctico. Registro de seguimiento aislado por sesión.

Módulo ampliado para presentar la implementación del AMFE con un formato más
profesional: criterios G-O-D, centro de implementación PHVA, seguimiento de
planes de acción, registro de fallas y simulador dinámico.

No altera la base histórica ni las proyecciones oficiales del T3.
"""
from __future__ import annotations

import io
from html import escape as html_escape
from datetime import date, timedelta, datetime
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

# Cifras oficiales del informe T3 del Problema 1. Permanecen inmutables.
ASIS = {
    "fallas": 60.0,
    "horas": 216.25,
    "horas_prog": 5008.0,
    "costo": 28069.58,
    "mttr": 3.60,
    "inactividad": 4.32,
}
T3 = {
    "fallas": 31.20,
    "horas": 43.80,
    "costo": 8459.35,
    "mttr": 1.40,
    "inactividad": 0.87,
}
PRIORITARIAS = {"fallas": 36, "horas": 126.25}
# Tabla 38 (página 98) del informe: AS IS 2025 → TO BE objetivo simulado 2026.
# Son valores técnicos proyectados, NO son una medición de seguimiento real.
T3_AMFE = {
    "C1": (5, 2, 2), "C2": (5, 2, 2),
    "C3": (5, 2, 2), "C4": (4, 2, 2),
}
# Rangos VISUALES internos para la escala 1–5 (IPR 1–125).
# No se presentan como umbrales normativos IEC ni como límites validados por CROSLAND.
RISK_RANGES = [
    (9, "MÍNIMO"), (24, "BAJO"), (49, "MEDIO"),
    (99, "ALTO"), (125, "MUY ALTO"),
]

METAS = {"fallas": 33.0, "mttr": 1.55, "inactividad": 2.50}
PHASE_COLORS = {
    "Planificar": "#2A66C8",
    "Hacer": "#15A5B8",
    "Verificar": "#F0A128",
    "Actuar": "#EF6A4B",
}
STATUSES = ["Pendiente", "En proceso", "Completada", "Bloqueada"]
MATRIX_COLS = [
    "Código",
    "Modo de falla / causa raíz",
    "Equipo asociado",
    "Fallas base",
    "G inicial",
    "O inicial",
    "D inicial",
    "G seguimiento",
    "O seguimiento",
    "D seguimiento",
    "Responsable",
    "Evidencia / observación",
    "Proceso / estación",
    "Modo de falla potencial",
    "Efecto potencial",
    "Control actual",
    "Acción preventiva propuesta",
    "Estado de acción",
    "Fecha prevista",
    "Fecha ejecutada",
    "G objetivo editable",
    "O objetivo editable",
    "D objetivo editable",
    "Fecha identificación",
    "Fecha reevaluación",
    "Origen del registro",
]
EVAL_COLS = ["Fecha", "Código", "G", "O", "D", "IPR calculado", "Responsable", "Justificación / evidencia", "Origen"]
PLAN_COLS = [
    "ID",
    "Fase PHVA",
    "Actividad programada",
    "Responsable",
    "Horas",
    "Semana inicio",
    "Semana fin",
    "Estado",
    "Evidencia / observación",
    "Fecha de cierre",
    "Fecha inicio planificada",
    "Fecha fin planificada",
    "Fecha inicio real",
    "Fecha fin real",
    "Horas ejecutadas",
    "Avance %",
    "Origen / verificación",
]
EVENT_COLS = [
    "Fecha",
    "Equipo",
    "Causa / modo",
    "Horas inactivas",
    "Costo S/",
    "Observación",
    "Registrado por",
]
RISK_LEVEL_COLORS = {
    "MÍNIMO": "#E7F0FF",
    "BAJO": "#DCF6E6",
    "MEDIO": "#FFF4CB",
    "ALTO": "#FFE2C5",
    "MUY ALTO": "#FFE0E5",
}
RISK_TEXT_COLORS = {
    "MÍNIMO": "#264F99",
    "BAJO": "#117A43",
    "MEDIO": "#936200",
    "ALTO": "#9B4A00",
    "MUY ALTO": "#B11F3A",
}
ASSET_DIR = Path(__file__).resolve().parent / "assets"


def asset_path(filename: str) -> str | None:
    path = ASSET_DIR / filename
    return str(path) if path.exists() else None


def initial_matrix() -> pd.DataFrame:
    data = [
        (
            "C1",
            "Ausencia de plan preventivo programado",
            "Equipos críticos",
            9,
            5,
            5,
            5,
            5,
            5,
            5,
            "Mantenimiento",
            "",
        ),
        (
            "C2",
            "Ausencia de monitoreo del sistema neumático",
            "Compresora / neumática",
            10,
            5,
            5,
            5,
            5,
            5,
            5,
            "Calidad y mantenimiento",
            "",
        ),
        (
            "C3",
            "Mangueras y uniones sin estanqueidad",
            "Red neumática / acoples",
            8,
            5,
            5,
            4,
            5,
            5,
            4,
            "Mantenimiento",
            "",
        ),
        (
            "C4",
            "Sin rutina de lubricación e inspección",
            "Equipos y herramientas",
            9,
            4,
            5,
            5,
            4,
            5,
            5,
            "Supervisión",
            "",
        ),
    ]
    frame = pd.DataFrame(data, columns=MATRIX_COLS[:12])
    descriptions = [
        ("Armado / inspección", "Parada de equipo crítico por mantenimiento reactivo",
         "Interrupción de la estación y retrasos del ensamblaje", "Atención correctiva posterior a la avería",
         "Programar mantenimiento preventivo con checklist y orden de trabajo"),
        ("Armado / sistema neumático", "Desviación de presión o condición neumática sin alerta",
         "Pérdida de continuidad en herramientas neumáticas", "Verificación reactiva del estado neumático",
         "Implementar monitoreo de presión y registro de condiciones"),
        ("Armado / red de aire", "Fuga de aire en mangueras, uniones o acoples",
         "Caída de presión y detenciones para reparación", "Revisión visual cuando se identifica la fuga",
         "Inspeccionar estanqueidad y sustituir uniones deterioradas"),
        ("Armado / herramientas", "Desgaste o fricción por lubricación insuficiente",
         "Falla temprana y mayor tiempo de reparación", "Lubricación no estandarizada",
         "Establecer rutina preoperacional de limpieza, lubricación e inspección"),
    ]
    extra_cols = ["Proceso / estación", "Modo de falla potencial", "Efecto potencial", "Control actual", "Acción preventiva propuesta"]
    for i, vals in enumerate(descriptions):
        for col, val in zip(extra_cols, vals):
            frame.loc[i, col] = val
    # Demostración: fechas anteriores a noviembre, NO constancia de ejecución real.
    # El usuario debe sustituir estos valores por soportes verificables.
    frame["Estado de acción"] = "Completada"
    frame["Fecha prevista"] = ["2026-10-15", "2026-10-19", "2026-10-22", "2026-10-26"]
    frame["Fecha ejecutada"] = ["2026-10-20", "2026-10-23", "2026-10-27", "2026-10-30"]
    frame["Fecha identificación"] = "2025-12-31"
    frame["Fecha reevaluación"] = frame["Fecha ejecutada"]
    frame["Origen del registro"] = "Demostración"
    frame["Evidencia / observación"] = "EJEMPLO DEMOSTRATIVO: cierre y fecha no verificados; reemplazar por evidencia real."
    for code, tup in T3_AMFE.items():
        idx=frame.index[frame["Código"]==code][0]
        frame.loc[idx, ["G objetivo editable", "O objetivo editable", "D objetivo editable"]] = list(tup)
    return frame[MATRIX_COLS]


def initial_plan() -> pd.DataFrame:
    rows = [
        ("A01", "Planificar", "Definir alcance y conformar el equipo AMFE", "Mantenimiento / Supervisión", 6, 1, 1),
        ("A02", "Planificar", "Recopilar registros e inventario funcional", "Mantenimiento / Calidad", 16, 1, 1),
        ("A03", "Planificar", "Identificar funciones, fallas, efectos y causas", "Mantenimiento / Calidad", 34, 1, 2),
        ("A04", "Planificar", "Definir criterios G-O-D, calcular IPR y priorizar", "Analista de calidad", 16, 2, 2),
        ("A05", "Hacer", "Elaborar matriz AMFE y diseñar acciones", "Calidad / Mantenimiento", 20, 3, 3),
        ("A06", "Hacer", "Definir inspecciones, controles y reemplazos", "Responsable de mantenimiento", 36, 3, 4),
        ("A07", "Hacer", "Crear formatos, asignar responsables y capacitar", "Supervisión / Mantenimiento", 26, 4, 4),
        ("A08", "Hacer", "Aplicar piloto de las acciones prioritarias", "Técnicos / Operaciones", 24, 4, 5),
        ("A09", "Verificar", "Registrar y comparar fallas posteriores", "Analista de calidad", 10, 5, 6),
        ("A10", "Verificar", "Evaluar inactividad, MTTR y costos", "Calidad / Mantenimiento", 14, 5, 6),
        ("A11", "Verificar", "Actualizar criterios G-O-D e IPR", "Analista de calidad", 12, 6, 6),
        ("A12", "Verificar", "Comprobar cumplimiento y revisar desviaciones", "Supervisión / Mantenimiento", 12, 5, 6),
        ("A13", "Actuar", "Revisar fallas críticas y ajustar acciones", "Responsable de mantenimiento", 12, 7, 7),
        ("A14", "Actuar", "Actualizar AMFE e identificar nuevos modos", "Calidad / Mantenimiento", 14, 7, 7),
        ("A15", "Actuar", "Ajustar y estandarizar procedimientos", "Mantenimiento / Supervisión", 16, 7, 7),
        ("A16", "Actuar", "Actualizar registros, indicadores y PHVA", "Mantenimiento / Calidad", 10, 7, 7),
    ]
    frame = pd.DataFrame(rows, columns=PLAN_COLS[:7])
    frame["Estado"] = "Pendiente"
    frame["Evidencia / observación"] = ""
    frame["Fecha de cierre"] = ""
    frame["Fecha inicio planificada"] = frame["Semana inicio"].map(lambda w: (date(2026,9,7) + timedelta(days=(int(w)-1)*7)).isoformat())
    frame["Fecha fin planificada"] = frame["Semana fin"].map(lambda w: (date(2026,9,7) + timedelta(days=int(w)*7-1)).isoformat())
    frame["Fecha inicio real"] = ""
    frame["Fecha fin real"] = ""
    frame["Horas ejecutadas"] = 0.0
    frame["Avance %"] = 0
    frame["Origen / verificación"] = "Programación"
    return frame[PLAN_COLS]



PLAN_DATE_COLS = ["Fecha inicio planificada", "Fecha fin planificada", "Fecha inicio real", "Fecha fin real"]
PLAN_ORIGINS = ["Programación", "Demostración", "Registrado", "Verificado"]
PLAN_BASE = date(2026, 9, 7)  # Referencia editable de calendario; no implica ejecución real.


def normalize_plan_date(value):
    """ISO YYYY-MM-DD for persisted data; tolerate datetime/date from Excel or editor."""
    if value is None or (not isinstance(value, (list, tuple, dict)) and pd.isna(value)):
        return ""
    if isinstance(value, (pd.Timestamp, datetime, date)):
        return value.date().isoformat() if isinstance(value, (pd.Timestamp, datetime)) else value.isoformat()
    val = str(value).strip()
    if not val or val.lower() in ("nan", "nat", "none"):
        return ""
    try:
        return date.fromisoformat(val[:10]).isoformat() if len(val) >= 10 else ""
    except ValueError:
        return val  # validation will report error


def to_editor_date(value):
    text = normalize_plan_date(value)
    try:
        return date.fromisoformat(text) if text else None
    except ValueError:
        return None


def week_start(base, week):
    return base + timedelta(days=(int(week) - 1)*7)


def week_end(base, week):
    return base + timedelta(days=int(week)*7 - 1)


def as_week(base, day):
    return max(1, ((day - base).days // 7) + 1)


def migrate_plan(frame, base=PLAN_BASE):
    """Upgrade V5–V8.2 plans without losing edited hours, weeks or statuses."""
    work = frame.copy()
    defaults = initial_plan().set_index("ID")
    for col in PLAN_COLS:
        if col not in work.columns:
            if col == "Fecha inicio planificada":
                work[col] = pd.to_numeric(work["Semana inicio"], errors="coerce").fillna(1).clip(1,104).map(lambda w: week_start(base,w).isoformat())
            elif col == "Fecha fin planificada":
                work[col] = pd.to_numeric(work["Semana fin"], errors="coerce").fillna(1).clip(1,104).map(lambda w: week_end(base,w).isoformat())
            elif col == "Horas ejecutadas": work[col] = 0.0
            elif col == "Avance %": work[col] = (work["Estado"].astype(str).eq("Completada") * 100).astype(int)
            elif col == "Origen / verificación": work[col] = "Programación"
            elif col in ("Fecha inicio real", "Fecha fin real"): work[col] = ""
            else: work[col] = work["ID"].astype(str).map(defaults[col]).fillna("")
    for col in PLAN_DATE_COLS+["Fecha de cierre"]:
        work[col] = work[col].map(normalize_plan_date)
    # Maintain compatibility with earlier exports which recorded only Fecha de cierre.
    fill = work["Fecha fin real"].astype(str).eq("") & work["Fecha de cierre"].astype(str).ne("")
    work.loc[fill,"Fecha fin real"] = work.loc[fill,"Fecha de cierre"]
    return work[PLAN_COLS].copy()


def calculate_plan_state(edited, mode, base=PLAN_BASE, original=None):
    """Normalize calendar, week indices and progress after each editor change."""
    out = migrate_plan(edited,base)
    errors=[]
    for i,row in out.iterrows():
        code = str(row["ID"])
        for col in ("Horas", "Horas ejecutadas", "Avance %", "Semana inicio", "Semana fin"):
            val = pd.to_numeric(pd.Series([row[col]]), errors="coerce").iloc[0]
            if pd.isna(val):
                errors.append(f"{code}: {col} sin valor numérico")
                val = 0 if col in ("Horas", "Horas ejecutadas", "Avance %") else 1
            top=100 if col=="Avance %" else 104 if col.startswith('Semana') else 100000
            low = 1 if col.startswith('Semana') else 0
            if val < low or val > top:
                errors.append(f"{code}: {col} fuera de rango ({low}–{top})")
            out.at[i,col]=int(min(top,max(low,val))) if col in ("Avance %", "Semana inicio", "Semana fin") else float(min(top,max(low,val)))
        start=int(out.at[i,"Semana inicio"]); end=int(out.at[i,"Semana fin"])
        if mode == "Semanas":
            if end < start:
                errors.append(f"{code}: la semana final debe ser igual o posterior a la inicial")
                end=start;out.at[i,"Semana fin"]=end
            out.at[i,"Fecha inicio planificada"]=week_start(base,start).isoformat()
            out.at[i,"Fecha fin planificada"]=week_end(base,end).isoformat()
        else:
            dstart=to_editor_date(out.at[i,"Fecha inicio planificada"])
            dend=to_editor_date(out.at[i,"Fecha fin planificada"])
            if dstart is None or dend is None:
                errors.append(f"{code}: completa las fechas planificadas")
                dstart=week_start(base,start);dend=week_end(base,end)
                out.at[i,"Fecha inicio planificada"]=dstart.isoformat()
                out.at[i,"Fecha fin planificada"]=dend.isoformat()
            if dend < dstart:
                errors.append(f"{code}: fecha final prevista anterior a su inicio")
                dend=dstart;out.at[i,"Fecha fin planificada"]=dend.isoformat()
            out.at[i,"Semana inicio"]=as_week(base,dstart)
            out.at[i,"Semana fin"]=as_week(base,dend)
        for col in ("Fecha inicio real","Fecha fin real"):
            v=normalize_plan_date(out.at[i,col]);out.at[i,col]=v
            if v and not to_editor_date(v): errors.append(f"{code}: {col} inválida")
        actual_start=to_editor_date(out.at[i,"Fecha inicio real"])
        actual_end=to_editor_date(out.at[i,"Fecha fin real"])
        if actual_start and actual_end and actual_end<actual_start:
            errors.append(f"{code}: la fecha real de fin es anterior al inicio")
            if original is not None and "Fecha fin real" in original:
                out.at[i,"Fecha fin real"]=str(original.loc[i,"Fecha fin real"])
            else:out.at[i,"Fecha fin real"]=""
        if str(row["Estado"]) not in STATUSES:
            out.at[i,"Estado"]="Pendiente"
        if str(row["Origen / verificación"]) not in PLAN_ORIGINS:
            out.at[i,"Origen / verificación"]="Programación"
        progress=int(out.at[i,"Avance %"])
        if out.at[i,"Estado"]=="Completada":out.at[i,"Avance %"]=100
        elif out.at[i,"Estado"]=="Pendiente" and progress>0:out.at[i,"Estado"]="En proceso"
        out.at[i,"Fecha de cierre"]=out.at[i,"Fecha fin real"]
    return out[PLAN_COLS],errors


def gantt_figure(plan):
    """Date-aware Gantt: translucent planning, colored progress, slim actual bar."""
    ms_day=86_400_000
    f=go.Figure()
    rows=plan.reset_index(drop=True)
    labels=rows["ID"].astype(str).tolist()
    for phase,color in PHASE_COLORS.items():
        group=rows[rows["Fase PHVA"]==phase]
        if group.empty:continue
        starts=[to_editor_date(x) for x in group["Fecha inicio planificada"]]
        ends=[to_editor_date(x) for x in group["Fecha fin planificada"]]
        width=[(b-a).days+1 if a and b else 1 for a,b in zip(starts,ends)]
        base=[a.isoformat() if a else PLAN_BASE.isoformat() for a in starts]
        details=[[str(x),str(p),str(st),f"{float(h):.1f} h"] for x,p,st,h in zip(group["Actividad programada"],group["Responsable"],group["Estado"],group["Horas"])]
        f.add_trace(go.Bar(y=group["ID"],x=[x*ms_day for x in width],base=base,
            marker=dict(color="#CBD7E7",line=dict(color=color,width=1.3)),name="Programación",legendgroup="plan",showlegend=(phase=="Planificar"),
            orientation="h",width=.70,customdata=details,
            hovertemplate="<b>%{y}</b> %{customdata[0]}<br>Responsable: %{customdata[1]}<br>Estado: %{customdata[2]}<br>Horas previstas: %{customdata[3]}<extra>Programación</extra>"))
        f.add_trace(go.Bar(y=group["ID"],x=[max(0,x*ms_day*float(p)/100) for x,p in zip(width,group["Avance %"])],base=base,
            marker_color=color,name=f"Avance · {phase}",legendgroup="avance",orientation="h",width=.45,
            customdata=[[int(p),str(task)] for p,task in zip(group["Avance %"],group["Actividad programada"])],
            hovertemplate="<b>%{y}</b> %{customdata[1]}<br>Avance registrado: %{customdata[0]}%<extra></extra>"))
    # Actual intervals are explicitly recorded; do not invent real dates.
    actual=rows[rows["Fecha inicio real"].astype(str).ne("") & rows["Fecha fin real"].astype(str).ne("")]
    if not actual.empty:
        starts=[to_editor_date(x) for x in actual["Fecha inicio real"]]
        ends=[to_editor_date(x) for x in actual["Fecha fin real"]]
        f.add_trace(go.Bar(y=actual["ID"],base=[x.isoformat() for x in starts],x=[((y-x).days+1)*ms_day for x,y in zip(starts,ends)],
            orientation="h",width=.16,marker_color="#172B50",name="Fechas reales registradas",legendgroup="real",
            customdata=[[str(a),str(b)] for a,b in zip(actual["Fecha inicio real"],actual["Fecha fin real"])],
            hovertemplate="<b>%{y}</b><br>Inicio real: %{customdata[0]}<br>Fin real: %{customdata[1]}<extra></extra>"))
    f.update_layout(
        title="Gantt interactivo · planificación, avance y ejecución",
        height=max(420, 90+32*len(rows)),
        barmode="overlay",margin=dict(l=12,r=25,t=70,b=28),
        paper_bgcolor="rgba(0,0,0,0)",plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#24446C"),
        legend=dict(orientation="h",y=1.08,font=dict(size=10)),
        xaxis=dict(type="date",tickformat="%d %b",gridcolor="#E6EDF7",title="Calendario de implementación (fechas editables)"),
        yaxis=dict(title="Actividades PHVA",categoryorder="array",categoryarray=labels,autorange="reversed"),
        bargap=.20,
    )
    return f


def initial_events() -> pd.DataFrame:
    return pd.DataFrame(columns=EVENT_COLS)


def initial_evaluations() -> pd.DataFrame:
    return pd.DataFrame(columns=EVAL_COLS)


def official_matrix() -> pd.DataFrame:
    """Copia de los cuatro datos oficiales inmutables para las comparativas T3."""
    result = initial_matrix()
    result["Estado de acción"] = "Pendiente"
    result["Fecha ejecutada"] = ""
    result["Fecha reevaluación"] = ""
    result["Evidencia / observación"] = ""
    result["Origen del registro"] = "Referencia T3"
    return result


def registration_matrix() -> pd.DataFrame:
    """Registro vacío real: no copiar ningún cierre, causa ni valor del caso DEMO."""
    return pd.DataFrame(columns=MATRIX_COLS)


def iso_date(text) -> bool:
    """Fecha en ISO real, con comprobación de calendario."""
    if pd.isna(text) or not str(text).strip():
        return True
    try:
        return date.fromisoformat(str(text).strip()).isoformat() == str(text).strip()
    except (ValueError, TypeError):
        return False


def matrix_warnings(matrix: pd.DataFrame) -> list[str]:
    issues = []
    for name in ("Fecha prevista", "Fecha ejecutada", "Fecha identificación", "Fecha reevaluación"):
        bad=matrix.loc[~matrix[name].map(iso_date), "Código"].astype(str).tolist()
        if bad: issues.append(f"{name}: fecha inválida (AAAA-MM-DD) en {', '.join(bad[:10])}.")
    for _, row in matrix.iterrows():
        if str(row["Estado de acción"]) == "Completada" and not str(row["Fecha ejecutada"]).strip():
            issues.append(f"{row['Código']}: acción completada sin fecha de cierre.")
        if str(row["Origen del registro"]) == "Verificado" and not str(row["Evidencia / observación"]).strip():
            issues.append(f"{row['Código']}: estado verificado sin evidencia o soporte.")
    return issues


def safe_number(x, default=0.0, lo=0, hi=1e12):
    try:
        value = float(x)
        return value if np.isfinite(value) and lo <= value <= hi else default
    except (ValueError, TypeError):
        return default



def risk_level(ipr: float) -> str:
    """Dashboard-only risk bands for the actual five-point CROSLAND scale."""
    value = safe_number(ipr, 0, 0, 125)
    if value < 1:
        return "MÍNIMO"
    for upper, label in RISK_RANGES:
        if value <= upper:
            return label
    return "MUY ALTO"



def risk_frame(frame: pd.DataFrame) -> pd.DataFrame:
    result = frame.copy()
    for col in ("G inicial", "O inicial", "D inicial", "G seguimiento", "O seguimiento", "D seguimiento"):
        result[col] = pd.to_numeric(result[col], errors="coerce").fillna(1).clip(lower=1, upper=5).round().astype(int)
    result["Fallas base"] = pd.to_numeric(result["Fallas base"], errors="coerce").fillna(0).clip(lower=0)
    result["IPR inicial"] = result["G inicial"] * result["O inicial"] * result["D inicial"]
    result["IPR seguimiento"] = result["G seguimiento"] * result["O seguimiento"] * result["D seguimiento"]
    result["Variación IPR"] = result["IPR seguimiento"] - result["IPR inicial"]
    result["Reducción %"] = np.where(result["IPR inicial"] > 0,
                                  (result["IPR inicial"] - result["IPR seguimiento"]) / result["IPR inicial"] * 100, 0).round(1)
    result["Nivel inicial"] = result["IPR inicial"].map(risk_level)
    result["Nivel seguimiento"] = result["IPR seguimiento"].map(risk_level)
    for col in ("G objetivo editable", "O objetivo editable", "D objetivo editable"):
        result[col] = pd.to_numeric(result[col], errors="coerce").fillna(1).clip(1, 5).round().astype(int)
    result["IPR escenario editable"] = result["G objetivo editable"] * result["O objetivo editable"] * result["D objetivo editable"]
    result["Nivel escenario editable"] = result["IPR escenario editable"].map(risk_level)
    result["Reducción escenario editable %"] = np.where(result["IPR inicial"] > 0,
        (result["IPR inicial"]-result["IPR escenario editable"])/result["IPR inicial"] * 100, 0).round(1)
    for dimension, index in (("G TO BE T3", 0), ("O TO BE T3", 1), ("D TO BE T3", 2)):
        result[dimension] = result["Código"].map({k: v[index] for k, v in T3_AMFE.items()})
    result["IPR objetivo T3"] = result["Código"].map({k: int(np.prod(v)) for k, v in T3_AMFE.items()})
    result["Nivel TO BE T3"] = result["IPR objetivo T3"].map(lambda x: risk_level(x) if pd.notna(x) else "SIN PROYECCIÓN")
    result["Reducción TO BE %"] = np.where(result["IPR objetivo T3"].notna() & (result["IPR inicial"] > 0),
                                         ((result["IPR inicial"] - result["IPR objetivo T3"]) / result["IPR inicial"] * 100).round(1),
                                         np.nan)
    return result


def impact_model(prevention_by_cause: dict[str, float], recovery_pct: float) -> dict:
    counts = {"C1": 9.0, "C2": 10.0, "C3": 8.0, "C4": 9.0}
    e = sum(
        counts[k] * (safe_number(prevention_by_cause.get(k, 0), lo=0, hi=100) / 100)
        for k in counts
    ) / PRIORITARIAS["fallas"]
    reduction = safe_number(recovery_pct, lo=0, hi=100) / 100
    f = max(0.0, ASIS["fallas"] - PRIORITARIAS["fallas"] * e)
    h = max(0.0, (ASIS["horas"] - PRIORITARIAS["horas"] * e) * (1 - reduction))
    rate = 100 * h / ASIS["horas_prog"]
    mttr = h / f if f else 0.0
    target_hr_ratio = ((ASIS["horas"] - 0.8 * PRIORITARIAS["horas"]) * 0.38) / ASIS["horas"]
    target_f_ratio = (ASIS["fallas"] - 0.8 * PRIORITARIAS["fallas"]) / ASIS["fallas"]
    target_cost_ratio = T3["costo"] / ASIS["costo"]
    w = (target_cost_ratio - target_f_ratio) / (target_hr_ratio - target_f_ratio)
    cost = max(0.0, ASIS["costo"] * (w * h / ASIS["horas"] + (1 - w) * f / ASIS["fallas"]))
    return {
        "fallas": f,
        "horas": h,
        "inactividad": rate,
        "mttr": mttr,
        "costo": cost,
        "ahorro": ASIS["costo"] - cost,
        "eficacia_media": e * 100,
        "disponibilidad": 100 - rate,
    }


AMFE_WORKSPACE_MODES = ["Demostración", "Registro"]


def _amfe_mode_suffix(mode: str | None = None) -> str:
    selected = mode or st.session_state.get("amfe_mode", "Demostración")
    return "demo" if selected == "Demostración" else "live"


def _amfe_mode_storage_key(name: str, mode: str | None = None) -> str:
    return f"amfe_{_amfe_mode_suffix(mode)}_{name}"


def _amfe_mode_defaults(mode: str) -> dict:
    if mode == "Demostración":
        matrix = initial_matrix()
        plan = initial_plan()
    else:
        # El modo Registro NUNCA hereda causas, acciones, cronogramas ni metas DEMO.
        matrix = registration_matrix()
        plan = pd.DataFrame(columns=PLAN_COLS)
    return {
        "matrix": matrix,
        "plan": plan,
        "events": initial_events(),
        "evaluations": initial_evaluations(),
        "gantt_base": PLAN_BASE,
        "gantt_mode": "Semanas",
        "hours_scheduled": 0.0,
        "recovery_pct": 62,
        "eff_C1": 80,
        "eff_C2": 80,
        "eff_C3": 80,
        "eff_C4": 80,
        "matrix_version": 0,
        "plan_version": 0,
        "events_version": 0,
        "evals_version": 0,
    }


def _amfe_ensure_mode_storage(mode: str) -> None:
    defaults = _amfe_mode_defaults(mode)
    for name, value in defaults.items():
        key = _amfe_mode_storage_key(name, mode)
        if key not in st.session_state:
            st.session_state[key] = value.copy() if isinstance(value, pd.DataFrame) else value


def _amfe_save_current_mode(mode: str) -> None:
    if "amfe_impl_matrix" not in st.session_state:
        return
    mapping = {
        "matrix": "amfe_impl_matrix",
        "plan": "amfe_impl_plan",
        "events": "amfe_impl_events",
        "evaluations": "amfe_impl_evaluations",
        "gantt_base": "amfe_gantt_base",
        "gantt_mode": "amfe_gantt_mode",
        "hours_scheduled": "amfe_hours_scheduled",
        "recovery_pct": "amfe_recovery_pct",
        "eff_C1": "amfe_eff_C1",
        "eff_C2": "amfe_eff_C2",
        "eff_C3": "amfe_eff_C3",
        "eff_C4": "amfe_eff_C4",
        "matrix_version": "amfe_matrix_version",
        "plan_version": "amfe_plan_version",
        "events_version": "amfe_events_version",
        "evals_version": "amfe_evals_version",
    }
    for name, fixed in mapping.items():
        if fixed in st.session_state:
            value = st.session_state[fixed]
            st.session_state[_amfe_mode_storage_key(name, mode)] = value.copy() if isinstance(value, pd.DataFrame) else value


def _amfe_load_mode(mode: str) -> None:
    _amfe_ensure_mode_storage(mode)
    mapping = {
        "matrix": "amfe_impl_matrix",
        "plan": "amfe_impl_plan",
        "events": "amfe_impl_events",
        "evaluations": "amfe_impl_evaluations",
        "gantt_base": "amfe_gantt_base",
        "gantt_mode": "amfe_gantt_mode",
        "hours_scheduled": "amfe_hours_scheduled",
        "recovery_pct": "amfe_recovery_pct",
        "eff_C1": "amfe_eff_C1",
        "eff_C2": "amfe_eff_C2",
        "eff_C3": "amfe_eff_C3",
        "eff_C4": "amfe_eff_C4",
        "matrix_version": "amfe_matrix_version",
        "plan_version": "amfe_plan_version",
        "events_version": "amfe_events_version",
        "evals_version": "amfe_evals_version",
    }
    for name, fixed in mapping.items():
        value = st.session_state[_amfe_mode_storage_key(name, mode)]
        st.session_state[fixed] = value.copy() if isinstance(value, pd.DataFrame) else value


def init_session() -> None:
    st.session_state.setdefault("amfe_mode", "Demostración")
    st.session_state.setdefault("amfe_loaded_mode", None)
    for workspace_mode in AMFE_WORKSPACE_MODES:
        _amfe_ensure_mode_storage(workspace_mode)
    selected_mode = st.session_state.get("amfe_mode", "Demostración")
    loaded_mode = st.session_state.get("amfe_loaded_mode")
    if loaded_mode != selected_mode:
        if loaded_mode in AMFE_WORKSPACE_MODES:
            _amfe_save_current_mode(loaded_mode)
        _amfe_load_mode(selected_mode)
        st.session_state["amfe_loaded_mode"] = selected_mode
    # IMPORTANTE: no reimportar las copias al hacer rerun del editor.
    # Los datos activos se guardan al CAMBIAR de modo, no en cada render.
    # La importación repetida borraba cambios recién capturados y provocaba reruns continuos.
    st.session_state.setdefault("amfe_impl_matrix", initial_matrix())
    st.session_state.setdefault("amfe_impl_plan", initial_plan())
    st.session_state.setdefault("amfe_gantt_base", PLAN_BASE)
    st.session_state.setdefault("amfe_gantt_mode", "Semanas")
    st.session_state["amfe_impl_plan"] = migrate_plan(st.session_state["amfe_impl_plan"], st.session_state["amfe_gantt_base"])

    st.session_state.setdefault("amfe_impl_events", initial_events())
    st.session_state.setdefault("amfe_impl_evaluations", initial_evaluations())
    # Migración suave si se recarga V8.1 y Streamlit conserva la sesión antigua.
    existing = st.session_state["amfe_impl_matrix"]
    if any(col not in existing.columns for col in MATRIX_COLS):
        defaults = initial_matrix().set_index("Código")
        migrated = existing.copy()
        for col in MATRIX_COLS:
            if col not in migrated.columns:
                migrated[col] = migrated["Código"].astype(str).map(defaults[col]).fillna("")
        for j,col in enumerate(("G objetivo editable", "O objetivo editable", "D objetivo editable")):
            fallback = pd.to_numeric(migrated[["G seguimiento", "O seguimiento", "D seguimiento"][j]], errors="coerce").fillna(1)
            migrated[col] = pd.to_numeric(migrated[col], errors="coerce").fillna(fallback).clip(1,5).round().astype(int)
        st.session_state["amfe_impl_matrix"] = migrated[MATRIX_COLS].copy()
    st.session_state.setdefault("amfe_matrix_version", 0)
    st.session_state.setdefault("amfe_plan_version", 0)
    st.session_state.setdefault("amfe_events_version", 0)
    st.session_state.setdefault("amfe_evals_version", 0)
    st.session_state.setdefault("amfe_hours_scheduled", 0.0)
    for k in ("C1", "C2", "C3", "C4"):
        st.session_state.setdefault(f"amfe_eff_{k}", 80)
    st.session_state.setdefault("amfe_recovery_pct", 62)


def refresh_keys():
    for name in ("amfe_matrix_version", "amfe_plan_version", "amfe_events_version", "amfe_evals_version"):
        st.session_state[name] += 1
    if st.session_state.get("amfe_mode") in AMFE_WORKSPACE_MODES:
        _amfe_save_current_mode(st.session_state["amfe_mode"])


def print_css() -> None:
    st.markdown(
        """<style>
        .amfe-head{background:linear-gradient(125deg,#081931,#0E2A55 34%,#1A4E8D 70%,#0D8CAB);color:white;padding:28px 30px;border-radius:22px;
            margin:18px 0 12px;position:relative;overflow:hidden;box-shadow:0 18px 38px rgba(9,39,84,.18)}
        .amfe-head:before{content:'';position:absolute;inset:auto -80px -90px auto;width:220px;height:220px;border-radius:50%;background:rgba(255,255,255,.06)}
        .amfe-head:after{content:'AMFE';position:absolute;right:24px;top:20px;font-size:3.6rem;font-weight:900;opacity:.08;letter-spacing:.12em}
        .amfe-kicker{color:#9BCAF8;font-weight:900;font-size:.68rem;letter-spacing:.19em;text-transform:uppercase}
        .amfe-head h2{color:white!important;font-size:clamp(1.65rem,3vw,2.5rem)!important;margin:8px 0 10px!important}
        .amfe-head p{color:#D9E7FA!important;font-size:.88rem;max-width:760px;line-height:1.7;margin:0!important}
        .amfe-subgrid{display:grid;grid-template-columns:repeat(2,minmax(180px,1fr));gap:10px;margin-top:16px;max-width:650px}
        .amfe-chip{background:rgba(255,255,255,.09);border:1px solid rgba(255,255,255,.12);border-radius:12px;padding:10px 12px;font-size:.8rem;color:#EDF4FF}
        .amfe-chip b{display:block;color:white;font-size:.92rem;margin-bottom:3px}
        .amfe-footnote{background:#EFF5FF;border-left:4px solid #2D6FCD;padding:12px 15px;color:#355277;font-size:.79rem;border-radius:0 10px 10px 0;margin:14px 0 18px}
        .amfe-eyebrow{font-size:.68rem;font-weight:900;letter-spacing:.15em;color:#5779A4;margin:18px 0 8px;text-transform:uppercase}
        .amfe-mini{font-size:.78rem;color:#4F678B;padding:10px 14px;border:1px solid #DBE6F3;border-radius:12px;background:white;min-height:74px}
        .amfe-panel{background:white;border:1px solid #DFE8F5;border-radius:18px;padding:18px 18px 14px;box-shadow:0 10px 22px rgba(16,50,96,.05);margin:8px 0 14px}
        .amfe-panel h4{margin:0 0 10px!important;color:#163A67!important;font-size:1.02rem!important}
        .amfe-panel p{margin:0;color:#506886;font-size:.8rem;line-height:1.6}
        .amfe-badge{display:inline-block;padding:5px 10px;border-radius:999px;font-size:.72rem;font-weight:800;border:1px solid transparent}
        .risk-grid{display:grid;grid-template-columns:repeat(5,minmax(110px,1fr));gap:10px}
        .risk-card{padding:12px;border-radius:16px;border:1px solid #DCE5F1;background:#fff;text-align:center}
        .risk-card b{display:block;font-size:1rem;margin-bottom:4px}
        .risk-card span{font-size:.74rem;color:#516B8D}
        .amfe-legend{display:flex;gap:8px;flex-wrap:wrap;margin-top:8px}
        .amfe-legend span{display:inline-flex;align-items:center;gap:6px;padding:6px 10px;border-radius:999px;font-size:.72rem;border:1px solid #E1E8F2;background:#fff}
        .dot{width:11px;height:11px;border-radius:50%;display:inline-block}
        div[data-testid='stDataEditor']{border:1px solid #E0E8F4;border-radius:13px;overflow:hidden}
        [data-testid='stMetricValue']{font-weight:800}

        /* V7: tabla técnica multisección similar a la plantilla AMFE; alto contraste */
        .amfe-ledger-shell{background:#fff;border:1px solid #DCE5EF;border-radius:17px;box-shadow:0 14px 30px rgba(14,42,78,.07);overflow:hidden;margin:10px 0 16px}
        .amfe-ledger-scroll{overflow-x:auto;max-height:590px;overflow-y:auto;scrollbar-color:#9CB5D0 #EEF2F8}
        .amfe-ledger{border-collapse:separate;border-spacing:0;min-width:1810px;width:100%;table-layout:fixed;font-family:Inter,Arial,sans-serif;font-size:12px;line-height:1.5;color:#132B4C}
        .amfe-ledger th,.amfe-ledger td{padding:12px 10px;border-right:1px solid #DCE5F0;border-bottom:1px solid #E5EBF3;vertical-align:top;word-break:normal;overflow-wrap:anywhere}
        .amfe-ledger thead tr:first-child th{position:sticky;top:0;z-index:3;text-align:center;text-transform:uppercase;letter-spacing:.055em;font-size:10px;font-weight:900;height:42px}
        .amfe-ledger thead tr:nth-child(2) th{position:sticky;top:42px;z-index:3;text-align:center;font-size:11px;font-weight:750;background:#E7EDF6;color:#1B365B;line-height:1.3;min-height:50px}
        .amfe-ledger thead .g-process{background:#F8C43A!important;color:#3F2F08!important}
        .amfe-ledger thead .g-fail{background:#86C84C!important;color:#1E3D12!important}
        .amfe-ledger thead .g-control{background:#33B5D8!important;color:#07384E!important}
        .amfe-ledger thead .g-initial{background:#FFE06C!important;color:#4B370A!important}
        .amfe-ledger thead .g-action{background:#C8D1DC!important;color:#22364C!important}
        .amfe-ledger thead .g-final{background:#4778C0!important;color:#fff!important}
        .amfe-ledger thead tr:nth-child(2) th:nth-child(-n+2){background:#FFF3CC!important;color:#63450E!important}
        .amfe-ledger thead tr:nth-child(2) th:nth-child(n+3):nth-child(-n+5){background:#E3F5D7!important;color:#245C29!important}
        .amfe-ledger thead tr:nth-child(2) th:nth-child(6){background:#D8F4FB!important;color:#095971!important}
        .amfe-ledger thead tr:nth-child(2) th:nth-child(n+7):nth-child(-n+11){background:#FFF1B8!important;color:#694800!important}
        .amfe-ledger thead tr:nth-child(2) th:nth-child(n+12):nth-child(-n+13){background:#E9EDF2!important;color:#42566B!important}
        .amfe-ledger thead tr:nth-child(2) th:nth-child(n+14){background:#DCE9FC!important;color:#194577!important}
        .amfe-ledger tbody tr:nth-child(even) td{background:#F6F9FD}
        .amfe-ledger tbody tr:hover td:not(.amfe-risk-td){background:#EDF4FC}
        .amfe-ledger .amfe-risk-td{background:var(--risk-bg)!important;color:var(--risk-fg)!important;font-weight:800;text-align:center}
        .amfe-ledger .amfe-risk-td .risk-label{padding:4px 8px;border-radius:6px;border:1px solid var(--risk-fg);display:inline-block;white-space:nowrap;letter-spacing:.02em;font-size:11px}
        .amfe-ledger .amfe-number{text-align:center;font-variant-numeric:tabular-nums;font-weight:750}
        .amfe-ledger .amfe-code{color:#0A4FA7;font-weight:900}
        .amfe-ledger .amfe-action-cell strong{display:block;margin-bottom:5px;color:#123D70}
        .amfe-ledger .muted-cell{font-size:11px;color:#607894}
        .amfe-ledger-caption{padding:11px 15px;border-top:1px solid #E7ECF4;color:#536B88;font-size:12px}
        .amfe-sec-title{font-weight:900;font-size:1rem;color:#143760;margin-top:12px;margin-bottom:5px}
        .amfe-info-row{display:grid;grid-template-columns:repeat(3,minmax(170px,1fr));gap:10px;margin:12px 0 16px}
        .amfe-info-cell{border:1px solid #DBE5F2;background:#fff;padding:14px 15px;border-radius:14px;box-shadow:0 6px 16px rgba(14,42,78,.03)}
        .amfe-info-cell strong{font-size:13px;color:#0C315E;display:block;margin-bottom:6px}
        .amfe-info-cell span{color:#627B98;font-size:12px;line-height:1.5}
        @media(max-width:820px){.amfe-info-row{grid-template-columns:1fr}.risk-grid{grid-template-columns:repeat(2,minmax(130px,1fr))}.amfe-subgrid{grid-template-columns:1fr}}

        /* V8: clearly distinct historical and simulated sections */
        .amfe-two-states{display:grid;grid-template-columns:minmax(0,1fr) 48px minmax(0,1fr);gap:10px;align-items:stretch;margin:17px 0 21px}
        .amfe-state{padding:19px 21px;border-radius:16px;border:1px solid #D9E5F2;box-shadow:0 8px 20px rgba(16,43,84,.04)}
        .amfe-state span{font-size:10px;letter-spacing:.13em;font-weight:850;display:block;margin-bottom:8px}
        .amfe-state strong{font-size:24px;display:block;letter-spacing:-.02em}
        .amfe-state p{font-size:12px;margin:5px 0 0;line-height:1.6}
        .amfe-state-before{background:#FFF8E7;color:#795015;border-top:4px solid #EB9D2D}
        .amfe-state-after{background:#EAF9F2;color:#0A6A51;border-top:4px solid #17A47E}
        .amfe-center-arrow{display:grid;place-items:center;font-size:32px;color:#277DB1;font-weight:800}
        .amfe-compare-table-wrap{overflow-x:auto;border-radius:14px;border:1px solid #D8E3F2;margin:10px 0 19px;box-shadow:0 10px 25px rgba(18,52,92,.07)}
        .amfe-compare-table{width:100%;border-collapse:collapse;font-size:12px;color:#244263;min-width:720px}
        .amfe-compare-table th{background:#E8EEF6;font-size:11px;color:#183B64;padding:14px 12px;text-align:center;border-right:1px solid #DCE4F0}
        .amfe-compare-table th:first-child{text-align:left}
        .amfe-compare-table th.compare-before{background:#FFD480;color:#654411}
        .amfe-compare-table th.compare-after{background:#6DB8D3;color:#09384B}
        .amfe-compare-table td{padding:12px;border-top:1px solid #DFE8F2;border-right:1px solid #E4EAF3;text-align:center}
        .amfe-compare-table td:first-child{text-align:left;min-width:210px}
        .amfe-compare-table tr:nth-child(even) td:first-child{background:#F8FAFD}
        .amfe-compare-table td strong{display:block;font-size:17px}
        .amfe-compare-table td small{display:block;font-size:10px;font-weight:800;margin-top:2px}
        .amfe-digit{font-weight:850;letter-spacing:.025em;font-variant-numeric:tabular-nums}
        .amfe-reduction{color:#078565!important;font-weight:900;font-size:17px}
        .amfe-improve{color:#0A8C69;margin-top:5px;font-weight:950;font-size:11px}
        .amfe-progress-panel{background:#fff;border:1px solid #DAE6F4;border-radius:16px;padding:16px 18px;margin-top:8px;box-shadow:0 8px 20px rgba(14,43,83,.04)}
        .amfe-progress-title{color:#193D68;font-size:13px;font-weight:900;margin-bottom:18px}
        .amfe-progress-row{margin-bottom:17px}
        .amfe-progress-top{display:flex;justify-content:space-between;color:#1D3E62;font-size:12px;margin-bottom:7px}
        .amfe-progress-top span{color:#0A9672;font-weight:800}
        .amfe-track{height:9px;border-radius:10px;background:#F2D29D;overflow:hidden}
        .amfe-track i{display:block;height:100%;border-radius:10px;background:#1CA583}
        .amfe-progress-values{display:flex;justify-content:space-between;gap:10px;font-size:10px;margin-top:6px;color:#7285A1}
        .amfe-progress-values b{color:#0B7659}
        @media(max-width:720px){.amfe-two-states{grid-template-columns:1fr}.amfe-center-arrow{transform:rotate(90deg);font-size:24px}}
        </style>""",
        unsafe_allow_html=True,
    )



def criteria_catalog() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    # Las escalas G/O/D son las utilizadas en la Tabla 10, p.43, FINAL CAPSTONE.
    sev = pd.DataFrame([
        (1, "Menor de S/ 500", "Impacto económico acumulado"),
        (2, "S/ 500–999", "Impacto económico acumulado"),
        (3, "S/ 1 000–1 999", "Impacto económico acumulado"),
        (4, "S/ 2 000–3 999", "Impacto económico acumulado"),
        (5, "S/ 4 000 o más", "Impacto económico acumulado"),
    ], columns=["G", "Impacto económico de la causa", "Criterio del diagnóstico"])
    occ = pd.DataFrame([
        (1, "1 evento anual", "Muy baja"),
        (2, "2 eventos anuales", "Baja"),
        (3, "3 eventos anuales", "Moderada"),
        (4, "4–5 eventos anuales", "Alta"),
        (5, "6 o más eventos anuales", "Muy alta"),
    ], columns=["O", "Frecuencia registrada", "Interpretación"])
    det = pd.DataFrame([
        (1, "Se detecta antes de afectar la operación", "Detección más favorable"),
        (2, "Alta probabilidad de detección previa", "Alta detección"),
        (3, "Se detecta durante inspección u operación", "Detección intermedia"),
        (4, "Aparece generalmente después de perder desempeño", "Detección tardía"),
        (5, "Difícil de detectar antes de la parada", "Detección menos favorable"),
    ], columns=["D", "Capacidad de detección", "Interpretación"])
    ranges = pd.DataFrame([
        ("1–9", "MÍNIMO"), ("10–24", "BAJO"), ("25–49", "MEDIO"),
        ("50–99", "ALTO"), ("100–125", "MUY ALTO"),
    ], columns=["Rango IPR (1–125)", "Categoría visual del tablero"])
    return sev, occ, det, ranges


def status_color(status: str) -> str:
    return {
        "Pendiente": "#B97600",
        "En proceso": "#0E6FB8",
        "Completada": "#117A43",
        "Bloqueada": "#B11F3A",
    }.get(status, "#5B6E88")


def badge_html(label: str, bg: str, fg: str) -> str:
    return f"<span class='amfe-badge' style='background:{bg};color:{fg};border-color:{fg}22'>{label}</span>"


def render_visual_strip() -> None:
    img1, img2 = asset_path("moto_banner.jpg"), asset_path("assembly_line.svg")
    c1, c2 = st.columns([1.3, 1])
    with c1:
        st.markdown("<div class='amfe-panel'><h4>Referente operacional</h4><p>El módulo conserva el enfoque del problema P1: equipos críticos de ensamblaje, confiabilidad del sistema neumático y control preventivo de fallas.</p></div>", unsafe_allow_html=True)
        if img1:
            st.image(img1, caption="Contexto visual del sistema CROSLAND")
    with c2:
        st.markdown("<div class='amfe-panel'><h4>Uso práctico del módulo</h4><p>Registra valoraciones G-O-D, asigna responsables, controla el estado de cada acción PHVA y revisa cómo los cambios modifican el IPR y el resumen gráfico.</p></div>", unsafe_allow_html=True)
        if img2:
            st.image(img2, caption="Referencia del flujo de operación")


def _safe_cell(value, limit=180) -> str:
    if pd.isna(value) if not isinstance(value, (list,dict)) else False:
        return "—"
    v = str(value).strip()
    return html_escape(v[:limit]) if v else "—"



def render_master_amfe_table(r: pd.DataFrame, mode: str = "escenario") -> None:
    """Planilla de trabajo editable o referencia oficial (según ``mode``)."""
    cols = [72,160,205,205,215,180,48,48,48,65,110,220,120,48,48,48,80,125]
    heads = ["ID", "Estación / proceso", "Modo de falla", "Efecto potencial", "Causa raíz", "Control AS IS",
             "G", "O", "D", "IPR", "Riesgo", "Acción preventiva TO BE", "Responsable / estado",
             "G", "O", "D", "IPR", "Mejora / riesgo"]
    target_mode = mode == "escenario"
    suffix = " · ESCENARIO EDITABLE" if target_mode else " · TO BE T3 FIJO"
    groups = [("PROCESO / COMPONENTE",2,"g-process"),("FALLOS POTENCIALES",3,"g-fail"),
              ("CONTROL AS IS",1,"g-control"),("EVALUACIÓN INICIAL · "+("AS IS EDITABLE" if target_mode else "AS IS 2025"),5,"g-initial"),
              ("PLAN DE ACCIÓN PREVISTO",2,"g-action"),("EVALUACIÓN FINAL"+suffix,5,"g-final")]
    html = ["<div class='amfe-ledger-shell'><div class='amfe-ledger-scroll'>", "<table class='amfe-ledger'>",
            "<colgroup>"+"".join(f"<col style='width:{v}px'>" for v in cols)+"</colgroup>","<thead><tr>"]
    for label,span,cl in groups:
        html.append(f"<th colspan='{span}' class='{cl}'>{label}</th>")
    html.append("</tr><tr>")
    for label in heads:
        html.append(f"<th>{label}</th>")
    html.append("</tr></thead><tbody>")
    for _, row in r.iterrows():
        li = str(row["Nivel inicial"])
        fi = str(row["Nivel escenario editable"] if target_mode else row["Nivel TO BE T3"])
        bgi, fgi = RISK_LEVEL_COLORS.get(li,"#F6F8FC"), RISK_TEXT_COLORS.get(li,"#123D67")
        bgf, fgf = RISK_LEVEL_COLORS.get(fi,"#F6F8FC"), RISK_TEXT_COLORS.get(fi,"#123D67")
        status = str(row.get("Estado de acción","Pendiente"))
        stc = status_color(status)
        found = target_mode or pd.notna(row["IPR objetivo T3"])
        end_cols = ["G objetivo editable", "O objetivo editable", "D objetivo editable"] if target_mode else ["G TO BE T3", "O TO BE T3", "D TO BE T3"]
        end_vals = [int(row[col]) for col in end_cols] if found else ["—"] * 3
        last_ipr = int(row["IPR escenario editable"] if target_mode else row["IPR objetivo T3"]) if found else "—"
        reduction_col = "Reducción escenario editable %" if target_mode else "Reducción TO BE %"
        change = f"<div class='amfe-improve'>↓ {float(row[reduction_col]):.0f}% IPR</div>" if found else "<div class='muted-cell'>Aún sin escenario T3</div>"
        fields = [
            f"<td><span class='amfe-code'>{_safe_cell(row['Código'],20)}</span></td>",
            f"<td>{_safe_cell(row.get('Proceso / estación',''),90)}<div class='muted-cell'>{_safe_cell(row['Equipo asociado'],75)}</div></td>",
            f"<td>{_safe_cell(row.get('Modo de falla potencial',''),120)}</td>",
            f"<td>{_safe_cell(row.get('Efecto potencial',''),140)}</td>",
            f"<td>{_safe_cell(row['Modo de falla / causa raíz'],140)}</td>",
            f"<td>{_safe_cell(row.get('Control actual',''),130)}</td>",
            *[f"<td class='amfe-number'>{int(row[c])}</td>" for c in ['G inicial','O inicial','D inicial']],
            f"<td class='amfe-risk-td' style='--risk-bg:{bgi};--risk-fg:{fgi}'>{int(row['IPR inicial'])}</td>",
            f"<td class='amfe-risk-td' style='--risk-bg:{bgi};--risk-fg:{fgi}'><span class='risk-label'>{_safe_cell(li,20)}</span></td>",
            f"<td class='amfe-action-cell'><strong>{_safe_cell(row.get('Acción preventiva propuesta',''),170)}</strong>"
            f"<div class='muted-cell'>Plan: {_safe_cell(row.get('Fecha prevista',''),20)} · Cierre: {_safe_cell(row.get('Fecha ejecutada',''),20)}</div></td>",
            f"<td>{_safe_cell(row['Responsable'],90)}<div style='color:{stc};font-weight:900;padding-top:7px'>● {_safe_cell(status,24)}</div><div class='muted-cell'> {_safe_cell(row.get('Origen del registro',''),28)}</div></td>",
            *[f"<td class='amfe-number'>{val}</td>" for val in end_vals],
            f"<td class='amfe-risk-td' style='--risk-bg:{bgf};--risk-fg:{fgf}'>{last_ipr}</td>",
            f"<td class='amfe-risk-td' style='--risk-bg:{bgf};--risk-fg:{fgf}'><span class='risk-label'>{_safe_cell(fi,20)}</span>{change}</td>"
        ]
        html.append("<tr>" + "".join(fields) + "</tr>")
    html.extend(["</tbody></table></div>",
      "<div class='amfe-ledger-caption'><b>Nota:</b> "+(
      ("Matriz de trabajo editable. Los resultados de referencia del T3 son independientes. " if st.session_state.get('amfe_mode') == 'Registro' else "Matriz de trabajo editable con fechas demostrativas, no cierres reales. El TO BE puede modificarse; los valores oficiales permanecen en la comparativa. ") if target_mode else
      "Matriz oficial de referencia: Tabla 38 del FINAL CAPSTONE. AS IS = diagnóstico 2025 y TO BE = simulación, no medición observada. ")+
      "Los colores son rangos internos ilustrativos para IPR de 1–125, no límites normativos de la IEC 60812.</div></div>"])
    st.markdown("".join(html), unsafe_allow_html=True)


def risk_donut(r: pd.DataFrame) -> None:
    counts=r['Nivel seguimiento'].value_counts().reindex(list(RISK_LEVEL_COLORS),fill_value=0)
    nonzero=counts[counts>0]
    if nonzero.empty:
        st.info('Todavía no hay riesgos registrados.'); return
    f=go.Figure(go.Pie(labels=nonzero.index.tolist(),values=nonzero.values.tolist(),hole=.72,
           sort=False,direction='clockwise',marker=dict(colors=[RISK_TEXT_COLORS[x] for x in nonzero.index],line=dict(color='#fff',width=3)),
           textinfo='none',hovertemplate='%{label}: %{value} modo(s) · %{percent}<extra></extra>'))
    f.update_layout(title=dict(text='Mapa de criticidad · seguimiento',x=.02,font=dict(size=14,color='#143760')),
         annotations=[dict(text=f'<b>{int(counts.sum())}</b><br>modos',x=.44,y=.49,showarrow=False,font=dict(size=19,color='#16375F'))],
         legend=dict(orientation='v',x=1.0,y=.66,xanchor='left',font=dict(size=11)),
         margin=dict(l=12,r=95,t=62,b=18),height=340,showlegend=True,
         paper_bgcolor='rgba(0,0,0,0)',font=dict(color='#203D65'))
    st.plotly_chart(f,width='stretch',config={'displayModeBar':False}, key="amfe_impl_risk_donut_564")



def _empty_amfe_record_table() -> None:
    """La estructura existe y es visible aunque no haya ninguna causa registrada."""
    labels = [
        ('Código','CÓDIGO'),('Proceso / estación','PROCESO / ÁREA'),
        ('Modo de falla / causa raíz','MODO DE FALLA / CAUSA'),
        ('Control actual','CONTROL ACTUAL'),('G inicial','G'),('O inicial','O'),
        ('D inicial','D'),('IPR inicial','IPR AS IS'),
        ('G seguimiento','G'),('O seguimiento','O'),('D seguimiento','D'),
        ('IPR seguimiento','IPR FINAL'),('Responsable','RESPONSABLE'),
        ('Estado de acción','ESTADO'),('Evidencia / observación','EVIDENCIA')]
    header = ''.join(f'<th>{html_escape(label)}</th>' for _,label in labels)
    st.markdown(
        "<div class='amfe-compare-table-wrap amfe-empty-matrix'><table class='amfe-compare-table'>"
        f"<thead><tr>{header}</tr></thead><tbody>"
        "<tr><td colspan='15'><div class='amfe-empty-grid'><b>Sin registros de AMFE</b>"
        "<span>Agrega una causa para activar el cálculo G × O × D y el seguimiento por responsable y fecha.</span>"
        "</div></td></tr></tbody></table></div>",unsafe_allow_html=True)


def registration_comparison_section(view: str = "comparativa") -> None:
    """AS IS / TO BE de Registro: nada procedente de las tablas oficiales del T3."""
    st.markdown("<div class='amfe-eyebrow'>01 · CENTRO DE COMPARACIÓN / SOLO REGISTROS</div>",unsafe_allow_html=True)
    st.markdown('### AS IS registrado ↔ reevaluación TO BE')
    st.caption('Las columnas y las gráficas se actualizan desde la matriz editable de Registro. No se muestran cifras de referencia ni resultados de la simulación T3.')
    raw=st.session_state['amfe_impl_matrix']
    if raw.empty:
        cols=st.columns(4)
        for col,name in zip(cols,['Causas documentadas','IPR AS IS','IPR reevaluado','Reducción del riesgo']):col.metric(name,'—' if name!='Causas documentadas' else '0')
        st.markdown('#### Matriz comparativa · preparada para nuevos registros')
        _empty_amfe_record_table()
        st.info('**Sin mediciones registradas.** No se calculan índices ni porcentajes hasta ingresar datos. La ficha que registres aparecerá automáticamente en este resumen, la matriz y el simulador.')
        _amfe_empty_editable_grid('comparativa')
        with st.expander('Alternativa · formulario de alta individual',expanded=False):
            _register_first_amfe_cause('comparativa')
        return
    frame=risk_frame(raw)
    initial=int(frame['IPR inicial'].sum()); follow=int(frame['IPR seguimiento'].sum()); n=len(frame)
    pct=(initial-follow)/initial*100 if initial else 0.
    cards=st.columns(4)
    cards[0].metric('Causas registradas',n)
    cards[1].metric('IPR AS IS · registrado',initial)
    cards[2].metric('IPR reevaluado · registrado',follow,delta=f'{follow-initial:+}',delta_color='inverse')
    cards[3].metric('Variación de IPR',f'{pct:+.1f} %')
    st.markdown('#### Matriz de evaluación · edición directa en Registro')
    fields=['Código','Proceso / estación','Modo de falla / causa raíz',
            'G inicial','O inicial','D inicial','G seguimiento','O seguimiento','D seguimiento',
            'Responsable','Estado de acción','Fecha reevaluación','Evidencia / observación']
    display=raw[fields].copy()
    config={
       **{key:st.column_config.NumberColumn(key,required=True,min_value=1,max_value=5,step=1) for key in
           ['G inicial','O inicial','D inicial','G seguimiento','O seguimiento','D seguimiento']},
       'Estado de acción':st.column_config.SelectboxColumn('Estado',options=STATUSES),
       'Modo de falla / causa raíz':st.column_config.TextColumn('Causa raíz',width='large'),
       'Evidencia / observación':st.column_config.TextColumn('Evidencia',width='large'),
    }
    result=st.data_editor(display,hide_index=True,width='stretch',height=300,
       num_rows='fixed',disabled=['Código'],column_config=config,
       key=f'amfe_record_compare_{_amfe_mode_suffix()}_{st.session_state["amfe_matrix_version"]}_{view}')
    if not result.equals(display):
        next_frame=raw.copy()
        for key in fields:
            if key=='Código':continue
            next_frame[key]=result[key].values
        for key in ['G inicial','O inicial','D inicial','G seguimiento','O seguimiento','D seguimiento']:
            next_frame[key]=pd.to_numeric(next_frame[key],errors='coerce').fillna(raw[key]).clip(1,5).round().astype(int)
        st.session_state['amfe_impl_matrix']=next_frame[MATRIX_COLS]
        st.session_state['amfe_matrix_version']+=1
        st.rerun()
    a,b=st.columns([1.1,0.9])
    with a:
        fig=go.Figure()
        fig.add_trace(go.Bar(x=frame['Código'],y=frame['IPR inicial'],name='Evaluación inicial',marker_color='#E6A337'))
        fig.add_trace(go.Bar(x=frame['Código'],y=frame['IPR seguimiento'],name='Reevaluación registrada',marker_color='#0EA784'))
        fig.update_layout(barmode='group',height=290,margin=dict(l=5,r=8,t=30,b=18),legend=dict(orientation='h',y=1.18),
              title='IPR por causa documentada',font=dict(color='#183B66'),
              paper_bgcolor='rgba(0,0,0,0)',plot_bgcolor='rgba(0,0,0,0)')
        st.plotly_chart(fig,width='stretch',config={'displayModeBar':False},key=f'amfe_registration_comparison_{view}')
    with b:
        st.markdown('<div class="amfe-panel"><h4>Interpretación</h4><p>El IPR se calcula automáticamente como G × O × D. La variación solo compara valoraciones introducidas por el usuario, no certifica reducción de fallas ni verifica por sí sola la ejecución de acciones.</p></div>',unsafe_allow_html=True)
        verified=int((raw['Origen del registro'].astype(str)=='Verificado').sum())
        st.metric('Evaluaciones verificadas',verified)
    st.caption('Puedes editar estos valores aquí o utilizar «Ficha y matriz AMFE» para registrar controles, acciones, fechas y observaciones más detalladas.')


def comparison_section(view: str = "comparativa"):
    """Demostración conserva el T3. Registro usa solo la evaluación ingresada."""
    if st.session_state.get('amfe_mode') == 'Registro':
        return registration_comparison_section(view=view)
    st.markdown("<div class='amfe-eyebrow'>00 · COMPARACIÓN OFICIAL DEL PROYECTO</div>", unsafe_allow_html=True)
    st.markdown("### Evaluación inicial AS IS 2025 → Evaluación final TO BE simulado 2026")
    st.caption("Mismo escenario del T3; no se modifica al cargar Excel o editar el seguimiento. La evaluación final corresponde a la simulación en Python, no a una intervención verificada en planta.")
    reduction_hours = 100*(ASIS['horas']-T3['horas'])/ASIS['horas']
    c1,c2,c3,c4=st.columns(4)
    c1.metric("Inactividad · AS IS",f"{ASIS['inactividad']:.2f} %")
    c2.metric("Inactividad · TO BE",f"{T3['inactividad']:.2f} %",delta=f"{T3['inactividad']-ASIS['inactividad']:+.2f} pp",delta_color='inverse')
    c3.metric("Reducción de horas",f"{reduction_hours:.2f} %")
    c4.metric("Ahorro bruto proyectado",f"S/ {ASIS['costo']-T3['costo']:,.2f}")
    st.markdown("<div class='amfe-two-states'>"
      "<div class='amfe-state amfe-state-before'><span>ANTES · DIAGNÓSTICO 2025</span><strong>AS IS</strong><p>60 fallas · 216,25 h inactivas · G/O/D inicial</p></div>"
      "<div class='amfe-center-arrow'>→</div>"
      "<div class='amfe-state amfe-state-after'><span>DESPUÉS · ESCENARIO PROYECTADO 2026</span><strong>TO BE simulado</strong><p>31,20 fallas · 43,80 h inactivas · controles AMFE previstos</p></div>"
      "</div>",unsafe_allow_html=True)

    r=risk_frame(official_matrix())
    report=r[r['Código'].isin(T3_AMFE)].copy().sort_values('Código')
    st.markdown("#### Tabla 38 · Evolución del IPR por causa priorizada")
    rows=[]
    for _,row in report.iterrows():
        initial=int(row['IPR inicial']); final=int(row['IPR objetivo T3'])
        lv0=str(row['Nivel inicial']);lv1=str(row['Nivel TO BE T3'])
        color0=RISK_TEXT_COLORS[lv0];bg0=RISK_LEVEL_COLORS[lv0]
        color1=RISK_TEXT_COLORS[lv1];bg1=RISK_LEVEL_COLORS[lv1]
        rows.append("<tr>"
            f"<td><b>{_safe_cell(row['Código'],3)}</b><div class='muted-cell'>{_safe_cell(row['Modo de falla / causa raíz'],100)}</div></td>"
            f"<td><div class='amfe-digit'> {int(row['G inicial'])} / {int(row['O inicial'])} / {int(row['D inicial'])}</div></td>"
            f"<td style='background:{bg0};color:{color0}'><strong>{initial}</strong><small>{lv0}</small></td>"
            f"<td><div class='amfe-digit'>{int(row['G TO BE T3'])} / {int(row['O TO BE T3'])} / {int(row['D TO BE T3'])}</div></td>"
            f"<td style='background:{bg1};color:{color1}'><strong>{final}</strong><small>{lv1}</small></td>"
            f"<td class='amfe-reduction'>↓ {float(row['Reducción TO BE %']):.0f}%</td>"
            "</tr>")
    st.markdown("<div class='amfe-compare-table-wrap'><table class='amfe-compare-table'>"
        "<thead><tr><th>Causa raíz del P1</th><th class='compare-before'>G/O/D AS IS</th>"
        "<th class='compare-before'>IPR inicial</th><th class='compare-after'>G/O/D TO BE</th>"
        "<th class='compare-after'>IPR final simulado</th><th>Mejora</th></tr></thead><tbody>"
        +"".join(rows)+"</tbody></table></div>",unsafe_allow_html=True)
    st.caption("Tabla 38, página 98 del informe. En las cuatro causas se conserva la gravedad del AS IS y se proyecta O = 2 y D = 2. La reducción del IPR no es equivalente a reducir el número de fallas en ese mismo porcentaje.")

    left,right=st.columns([1.02,1])
    with left:
        fig=go.Figure()
        fig.add_trace(go.Bar(x=report['Código'],y=report['IPR inicial'],name='IPR AS IS 2025',marker_color='#F0A844',text=report['IPR inicial'],textposition='outside'))
        fig.add_trace(go.Bar(x=report['Código'],y=report['IPR objetivo T3'],name='IPR TO BE simulado',marker_color='#139B81',text=report['IPR objetivo T3'].astype(int),textposition='outside'))
        fig.update_layout(barmode='group',height=330,margin=dict(l=6,r=8,t=42,b=15),title=dict(text='Riesgo por causa · antes y después',font=dict(size=14,color='#183B66')),legend=dict(orientation='h',y=1.17),yaxis=dict(title='IPR (escala 1–125)',range=[0,145],gridcolor='#E3EBF5'),paper_bgcolor='rgba(0,0,0,0)',plot_bgcolor='rgba(0,0,0,0)',font=dict(color='#28466B'))
        st.plotly_chart(fig,width='stretch',config={'displayModeBar':False}, key=f"amfe_comparison_ipr_{view}")
    with right:
        items=[("Fallas/año",ASIS['fallas'],T3['fallas'],"fallas"),
               ("Horas inactivas",ASIS['horas'],T3['horas'],"h"),
               ("MTTR",ASIS['mttr'],T3['mttr'],"h/falla"),
               ("Costo anual",ASIS['costo'],T3['costo'],"S/")]
        blocks=[]
        for title,a,b,unit in items:
            pct=(a-b)/a*100 if a else 0
            blocks.append(f"<div class='amfe-progress-row'><div class='amfe-progress-top'><strong>{title}</strong><span>↓ {pct:.1f}%</span></div>"
                         f"<div class='amfe-track'><i style='width:{max(0,min(100,b/a*100 if a else 0)):.1f}%'></i></div>"
                         f"<div class='amfe-progress-values'>AS IS: {a:,.2f} {unit}<b>TO BE: {b:,.2f} {unit}</b></div></div>")
        st.markdown("<div class='amfe-progress-panel'><div class='amfe-progress-title'>Impacto operativo proyectado · Tabla 36</div>"+"".join(blocks)+"</div>",unsafe_allow_html=True)
    st.info("**Cómo se obtiene la mejora:** el AMFE prioriza cuatro causas; el PHVA contempla mantenimiento preventivo, monitoreo neumático, reemplazo de mangueras y rutinas de inspección. Python evaluó el escenario objetivo de 10 000 iteraciones del informe, obteniendo la proyección TO BE. La app presenta esos resultados sin recalcular ni sustituir la simulación original.")


def executive_section():
    if st.session_state.get('amfe_mode')=='Demostración':
        comparison_section(view="resumen")
    else:
        st.info('**Registro operativo:** este resumen y la comparativa utilizan únicamente las causas y actividades documentadas aquí. Las referencias históricas del T3 se encuentran en Demostración, sin mezclarse con el registro.')
    st.divider()
    st.markdown("<div class='amfe-eyebrow'>00 · RESUMEN EJECUTIVO</div>", unsafe_allow_html=True)
    st.markdown("### Seguimiento editable · no sustituye el TO BE")
    r = risk_frame(st.session_state["amfe_impl_matrix"])
    plan = st.session_state["amfe_impl_plan"]
    events = st.session_state["amfe_impl_events"]

    initial_total = int(r["IPR inicial"].sum())
    follow_total = int(r["IPR seguimiento"].sum())
    reduction_pct = 0 if initial_total == 0 else round((initial_total - follow_total) / initial_total * 100, 1)
    completed = int((plan["Estado"] == "Completada").sum())
    progress_pct = round(100 * completed / len(plan), 1) if len(plan) else 0
    event_hours = float(pd.to_numeric(events["Horas inactivas"], errors="coerce").fillna(0).sum()) if not events.empty else 0.0

    cards = st.columns(5)
    cards[0].metric("IPR inicial total", f"{initial_total}" if len(r) else "—")
    cards[1].metric("IPR editable · sin validar", f"{follow_total}" if len(r) else "—", delta=f"{follow_total-initial_total:+d}" if len(r) else None, delta_color="inverse")
    cards[2].metric("Variación editable IPR", f"{reduction_pct:.1f} %" if len(r) else "—")
    cards[3].metric("Avance PHVA", f"{progress_pct:.1f} %", delta=f"{completed}/{len(plan)} actividades")
    cards[4].metric("Horas registradas", f"{event_hours:.2f} h", delta=f"{len(events)} evento(s)")

    if st.session_state.get('amfe_mode')=='Registro' and r.empty and plan.empty and events.empty:
        st.markdown('#### Matriz del proyecto · aún sin registros')
        _empty_amfe_record_table()
        st.info('Este tablero se activa al documentar causas y acciones. No se muestran resultados de la simulación en Registro.')
        return

    left, right = st.columns([1.15, 1])
    with left:
        counts_initial = r["Nivel inicial"].value_counts().reindex(list(RISK_LEVEL_COLORS.keys()), fill_value=0)
        counts_follow = r["Nivel seguimiento"].value_counts().reindex(list(RISK_LEVEL_COLORS.keys()), fill_value=0)
        fig = go.Figure()
        fig.add_trace(go.Bar(x=counts_initial.index, y=counts_initial.values, name="Inicial", marker_color="#A9BAD4"))
        fig.add_trace(go.Bar(x=counts_follow.index, y=counts_follow.values, name="Seguimiento", marker_color="#F32948"))
        fig.update_layout(
            height=300,
            barmode="group",
            margin=dict(l=8, r=8, t=30, b=15),
            title="Distribución por nivel de riesgo",
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font=dict(color="#24446C"),
        )
        st.plotly_chart(fig, width="stretch", config={"displayModeBar": False}, key="amfe_impl_executive_section_670")
    with right:
        if plan.empty:
            st.markdown('<div class="amfe-panel" style="min-height:275px"><h4>Plan de acción PHVA</h4><p>Todavía no hay actividades registradas. Al añadir tareas en Implementación PHVA aparecerá automáticamente el estado de ejecución.</p></div>',unsafe_allow_html=True)
        else:
            status = plan["Estado"].value_counts().reindex(STATUSES, fill_value=0)
            donut = go.Figure(go.Pie(labels=status.index, values=status.values, hole=0.60,
                                     marker=dict(colors=["#FFBF47", "#19A0E1", "#17A26B", "#D94B6B"])))
            donut.update_layout(height=300, margin=dict(l=8,r=8,t=30,b=10),
                title="Estado del plan de acción",paper_bgcolor="rgba(0,0,0,0)",
                font=dict(color="#24446C"),showlegend=True)
            st.plotly_chart(donut, width="stretch", config={"displayModeBar": False}, key="amfe_impl_executive_section_683")

    st.markdown("<div class='risk-grid'>" + "".join(
        [
            f"<div class='risk-card' style='background:{RISK_LEVEL_COLORS[level]};border-color:{RISK_TEXT_COLORS[level]}33'>"
            f"<b style='color:{RISK_TEXT_COLORS[level]}'>{level}</b><span>{int(r['Nivel seguimiento'].eq(level).sum())} modo(s)</span></div>"
            for level in RISK_LEVEL_COLORS
        ]
    ) + "</div>", unsafe_allow_html=True)

    st.markdown(
        "<div class='amfe-footnote'><b>Lectura del módulo:</b> el resumen distingue tres capas: "
        "(1) registros de diagnóstico, (2) matriz editable y (3) seguimiento con historial de reevaluaciones. En Demostración se preserva además la referencia T3. "
        "La reducción IPR proyectada no demuestra una reducción real de fallas; esta requiere un piloto con evidencia y horas programadas equivalentes.</div>",
        unsafe_allow_html=True,
    )
    render_visual_strip()



def criteria_section():
    st.markdown("<div class='amfe-eyebrow'>01 · CRITERIOS UTILIZADOS EN CROSLAND</div>", unsafe_allow_html=True)
    st.markdown("### G · O · D: escala original de 1 a 5")
    st.caption("En la Tabla 10 del informe, Gravedad (G) utiliza el impacto económico acumulado por causa; Ocurrencia (O), la frecuencia anual; y Detección (D), la anticipación de la falla. IPR = G × O × D (máximo 125).")
    a,b,c = st.columns(3)
    a.markdown("<div class='amfe-panel'><h4>G · Gravedad</h4><p>Impacto económico acumulado registrado para la causa. A mayor impacto en soles, mayor puntuación.</p></div>", unsafe_allow_html=True)
    b.markdown("<div class='amfe-panel'><h4>O · Ocurrencia</h4><p>Número de eventos de falla asociados a la causa durante 2025. A más eventos, mayor puntuación.</p></div>", unsafe_allow_html=True)
    c.markdown("<div class='amfe-panel'><h4>D · Detección</h4><p>Qué tan difícil resulta advertir la falla antes de que cause una parada. Valor 5 significa detección difícil.</p></div>", unsafe_allow_html=True)
    sev,occ,det,level=criteria_catalog()
    def table_style(frame, score_col, palette):
        return frame.style.apply(lambda row: [
            f"background-color:{palette[int(row[score_col])-1]};color:#17365D" for _ in row
        ], axis=1)
    g_colors=['#F8FAFE','#FFF4D6','#FFEAB5','#FFDC8C','#F7C86D']
    o_colors=['#F8FAFE','#E6F5EC','#C6EAD9','#9BDEC2','#73CBA5']
    d_colors=['#F8FAFE','#E8F0FD','#CFE2F9','#A5C9EF','#75AADF']
    left,right=st.columns(2)
    with left:
        st.markdown("**Gravedad (G) · Tabla 10 del informe**")
        st.dataframe(table_style(sev,'G',g_colors),width='stretch',hide_index=True)
        st.markdown("**Ocurrencia (O) · Tabla 10 del informe**")
        st.dataframe(table_style(occ,'O',o_colors),width='stretch',hide_index=True)
    with right:
        st.markdown("**Detección (D) · Tabla 10 del informe**")
        st.dataframe(table_style(det,'D',d_colors),width='stretch',hide_index=True)
        st.markdown("**Semáforo visual · escala compatible 1–125**")
        st.dataframe(level.style.apply(lambda row: [f"background-color:{RISK_LEVEL_COLORS[row['Categoría visual del tablero']]};color:{RISK_TEXT_COLORS[row['Categoría visual del tablero']]}" for _ in row],axis=1),width='stretch',hide_index=True)
    st.markdown("<div class='amfe-legend'>" + "".join(
        f"<span><i class='dot' style='background:{RISK_LEVEL_COLORS[k]};border:1px solid {RISK_TEXT_COLORS[k]}66'></i><b style='color:{RISK_TEXT_COLORS[k]}'>{k}</b></span>" for k in RISK_LEVEL_COLORS
    ) + "</div>", unsafe_allow_html=True)
    st.info("**Importante:** los rangos del semáforo son una agrupación visual configurada para esta aplicación. El informe T3 define la puntuación G–O–D, pero no establece estos cinco umbrales como una norma oficial. La prioridad se determina por valores IPR y criterio técnico.")



def _amfe_empty_editable_grid(source: str = "matriz") -> None:
    """Matriz de alta realmente editable desde cero, sin datos DEMO precargados."""
    schema=pd.DataFrame({
        'Causa raíz':pd.Series(dtype='str'),
        'Equipo asociado':pd.Series(dtype='str'),
        'Proceso / estación':pd.Series(dtype='str'),
        'Modo de falla':pd.Series(dtype='str'),
        'Efecto potencial':pd.Series(dtype='str'),
        'G':pd.Series(dtype='Int64'),
        'O':pd.Series(dtype='Int64'),
        'D':pd.Series(dtype='Int64'),
        'Responsable':pd.Series(dtype='str'),
        'Acción preventiva':pd.Series(dtype='str'),
        'Evidencia':pd.Series(dtype='str'),
    })
    st.markdown('#### Registrar directamente en la matriz')
    st.caption('Añade una o más filas con el botón “+” del editor. Requiere causa, equipo y G/O/D del 1 al 5. El registro actualiza todos los indicadores del módulo.')
    with st.form(f'amfe_empty_grid_form_{source}',clear_on_submit=True):
        entries=st.data_editor(schema,width='stretch',height=205,hide_index=True,num_rows='dynamic',
           key=f'amfe_empty_grid_{source}_{_amfe_mode_suffix()}',
           column_config={
               **{k:st.column_config.NumberColumn(k,min_value=1,max_value=5,step=1,required=True) for k in ('G','O','D')},
               'Causa raíz':st.column_config.TextColumn('Causa raíz *',width='large',required=True),
               'Equipo asociado':st.column_config.TextColumn('Equipo *',required=True),
               'Acción preventiva':st.column_config.TextColumn('Acción preventiva',width='large'),
               'Evidencia':st.column_config.TextColumn('Evidencia',width='large'),
            })
        submit=st.form_submit_button('Guardar filas en matriz AMFE',type='primary')
    if submit:
        entries=entries.dropna(how='all')
        if entries.empty:
            st.error('Añade al menos una fila antes de guardar.')
            return
        current=st.session_state['amfe_impl_matrix'].copy()
        added=[]
        count=max([int(x[1:]) for x in current['Código'].astype(str) if x.startswith('R') and x[1:].isdigit()] or [0])
        for idx, record in entries.iterrows():
            def cell_text(field):
                val=record.get(field,'')
                return '' if pd.isna(val) else str(val).strip()
            cause=cell_text('Causa raíz')
            equipment=cell_text('Equipo asociado')
            levels=[]
            for field in ('G','O','D'):
                try:
                    val=float(record.get(field))
                    if not np.isfinite(val) or not (1<=val<=5) or int(val)!=val:
                        raise ValueError('Puntaje fuera de rango')
                    levels.append(int(val))
                except (ValueError,TypeError):
                    st.error(f'Fila {idx+1}: completa G, O y D con números enteros de 1 a 5.')
                    return
            if not cause or not equipment:
                st.error(f'Fila {idx+1}: completa causa raíz y equipo asociado.')
                return
            count+=1
            row={col:'' for col in MATRIX_COLS}
            row.update({
                'Código':f'R{count:03d}', 'Modo de falla / causa raíz':cause,
                'Equipo asociado':equipment,'Proceso / estación':cell_text('Proceso / estación'),
                'Modo de falla potencial':cell_text('Modo de falla') or cause,
                'Efecto potencial':cell_text('Efecto potencial'),
                'G inicial':levels[0],'O inicial':levels[1],'D inicial':levels[2],
                'G seguimiento':levels[0],'O seguimiento':levels[1],'D seguimiento':levels[2],
                'G objetivo editable':levels[0],'O objetivo editable':levels[1],'D objetivo editable':levels[2],
                'Fallas base':0, 'Responsable':cell_text('Responsable'),
                'Acción preventiva propuesta':cell_text('Acción preventiva'),
                'Estado de acción':'Pendiente','Fecha identificación':date.today().isoformat(),
                'Origen del registro':'Registrado',
                'Evidencia / observación':cell_text('Evidencia')})
            added.append(row)
        st.session_state['amfe_impl_matrix']=pd.concat([current,pd.DataFrame(added,columns=MATRIX_COLS)],ignore_index=True)
        st.session_state['amfe_matrix_version']+=1
        st.rerun()


def _register_first_amfe_cause(source: str = "matriz"):
    """Formulario de alta, usable en ambas pestañas sin duplicar claves Streamlit."""
    with st.form(f'amfe_register_first_cause_{source}',clear_on_submit=True):
        st.markdown('#### Primera causa / modo de falla')
        a,b,c=st.columns(3)
        with a:
            cause=st.text_input('Causa raíz *',placeholder='Ej. Fuga en la red neumática')
            equipment=st.text_input('Equipo o componente *',placeholder='Compresora / acoples')
            station=st.text_input('Proceso o estación',placeholder='Armado / sistema neumático')
            mode=st.text_input('Modo de falla',placeholder='Caída de presión')
        with b:
            effect=st.text_input('Efecto / consecuencia',placeholder='Parada de línea')
            control=st.text_input('Control actual',placeholder='Inspección visual')
            action=st.text_input('Acción preventiva',placeholder='Revisar estanqueidad')
            owner=st.text_input('Responsable',placeholder='Supervisor de mantenimiento')
        with c:
            identified=st.date_input('Fecha de identificación',value=date.today())
            g=st.number_input('G · Gravedad',min_value=1,max_value=5,value=3,step=1)
            o=st.number_input('O · Ocurrencia',min_value=1,max_value=5,value=3,step=1)
            d=st.number_input('D · Detección',min_value=1,max_value=5,value=3,step=1)
        evidence=st.text_input('Evidencia / referencia (opcional)',placeholder='Ficha, parte de avería, fotografía')
        submitted=st.form_submit_button('Registrar primera causa e iniciar seguimiento',type='primary')
        if submitted:
            if not cause.strip() or not equipment.strip():
                st.error('Indica la causa raíz y el equipo. Sin ambos no se registrará una causa.')
            else:
                row={col:'' for col in MATRIX_COLS}
                row.update({
                    'Código':'R001','Modo de falla / causa raíz':cause.strip(),
                    'Equipo asociado':equipment.strip(),'Proceso / estación':station.strip(),
                    'Modo de falla potencial':mode.strip() or cause.strip(),
                    'Efecto potencial':effect.strip(),'Control actual':control.strip(),
                    'Acción preventiva propuesta':action.strip(),'Responsable':owner.strip(),
                    'Fallas base':0,'G inicial':int(g),'O inicial':int(o),'D inicial':int(d),
                    'G seguimiento':int(g),'O seguimiento':int(o),'D seguimiento':int(d),
                    'G objetivo editable':int(g),'O objetivo editable':int(o),'D objetivo editable':int(d),
                    'Fecha identificación':identified.isoformat(),'Fecha prevista':'',
                    'Fecha ejecutada':'','Fecha reevaluación':'',
                    'Estado de acción':'Pendiente','Origen del registro':'Registrado',
                    'Evidencia / observación':evidence.strip(),
                })
                st.session_state['amfe_impl_matrix']=pd.DataFrame([row],columns=MATRIX_COLS)
                st.session_state['amfe_matrix_version']+=1
                st.rerun()


def risk_section():
    st.markdown("<div class='amfe-eyebrow'>02 · CENTRO DE REGISTRO AMFE</div>", unsafe_allow_html=True)
    st.markdown("### Matriz completa y editable · situación inicial, escenario final y seguimiento")
    st.caption("La matriz de este espacio es editable y alimenta automáticamente la comparativa, el resumen y los escenarios. En Registro empieza vacía; en Demostración conserva ejemplos independientes.")
    if st.session_state.get('amfe_mode') == 'Registro':
        st.info('**Registro independiente:** el histórico T3 no se copia a esta matriz. La comparativa mostrará únicamente tus causas y reevaluaciones documentadas.')
    else:
        st.warning('**Datos de demostración:** las fechas y los cierres de octubre de 2026 son ilustrativos, no ejecución verificada.')

    frame=st.session_state['amfe_impl_matrix'].copy()
    if frame.empty:
        aa,bb,cc=st.columns(3)
        aa.metric('Causas registradas','0')
        bb.metric('IPR registrado','—')
        cc.metric('Seguimientos verificados','0')
        st.markdown('#### Matriz operativa de riesgos · sin filas registradas')
        _empty_amfe_record_table()
        st.info('No se muestran resultados ni gráficas de riesgo hasta ingresar la primera causa. Al guardar el registro aparecerá automáticamente en todas las tablas del módulo.')
        _amfe_empty_editable_grid('matriz')
        with st.expander('Alternativa · formulario de alta individual',expanded=False):
            _register_first_amfe_cause('matriz')
        return
    r=risk_frame(frame)
    initial_sum=int(r['IPR inicial'].sum())
    scen_sum=int(r['IPR escenario editable'].sum())
    official_total=sum(int(np.prod(values)) for values in T3_AMFE.values())
    a,b,c,d=st.columns(4)
    a.metric('IPR inicial · copia editable',initial_sum)
    b.metric('IPR final · escenario editable',scen_sum,delta=f"{scen_sum-initial_sum:+}",delta_color='inverse')
    if st.session_state.get('amfe_mode')=='Registro':
        c.metric('IPR reevaluado · registrado',int(r['IPR seguimiento'].sum()))
    else:
        c.metric('IPR TO BE T3 · referencia fija',official_total)
    d.metric('Causas registradas',len(r),delta=(f"{max(0,len(r)-4)} nuevas" if st.session_state.get('amfe_mode')=='Demostración' else None))

    render_master_amfe_table(r,mode='escenario')
    st.markdown("#### 1 · Editar TODOS los campos de la ficha")
    st.caption("La tabla se desplaza horizontalmente. Puedes cambiar descripción, puntuación inicial y final, controles, acciones, responsables, estado, fechas y evidencia. El código se conserva como identificador único.")
    all_editor_cols=[
        'Código','Proceso / estación','Equipo asociado','Modo de falla potencial',
        'Efecto potencial','Modo de falla / causa raíz','Control actual',
        'Fallas base','G inicial','O inicial','D inicial',
        'G objetivo editable','O objetivo editable','D objetivo editable',
        'Acción preventiva propuesta','Responsable','Estado de acción',
        'Fecha prevista','Fecha ejecutada','Fecha identificación',
        'Fecha reevaluación','Origen del registro',
        'G seguimiento','O seguimiento','D seguimiento','Evidencia / observación'
    ]
    columns={
        **{k:st.column_config.NumberColumn(k, min_value=1,max_value=5,step=1,required=True)
          for k in ['G inicial','O inicial','D inicial','G seguimiento','O seguimiento','D seguimiento',
                    'G objetivo editable','O objetivo editable','D objetivo editable']},
        'Fallas base':st.column_config.NumberColumn('Fallas base',min_value=0,step=1),
        'Estado de acción':st.column_config.SelectboxColumn('Estado de acción',options=STATUSES,required=True),
        'Origen del registro':st.column_config.SelectboxColumn('Origen del registro',options=['Demostración','Hipótesis','Registrado','Verificado'],required=True),
        **{k:st.column_config.TextColumn(k,width='large') for k in
           ['Modo de falla potencial','Modo de falla / causa raíz','Efecto potencial','Control actual',
            'Acción preventiva propuesta','Evidencia / observación']},
        **{k:st.column_config.TextColumn(k,help='Fecha AAAA-MM-DD; deja en blanco si no aplica') for k in
           ['Fecha identificación','Fecha prevista','Fecha ejecutada','Fecha reevaluación']},
    }
    edited=st.data_editor(frame[all_editor_cols],key=f"amfe_matrix_editor_{_amfe_mode_suffix()}_{st.session_state['amfe_matrix_version']}",
        width='stretch',hide_index=True,num_rows='fixed',disabled=['Código'],column_config=columns)
    for name in ['G inicial','O inicial','D inicial','G seguimiento','O seguimiento','D seguimiento',
                 'G objetivo editable','O objetivo editable','D objetivo editable']:
        edited[name]=pd.to_numeric(edited[name],errors='coerce').fillna(frame[name]).clip(1,5).round().astype(int)
    edited['Fallas base']=pd.to_numeric(edited['Fallas base'],errors='coerce').fillna(0).clip(lower=0).round().astype(int)
    edited['Estado de acción']=edited['Estado de acción'].where(edited['Estado de acción'].isin(STATUSES),'Pendiente')
    edited['Origen del registro']=edited['Origen del registro'].where(edited['Origen del registro'].isin(['Demostración','Hipótesis','Registrado','Verificado']),'Hipótesis')
    for name in ['Fecha identificación','Fecha prevista','Fecha ejecutada','Fecha reevaluación']:
        edited[name]=edited[name].fillna('').astype(str).str.strip()
    new_frame=edited[MATRIX_COLS].copy()
    st.session_state['amfe_impl_matrix']=new_frame
    if not new_frame.equals(frame[MATRIX_COLS]):
        st.rerun()
    for issue in matrix_warnings(new_frame)[:6]:
        st.warning(issue)

    r=risk_frame(new_frame)
    st.markdown('#### 2 · Comparación de riesgos de la versión editable')
    follow=r[['Código','Modo de falla / causa raíz','Fecha identificación','Fecha ejecutada',
         'Estado de acción','Origen del registro','IPR inicial','Nivel inicial','IPR escenario editable',
         'Nivel escenario editable','Reducción escenario editable %','IPR seguimiento','Fecha reevaluación']].copy()
    def color_risk(row):
        lv=row['Nivel escenario editable']; bg=RISK_LEVEL_COLORS.get(lv,'#F7FAFE'); fg=RISK_TEXT_COLORS.get(lv,'#18385F')
        return [f'background-color:{bg};color:{fg};font-weight:700' if key in ['IPR escenario editable','Nivel escenario editable','Reducción escenario editable %'] else '' for key in row.index]
    st.dataframe(follow.style.apply(color_risk,axis=1).format({'Reducción escenario editable %':'{:.1f}%'}),width='stretch',hide_index=True)
    st.info('La reducción del IPR es una evaluación ordinal del riesgo; no equivale a la reducción porcentual de fallas ni modifica las 10 000 iteraciones Monte Carlo del T3.')

    with st.expander('➕ Añadir nueva causa con fecha posterior',expanded=False):
        with st.form('amfe_new_mode',clear_on_submit=True):
            ca,cb=st.columns(2)
            with ca:
                cause=st.text_input('Nueva causa raíz',placeholder='Ej. Torquímetro descalibrado')
                equipment=st.text_input('Equipo asociado',placeholder='Torquímetro')
                station=st.text_input('Proceso / estación',value='Armado / inspección')
                effect=st.text_input('Efecto de la falla',placeholder='Retrabajos o parada')
                control=st.text_input('Control AS IS',value='Pendiente de definir')
                mode=st.text_input('Modo de falla potencial',placeholder='Modo de falla identificado')
            with cb:
                detected=st.date_input('Fecha de identificación',value=date.today() if st.session_state.get('amfe_mode')=='Registro' else date(2026,11,10),min_value=date(2020,1,1) if st.session_state.get('amfe_mode')=='Registro' else date(2026,11,1),key=f'new_cause_date_{_amfe_mode_suffix()}')
                ng=st.number_input('G inicial',1,5,4)
                no=st.number_input('O inicial',1,5,4)
                nd=st.number_input('D inicial',1,5,4)
                owner=st.text_input('Responsable',value='Por asignar')
                action=st.text_input('Acción para mejorar',value='Definir inspección / control preventivo')
            if st.form_submit_button('Registrar nueva causa y habilitar evaluación posterior',type='primary'):
                if not cause.strip():
                    st.error('Indica una causa para el nuevo registro.')
                else:
                    ids=st.session_state['amfe_impl_matrix']['Código'].astype(str)
                    if st.session_state.get('amfe_mode')=='Registro':
                        code=f"R{max([int(x[1:]) for x in ids if x.startswith('R') and x[1:].isdigit()] or [0])+1:03d}"
                    else:
                        code=f"C{max([int(x[1:]) for x in ids if x.startswith('C') and x[1:].isdigit()] or [4])+1}"
                    payload={col:'' for col in MATRIX_COLS}
                    payload.update({'Código':code,'Modo de falla / causa raíz':cause.strip()[:180],
                      'Equipo asociado':equipment.strip()[:100],'Fallas base':0,
                      'G inicial':ng,'O inicial':no,'D inicial':nd,
                      'G seguimiento':ng,'O seguimiento':no,'D seguimiento':nd,
                      'G objetivo editable':ng,'O objetivo editable':no,'D objetivo editable':nd,
                      'Responsable':owner[:100],'Proceso / estación':station[:100],
                      'Modo de falla potencial':mode.strip()[:180] or cause.strip()[:180],
                      'Efecto potencial':effect.strip()[:150],'Control actual':control.strip()[:150],
                      'Acción preventiva propuesta':action[:180],
                      'Estado de acción':'Pendiente','Fecha identificación':detected.isoformat(),
                      'Fecha prevista':detected.isoformat(),'Fecha ejecutada':'',
                      'Fecha reevaluación':'','Origen del registro':('Registrado' if st.session_state.get('amfe_mode')=='Registro' else 'Hipótesis'),
                      'Evidencia / observación':('Nuevo registro: pendiente de validar.' if st.session_state.get('amfe_mode')=='Registro' else 'Causa agregada en el simulador: pendiente de validar.')})
                    st.session_state['amfe_impl_matrix']=pd.concat([
                        st.session_state['amfe_impl_matrix'],pd.DataFrame([payload],columns=MATRIX_COLS)],ignore_index=True)
                    st.session_state['amfe_matrix_version']+=1
                    st.rerun()

    st.markdown('#### 3 · Historial de nuevas evaluaciones (mejoras posteriores)')
    st.caption('Registra una reevaluación para una causa existente. El historial conserva cada fecha y el IPR previo; en la ficha se actualiza G/O/D del seguimiento. Puedes obtener un valor inferior al objetivo T3, pero se mostrará como hipótesis o registro hasta verificarlo.')
    with st.form('amfe_new_evaluation',clear_on_submit=True):
        ea,eb,ec=st.columns(3)
        with ea:
            code=st.selectbox('Causa a reevaluar',new_frame['Código'].astype(str).tolist())
            dt=st.date_input('Fecha de reevaluación',value=date(2026,11,20),key='new_eval_date')
        with eb:
            g=st.number_input('Nueva G',1,5,4,key='reval_g')
            o=st.number_input('Nueva O',1,5,2,key='reval_o')
            d=st.number_input('Nueva D',1,5,2,key='reval_d')
        with ec:
            origin=st.selectbox('Tipo de evaluación',['Hipótesis','Registrado','Verificado'],key='reval_source')
            reporter=st.text_input('Evaluado por',value='Equipo AMFE')
            evidence=st.text_input('Sustento / evidencia',placeholder='Registro de inspección, orden de trabajo, acta...')
        st.metric('IPR de la reevaluación propuesta',g*o*d)
        if st.form_submit_button('Guardar nueva evaluación',type='primary'):
            prev=new_frame.loc[new_frame['Código']==code,'Fecha reevaluación'].iloc[0]
            if prev and iso_date(prev) and dt.isoformat()<prev:
                st.error('La nueva fecha debe ser igual o posterior a la última reevaluación de esta causa.')
            elif origin=='Verificado' and not evidence.strip():
                st.error('Para señalar una mejora como verificada, registra su evidencia.')
            else:
                ix=st.session_state['amfe_impl_matrix'].index[st.session_state['amfe_impl_matrix']['Código']==code][0]
                for col,value in zip(['G seguimiento','O seguimiento','D seguimiento'],[g,o,d]):
                    st.session_state['amfe_impl_matrix'].at[ix,col]=int(value)
                st.session_state['amfe_impl_matrix'].at[ix,'Fecha reevaluación']=dt.isoformat()
                st.session_state['amfe_impl_matrix'].at[ix,'Origen del registro']=origin
                st.session_state['amfe_impl_matrix'].at[ix,'Evidencia / observación']=evidence.strip()[:300]
                item={'Fecha':dt.isoformat(),'Código':code,'G':g,'O':o,'D':d,
                      'IPR calculado':g*o*d,'Responsable':reporter.strip()[:100],
                      'Justificación / evidencia':evidence.strip()[:300],'Origen':origin}
                st.session_state['amfe_impl_evaluations']=pd.concat([
                    st.session_state['amfe_impl_evaluations'],pd.DataFrame([item])],ignore_index=True)
                st.session_state['amfe_matrix_version']+=1
                st.session_state['amfe_evals_version']+=1
                st.rerun()

    history=st.session_state['amfe_impl_evaluations']
    if history.empty:
        st.info('Aún no hay reevaluaciones posteriores en este espacio. Registra una nueva evaluación para ver la evolución del IPR.')
    else:
        st.dataframe(history.sort_values(['Fecha','Código']),width='stretch',hide_index=True)
        fig=go.Figure()
        for code, group in history.groupby('Código'):
            fig.add_trace(go.Scatter(x=group.sort_values('Fecha')['Fecha'],y=group.sort_values('Fecha')['IPR calculado'],
              name=str(code),mode='lines+markers',line=dict(width=3),marker=dict(size=9)))
        fig.update_layout(title='Evolución posterior del IPR por fecha',height=300,
           plot_bgcolor='rgba(0,0,0,0)',paper_bgcolor='rgba(0,0,0,0)',
           margin=dict(l=10,r=10,t=50,b=10),font=dict(color='#254569'),yaxis=dict(range=[0,130],title='IPR'))
        st.plotly_chart(fig,width='stretch',config={'displayModeBar':False},key='amfe_impl_evaluation_timeline_v82')

    st.markdown('#### 4 · Seguimiento del riesgo: comparación completa')
    current=risk_frame(st.session_state['amfe_impl_matrix'])
    x=go.Figure()
    x.add_trace(go.Bar(y=current['Código'],x=current['IPR inicial'],name='AS IS editable',orientation='h',marker_color='#EFA94B'))
    x.add_trace(go.Bar(y=current['Código'],x=current['IPR escenario editable'],name='Escenario editable',orientation='h',marker_color='#118F7D'))
    x.add_trace(go.Scatter(y=current['Código'],x=current['IPR seguimiento'],name='Último seguimiento',mode='markers',marker=dict(symbol='diamond',size=14,color='#2D69C7')))
    x.update_layout(barmode='group',height=max(320,50*len(current)+120),margin=dict(l=10,r=10,t=60,b=16),
        legend=dict(orientation='h',y=1.15),font=dict(color='#254569'),plot_bgcolor='rgba(0,0,0,0)',paper_bgcolor='rgba(0,0,0,0)',xaxis=dict(range=[0,130],title='IPR'),yaxis=dict(autorange='reversed'))
    st.plotly_chart(x,width='stretch',config={'displayModeBar':False},key='amfe_impl_v82_full_comparison')
    st.info('Las cuatro causas y resultados originales se conservan en «Comparativa AS IS / TO BE». Una mejora posterior adicional es una hipótesis hasta que se documenten acciones, fechas y mediciones comparables.')


def _register_first_amfe_activity() -> None:
    st.markdown('#### Matriz PHVA · lista para registrar actividades')
    columns=['ID','Fase PHVA','Actividad programada','Responsable','Semana inicio','Semana fin','Horas','Avance %','Estado','Evidencia / observación']
    st.dataframe(pd.DataFrame(columns=columns),hide_index=True,width='stretch')
    st.info('El Gantt permanece vacío hasta registrar una actividad. Las siete semanas y 278 horas del T3 se conservan únicamente en Demostración.')
    with st.form('amfe_first_real_activity',clear_on_submit=True):
        a,b,c=st.columns(3)
        phase=a.selectbox('Fase PHVA',options=list(PHASE_COLORS))
        activity=b.text_input('Actividad concreta *',placeholder='Inspección técnica de compresora')
        owner=c.text_input('Responsable',placeholder='Mantenimiento')
        aa,bb,cc=st.columns(3)
        week_a=aa.number_input('Semana inicio',min_value=1,max_value=104,value=1,step=1)
        week_b=bb.number_input('Semana fin',min_value=1,max_value=104,value=1,step=1)
        hours=cc.number_input('Horas previstas',min_value=0.0,value=8.0,step=1.0)
        evidence=st.text_area('Alcance / evidencia prevista',placeholder='Formato, fotografía, checklist...')
        if st.form_submit_button('Registrar primera actividad PHVA',type='primary'):
            if not activity.strip() or week_b<week_a:
                st.error('Ingresa una actividad y un rango semanal válido.')
            else:
                base=st.session_state.get('amfe_gantt_base',PLAN_BASE)
                row={c:'' for c in PLAN_COLS}
                row.update({'ID':'A01','Fase PHVA':phase,'Actividad programada':activity.strip(),
                    'Responsable':owner.strip(), 'Horas':float(hours),'Semana inicio':int(week_a),
                    'Semana fin':int(week_b),'Estado':'Pendiente',
                    'Evidencia / observación':evidence.strip(),'Horas ejecutadas':0.0,
                    'Avance %':0,'Origen / verificación':'Registrado',
                    'Fecha inicio planificada':week_start(base,int(week_a)).isoformat(),
                    'Fecha fin planificada':week_end(base,int(week_b)).isoformat(),
                    'Fecha inicio real':'','Fecha fin real':'','Fecha de cierre':''})
                st.session_state['amfe_impl_plan']=pd.DataFrame([row],columns=PLAN_COLS)
                st.session_state['amfe_plan_version']+=1
                st.rerun()


def plan_section():
    st.markdown("<div class='amfe-eyebrow'>03 · CRONOGRAMA PHVA EDITABLE / GANTT EN TIEMPO REAL</div>", unsafe_allow_html=True)
    st.markdown("### Centro de programación y ejecución del AMFE")
    st.caption("Edita semanas, calendario, actividad, responsable, horas, avance y estado. El Gantt se recalcula automáticamente al registrar tareas; la Tabla 22 original se conserva como referencia histórica de 7 semanas y 278 horas.")
    if st.session_state.get('amfe_mode')=='Registro' and st.session_state['amfe_impl_plan'].empty:
        _register_first_amfe_activity()
        return

    settings=st.columns([1.05,1,1.3])
    with settings[0]:
        base=st.date_input("Fecha base del cronograma",key="amfe_gantt_base",help="Inicio de la semana 1. Se utiliza para traducir semanas a fechas.")
    with settings[1]:
        mode=st.radio("Planificar por",["Semanas","Fechas"],horizontal=True,key="amfe_gantt_mode",help="Semanas: edita semana inicial y final. Fechas: edita las dos fechas previstas y las semanas se calculan.")
    with settings[2]:
        st.markdown("<div class='amfe-panel' style='margin:0;padding:14px'><h4>Cómo usarlo</h4><p>Modifica la tabla inferior. <b>Gris</b> = programado; <b>colores PHVA</b> = avance; <b>azul oscuro</b> = fechas reales registradas. No hace falta presionar Guardar para actualizar el gráfico.</p></div>",unsafe_allow_html=True)

    plan=migrate_plan(st.session_state["amfe_impl_plan"],base)
    # Date inputs (as date objects) are easier to use than manually typing YYYY-MM-DD.
    editor=plan.copy()
    if mode=="Semanas":
        for i,rec in editor.iterrows():
            editor.at[i,"Fecha inicio planificada"]=week_start(base,int(rec["Semana inicio"])).isoformat()
            editor.at[i,"Fecha fin planificada"]=week_end(base,int(rec["Semana fin"])).isoformat()
    for field in PLAN_DATE_COLS:
        editor[field]=pd.Series([to_editor_date(v) for v in editor[field]],index=editor.index,dtype="object")

    st.markdown("**Programación editable · Tabla 22 PHVA (copia de trabajo)**")
    st.caption("Puedes desplazar columnas horizontalmente. Las fechas reales solo aparecen en el Gantt si las registras. El avance es un dato declarado, no una medición automática de ejecución.")
    edited=st.data_editor(
        editor,height=485,width="stretch",hide_index=True,num_rows="fixed",
        key=f"amfe_gantt_editor_{st.session_state['amfe_plan_version']}_{mode}",
        column_order=["ID","Fase PHVA","Actividad programada","Responsable","Horas","Horas ejecutadas","Semana inicio","Semana fin","Fecha inicio planificada","Fecha fin planificada","Fecha inicio real","Fecha fin real","Avance %","Estado","Evidencia / observación","Origen / verificación"],
        disabled=["ID"]+["Fecha inicio planificada","Fecha fin planificada"] if mode=="Semanas" else ["ID","Semana inicio","Semana fin"],
        column_config={
            "Fase PHVA":st.column_config.SelectboxColumn("Fase PHVA",options=list(PHASE_COLORS),required=True),
            "Actividad programada":st.column_config.TextColumn("Actividad",required=True,width="large"),
            "Responsable":st.column_config.TextColumn("Responsable",width="medium"),
            "Horas":st.column_config.NumberColumn("Horas plan",min_value=0,max_value=100000,step=1),
            "Horas ejecutadas":st.column_config.NumberColumn("Horas ejecutadas",min_value=0,max_value=100000,step=.5),
            "Semana inicio":st.column_config.NumberColumn("S. inicio",min_value=1,max_value=104,step=1,required=True),
            "Semana fin":st.column_config.NumberColumn("S. fin",min_value=1,max_value=104,step=1,required=True),
            "Fecha inicio planificada":st.column_config.DateColumn("Inicio previsto",format="DD/MM/YYYY",required=True),
            "Fecha fin planificada":st.column_config.DateColumn("Fin previsto",format="DD/MM/YYYY",required=True),
            "Fecha inicio real":st.column_config.DateColumn("Inicio real",format="DD/MM/YYYY"),
            "Fecha fin real":st.column_config.DateColumn("Fin real",format="DD/MM/YYYY"),
            "Avance %":st.column_config.NumberColumn("Avance %",min_value=0,max_value=100,step=5,format="%d%%",help="Editable: 0 a 100. Se refleja sobre la barra del Gantt."),
            "Estado":st.column_config.SelectboxColumn("Estado",options=STATUSES,required=True),
            "Origen / verificación":st.column_config.SelectboxColumn("Origen",options=PLAN_ORIGINS,required=True),
            "Evidencia / observación":st.column_config.TextColumn("Evidencia / observación",width="large"),
        },
    )
    normalized,errors=calculate_plan_state(edited,mode,base,original=plan)
    st.session_state["amfe_impl_plan"]=normalized.copy()
    plan=normalized
    if errors:
        st.warning("Revisa estos valores del cronograma: " + "; ".join(errors[:5]))
    mismatch=plan[(plan["Estado"]=="Completada") & (plan["Evidencia / observación"].fillna("").astype(str).str.strip().eq(""))]
    if len(mismatch):st.warning(f"{len(mismatch)} actividad(es) completadas sin evidencia de ejecución. Para sustentación, adjunta respaldo verificable.")
    if len(plan[(plan['Estado']=='Completada') & (plan['Fecha fin real'].astype(str).eq(''))]):
        st.info("Hay actividades completadas sin fecha real de cierre. Agrégala para mostrar el periodo efectivamente ejecutado.")

    st.markdown("#### Indicadores del cronograma actualizado")
    total=len(plan)
    complete=int((plan["Estado"]=="Completada").sum())
    running=int((plan["Estado"]=="En proceso").sum())
    blocked=int((plan["Estado"]=="Bloqueada").sum())
    hours=float(pd.to_numeric(plan["Horas"],errors="coerce").fillna(0).sum())
    hours_real=float(pd.to_numeric(plan["Horas ejecutadas"],errors="coerce").fillna(0).sum())
    weighted=round(float((plan["Horas"]*plan["Avance %"]).sum()/hours),1) if hours>0 else 0.0
    latest=max((to_editor_date(v) or PLAN_BASE) for v in plan["Fecha fin planificada"]) if total else base
    week_count=int(pd.to_numeric(plan["Semana fin"],errors="coerce").fillna(0).max()) if total else 0
    metrics=st.columns(6)
    metrics[0].metric("Actividades",f"{total}",delta=f"+{total-16} vs T3" if total!=16 else None)
    metrics[1].metric("Completadas",f"{complete}/{total}")
    metrics[2].metric("En proceso / bloqueadas",f"{running} / {blocked}")
    metrics[3].metric("Avance ponderado",f"{weighted:.1f} %")
    metrics[4].metric("Horas programadas",f"{hours:,.1f} h",delta=f"{hours-278:+.1f} h vs T3" if hours!=278 else None)
    metrics[5].metric("Horas ejecutadas",f"{hours_real:,.1f} h")
    st.progress(max(0.,min(1.,weighted/100)),text=f"Avance acumulado registrado: {weighted:.1f} % · horizonte actual: {week_count} semana(s) · hasta {latest:%d/%m/%Y}")
    st.markdown("<div class='amfe-footnote'><b>Referencia T3 inalterable:</b> 16 actividades, 278 horas y 7 semanas. Los indicadores superiores son de la <b>copia editable</b> y se recalculan tras modificar fechas, duración, avance o añadir tareas.</div>",unsafe_allow_html=True)

    phases=[]
    for phase,color in PHASE_COLORS.items():
        sub=plan[plan["Fase PHVA"]==phase]
        if sub.empty:continue
        weight=float(sub["Horas"].sum())
        pct=round(float((sub["Horas"]*sub["Avance %"]).sum()/weight),1) if weight>0 else 0.
        phases.append({"Fase":phase,"Actividades":len(sub),"Completadas":int((sub["Estado"]=="Completada").sum()),"Horas programadas":weight,"Horas reales":float(sub["Horas ejecutadas"].sum()),"Avance ponderado %":pct})
    summary=pd.DataFrame(phases)
    left,right=st.columns([.78,1.62])
    with left:
        st.markdown("**Control por etapa**")
        st.dataframe(summary,hide_index=True,width="stretch",height=290)
        bar=go.Figure(go.Bar(x=summary["Fase"],y=summary["Avance ponderado %"],marker_color=[PHASE_COLORS[p] for p in summary["Fase"]],text=[f"{x:.0f}%" for x in summary["Avance ponderado %"]],textposition="outside"))
        bar.update_layout(height=260,yaxis=dict(range=[0,115],title="Avance %"),margin=dict(l=8,r=8,t=15,b=12),paper_bgcolor="rgba(0,0,0,0)",plot_bgcolor="rgba(0,0,0,0)",font=dict(color="#254569"))
        st.plotly_chart(bar,key="amfe_impl_gantt_v83_phase_progress",width="stretch",config={"displayModeBar":False})
    with right:
        fig=gantt_figure(plan)
        st.plotly_chart(fig,key="amfe_impl_gantt_v83_timeline",width="stretch",config={"displayModeBar":False})
    st.caption("Las barras grises representan fechas previstas; las barras de color reflejan el porcentaje ingresado; las marcas azul oscuro aparecen solo cuando existen fechas reales. Los 278 h son dedicación programada, no inactividad de equipos.")

    with st.expander("➕ Añadir una actividad nueva al cronograma (A17, A18…)", expanded=False):
        with st.form("amfe_add_activity",clear_on_submit=True):
            a,b,c=st.columns(3)
            with a:
                activity=st.text_input("Nombre de actividad",placeholder="Ej. Nueva inspección del sistema neumático")
                phase=st.selectbox("Fase PHVA",options=list(PHASE_COLORS))
                owner=st.text_input("Responsable",placeholder="Mantenimiento / Calidad")
            with b:
                start_week=st.number_input("Semana de inicio",min_value=1,max_value=104,value=8,step=1)
                end_week=st.number_input("Semana de fin",min_value=1,max_value=104,value=8,step=1)
                budget=st.number_input("Horas previstas",min_value=0.0,max_value=100000.0,value=8.0,step=1.0)
            with c:
                observations=st.text_area("Alcance u observación",placeholder="Qué acción se llevará a cabo y con qué evidencia")
                origin=st.selectbox("Tipo de registro",PLAN_ORIGINS)
            create=st.form_submit_button("Añadir actividad y actualizar Gantt",type="primary")
            if create:
                if not activity.strip():st.error("Escribe la actividad.")
                elif end_week<start_week:st.error("La semana final no puede ser anterior a la de inicio.")
                elif len(plan)>=300:st.error("Se alcanzó el máximo de actividades permitidas.")
                else:
                    codes=plan["ID"].astype(str)
                    next_id=max([int(x[1:]) for x in codes if x.startswith('A') and x[1:].isdigit()] or [16])+1
                    row={
                        "ID":f"A{next_id:02d}","Fase PHVA":phase,"Actividad programada":activity.strip()[:220],
                        "Responsable":owner.strip()[:100],"Horas":budget,"Semana inicio":start_week,"Semana fin":end_week,
                        "Estado":"Pendiente","Evidencia / observación":observations[:500],"Fecha de cierre":"",
                        "Fecha inicio planificada":week_start(base,start_week).isoformat(),
                        "Fecha fin planificada":week_end(base,end_week).isoformat(),
                        "Fecha inicio real":"","Fecha fin real":"","Horas ejecutadas":0.,"Avance %":0,
                        "Origen / verificación":origin,
                    }
                    st.session_state["amfe_impl_plan"]=pd.concat([plan,pd.DataFrame([row],columns=PLAN_COLS)],ignore_index=True)
                    st.session_state["amfe_plan_version"]+=1
                    st.rerun()
    with st.expander("Eliminar una actividad añadida por error"):
        added=[x for x in plan["ID"].astype(str) if x not in [f"A{n:02d}" for n in range(1,17)]]
        if not added:st.caption("No hay actividades nuevas para eliminar.")
        else:
            chosen=st.selectbox("Actividad agregada",added,key="amfe_delete_task")
            if st.button("Eliminar esta actividad extra",key="amfe_delete_task_button"):
                st.session_state["amfe_impl_plan"]=plan[plan["ID"]!=chosen].reset_index(drop=True)
                st.session_state["amfe_plan_version"]+=1
                st.rerun()


def events_section():
    st.markdown("<div class='amfe-eyebrow'>04 · REGISTRO Y SEGUIMIENTO OPERATIVO</div>", unsafe_allow_html=True)
    st.markdown("### Registro de fallas durante la implementación")
    st.caption("Este bloque permite registrar evidencia real del piloto o seguimiento. Cada nuevo evento alimenta los indicadores del módulo.")

    with st.form("amfe_event_entry", clear_on_submit=True):
        c1, c2, c3 = st.columns(3)
        with c1:
            when = st.date_input("Fecha del evento", value=date.today())
            equipment = st.selectbox("Equipo", [
                "Compresora industrial", "Red de aire comprimido", "Pistola neumática",
                "Elevador de bahía", "Torquímetro", "Escáner diagnóstico", "Otro equipo"
            ])
        with c2:
            causes = st.session_state["amfe_impl_matrix"]
            cause = st.selectbox("Modo de falla", causes["Código"].astype(str).tolist() + ["No clasificado"])
            downtime = st.number_input("Horas de inactividad", min_value=0.0, max_value=1000.0, step=0.25, value=1.0)
        with c3:
            cost = st.number_input("Costo de la falla (S/)", min_value=0.0, step=50.0, value=0.0)
            owner = st.text_input("Registrado por", placeholder="Responsable / investigador")
        observation = st.text_input("Detalle de la falla y acción realizada", placeholder="Ej. Revisión de fuga, reemplazo de acople...")
        submitted = st.form_submit_button("➕ Registrar falla observada", type="primary")
        if submitted:
            rec = {
                "Fecha": when.isoformat(),
                "Equipo": equipment,
                "Causa / modo": cause,
                "Horas inactivas": float(downtime),
                "Costo S/": float(cost),
                "Observación": observation[:350],
                "Registrado por": owner[:90],
            }
            st.session_state["amfe_impl_events"] = pd.concat([st.session_state["amfe_impl_events"], pd.DataFrame([rec])], ignore_index=True)
            st.session_state["amfe_events_version"] += 1
            st.rerun()

    rows = st.session_state["amfe_impl_events"]
    if not rows.empty:
        st.markdown("**Eventos registrados en esta sesión**")
        edited = st.data_editor(
            rows,
            width="stretch",
            num_rows="dynamic",
            hide_index=True,
            key=f"amfe_events_editor_{_amfe_mode_suffix()}_{st.session_state['amfe_events_version']}",
            column_config={
                "Horas inactivas": st.column_config.NumberColumn("Horas inactivas", min_value=0, max_value=1000),
                "Costo S/": st.column_config.NumberColumn("Costo S/", min_value=0, max_value=10000000),
            },
        )
        edited = edited.dropna(subset=["Fecha", "Equipo"], how="all")
        st.session_state["amfe_impl_events"] = edited[EVENT_COLS].copy()
        rows = st.session_state["amfe_impl_events"]

    hours = float(pd.to_numeric(rows["Horas inactivas"], errors="coerce").fillna(0).clip(lower=0).sum()) if not rows.empty else 0.0
    costs = float(pd.to_numeric(rows["Costo S/"], errors="coerce").fillna(0).clip(lower=0).sum()) if not rows.empty else 0.0
    cnt = int(len(rows))
    st.markdown("**Horas programadas del periodo observado**")
    programmed = st.number_input(
        "Horas programadas del seguimiento",
        min_value=0.0,
        step=8.0,
        key="amfe_hours_scheduled",
        help="Debe corresponder al mismo periodo y alcance del registro",
    )
    c = st.columns(5)
    c[0].metric("Fallas registradas", cnt)
    c[1].metric("Horas inactivas", f"{hours:.2f}")
    c[2].metric("MTTR observado", f"{hours / cnt:.2f} h" if cnt else "Sin datos")
    c[3].metric("Costo registrado", f"S/ {costs:,.2f}")
    c[4].metric("Tasa observada", f"{100 * hours / programmed:.2f} %" if programmed > 0 else "Sin base horaria")

    if cnt:
        by_cause = rows.groupby("Causa / modo").agg({"Horas inactivas": "sum", "Costo S/": "sum"}).reset_index()
        fig = make_subplots(rows=1, cols=2, subplot_titles=("Horas por modo de falla", "Costo por modo de falla"))
        fig.add_trace(go.Bar(x=by_cause["Causa / modo"], y=by_cause["Horas inactivas"], marker_color="#2C6ECB"), row=1, col=1)
        fig.add_trace(go.Bar(x=by_cause["Causa / modo"], y=by_cause["Costo S/"], marker_color="#F32948"), row=1, col=2)
        fig.update_layout(height=360, margin=dict(l=8, r=8, t=38, b=18), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", font=dict(color="#24446C"))
        st.plotly_chart(fig, width="stretch", config={"displayModeBar": False}, key="amfe_impl_events_section_1010")

    if cnt and programmed > 0:
        st.caption("La tasa calculada corresponde solo al periodo efectivamente observado. Para comparar con 2025, el seguimiento debe cubrir un alcance y una base horaria equivalentes.")
    elif not cnt:
        st.info("Todavía no hay eventos del piloto registrados. El seguimiento real se activará con tu primer registro.")


def _registration_simulator():
    st.markdown('<div class="amfe-eyebrow">06 · ESCENARIOS REGISTRADOS · SIN CIFRAS OFICIALES</div>',unsafe_allow_html=True)
    st.markdown('### Laboratorio G–O–D de las causas ingresadas')
    source=st.session_state['amfe_impl_matrix'].copy()
    if source.empty:
        st.info('Sin causas registradas: el simulador permanece vacío. Registra la primera causa para habilitar una sensibilidad propia de ocurrencia y detección.')
        st.dataframe(pd.DataFrame(columns=['Causa','G','O actual','D actual','IPR actual','O escenario','D escenario','IPR escenario']),hide_index=True,width='stretch')
        return
    source=risk_frame(source)
    st.caption('Ajusta ocurrencia y detección para explorar el efecto sobre el IPR. Son escenarios técnicos; no demuestran fallas evitadas ni ahorros monetarios.')
    selected=st.selectbox('Causa documentada',source['Código'].astype(str).tolist(),key='amfe_live_sim_cause')
    item=source[source['Código'].astype(str)==selected].iloc[0]
    a,b=st.columns(2)
    o=a.slider('O · Ocurrencia propuesta',min_value=1,max_value=5,value=int(item['O seguimiento']),key=f'amfe_live_occ_{selected}')
    d=b.slider('D · Detección propuesta',min_value=1,max_value=5,value=int(item['D seguimiento']),key=f'amfe_live_det_{selected}')
    g=int(item['G seguimiento']); current=int(item['IPR seguimiento']); scenario=g*o*d
    cc=st.columns(3)
    cc[0].metric('IPR registrado',current)
    cc[1].metric('IPR del escenario',scenario,delta=f'{scenario-current:+}',delta_color='inverse')
    cc[2].metric('Nivel estimado',risk_level(scenario))
    fig=go.Figure(go.Bar(x=['Registro actual','Escenario ajustable'],y=[current,scenario],
          marker_color=['#EAA637','#12A889'],text=[current,scenario],textposition='outside'))
    fig.update_layout(height=280,margin=dict(l=10,r=10,t=26,b=12),yaxis_range=[0,140],
         paper_bgcolor='rgba(0,0,0,0)',plot_bgcolor='rgba(0,0,0,0)',font=dict(color='#173D65'))
    st.plotly_chart(fig,width='stretch',config={'displayModeBar':False},key='amfe_live_sim_plot')
    st.info('Para convertir este escenario en una **reevaluación registrada**, documenta la fecha, responsable, evidencias y puntuaciones en «Ficha y matriz AMFE». Mover deslizadores no modifica la matriz.')


def sim_section():
    if st.session_state.get('amfe_mode')=='Registro':
        return _registration_simulator()
    st.markdown("<div class='amfe-eyebrow'>05 · SIMULADOR DINÁMICO</div>", unsafe_allow_html=True)
    st.markdown("### Escenarios de decisión y sensibilidad")
    st.caption("El simulador traduce el nivel de ejecución preventiva y la rapidez de recuperación en resultados operativos proyectados. Los indicadores cambian en tiempo real sin modificar el TO BE oficial del T3.")

    if st.button("↺ Recuperar supuestos del T3 (80 % / 62 %)", key="amfe_reset_parameters"):
        for k in ("C1", "C2", "C3", "C4"):
            st.session_state[f"amfe_eff_{k}"] = 80
        st.session_state["amfe_recovery_pct"] = 62
        st.rerun()

    co = st.columns(2)
    eficacias = {}
    labels = initial_matrix().set_index("Código")["Modo de falla / causa raíz"].to_dict()
    for j, k in enumerate(("C1", "C2", "C3", "C4")):
        with co[j % 2]:
            eficacias[k] = st.slider(f"{k} · Prevención (%)", min_value=0, max_value=100, step=5, key=f"amfe_eff_{k}", help=labels.get(k, ""))
    recovery = st.slider("Reducción del tiempo de atención de fallas persistentes (%)", 0, 100, step=1, key="amfe_recovery_pct")
    result = impact_model(eficacias, recovery)

    cols = st.columns(4)
    cols[0].metric("Fallas proyectadas", f"{result['fallas']:.2f}", delta=f"{result['fallas'] - ASIS['fallas']:+.2f}", delta_color="inverse")
    cols[1].metric("Inactividad proyectada", f"{result['inactividad']:.2f} %", delta=f"{result['inactividad'] - ASIS['inactividad']:+.2f} pp", delta_color="inverse")
    cols[2].metric("MTTR proyectado", f"{result['mttr']:.2f} h", delta=f"{result['mttr'] - ASIS['mttr']:+.2f} h", delta_color="inverse")
    cols[3].metric("Ahorro bruto exploratorio", f"S/ {result['ahorro']:,.2f}")

    tab = pd.DataFrame([
        {"Indicador": "Fallas anuales", "AS IS 2025": 60.0, "TO BE T3 fijo": 31.20, "Escenario editable": result["fallas"], "Meta": 33.0},
        {"Indicador": "Horas inactivas", "AS IS 2025": 216.25, "TO BE T3 fijo": 43.80, "Escenario editable": result["horas"], "Meta": np.nan},
        {"Indicador": "Inactividad (%)", "AS IS 2025": 4.32, "TO BE T3 fijo": 0.87, "Escenario editable": result["inactividad"], "Meta": 2.50},
        {"Indicador": "MTTR (h)", "AS IS 2025": 3.60, "TO BE T3 fijo": 1.40, "Escenario editable": result["mttr"], "Meta": 1.55},
        {"Indicador": "Costo anual (S/)", "AS IS 2025": 28069.58, "TO BE T3 fijo": 8459.35, "Escenario editable": result["costo"], "Meta": np.nan},
    ])
    st.dataframe(tab.style.format({"AS IS 2025": "{:,.2f}", "TO BE T3 fijo": "{:,.2f}", "Escenario editable": "{:,.2f}", "Meta": "{:,.2f}"}), width="stretch", hide_index=True)

    result_labels = [("Inactividad", "inactividad", "%"), ("Fallas", "fallas", ""), ("MTTR", "mttr", "h")]
    meets = {key: result[key] <= METAS[key] + 1e-9 for _, key, _ in result_labels}
    cc = st.columns(3)
    for c, (label, key, unit) in zip(cc, result_labels):
        color = "#0E9477" if meets[key] else "#E9A126"
        c.markdown(f"<div class='amfe-mini'><b style='color:{color}'>{'● Cumple referencia' if meets[key] else '● Requiere ajustes'}</b><br>{label}: <b>{result[key]:.2f} {unit}</b> · Meta ≤ {METAS[key]:.2f} {unit}</div>", unsafe_allow_html=True)

    fig = go.Figure()
    fig.add_trace(go.Bar(x=["Fallas", "Horas inactivas", "Costo anual / 1000"], y=[ASIS["fallas"], ASIS["horas"], ASIS["costo"] / 1000], name="AS IS 2025", marker_color="#8EA8CA"))
    fig.add_trace(go.Bar(x=["Fallas", "Horas inactivas", "Costo anual / 1000"], y=[T3["fallas"], T3["horas"], T3["costo"] / 1000], name="TO BE T3 fijo", marker_color="#0C9976"))
    fig.add_trace(go.Bar(x=["Fallas", "Horas inactivas", "Costo anual / 1000"], y=[result["fallas"], result["horas"], result["costo"] / 1000], name="Escenario editable", marker_color="#F52C4D"))
    fig.update_layout(barmode="group", height=330, margin=dict(l=10, r=12, t=18, b=25), font=dict(color="#23436B"), legend=dict(orientation="h", y=1.15), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False}, key="amfe_impl_sim_section_1065")

    st.markdown("<div class='amfe-footnote'><b>Rigor metodológico:</b> la frecuencia responde a la prevención de las cuatro causas que concentran 36 de 60 fallas; las horas incorporan recuperación más rápida y el costo es una aproximación de sensibilidad calibrada con el escenario T3. El simulador apoya la explicación del impacto del AMFE, pero no reemplaza las 10 000 iteraciones Monte Carlo del informe.</div>", unsafe_allow_html=True)


def _safe_excel(frame: pd.DataFrame) -> pd.DataFrame:
    result = frame.copy()
    for col in result.select_dtypes(include=["object", "string"]).columns:
        result[col] = result[col].map(lambda x: "'" + x if isinstance(x, str) and x.lstrip().startswith(("=", "+", "-", "@")) else x)
    return result


def snapshot_bytes() -> bytes:
    buffer = io.BytesIO()
    r = risk_frame(st.session_state["amfe_impl_matrix"])
    plan = st.session_state["amfe_impl_plan"]
    events = st.session_state["amfe_impl_events"]
    evaluations = st.session_state["amfe_impl_evaluations"]
    # No exportar supuestos ni eficacias del escenario T3 dentro del Registro.
    params = ([] if st.session_state.get('amfe_mode')=='Registro' else [
        {"Parámetro": f"Eficacia_{k}", "Valor": st.session_state[f"amfe_eff_{k}"]}
        for k in ("C1", "C2", "C3", "C4")])
    if st.session_state.get('amfe_mode')=='Demostración':
        params.append({"Parámetro": "Reduccion_duracion", "Valor": st.session_state["amfe_recovery_pct"]})
    params.extend([
        {"Parámetro": "Horas_programadas_seguimiento", "Valor": st.session_state["amfe_hours_scheduled"]},
        {"Parámetro": "Fecha_base_cronograma", "Valor": st.session_state["amfe_gantt_base"].isoformat()},
        {"Parámetro": "Modo_tablero", "Valor": st.session_state.get("amfe_mode", "Demostración")},
    ])
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        _safe_excel(r).to_excel(writer, sheet_name="Matriz_AMFE", index=False)
        _safe_excel(plan).to_excel(writer, sheet_name="Plan_PHVA", index=False)
        _safe_excel(events).to_excel(writer, sheet_name="Registro_Fallas", index=False)
        _safe_excel(evaluations).to_excel(writer, sheet_name="Historial_AMFE", index=False)
        pd.DataFrame(params).to_excel(writer, sheet_name="Parametros", index=False)
        for sheet in writer.book:
            sheet.freeze_panes = "A2"
            sheet.auto_filter.ref = sheet.dimensions
            from openpyxl.styles import Alignment, Font, PatternFill
            for cell in sheet[1]:
                cell.fill = PatternFill("solid", fgColor="123C79")
                cell.font = Font(color="FFFFFF", bold=True)
                cell.alignment = Alignment(wrap_text=True)
            for column in sheet.columns:
                letter = column[0].column_letter
                sheet.column_dimensions[letter].width = min(45, max(16, len(str(column[0].value)) + 3))
    return buffer.getvalue()


def load_snapshot(content: bytes):
    book = pd.ExcelFile(io.BytesIO(content))
    required = {"Matriz_AMFE", "Plan_PHVA", "Registro_Fallas", "Parametros"}
    if not required.issubset(set(book.sheet_names)):
        raise ValueError("Se requiere un Excel exportado desde Implementación AMFE, con las cuatro hojas del seguimiento.")
    matrix = pd.read_excel(book, "Matriz_AMFE").fillna("")
    plan = pd.read_excel(book, "Plan_PHVA").fillna("")
    events = pd.read_excel(book, "Registro_Fallas").fillna("")
    evaluations = pd.read_excel(book, "Historial_AMFE").fillna("") if "Historial_AMFE" in book.sheet_names else initial_evaluations()
    if not set(EVAL_COLS).issubset(evaluations.columns):
        raise ValueError("La hoja Historial_AMFE debe conservar sus campos originales.")
    params = pd.read_excel(book, "Parametros")
    params_base = dict(zip(params["Parámetro"], params["Valor"]))
    restored_mode = str(params_base.get("Modo_tablero", st.session_state.get("amfe_mode", "Demostración")))
    current_mode = st.session_state.get("amfe_mode", "Demostración")
    if restored_mode and restored_mode != current_mode:
        raise ValueError("El respaldo pertenece al modo " + restored_mode + ". Cambia el selector Demostración/Registro antes de restaurar.")
    restored_base = to_editor_date(params_base.get("Fecha_base_cronograma", PLAN_BASE.isoformat())) or PLAN_BASE
    plan = migrate_plan(plan, restored_base)  # Backward compatibility with V5–V8.2.
    # Permitir restaurar respaldos de la V5/V6 añadiendo columnas nuevas sin alterar datos.
    legacy_cols=MATRIX_COLS[:12]
    if set(legacy_cols).issubset(matrix.columns):
        defaults=initial_matrix().set_index('Código')
        for col in MATRIX_COLS[12:]:
            if col not in matrix.columns:
                matrix[col]=matrix['Código'].astype(str).map(defaults[col]).fillna('')
    for df, cols, label in ((matrix, MATRIX_COLS, "Matriz"), (plan, PLAN_COLS, "Plan"), (events, EVENT_COLS, "Fallas")):
        if not set(cols).issubset(df.columns):
            raise ValueError(f"La hoja {label} no contiene todas las columnas del seguimiento.")
    if len(matrix) > 200 or len(plan) > 300 or len(events) > 20000:
        raise ValueError("Se excedió el tamaño permitido de registros. Divide el historial en varios periodos.")
    # Los mínimos C1–C4 y A01–A16 solo pertenecen a la DEMOSTRACIÓN del T3.
    # Registro puede estar completamente vacío o contener cualquier número de registros válidos.
    if current_mode=='Demostración':
        if not {"C1", "C2", "C3", "C4"}.issubset(set(matrix["Código"].astype(str))):
            raise ValueError("Faltan C1–C4 en el respaldo de Demostración.")
        if plan["ID"].astype(str).isin([f"A{i:02d}" for i in range(1, 17)]).sum() < 16:
            raise ValueError("Faltan actividades A01–A16 del plan de Demostración.")
    elif (matrix.get('Origen del registro',pd.Series(dtype=str)).astype(str)=='Demostración').any():
        raise ValueError('Registro no admite cierres de Demostración. Utiliza un respaldo de Registro.')

    # No sobrescribir la copia editable en la importación; los valores oficiales
    # permanecen en official_matrix(), independiente del estado restaurado.
    # Restaurar archivos V8.1: agregar columnas para escenarios editables.
    baseline_tuples=T3_AMFE
    for j, col in enumerate(("G objetivo editable", "O objetivo editable", "D objetivo editable")):
        if col not in matrix:
            matrix[col]=matrix['Código'].astype(str).map({k:v[j] for k,v in baseline_tuples.items()})
            matrix[col]=matrix[col].fillna(pd.to_numeric(matrix[["G seguimiento", "O seguimiento", "D seguimiento"][j]],errors='coerce')).fillna(1)
    for col in ("Fecha identificación","Fecha reevaluación"):
        if col not in matrix:
            matrix[col]=""
    if "Origen del registro" not in matrix:
        matrix["Origen del registro"]="Registrado"
    for col in ("G seguimiento", "O seguimiento", "D seguimiento", "G inicial", "O inicial", "D inicial",
                "G objetivo editable", "O objetivo editable", "D objetivo editable"):
        x = pd.to_numeric(matrix[col], errors="coerce")
        if x.isna().any() or not x.between(1, 5).all():
            raise ValueError("Las valoraciones de seguimiento deben ser de 1 a 5. Corrige los valores heredados 6–10 de V7 antes de restaurar.")
        matrix[col] = x.round().astype(int)
    if not matrix['Estado de acción'].isin(STATUSES).all():
        raise ValueError("La matriz contiene estados de acción no reconocidos.")
    if matrix['Código'].duplicated().any():
        raise ValueError('Los códigos de la matriz deben ser únicos.')
    if any(not iso_date(value) for col in ['Fecha prevista','Fecha ejecutada','Fecha identificación','Fecha reevaluación'] for value in matrix[col]):
        raise ValueError('Hay una fecha inválida en la matriz. Usa AAAA-MM-DD.')
    if not matrix['Origen del registro'].isin(['Demostración','Hipótesis','Registrado','Verificado']).all():
        raise ValueError('Origen del registro no reconocido.')
    if len(evaluations)>20000:
        raise ValueError('El historial supera el límite de registros.')
    if not plan["Estado"].isin(STATUSES).all():
        raise ValueError("Hay estados PHVA no reconocidos.")
    # In V8.3, the editable PHVA schedule is not overwritten by original T3 values.
    mapping = dict(zip(params["Parámetro"], params["Valor"]))
    plan = migrate_plan(plan,restored_base)
    if plan["ID"].astype(str).duplicated().any():
        raise ValueError("El plan PHVA contiene códigos de actividad duplicados.")
    if not plan["Fase PHVA"].isin(PHASE_COLORS).all():
        raise ValueError("Hay fases PHVA que no existen en el programa.")
    if not plan["Origen / verificación"].isin(PLAN_ORIGINS).all():
        raise ValueError("Hay un origen de registro no reconocido en el PHVA.")
    for col in PLAN_DATE_COLS:
        if not all(iso_date(v) for v in plan[col]):
            raise ValueError(f"Hay fechas no válidas en {col} del cronograma.")
    for _,rec in plan.iterrows():
        a,b=to_editor_date(rec["Fecha inicio planificada"]),to_editor_date(rec["Fecha fin planificada"])
        if not a or not b or a>b:
            raise ValueError(f"Fechas previstas inválidas en actividad {rec['ID']}.")
        x,y=to_editor_date(rec["Fecha inicio real"]),to_editor_date(rec["Fecha fin real"])
        if x and y and x>y:
            raise ValueError(f"Fechas reales invertidas en actividad {rec['ID']}.")
        for col,lo,hi in (("Semana inicio",1,104),("Semana fin",1,104),("Avance %",0,100),("Horas",0,100000),("Horas ejecutadas",0,100000)):
            z=safe_number(rec[col],default=-1,lo=lo,hi=hi)
            if z==-1:
                raise ValueError(f"Valor fuera de rango en {col} ({rec['ID']}).")
        if rec["Semana fin"]<rec["Semana inicio"]:
            raise ValueError(f"Semana final anterior a inicio en {rec['ID']}.")
    st.session_state["amfe_impl_matrix"] = matrix[MATRIX_COLS].copy()
    st.session_state["amfe_impl_plan"] = plan[PLAN_COLS].copy()
    st.session_state["amfe_gantt_base"] = restored_base
    st.session_state["amfe_impl_events"] = events[EVENT_COLS].copy()
    st.session_state["amfe_impl_evaluations"] = evaluations[EVAL_COLS].copy()
    mapping = dict(zip(params["Parámetro"], params["Valor"]))
    for k in ("C1", "C2", "C3", "C4"):
        st.session_state[f"amfe_eff_{k}"] = int(safe_number(mapping.get(f"Eficacia_{k}", 80), 80, 0, 100))
    st.session_state["amfe_recovery_pct"] = int(safe_number(mapping.get("Reduccion_duracion", 62), 62, 0, 100))
    st.session_state["amfe_hours_scheduled"] = safe_number(mapping.get("Horas_programadas_seguimiento", 0), 0, 0, 1e9)
    refresh_keys()


def _restore_callback(binary: bytes) -> None:
    try:
        if len(binary) > 15 * 1024 * 1024:
            raise ValueError("El archivo supera los 15 MB permitidos para este seguimiento.")
        load_snapshot(binary)
    except Exception as exc:
        st.session_state["amfe_feedback"] = ("error", f"No se pudo importar el seguimiento: {exc}")
    else:
        st.session_state["amfe_feedback"] = ("success", "Seguimiento AMFE recuperado correctamente.")


def _reset_callback() -> None:
    mode = st.session_state.get("amfe_mode", "Demostración")
    defaults = _amfe_mode_defaults(mode)
    st.session_state["amfe_impl_matrix"] = defaults["matrix"].copy()
    st.session_state["amfe_impl_plan"] = defaults["plan"].copy()
    st.session_state["amfe_gantt_base"] = defaults["gantt_base"]
    st.session_state["amfe_gantt_mode"] = defaults["gantt_mode"]
    st.session_state["amfe_impl_events"] = defaults["events"].copy()
    st.session_state["amfe_impl_evaluations"] = defaults["evaluations"].copy()
    st.session_state["amfe_hours_scheduled"] = defaults["hours_scheduled"]
    for k in ("C1", "C2", "C3", "C4"):
        st.session_state[f"amfe_eff_{k}"] = defaults[f"eff_{k}"]
    st.session_state["amfe_recovery_pct"] = defaults["recovery_pct"]
    refresh_keys()
    _amfe_save_current_mode(mode)
    st.session_state["amfe_feedback"] = ("success", f"Se reinició el seguimiento editable del modo {mode}. Los indicadores oficiales T3 siguen intactos.")


def export_section():
    st.markdown("<div class='amfe-eyebrow'>06 · TRAZABILIDAD Y CONTINUIDAD</div>", unsafe_allow_html=True)
    st.markdown("### Guardar, recuperar y compartir el seguimiento")
    st.info("**En la versión web, los cambios del módulo son privados de la sesión** y pueden perderse si reinicias el servidor. Descarga el Excel y vuelve a cargarlo para continuar. La base histórica y las proyecciones oficiales no se modifican.")
    if "amfe_feedback" in st.session_state:
        kind, message = st.session_state.pop("amfe_feedback")
        (st.success if kind == "success" else st.error)(message)
    safe_mode='DEMO' if st.session_state.get('amfe_mode')=='Demostración' else 'REGISTRO'
    st.download_button(
        "⬇ Guardar seguimiento completo en Excel",
        snapshot_bytes(),
        file_name=f"CROSLAND_AMFE_SEGUIMIENTO_{safe_mode}_{date.today():%Y%m%d}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        type="primary",
        width="stretch",
    )
    uploaded = st.file_uploader("Restaurar un Excel de seguimiento exportado desde este mismo modo", type=["xlsx"], key=f"amfe_restore_file_{st.session_state.get("amfe_mode","Demostración")}")
    if uploaded is not None:
        st.button("Restaurar seguimiento desde este Excel", key="amfe_restore_button", on_click=_restore_callback, args=(uploaded.getvalue(),))
    with st.expander("Reiniciar los datos editables de AMFE"):
        st.warning("Esto reinicia únicamente la matriz de seguimiento, el plan PHVA y los registros de la sesión. No altera los resultados históricos ni el modelo T3.")
        confirm = st.checkbox("Confirmo que exporté mi respaldo, si corresponde", key="amfe_confirm_reset")
        st.button("Restablecer módulo de implementación", disabled=not confirm, key="amfe_confirm_reset_button", on_click=_reset_callback)


def render_amfe_implementation():
    print_css()
    st.markdown("""<style>
      .amfe-head{background:linear-gradient(115deg,#06162F,#0B315F 45%,#087A9B)!important;border:1px solid #286CA3!important;box-shadow:0 20px 38px rgba(2,25,54,.2)!important}
      .amfe-head-dot{font-size:13px;color:#29D7A4;margin:0 8px}
      .amfe-head .amfe-chip{background:rgba(255,255,255,.09)!important;border:1px solid rgba(135,204,246,.25)!important}
      .amfe-mode-banner{display:flex;align-items:center;justify-content:space-between;gap:16px;border-radius:12px;padding:13px 18px;margin:12px 0 19px;font-size:13px;line-height:1.55;border:1px solid #B5D9F5;background:#ECF6FF;color:#103B69}
      .amfe-mode-banner b{font-size:12px;letter-spacing:.5px}.amfe-mode-banner span{font-size:12px}
      .amfe-mode-registro{border-color:#A0DDCB;background:#E9F9F3;color:#075A47}
      .amfe-mode-demo{border-color:#9EC8FA;background:#EAF2FF;color:#113D78}
      .amfe-empty-matrix{border:1px solid #C9D9EC;overflow-x:auto;border-radius:13px;background:#fff}
      .amfe-empty-matrix .amfe-compare-table{min-width:1250px}
      .amfe-empty-matrix th{background:#123E6D!important;color:#F1F8FF!important;white-space:nowrap}
      .amfe-empty-matrix th:nth-child(n+5):nth-child(-n+8){background:#E6AE3B!important;color:#302100!important}
      .amfe-empty-matrix th:nth-child(n+9):nth-child(-n+12){background:#1C9E99!important;color:white!important}
      .amfe-empty-grid{padding:36px 20px;display:flex;gap:6px;flex-direction:column;text-align:center;align-items:center;color:#284C70}
      .amfe-empty-grid b{font-size:17px;color:#0A3970}.amfe-empty-grid span{font-size:13px;color:#66809B}
      div[data-testid='stTabs'] button[data-baseweb='tab']{font-weight:700!important;font-size:.86rem!important}
    </style>""",unsafe_allow_html=True)
    st.markdown(
        """<div class='amfe-head'>
        <div class='amfe-kicker'>CROSLAND INSIGHT 360 <span class='amfe-head-dot'>●</span> P1 / CONFIABILIDAD Y MANTENIMIENTO</div>
        <h2>AMFE <span style='color:#76E2FF'>CONTROL TOWER</span></h2>
        <p>Gestión de riesgos del ensamblaje · identificación de fallas, evaluación G × O × D, planes preventivos PHVA y trazabilidad de la implementación.</p>
        <div class='amfe-subgrid'>
            <div class='amfe-chip'><b>01 · DETECCIÓN</b>Modos de falla y causas raíz</div>
            <div class='amfe-chip'><b>02 · CRITICIDAD</b>IPR AS IS y reevaluación</div>
            <div class='amfe-chip'><b>03 · INTERVENCIÓN</b>Acciones, fechas y responsables</div>
            <div class='amfe-chip'><b>04 · SEGUIMIENTO</b>Evidencia, alertas y PHVA</div>
        </div>
        </div>""",
        unsafe_allow_html=True,
    )
    st.caption("Módulo complementario al P1 existente. Datos originales T3 protegidos · Seguimiento editable por visitante · Exportación y restauración en Excel.")
    st.radio('Fuente del tablero de implementación', options=['Demostración','Registro'], horizontal=True, key='amfe_mode', help='Demostración usa ejemplos ilustrativos; Registro parte de una plantilla editable para documentar la implementación real.')
    init_session()  # selector procesado ANTES de construir cualquier tabla del modo seleccionado
    amfe_mode = st.session_state.get('amfe_mode','Demostración')
    st.markdown(f"<div class='amfe-mode-banner amfe-mode-{'demo' if amfe_mode=='Demostración' else 'registro'}'><b>{'● DEMOSTRACIÓN · REFERENCIA T3' if amfe_mode=='Demostración' else '● REGISTRO · DATOS DE USUARIO'}</b><span>{'Ejemplos explicativos; cifras del T3 protegidas y no equivalentes a ejecución observada.' if amfe_mode=='Demostración' else 'Matriz, comparativa, Gantt y simulador empiezan sin resultados y se construyen solo con las fichas registradas.'}</span></div>", unsafe_allow_html=True)

    tabs = st.tabs([
        "◎ Resumen ejecutivo",
        "⇄ Comparativa AS IS / TO BE",
        "◬ Criterios G-O-D",
        "◈ Ficha y matriz AMFE",
        "▦ Implementación PHVA",
        "⚙ Registro de fallas",
        "↗ Simulador dinámico",
        "⇩ Guardar / Restaurar",
    ])
    with tabs[0]:
        executive_section()
    with tabs[1]:
        comparison_section()
    with tabs[2]:
        criteria_section()
    with tabs[3]:
        risk_section()
    with tabs[4]:
        plan_section()
    with tabs[5]:
        events_section()
    with tabs[6]:
        sim_section()
    with tabs[7]:
        export_section()
