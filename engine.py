"""CROSLAND 360: reliable Excel -> SQLite integration, KPIs and finance."""
from __future__ import annotations

import hashlib
import io
import json
import math
import re
import sqlite3
import unicodedata
from datetime import date, datetime
from pathlib import Path

import pandas as pd
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill

MONTHS = ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"]
MONTH_LOOKUP = {m.lower(): i + 1 for i, m in enumerate(MONTHS)}
PROBLEMS = {"P1": "Confiabilidad · AMFE", "P2": "Inventarios · MRP", "P3": "Calidad PDI · 5S"}
APP_DIR = Path(__file__).resolve().parent
DB_PATH = APP_DIR / "database" / "crosland.sqlite3"


def clean(value):
    return unicodedata.normalize("NFKD", str(value or "")).encode("ascii", "ignore").decode().strip().lower()


def num(value, default=0.0):
    if value is None or isinstance(value, bool):
        return default
    if isinstance(value, (int, float)):
        return float(value) if math.isfinite(float(value)) else default
    try:
        s = str(value).strip().replace("S/", "").replace("%", "").replace(" ", "")
        if "," in s and "." in s:
            s = s.replace(",", "") if s.rfind(".") > s.rfind(",") else s.replace(".", "").replace(",", ".")
        elif "," in s:
            s = s.replace(",", ".")
        return float(s)
    except (TypeError, ValueError):
        return default


def integer(value, default=0):
    return int(round(num(value, default)))


def month_of(value):
    if isinstance(value, datetime):
        return value.month
    if isinstance(value, date):
        return value.month
    if isinstance(value, (int, float)):
        return int(value) if 1 <= value <= 12 else 0
    s = clean(value)
    if s in MONTH_LOOKUP:
        return MONTH_LOOKUP[s]
    for k, v in MONTH_LOOKUP.items():
        if s.startswith(k[:3]):
            return v
    return 0


def date_of(value, fallback_year=2025, fallback_month=1):
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, (int, float)) and 35000 < value < 100000:
        from openpyxl.utils.datetime import from_excel
        try:
            return from_excel(value).date().isoformat()
        except ValueError:
            pass
    s = str(value or "").strip()
    if s:
        try:
            return pd.to_datetime(s, dayfirst=not bool(re.match(r"^\d{4}-", s))).date().isoformat()
        except (ValueError, TypeError):
            pass
    return f"{fallback_year:04d}-{max(1, fallback_month):02d}-01"


def get_connection(db_path=DB_PATH):
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=20, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init_db(db_path=DB_PATH):
    with get_connection(db_path) as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS imports (
          sha256 TEXT PRIMARY KEY, name TEXT NOT NULL, imported_at TEXT NOT NULL,
          rows_inserted INTEGER NOT NULL, summary TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS events (
          problem TEXT NOT NULL, event_id TEXT NOT NULL,
          day TEXT NOT NULL, year INTEGER NOT NULL, month INTEGER NOT NULL,
          model TEXT NOT NULL DEFAULT '', equipment TEXT NOT NULL DEFAULT '',
          area TEXT NOT NULL DEFAULT '', kind TEXT NOT NULL DEFAULT '',
          cause TEXT NOT NULL DEFAULT '', severity TEXT NOT NULL DEFAULT '',
          downtime REAL NOT NULL DEFAULT 0, units REAL NOT NULL DEFAULT 0,
          cost REAL NOT NULL DEFAULT 0, status TEXT NOT NULL DEFAULT 'Registrado',
          source TEXT NOT NULL DEFAULT '', origin TEXT NOT NULL DEFAULT 'Excel',
          metadata TEXT NOT NULL DEFAULT '{}', updated_at TEXT NOT NULL,
          PRIMARY KEY(problem,event_id));
        CREATE INDEX IF NOT EXISTS idx_events_date ON events(problem,year,month);
        CREATE TABLE IF NOT EXISTS inventory (
          year INTEGER NOT NULL, month INTEGER NOT NULL, model TEXT NOT NULL,
          opening REAL NOT NULL DEFAULT 0, receipts REAL NOT NULL DEFAULT 0,
          demand REAL NOT NULL DEFAULT 0, closing REAL NOT NULL DEFAULT 0,
          objective REAL NOT NULL DEFAULT 0, cost REAL NOT NULL DEFAULT 0,
          source TEXT NOT NULL DEFAULT '', updated_at TEXT NOT NULL,
          PRIMARY KEY(year,month,model));
        CREATE TABLE IF NOT EXISTS quality (
          year INTEGER NOT NULL, month INTEGER NOT NULL, model TEXT NOT NULL,
          inspected REAL NOT NULL DEFAULT 0, defective REAL NOT NULL DEFAULT 0,
          rework REAL NOT NULL DEFAULT 0, cost REAL NOT NULL DEFAULT 0,
          source TEXT NOT NULL DEFAULT '', updated_at TEXT NOT NULL,
          PRIMARY KEY(year,month,model));
        CREATE TABLE IF NOT EXISTS monthly (
          year INTEGER NOT NULL, month INTEGER NOT NULL,
          sales REAL NOT NULL DEFAULT 0, receipts REAL NOT NULL DEFAULT 0,
          stock REAL NOT NULL DEFAULT 0, assembled REAL NOT NULL DEFAULT 0,
          work_hours REAL NOT NULL DEFAULT 0,
          source TEXT NOT NULL DEFAULT '', updated_at TEXT NOT NULL,
          PRIMARY KEY(year,month));
        CREATE TABLE IF NOT EXISTS mrp_monthly (
          year INTEGER NOT NULL, month INTEGER NOT NULL,
          demand REAL NOT NULL DEFAULT 0, receipts_asis REAL NOT NULL DEFAULT 0,
          receipts_tobe REAL NOT NULL DEFAULT 0, excess_asis REAL NOT NULL DEFAULT 0,
          excess_tobe REAL NOT NULL DEFAULT 0, overstock_asis REAL NOT NULL DEFAULT 0,
          overstock_tobe REAL NOT NULL DEFAULT 0, holding_asis REAL NOT NULL DEFAULT 0,
          holding_tobe REAL NOT NULL DEFAULT 0,
          source TEXT NOT NULL, updated_at TEXT NOT NULL,
          PRIMARY KEY(year,month));
        CREATE TABLE IF NOT EXISTS actions (
          id INTEGER PRIMARY KEY AUTOINCREMENT, problem TEXT NOT NULL,
          title TEXT NOT NULL, owner TEXT NOT NULL DEFAULT 'Por asignar',
          priority TEXT NOT NULL DEFAULT 'Media', stage TEXT NOT NULL DEFAULT 'Pendiente',
          due TEXT NOT NULL DEFAULT '', details TEXT NOT NULL DEFAULT '',
          created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS idx_actions_stage ON actions(problem,stage);
        CREATE TABLE IF NOT EXISTS plan_progress (
          task_id TEXT PRIMARY KEY, completed INTEGER NOT NULL DEFAULT 0,
          updated_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS finance (
          problem TEXT PRIMARY KEY, investment REAL NOT NULL,
          baseline REAL NOT NULL, projected REAL NOT NULL, savings REAL NOT NULL,
          van REAL NOT NULL, irr_month REAL NOT NULL, bc REAL NOT NULL,
          payback REAL NOT NULL, cok_year REAL NOT NULL,
          source TEXT NOT NULL, updated_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS cashflows (
          problem TEXT NOT NULL, period INTEGER NOT NULL,
          asis_cost REAL NOT NULL DEFAULT 0, tobe_cost REAL NOT NULL DEFAULT 0,
          savings REAL NOT NULL DEFAULT 0, opex REAL NOT NULL DEFAULT 0,
          investment REAL NOT NULL DEFAULT 0, cashflow REAL NOT NULL DEFAULT 0,
          source TEXT NOT NULL, updated_at TEXT NOT NULL,
          PRIMARY KEY(problem, period));
        CREATE TABLE IF NOT EXISTS projections (
          problem TEXT NOT NULL, metric TEXT NOT NULL,
          actual REAL NOT NULL, reference REAL NOT NULL, projected REAL NOT NULL,
          unit TEXT NOT NULL, source TEXT NOT NULL, updated_at TEXT NOT NULL,
          PRIMARY KEY(problem,metric));
        """)


def _now():
    return datetime.now().isoformat(timespec="seconds")


def _rowdict(row, headers):
    return {headers[j]: row[j] if j < len(row) else None for j in range(len(headers))}


def _header_position(rows, required, max_scan=12):
    for i, row in enumerate(rows[:max_scan]):
        names = {clean(v) for v in row if v is not None}
        if required.issubset(names):
            return i
    return None


def _get(d, *names, default=None):
    for x in names:
        if clean(x) in d:
            v = d[clean(x)]
            if v is not None:
                return v
    return default


def _valid_year(year):
    return 2000 <= int(year) <= 2100


def _sheet_kind(name, rows):
    alias = clean(name).replace(" ", "_")
    if alias in {"p1_eventos", "mantenimiento_eventos"}:
        return "P1"
    if alias in {"p2_eventos", "inventario_eventos"}:
        return "P2"
    if alias in {"p4_eventos", "calidad_eventos", "p3_calidad_eventos"}:
        return "P3"
    if alias == "p3_eventos":
        fields = {clean(x) for r in rows[:8] for x in r if x is not None}
        return "P3" if "severidad" in fields or "reproceso min" in fields else None
    if alias in {"p2_inventario", "inventario"}:
        return "inventory"
    if alias in {"p4_calidad", "p3_calidad", "calidad_mensual"}:
        return "quality"
    if alias in {"02_maestro_mensual", "resumen_mensual"}:
        return "monthly"
    if alias in {"proyecciones", "escenarios"}:
        return "projections"
    return None


def ingest_excel(binary: bytes, filename: str, db_path=DB_PATH):
    """Atomic, idempotent import of known master or normalized workbook; skip unrelated sheets."""
    init_db(db_path)
    digest = hashlib.sha256(binary).hexdigest()
    with get_connection(db_path) as conn:
        old = conn.execute("SELECT name,rows_inserted FROM imports WHERE sha256=?", (digest,)).fetchone()
        if old:
            return {"duplicate": True, "rows": 0, "detail": f"Archivo ya importado: {old['name']}"}
    try:
        book = load_workbook(io.BytesIO(binary), read_only=False, data_only=True)
    except Exception as ex:
        raise ValueError(f"Excel no válido: {ex}") from ex
    counts = {"P1": 0, "P2": 0, "P3": 0, "inventory": 0, "quality": 0, "monthly": 0, "finance": 0, "projections": 0}
    with get_connection(db_path) as c:
        for sheet in book:
            if sheet.max_row < 2:
                continue
            rows = list(sheet.values)
            kind = _sheet_kind(sheet.title, rows)
            if kind is None:
                continue
            required = ({"obs_id", "fecha"} if kind in PROBLEMS else
                        {"problema", "indicador"} if kind == "projections" else
                        {"mes"} if kind == "monthly" else {"mes", "modelo"})
            header_i = _header_position(rows, required)
            if header_i is None:
                continue
            columns = [clean(v) for v in rows[header_i]]
            for raw in rows[header_i + 1:]:
                if not any(v is not None for v in raw):
                    continue
                d = _rowdict(raw, columns)
                if kind in PROBLEMS:
                    raw_id = str(_get(d, "Obs_ID", default="") or "").strip()
                    if not raw_id or raw_id.lower().startswith("total"):
                        continue
                    # Old P4 ids are preserved as provenance; reporting is always P3.
                    dt = date_of(_get(d, "Fecha"), 2025)
                    yr, mo = int(dt[:4]), int(dt[5:7])
                    if not _valid_year(yr):
                        continue
                    event_id = f"{yr}-{raw_id}"
                    downtime = num(_get(d, "Horas inactivas", "Horas", default=0)) if kind == "P1" else 0
                    cost = num(_get(d, "Impacto económico", "Impacto económico evento", "Impacto evento", default=None), None)
                    if cost is None:
                        if kind == "P1":
                            cost = downtime * num(_get(d, "Costo h proceso")) + num(_get(d, "Repuestos")) + num(_get(d, "Servicio externo")) + num(_get(d, "HE persona")) * num(_get(d, "Tarifa HE"))
                        elif kind == "P2":
                            cost = num(_get(d, "Urgencia")) + num(_get(d, "Margen perdido")) + num(_get(d, "Almacenamiento evento")) + num(_get(d, "Costo oportunidad evento"))
                        else:
                            cost = num(_get(d, "Repuestos")) + num(_get(d, "MO")) + num(_get(d, "Pintura")) + num(_get(d, "Costo NC"))
                    meta = {str(k): str(v)[:120] for k, v in d.items() if v is not None and k in {"s", "o", "d", "ipr", "accion", "descripcion"}}
                    meta["id_origen"] = raw_id
                    c.execute("""INSERT INTO events(problem,event_id,day,year,month,model,equipment,area,kind,cause,severity,downtime,units,cost,status,source,origin,metadata,updated_at)
                      VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(problem,event_id) DO UPDATE SET day=excluded.day,year=excluded.year,month=excluded.month,model=excluded.model,equipment=excluded.equipment,area=excluded.area,kind=excluded.kind,cause=excluded.cause,severity=excluded.severity,downtime=excluded.downtime,units=excluded.units,cost=excluded.cost,source=excluded.source,metadata=excluded.metadata,updated_at=excluded.updated_at""",
                      (kind, event_id, dt, yr, mo, str(_get(d, "Modelo", default="") or ""), str(_get(d, "Equipo", default="") or ""), str(_get(d, "Area", "Área", default="") or ""), str(_get(d, "Tipo", "Tipo falla", default="") or ""), str(_get(d, "Causa registrada", "Causa", default="") or ""), str(_get(d, "Severidad", default="") or ""), downtime, num(_get(d, "Unid. afectadas", "Unidades", default=0)), cost, "Registrado", filename, "Excel", json.dumps(meta, ensure_ascii=False), _now()))
                elif kind == "projections":
                    problem = str(_get(d,"Problema",default="") or "").strip().upper()
                    metric = str(_get(d,"Indicador",default="") or "").strip()
                    if problem not in PROBLEMS or not metric:
                        continue
                    c.execute("""INSERT INTO projections VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(problem,metric) DO UPDATE SET actual=excluded.actual,reference=excluded.reference,projected=excluded.projected,unit=excluded.unit,source=excluded.source,updated_at=excluded.updated_at""",
                        (problem,metric,num(_get(d,"As Is")),num(_get(d,"Referencia")),num(_get(d,"To Be")),str(_get(d,"Unidad") or ""),filename,_now()))
                else:
                    mo = month_of(_get(d, "Mes"))
                    yr = integer(_get(d, "Año", "Ano", default=2025))
                    if mo == 0 or not _valid_year(yr):
                        continue
                    if kind == "inventory":
                        model = str(_get(d, "Modelo", default="") or "").strip()
                        if not model:
                            continue
                        c.execute("""INSERT INTO inventory(year,month,model,opening,receipts,demand,closing,objective,cost,source,updated_at)
                            VALUES(?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(year,month,model) DO UPDATE SET opening=excluded.opening,receipts=excluded.receipts,demand=excluded.demand,closing=excluded.closing,objective=excluded.objective,cost=excluded.cost,source=excluded.source,updated_at=excluded.updated_at""",
                            (yr, mo, model, num(_get(d,"Stock inicial")), num(_get(d,"Recepciones")), num(_get(d,"Demanda")), num(_get(d,"Stock final")), num(_get(d,"Stock objetivo")), num(_get(d,"Impacto holding")), filename, _now()))
                    elif kind == "quality":
                        model = str(_get(d, "Modelo", default="") or "").strip()
                        if not model:
                            continue
                        c.execute("""INSERT INTO quality(year,month,model,inspected,defective,rework,cost,source,updated_at)
                           VALUES(?,?,?,?,?,?,?,?,?) ON CONFLICT(year,month,model) DO UPDATE SET inspected=excluded.inspected,defective=excluded.defective,rework=excluded.rework,cost=excluded.cost,source=excluded.source,updated_at=excluded.updated_at""",
                           (yr,mo,model,num(_get(d,"Inspeccionadas PDI","Inspeccionadas")),num(_get(d,"No conformes")),num(_get(d,"Reprocesos")),num(_get(d,"Impacto económico","Costo anual")),filename,_now()))
                    elif kind == "monthly":
                        c.execute("""INSERT INTO monthly(year,month,sales,receipts,stock,assembled,work_hours,source,updated_at)
                           VALUES(?,?,?,?,?,?,?,?,?) ON CONFLICT(year,month) DO UPDATE SET sales=excluded.sales,receipts=excluded.receipts,stock=excluded.stock,assembled=excluded.assembled,work_hours=excluded.work_hours,source=excluded.source,updated_at=excluded.updated_at""",
                           (yr,mo,num(_get(d,"Ventas")),num(_get(d,"Recepciones")),num(_get(d,"Stock final")),num(_get(d,"Ensambladas")),num(_get(d,"Horas programadas")),filename,_now()))
                counts[kind] += 1
        counts["finance"] += _ingest_finance(book, c, filename)
        counts["projections"] += _ingest_simulation(book, c, filename)
        total = sum(counts.values())
        if not total:
            raise ValueError("No se encontraron hojas compatibles. Descarga la plantilla y revisa nombres y encabezados.")
        c.execute("INSERT INTO imports VALUES (?,?,?,?,?)", (digest, filename, _now(), total, json.dumps({k:v for k,v in counts.items() if v}, ensure_ascii=False)))
    return {"duplicate": False, "rows": total, "detail": {k:v for k,v in counts.items() if v}}


def _ingest_finance(wb, conn, filename):
    specs = [
      ("P1", "Evaluación 1.11", {"investment":"B5","baseline":28069.58,"projected":8459.34655,"savings":"H5","van":"B7","irr_month":"E7","bc":"B9","payback":"H9","cok_year":"E5"}),
      ("P2", "Resultados 2.11", {"investment":"C5","baseline":"C6","projected":"C7","savings":"C8","van":"C12","irr_month":"C13","bc":"C15","payback":"C16","cok_year":"C10"}),
      ("P3", "Evaluación 3.11", {"investment":"C5","baseline":"C6","projected":"C7","savings":"C8","van":"C12","irr_month":"C13","bc":"C15","payback":"C17","cok_year":"C10"}),
    ]
    count=0
    for p, name, cells in specs:
        if name not in wb.sheetnames:
            continue
        s=wb[name]
        vals={k: num(s[v].value if isinstance(v,str) else v) for k,v in cells.items()}
        conn.execute("""INSERT INTO finance VALUES(?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(problem) DO UPDATE SET investment=excluded.investment,baseline=excluded.baseline,projected=excluded.projected,savings=excluded.savings,van=excluded.van,irr_month=excluded.irr_month,bc=excluded.bc,payback=excluded.payback,cok_year=excluded.cok_year,source=excluded.source,updated_at=excluded.updated_at""",
            (p,*(vals[k] for k in ("investment","baseline","projected","savings","van","irr_month","bc","payback","cok_year")),filename,_now()))
        count += 1
        # Read the original monthly incremental cash flow, not an invented
        # annual average. Periods t=1-2 are implementation months.
        if "Flujo de caja" in wb.sheetnames:
            flow=wb["Flujo de caja"]
            locations={
              "P1":dict(asis=6,tobe=7,savings=8,opex=9,investment=11,cashflow=12),
              "P2":dict(asis=8,tobe=9,savings=12,opex=13,investment=16,cashflow=17),
              "P3":dict(asis=8,tobe=9,savings=10,opex=11,investment=21,cashflow=12),
            }[p]
            candidates=[]
            for t,col in enumerate(range(3,18)):
                data={k:num(flow.cell(row,col).value,0) for k,row in locations.items()}
                if t==0 and abs(data["investment"])<.01:
                    candidates=[];break
                candidates.append((p,t,*(data[k] for k in ("asis","tobe","savings","opex","investment","cashflow")),filename,_now()))
            if candidates and len(candidates)==15:
                # Fully replace the horizon for this problem, never mix 2025
                # and a subsequent edition of the finance spreadsheet.
                conn.execute("DELETE FROM cashflows WHERE problem=?",(p,))
                conn.executemany("INSERT INTO cashflows VALUES(?,?,?,?,?,?,?,?,?,?)",candidates)
    return count


def _ingest_simulation(wb, conn, filename):
    count=0
    if "Panel MRP" in wb.sheetnames:
        ws=wb["Panel MRP"]
        for metric,row,unit,transform in [
          ("Sobrestock",6,"%",100),("Quiebres",8,"eventos",1),
          ("Recepciones oportunas",9,"%",100)]:
            a=num(ws[f"B{row}"].value,None);b=num(ws[f"C{row}"].value,None)
            if a is None or b is None:continue
            raw_reference=ws[f"D{row}"].value
            # The workbook's D8 is "3.58%*" (a DIFFERENT denominator),
            # not a goal of zero stockout events. T3's event goal is 4.
            if metric=="Quiebres":
                ref=4.0
            else:
                ref=num(raw_reference,None)
                if ref is None:
                    old=conn.execute("SELECT reference FROM projections WHERE problem='P2' AND metric=?",(metric,)).fetchone()
                    ref=(float(old[0])/transform) if old else (a if metric=="Recepciones oportunas" else 0.0)
            conn.execute("""INSERT INTO projections VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(problem,metric) DO UPDATE SET actual=excluded.actual,reference=excluded.reference,projected=excluded.projected,unit=excluded.unit,source=excluded.source,updated_at=excluded.updated_at""",
              ("P2",metric,a*transform,ref*transform,b*transform,unit,filename,_now()))
            count+=1
        for row in range(21,33):
            mo=month_of(ws[f"A{row}"].value)
            if not mo:continue
            metrics=[num(ws.cell(row,col).value) for col in range(2,11)]
            conn.execute("""INSERT INTO mrp_monthly VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)
              ON CONFLICT(year,month) DO UPDATE SET demand=excluded.demand,receipts_asis=excluded.receipts_asis,receipts_tobe=excluded.receipts_tobe,excess_asis=excluded.excess_asis,excess_tobe=excluded.excess_tobe,overstock_asis=excluded.overstock_asis,overstock_tobe=excluded.overstock_tobe,holding_asis=excluded.holding_asis,holding_tobe=excluded.holding_tobe,source=excluded.source,updated_at=excluded.updated_at""",
              (2025,mo,*metrics,filename,_now()))
            count+=1
    if "Resumen" in wb.sheetnames and "Parámetros" in wb.sheetnames and "Base 36 segmentos" in wb.sheetnames:
        ws=wb["Resumen"]
        for metric,row,unit in [("Tasa de no conformidad",8,"%"),("First Pass Yield",9,"%"),("Unidades no conformes",7,"unidades")]:
            a=num(ws[f"C{row}"].value,None);b=num(ws[f"E{row}"].value,None)
            if a is None or b is None:continue
            conn.execute("""INSERT INTO projections VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(problem,metric) DO UPDATE SET actual=excluded.actual,reference=excluded.reference,projected=excluded.projected,unit=excluded.unit,source=excluded.source,updated_at=excluded.updated_at""",
              ("P3",metric,a,num(ws[f"D{row}"].value),b,unit,filename,_now()))
            count+=1
    return count


def seed_finance(db_path=DB_PATH):
    data = [
      ("P1",12496.48,28069.58,8459.34655,19610.23345,5448.42796,.05233985,1.435997,10.86967,.124258),
      ("P2",6612.90,182674.40,108086.63333,74587.76667,62394.74386,.42074209,9.801138,3.45164,.124258),
      ("P3",5020,205185,162225.28853,42959.71147,34292.05199,.31342797,7.831086,4.57119,.124258),
    ]
    init_db(db_path)
    with get_connection(db_path) as conn:
        for row in data:
            conn.execute("INSERT OR IGNORE INTO finance VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", (*row,"Informe T3 · evaluación económica ex ante",_now()))
        for row in [
          ("P1","Tasa de inactividad",4.32,2.50,.87,"%"),
          ("P1","Fallas anuales",60,33,31.20,"fallas"),
          ("P1","Horas inactivas",216.25,125.20,43.80,"horas"),
          ("P1","MTTR",3.60,1.55,1.40,"h/falla"),
          ("P2","Sobrestock",8.87,5.93,6.21,"%"),
          ("P2","Quiebres",12,4,4,"eventos"),
          ("P2","Recepciones oportunas",78.33,94.53,84.17,"%"),
          ("P3","Tasa de no conformidad",3.87,2.67,2.57,"%"),
          ("P3","First Pass Yield",96.13,97.33,97.43,"%"),
          ("P3","Unidades no conformes",4384,0,2915,"unidades"),
          ("P3","Incidencias operativas",80,55,49.70,"eventos"),
        ]:
            conn.execute("INSERT OR IGNORE INTO projections VALUES (?,?,?,?,?,?,?,?)", (*row,"Informe T3 · escenario simulado",_now()))


def read_frame(table, db_path=DB_PATH, where="", params=()):
    if table not in {"events","inventory","quality","monthly","mrp_monthly","actions","plan_progress","finance","cashflows","projections","imports"}:
        raise ValueError("Tabla no permitida")
    with get_connection(db_path) as c:
        return pd.read_sql_query(f"SELECT * FROM {table} {where}", c, params=params)


def available_years(db_path=DB_PATH):
    with get_connection(db_path) as c:
        values = c.execute("SELECT year FROM events UNION SELECT year FROM inventory UNION SELECT year FROM quality UNION SELECT year FROM monthly ORDER BY year DESC").fetchall()
    return [int(r[0]) for r in values] or [2025]


def kpis(year=2025, db_path=DB_PATH):
    ev=read_frame("events",db_path,"WHERE year=?",(year,))
    iv=read_frame("inventory",db_path,"WHERE year=?",(year,))
    q=read_frame("quality",db_path,"WHERE year=?",(year,))
    m=read_frame("monthly",db_path,"WHERE year=?",(year,))
    e1=ev[ev.problem=="P1"] if not ev.empty else ev
    e2=ev[ev.problem=="P2"] if not ev.empty else ev
    e3=ev[ev.problem=="P3"] if not ev.empty else ev
    downtime=float(e1.downtime.sum()) if len(e1) else 0
    # 2025 reference capacity 5008 h; in subsequent years prefer explicit program hours.
    hours=float(m.work_hours.sum()) if len(m) and float(m.work_hours.sum())>0 else (5008 if year==2025 else 0)
    inventory_demand=float(iv.demand.sum()) if len(iv) else 0
    overstock_excess=float((iv.receipts-iv.demand).clip(lower=0).sum()) if len(iv) else 0
    inspected=float(q.inspected.sum()) if len(q) else 0
    defective=float(q.defective.sum()) if len(q) else 0
    return {
       "year":year, "events":ev, "inventory":iv, "quality":q, "monthly":m,
       "p1":{"count":len(e1),"hours":downtime,"program_hours":hours,"rate":100*downtime/hours if hours else None,"mttr":downtime/len(e1) if len(e1) else None,"cost":float(e1.cost.sum()) if len(e1) else 0},
       "p2":{"count":len(e2),"rate":100*overstock_excess/inventory_demand if inventory_demand else None,"excess":overstock_excess,"demand":inventory_demand,"receipts":float(iv.receipts.sum()) if len(iv) else 0,"stockouts":len(e2[e2.kind.str.contains("quiebre",case=False,na=False) & ~e2.kind.str.contains("riesgo",case=False,na=False)]) if len(e2) else 0},
       "p3":{"count":len(e3),"inspected":inspected,"defective":defective,"rate":100*defective/inspected if inspected else None,"fpy":100*(1-defective/inspected) if inspected else None,"cost_events":float(e3.cost.sum()) if len(e3) else 0},
    }


def add_action(problem,title,owner,priority,stage,due,details,db_path=DB_PATH):
    with get_connection(db_path) as c:
        c.execute("INSERT INTO actions(problem,title,owner,priority,stage,due,details,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?)",
          (problem,title.strip(),owner.strip(),priority,stage,str(due or ""),details.strip(),_now(),_now()))


def update_action(action_id,stage,db_path=DB_PATH):
    if stage not in {"Pendiente","En ejecución","En revisión","Completada"}:
        raise ValueError("Estado inválido")
    with get_connection(db_path) as c:
        c.execute("UPDATE actions SET stage=?,updated_at=? WHERE id=?",(stage,_now(),int(action_id)))


def set_plan_progress(task_id,completed,db_path=DB_PATH):
    if not re.fullmatch(r"P[123]-A\d{2}",task_id):
        raise ValueError("Identificador de acción no válido")
    with get_connection(db_path) as c:
        c.execute("""INSERT INTO plan_progress(task_id,completed,updated_at) VALUES(?,?,?)
          ON CONFLICT(task_id) DO UPDATE SET completed=excluded.completed,updated_at=excluded.updated_at""",
          (task_id,int(bool(completed)),_now()))


def add_event(problem,day,model,equipment,kind,cause,severity,downtime,units,cost,db_path=DB_PATH):
    if problem not in PROBLEMS:
        raise ValueError("Problema inválido")
    dt=date_of(day)
    ident=f"{problem}-MAN-{datetime.now():%Y%m%d%H%M%S%f}"
    with get_connection(db_path) as c:
        c.execute("""INSERT INTO events(problem,event_id,day,year,month,model,equipment,area,kind,cause,severity,downtime,units,cost,status,source,origin,metadata,updated_at)
           VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
           (problem,ident,dt,int(dt[:4]),int(dt[5:7]),model,equipment,"",kind,cause,severity,float(downtime),float(units),float(cost),"Registrado","Registro web","Manual","{}",_now()))
    return ident


def save_inventory(year,month,model,opening,receipts,demand,closing,objective,db_path=DB_PATH):
    if not model.strip() or not 1 <= int(month) <= 12 or not _valid_year(year):
        raise ValueError("Periodo o modelo inválido")
    with get_connection(db_path) as c:
        c.execute("""INSERT INTO inventory VALUES (?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(year,month,model) DO UPDATE SET opening=excluded.opening,receipts=excluded.receipts,demand=excluded.demand,closing=excluded.closing,objective=excluded.objective,cost=excluded.cost,source=excluded.source,updated_at=excluded.updated_at""",
             (int(year),int(month),model.strip(),float(opening),float(receipts),float(demand),float(closing),float(objective),0.0,"Registro web",_now()))


def save_quality(year,month,model,inspected,defective,rework,db_path=DB_PATH):
    if not model.strip() or not 1 <= int(month) <= 12 or not _valid_year(year):
        raise ValueError("Periodo o modelo inválido")
    if float(defective)>float(inspected):
        raise ValueError("Las unidades no conformes no pueden superar las inspeccionadas")
    with get_connection(db_path) as c:
        c.execute("""INSERT INTO quality VALUES (?,?,?,?,?,?,?,?,?) ON CONFLICT(year,month,model) DO UPDATE SET inspected=excluded.inspected,defective=excluded.defective,rework=excluded.rework,cost=excluded.cost,source=excluded.source,updated_at=excluded.updated_at""",
             (int(year),int(month),model.strip(),float(inspected),float(defective),float(rework),0.0,"Registro web",_now()))


def export_data(tables=("events","inventory","quality","monthly","mrp_monthly","actions","plan_progress","finance","cashflows","projections"),db_path=DB_PATH):
    buff=io.BytesIO()
    with pd.ExcelWriter(buff,engine="openpyxl") as writer:
        for table in tables:
            read_frame(table,db_path).to_excel(writer,sheet_name=table,index=False)
        for ws in writer.book:
            ws.freeze_panes="A2"
            ws.auto_filter.ref=ws.dimensions
            for cell in ws[1]:
                cell.fill=PatternFill("solid",fgColor="0B2354")
                cell.font=Font(color="FFFFFF",bold=True)
            for col in ws.columns:
                ws.column_dimensions[col[0].column_letter].width=min(34,max(14,max(len(str(c.value or "")) for c in list(col)[:100])+2))
    return buff.getvalue()


def template_bytes():
    definitions={
      "MANTENIMIENTO_EVENTOS":["Obs_ID","Fecha","Modelo","Equipo","Área","Tipo","Causa","Horas inactivas","Impacto económico","Severidad"],
      "INVENTARIO_EVENTOS":["Obs_ID","Fecha","Modelo","Tipo","Causa","Unid. afectadas","Impacto económico evento","Severidad"],
      "CALIDAD_EVENTOS":["Obs_ID","Fecha","Modelo","Tipo","Causa","Repuestos","MO","Pintura","Costo NC","Severidad"],
      "INVENTARIO":["Año","Mes","Modelo","Stock inicial","Recepciones","Demanda","Stock final","Stock objetivo","Impacto holding"],
      "CALIDAD_MENSUAL":["Año","Mes","Modelo","Inspeccionadas PDI","No conformes","Reprocesos","Impacto económico"],
      "RESUMEN_MENSUAL":["Año","Mes","Ventas","Recepciones","Stock final","Ensambladas","Horas programadas"],
      "PROYECCIONES":["Problema","Indicador","As Is","Referencia","To Be","Unidad"],
    }
    w=Workbook();w.remove(w.active)
    for name, columns in definitions.items():
        s=w.create_sheet(name)
        s.append(columns)
        for c in s[1]:
            c.fill=PatternFill("solid",fgColor="0B2354");c.font=Font(color="FFFFFF",bold=True)
            c.alignment=Alignment(wrap_text=True)
        for i,head in enumerate(columns,1):
            s.column_dimensions[s.cell(1,i).column_letter].width=min(25,max(17,len(head)+3))
        s.freeze_panes="A2"
        s.auto_filter.ref=f"A1:{s.cell(1,len(columns)).column_letter}2"
    buff=io.BytesIO();w.save(buff);return buff.getvalue()


def ensure_seed(db_path=DB_PATH):
    """Keep shipped baseline; if DB absent, load optional clean baseline file."""
    init_db(db_path)
    seed_finance(db_path)
    with get_connection(db_path) as c:
        count=int(c.execute("SELECT COUNT(*) FROM events").fetchone()[0])
    example=APP_DIR / "data" / "BASE_CROSLAND_2025.xlsx"
    if not count and example.exists():
        ingest_excel(example.read_bytes(),example.name,db_path)
