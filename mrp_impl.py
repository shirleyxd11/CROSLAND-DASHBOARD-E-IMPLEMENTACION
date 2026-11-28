"""CROSLAND P2 - MRP Control Tower V9.1. Añadido sin alterar el módulo AMFE.

Incluye editor de MPS/BOM/recepciones, motor de neteo y liberación,
Gantt PHVA, escenarios de compra y exportación de trazabilidad.
"""
from __future__ import annotations
import io, json, math, sqlite3
from html import escape as html_escape
from textwrap import shorten, wrap
from datetime import date
from pathlib import Path
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
import streamlit as st
from mrp_core import (OFFICIAL, PERIODS, MODELS, SOURCE, seed_tables, calculate_mps,
    calculate_materials, monthly_summary, order_plan, bom_explosion, valid_bom, nonnegative,
    source_rows, month_key)

NAVY='#09234C'; BLUE='#164C9B'; CYAN='#23B5DC'; RED='#F2354A'; GREEN='#119C79'; AMBER='#E1A02F'; PURPLE='#7653C6'
STAGES={'Planificar':'#42CDA3','Hacer':'#29B9DD','Verificar':'#EAB64E','Actuar':'#F18D75'}
TABLES={'Demanda MPS':'demanda','BOM':'bom','Recepciones':'recepciones','Cronograma PHVA':'phva'}
DB=Path(__file__).resolve().parent/'database'/'crosland.sqlite3'

CSS='''
<style>
.mrp-title {background:linear-gradient(115deg,#071D40,#123E7B 65%,#0D6B93);border:1px solid #2A73AD;border-radius:18px;padding:24px 27px;color:#FFFFFF!important;margin:6px 0 14px}
.mrp-title small{color:#73DDFF!important;letter-spacing:2px;font-size:11px;font-weight:900}.mrp-title h2{color:white!important;margin:8px 0 5px;font-size:30px}.mrp-title p{color:#D7E9FF!important;margin:0;font-size:14px}
.mrp-card{background:#FFFFFF;border:1px solid #D6E4F4;border-top:4px solid #0E61C8;border-radius:14px;padding:16px 18px;min-height:107px;box-shadow:0 6px 20px rgba(11,45,85,.055)}
.mrp-card .cap{font-size:11px;letter-spacing:.6px;text-transform:uppercase;color:#58708D;font-weight:850}.mrp-card .val{font-size:26px;line-height:1.35;font-weight:900;color:#0C2A58}.mrp-card .sub{font-size:11px;color:#657B95}
.mrp-step{display:inline-block;padding:9px 12px;margin:5px 4px 5px 0;border-radius:10px;background:#E9F4FF;color:#07539E;border:1px solid #B9D9F7;font-size:12px;font-weight:800}
.mrp-note{padding:12px 15px;border-left:4px solid #17A5CD;background:#E8F6FC;border-radius:9px;color:#16456B;font-size:13px;line-height:1.6;margin-bottom:12px}
.mrp-legend{padding:8px 11px;display:inline-block;border-radius:7px;margin:2px 5px 2px 0;font-size:11px;font-weight:900}
.mrp-section{font-size:12px;font-weight:900;color:#16548C;text-transform:uppercase;letter-spacing:1.2px;border-bottom:1px solid #C9DDEE;padding-bottom:8px;margin:20px 0 12px}

.mrp-legend-pro{display:flex;gap:11px;flex-wrap:wrap;padding:10px 6px 14px}
.mrp-legend-pro span{border-radius:9px;padding:8px 12px;font-size:12px;font-weight:800;border:1px solid transparent}
.mrp-flowhead{background:linear-gradient(110deg,#124582,#17B4C9);color:#fff;border-radius:12px;padding:13px 18px;margin:13px 0 10px;font-size:14px;font-weight:850}
.mrp-pill{display:inline-block;border-radius:9px;margin:5px 7px 5px 0;padding:7px 13px;border:1px solid #c8dced;background:#fff;color:#184577;font-size:11px;font-weight:800}
.mrp-editor-help{border-left:5px solid #2B91C9;background:#EFF7FE;color:#17476A;border-radius:8px;padding:11px 14px;margin:9px 0 11px;font-size:12px}
.mrp-title{background:linear-gradient(113deg,#07172F 0%,#123C77 57%,#077D9D 100%)!important;box-shadow:0 17px 38px rgba(4,29,66,.17);border-color:#256AA3!important}
.mrp-title .mrp-label{color:#85DEFB;font-size:11px;font-weight:900;letter-spacing:2px}
.mrp-title .mrp-headword{color:#8BE4FD}
.mrp-mode-banner{border:1px solid #A5C9F1;border-radius:12px;background:#ECF5FE;color:#124475;padding:13px 18px;margin:12px 0 16px;display:flex;justify-content:space-between;gap:12px;font-size:13px;align-items:center}
.mrp-mode-banner b{font-size:12px;letter-spacing:.65px}.mrp-mode-banner span{font-size:12px}
.mrp-mode-banner.reg{background:#E9F8F1;border-color:#8EDAC6;color:#095E49}
.mrp-matrix-table{background:#FFF;border:1px solid #D2E1F0;border-radius:14px;margin:16px 0;overflow-x:auto;box-shadow:0 7px 23px rgba(7,48,96,.055)}
.mrp-matrix-table table{border-collapse:collapse;min-width:950px;width:100%}
.mrp-matrix-table th{background:#10416F;color:white;font-size:11px;letter-spacing:.35px;padding:13px 14px;white-space:nowrap;border-right:1px solid #37709C}
.mrp-matrix-table th:nth-child(1),.mrp-matrix-table th:nth-child(2){background:#0D5594}
.mrp-matrix-table th:nth-child(4),.mrp-matrix-table th:nth-child(5){background:#149D92}
.mrp-matrix-table th:nth-child(6),.mrp-matrix-table th:nth-child(7){background:#E6AA35;color:#172F44}
.mrp-empty-label{text-align:center;padding:30px 18px 36px;color:#4B6D91;font-size:13px}
.mrp-empty-label strong{display:block;font-size:18px;color:#0C3767;margin-bottom:6px}
.mrp-stat-row{display:flex;gap:10px;flex-wrap:wrap;margin:8px 0 14px}
.mrp-stat-chip{display:flex;flex:1;min-width:170px;flex-direction:column;border-left:4px solid #16B5C7;border-radius:9px;background:white;border-top:1px solid #D9E7F3;border-right:1px solid #D9E7F3;border-bottom:1px solid #D9E7F3;padding:12px 14px}
.mrp-stat-chip strong{color:#103B6B;font-size:23px}.mrp-stat-chip span{color:#617992;font-size:12px;font-weight:700}
.mrp-section{color:#114D8E;letter-spacing:1.3px;font-size:12px}
div[data-testid='stTabs'] button[data-baseweb='tab']{font-weight:700!important}

</style>'''

def title(kicker,heading,body):
    st.markdown(f'<div class="mrp-title"><div class="mrp-label">◈ CROSLAND INSIGHT 360 · GESTIÓN DE MATERIALES</div><small>{kicker}</small><h2>{heading}</h2><p>{body}</p></div>',unsafe_allow_html=True)

def card(col,label,value,detail,tone=BLUE):
    with col:st.markdown(f'<div class="mrp-card" style="border-top-color:{tone}"><div class="cap">{label}</div><div class="val">{value}</div><div class="sub">{detail}</div></div>',unsafe_allow_html=True)

def heading(text):st.markdown(f'<div class="mrp-section">{text}</div>',unsafe_allow_html=True)

def empty_mrp_matrix(name, label=None):
    """Muestra la estructura lista para trabajar sin filas precargadas."""
    cols={
       'demanda':['Periodo','Modelo','Pronóstico','Pedidos firmes','Stock inicial','Stock seguridad','Stock objetivo','Responsable'],
       'bom':['Modelo','Nivel','Código','Padre','Descripción','Tipo','Cantidad por padre','Unidad','Stock inicial','Stock seguridad','Proveedor / Proceso'],
       'recepciones':['ID','Periodo','Código','Modelo','Cantidad','Fecha prevista','Estado','Documento'],
       'phva':['ID','Etapa PHVA','Actividad','Responsable','Inicio previsto','Fin previsto','Horas previstas','Avance (%)','Estado'],
    }.get(name,[])
    import html
    headers=''.join('<th>'+html.escape(c)+'</th>' for c in cols)
    label=label or 'Aún no hay registros'
    st.markdown(f'<div class="mrp-matrix-table"><table><thead><tr>{headers}</tr></thead><tbody><tr><td colspan="{len(cols)}" class="mrp-empty-label"><strong>{html.escape(label)}</strong>Agrega la primera fila con el formulario o el editor. La matriz se actualizará automáticamente.</td></tr></tbody></table></div>',unsafe_allow_html=True)


def steps():
    st.markdown(''.join('<span class="mrp-step">'+x+'</span>' for x in
      ['01 · MPS / Demanda','02 · Explosión BOM','03 · Requerimientos netos','04 · Lotes + plazos','05 · Órdenes','06 · PHVA']),unsafe_allow_html=True)

MRP_WORKSPACE_MODES=['Demostración','Registro']


def _mrp_workspace_suffix(mode=None):
    selected=mode or st.session_state.get('mrp_v9_workspace','Demostración')
    return 'demo' if selected=='Demostración' else 'live'


def _mrp_workspace_key(name,mode=None):
    return f"mrp_v9_{_mrp_workspace_suffix(mode)}_{name}"


def _mrp_workspace_defaults(mode):
    defaults=seed_tables()
    data={k:v.copy() for k,v in defaults.items()}
    if mode=='Registro':
        # Sin pedidos, BOM, demanda, recepciones, auditorías ni tareas ficticias.
        # Los formatos vacíos conservan columnas para permitir el alta mediante editores.
        data={name:frame.iloc[0:0].copy() for name,frame in data.items()}
    return data


def _mrp_ensure_workspace(mode):
    defaults=_mrp_workspace_defaults(mode)
    for name,frame in defaults.items():
        key=_mrp_workspace_key(name,mode)
        if key not in st.session_state:
            st.session_state[key]=frame.copy()


def _mrp_save_workspace(mode):
    for name in TABLES.values():
        fixed='mrp_v9_'+name
        if fixed in st.session_state:
            st.session_state[_mrp_workspace_key(name,mode)] = st.session_state[fixed].copy()


def _mrp_load_workspace(mode):
    _mrp_ensure_workspace(mode)
    for name in TABLES.values():
        st.session_state['mrp_v9_'+name]=st.session_state[_mrp_workspace_key(name,mode)].copy()


def state_init():
    st.session_state.setdefault('mrp_v9_workspace','Demostración')
    st.session_state.setdefault('mrp_v9_loaded_workspace',None)
    for workspace_mode in MRP_WORKSPACE_MODES:
        _mrp_ensure_workspace(workspace_mode)
    selected_workspace=st.session_state.get('mrp_v9_workspace','Demostración')
    loaded_workspace=st.session_state.get('mrp_v9_loaded_workspace')
    if loaded_workspace != selected_workspace:
        if loaded_workspace in MRP_WORKSPACE_MODES:
            _mrp_save_workspace(loaded_workspace)
            st.session_state[_mrp_workspace_key('calc_mode',loaded_workspace)]=st.session_state.get('mrp_v9_mode','Referencia TO BE T3')
        _mrp_load_workspace(selected_workspace)
        st.session_state['mrp_v9_mode']=st.session_state.get(
            _mrp_workspace_key('calc_mode',selected_workspace),
            'Referencia TO BE T3' if selected_workspace=='Demostración' else 'Recepciones registradas')
        st.session_state['mrp_v9_loaded_workspace']=selected_workspace
    # Nunca volver a cargar los DataFrames almacenados si NO cambió el modo.
    # Una recarga en cada rerun sobrescribía ediciones, desencadenando aparente carga infinita.
    st.session_state.setdefault('mrp_v9_mode','Referencia TO BE T3')
    st.session_state.setdefault('mrp_v9_version',0)
    st.session_state.setdefault('mrp_v9_first_notice',False)
    st.session_state.setdefault('mrp_v9_lot_model',1)
    st.session_state.setdefault('mrp_v9_lead_model',1)

def get(name):return st.session_state['mrp_v9_'+name]

def put(name,value):
    st.session_state['mrp_v9_'+name]=value.copy()
    if st.session_state.get('mrp_v9_workspace') in MRP_WORKSPACE_MODES:
        st.session_state[_mrp_workspace_key(name,st.session_state['mrp_v9_workspace'])]=value.copy()


def parse_editor(data,name,required):
    data=data.copy();data=data.dropna(how='all')
    for col in required:
        if col not in data.columns:raise ValueError(f'{name}: falta columna {col}')
    if name=='demanda':
        data['Periodo']=data['Periodo'].astype(str).str[:7]
        if not data['Periodo'].str.match(r'^\d{4}-(0[1-9]|1[0-2])$').all():raise ValueError('El periodo debe ser AAAA-MM')
        if data.duplicated(['Periodo','Modelo']).any():raise ValueError('Hay periodos repetidos para el mismo modelo')
    if name=='bom':
        if data.duplicated(['Modelo','Código']).any():raise ValueError('No se puede repetir el código dentro de un modelo')
        errors=valid_bom(data)
        if errors:raise ValueError('BOM: '+ '; '.join(errors[:2]))
    if name=='phva':
        if data['ID'].astype(str).duplicated().any():raise ValueError('Hay códigos de actividad duplicados')
        for k in ['Semana inicio','Semana fin']:
            if (pd.to_numeric(data[k],errors='coerce').fillna(0)<1).any():raise ValueError('Las semanas del Gantt deben empezar en 1')
        if (pd.to_numeric(data['Semana inicio'],errors='coerce')>pd.to_numeric(data['Semana fin'],errors='coerce')).any():raise ValueError('La semana final no puede preceder a la inicial')
    return data

def editor(name,visible=None,height=350,add=True,config=None,placement='principal'):
    frame=get(name)
    tmp=frame if visible is None else frame[visible]
    # Streamlit 1.4x/1.5x no admite disabled=None: debe omitirse o ser una lista.
    # El error anterior se producía en BOM, MPS, recepciones y PHVA por este argumento.
    kwargs=dict(hide_index=True,use_container_width=True,
        num_rows='dynamic' if add else 'fixed',
        key=f'mrp_v9_{_mrp_workspace_suffix()}_{name}_{placement}_editor_{st.session_state["mrp_v9_version"]}',
        height=height,column_config=config or {})
    if name=='demanda':
        kwargs['disabled']=['Recepción AS IS 2025','Recepción TO BE T3']
    edit=st.data_editor(tmp,**kwargs)
    if edit is None:
        # Protección adicional ante fallas transitorias del componente de edición.
        st.warning('El editor no devolvió registros. Se conservó la versión anterior.')
        return
    if not isinstance(edit,pd.DataFrame):
        st.error('No se reconoció la tabla devuelta por el editor; no se aplicaron cambios.')
        return
    if not edit.equals(tmp):
        if visible is None:new=edit
        else:
            new=frame.copy()
            if len(edit)==len(new):
                for col in visible:new[col]=edit[col].values
            else:new=edit # preserve the editable subset if records were added
        try:
            put(name,parse_editor(new,name,{'demanda':['Periodo','Modelo'],'bom':['Modelo','Código','Padre'],'phva':['ID','Semana inicio','Semana fin']}.get(name,[])))
            st.session_state['mrp_v9_version']+=1
            st.rerun()
        except ValueError as exc:st.error(str(exc))
    st.caption('Los cambios se actualizan al registrar datos. Respáldalos en Guardar / Restaurar (Excel/JSON), ya que Streamlit no los conserva indefinidamente.')

def _mrp_add_form(section: str):
    """High-integrity single-row forms: avoid incomplete intermediate data_editor rows."""
    if st.session_state.get('mrp_v9_workspace')!='Registro':
        return
    if section == 'bom':
        with st.expander('➕ Registrar componente o producto en BOM', expanded=get('bom').empty):
            model=st.selectbox('Modelo para alta de BOM',MODELS,key='mrp_v1010_add_bom_model')
            parent_candidates=['–']+get('bom').loc[get('bom')['Modelo'].eq(model),'Código'].astype(str).tolist()
            parent=st.selectbox('Padre / ensamble superior (– = producto raíz)',parent_candidates,key=f'mrp_v1010_add_bom_parent_{model}')
            with st.form('mrp_v1010_bom_entry',clear_on_submit=True):
                a,b,c=st.columns(3)
                code=a.text_input('Código único *',placeholder='NS200-MOTO / NS200-FR...')
                desc=b.text_input('Descripción técnica *',placeholder='Kit de frenos...')
                kind=c.selectbox('Tipo',['Producto','Ensamble fantasma','Compra'],index=0 if parent=='–' else 2)
                qty=st.number_input('Cantidad por padre',min_value=0.01,value=1.0,step=1.0)
                a,b,c=st.columns(3)
                unit=a.text_input('Unidad',value='unidad')
                lead=b.number_input('Plazo (meses)',min_value=0,max_value=24,value=1,step=1)
                lot=c.number_input('Lote múltiplo',min_value=1,max_value=100000,value=1,step=1)
                a,b,c,d=st.columns(4)
                initial=a.number_input('Stock inicial',min_value=0.0,value=0.0,step=1.0)
                safety=b.number_input('Stock seguridad',min_value=0.0,value=0.0,step=1.0)
                scrap=c.number_input('Merma (%)',min_value=0.0,max_value=90.0,value=0.0,step=0.5)
                cost=d.number_input('Costo unitario (S/)',min_value=0.0,value=0.0,step=1.0)
                provider=st.text_input('Proveedor / proceso',value='Por definir')
                if st.form_submit_button('Registrar en BOM',type='primary'):
                    if not code.strip() or not desc.strip():
                        st.error('Completa código y descripción.')
                    elif (get('bom')['Modelo'].eq(model)&get('bom')['Código'].astype(str).eq(code.strip())).any():
                        st.error('El código ya existe para este modelo.')
                    elif parent=='–' and kind!='Producto':
                        st.error('El nodo raíz debe ser de tipo Producto; selecciona un padre si es un componente.')
                    elif parent!='–' and kind=='Producto':
                        st.error('Un componente de la BOM debe ser Compra o Ensamble fantasma.')
                    else:
                        frame=get('bom').copy()
                        lineage=frame[(frame['Modelo']==model)&(frame['Código'].astype(str)==parent)]
                        level=0 if parent=='–' else int(pd.to_numeric(lineage['Nivel'].iloc[0],errors='coerce'))+1
                        row={'Modelo':model,'Nivel':level,'Código':code.strip(),'Padre':parent,
                            'Descripción':desc.strip(),'Tipo':kind,'Cantidad por padre':float(qty),
                            'Unidad':unit,'Plazo (meses)':int(lead),'Lote múltiplo':int(lot),
                            'Stock seguridad':float(safety),'Stock inicial':float(initial),
                            'Merma (%)':float(scrap),'Costo unitario (S/)':float(cost),
                            'Costo posesión unit. (S/)':0.0,'Proveedor / Proceso':provider,
                            'Estado':'Activo'}
                        new=pd.concat([frame,pd.DataFrame([row],columns=frame.columns)],ignore_index=True)
                        errors=valid_bom(new)
                        if errors:st.error('; '.join(errors[:3]))
                        else:
                            put('bom',new)
                            st.rerun()
    elif section == 'demanda':
        with st.expander('➕ Registrar demanda / MPS por modelo y mes',expanded=get('demanda').empty):
            with st.form('mrp_v1010_demand_entry',clear_on_submit=True):
                a,b,c=st.columns(3)
                period=a.text_input('Periodo (AAAA-MM) *',value='2026-11')
                model=b.selectbox('Modelo',MODELS)
                owner=c.text_input('Responsable',value='Planeamiento')
                a,b,c=st.columns(3)
                forecast=a.number_input('Pronóstico (motos)',min_value=0.0,value=0.0,step=1.0)
                confirmed=b.number_input('Pedidos firmes',min_value=0.0,value=0.0,step=1.0)
                initial=c.number_input('Stock inicial',min_value=0.0,value=0.0,step=1.0)
                a,b=st.columns(2)
                safety=a.number_input('Stock seguridad',min_value=0.0,value=0.0,step=1.0)
                goal=b.number_input('Stock objetivo',min_value=0.0,value=0.0,step=1.0)
                if st.form_submit_button('Añadir al programa maestro MPS',type='primary'):
                    import re
                    if not re.fullmatch(r'\d{4}-(0[1-9]|1[0-2])',period.strip()):
                        st.error('Ingresa un periodo AAAA-MM válido.')
                    elif ((get('demanda')['Periodo'].astype(str)==period.strip())&(get('demanda')['Modelo']==model)).any():
                        st.error('Ya existe un registro para ese modelo y periodo. Edítalo en la tabla.')
                    else:
                        frame=get('demanda').copy()
                        row={'Periodo':period.strip(),'Modelo':model,'Pronóstico':float(forecast),
                            'Pedidos firmes':float(confirmed),'Stock inicial':float(initial),
                            'Stock seguridad':float(safety),'Stock objetivo':float(goal),
                            'Recepción AS IS 2025':0.0,'Recepción TO BE T3':0.0,'Responsable':owner}
                        put('demanda',pd.concat([frame,pd.DataFrame([row],columns=frame.columns)],ignore_index=True))
                        st.rerun()
    elif section == 'recepciones':
        with st.expander('➕ Registrar recepción / pedido confirmado',expanded=get('recepciones').empty):
            with st.form('mrp_v1010_receipt_entry',clear_on_submit=True):
                a,b,c=st.columns(3)
                code=a.text_input('Código moto / insumo *',placeholder='NS200 / NS200-MOT')
                model=b.selectbox('Modelo',MODELS)
                period=c.text_input('Periodo de recepción (AAAA-MM)',value='2026-11')
                a,b,c=st.columns(3)
                qty=a.number_input('Cantidad',min_value=0.0,value=1.0,step=1.0)
                expected=b.date_input('Fecha prevista',value=date.today())
                status=c.selectbox('Estado',['Confirmado','Programado','Recibido','Cancelado'])
                a,b=st.columns(2)
                actual=a.text_input('Fecha real, si recibió (AAAA-MM-DD)')
                document=b.text_input('Documento o evidencia',placeholder='OC-001')
                owner=st.text_input('Responsable',value='Logística / Almacén')
                if st.form_submit_button('Registrar recepción',type='primary'):
                    import re
                    if not code.strip() or not re.fullmatch(r'\d{4}-(0[1-9]|1[0-2])',period.strip()):
                        st.error('Indica un código y periodo AAAA-MM válido.')
                    else:
                        frame=get('recepciones').copy()
                        rid=f"REC-{len(frame)+1:04d}"
                        row={'ID':rid,'Periodo':period.strip(),'Código':code.strip(),'Modelo':model,
                             'Cantidad':float(qty),'Fecha prevista':expected.isoformat(),
                             'Fecha real':actual.strip(),'Estado':status,'Documento':document,
                             'Responsable':owner,'Observación':''}
                        put('recepciones',pd.concat([frame,pd.DataFrame([row],columns=frame.columns)],ignore_index=True))
                        st.rerun()
    elif section == 'phva':
        with st.expander('➕ Añadir actividad PHVA al Gantt',expanded=get('phva').empty):
            with st.form('mrp_v1010_phva_entry',clear_on_submit=True):
                a,b,c=st.columns(3)
                phase=a.selectbox('Fase PHVA',list(STAGES))
                activity=b.text_input('Actividad programada *')
                owner=c.text_input('Responsable',value='Planeamiento')
                a,b,c=st.columns(3)
                start=a.number_input('Semana inicio',min_value=1,max_value=52,value=1)
                end=b.number_input('Semana final',min_value=1,max_value=52,value=1)
                hours=c.number_input('Horas previstas',min_value=0.0,value=8.0,step=1.0)
                if st.form_submit_button('Añadir al Gantt',type='primary'):
                    if not activity.strip() or end<start:
                        st.error('Indica una actividad y semanas válidas.')
                    else:
                        from datetime import timedelta
                        anchor=date(2026,9,7)
                        frame=get('phva').copy()
                        row={'ID':f'MRP-R{len(frame)+1:03d}', 'Etapa PHVA':phase,'Actividad':activity.strip(),
                            'Responsable':owner,'Semana inicio':int(start),'Semana fin':int(end),
                            'Inicio previsto':(anchor+timedelta(days=(start-1)*7)).isoformat(),
                            'Fin previsto':(anchor+timedelta(days=end*7-1)).isoformat(),
                            'Horas previstas':float(hours),'Horas ejecutadas':0.0,'Avance (%)':0,
                            'Estado':'Pendiente','Inicio real':'','Fin real':'','Evidencia':'',
                            'Tipo registro':'Registrado'}
                        put('phva',pd.concat([frame,pd.DataFrame([row],columns=frame.columns)],ignore_index=True))
                        st.rerun()


def dfcols(name):
    if name=='demanda':return {'Pronóstico':st.column_config.NumberColumn(min_value=0,step=10),
       'Pedidos firmes':st.column_config.NumberColumn(min_value=0,step=10),
       'Stock inicial':st.column_config.NumberColumn(min_value=0),
       'Stock seguridad':st.column_config.NumberColumn(min_value=0),
       'Stock objetivo':st.column_config.NumberColumn(min_value=0),
       'Recepción AS IS 2025':st.column_config.NumberColumn(),
       'Recepción TO BE T3':st.column_config.NumberColumn()}
    if name=='bom':return {'Nivel':st.column_config.NumberColumn(min_value=0,step=1),
        'Cantidad por padre':st.column_config.NumberColumn(min_value=0,step=1),
        'Plazo (meses)':st.column_config.NumberColumn(min_value=0,max_value=24,step=1),
        'Lote múltiplo':st.column_config.NumberColumn(min_value=1,step=1),
        'Merma (%)':st.column_config.NumberColumn(min_value=0,max_value=95,step=0.5),
        'Costo unitario (S/)':st.column_config.NumberColumn(min_value=0,format='S/ %.2f'),
        'Stock inicial':st.column_config.NumberColumn(min_value=0),
        'Tipo':st.column_config.SelectboxColumn(options=['Producto','Compra','Ensamble fantasma']),
        'Estado':st.column_config.SelectboxColumn(options=['Activo','Suspendido','En revisión'])}
    if name=='recepciones':return {'Cantidad':st.column_config.NumberColumn(min_value=0,step=1),
       'Estado':st.column_config.SelectboxColumn(options=['Programado','Confirmado','Recibido','Cancelado','Reprogramado'])}
    if name=='phva':return {'Etapa PHVA':st.column_config.SelectboxColumn(options=list(STAGES)),
       'Estado':st.column_config.SelectboxColumn(options=['Pendiente','En proceso','En revisión','Completada','Reprogramada','Bloqueada']),
       'Horas previstas':st.column_config.NumberColumn(min_value=0),
       'Horas ejecutadas':st.column_config.NumberColumn(min_value=0),
       'Semana inicio':st.column_config.NumberColumn(min_value=1,step=1),
       'Semana fin':st.column_config.NumberColumn(min_value=1,step=1),
       'Avance (%)':st.column_config.NumberColumn(min_value=0,max_value=100,step=5)}
    return {}

def style_risk(row):
    if 'Alerta' in row.index:
        if row['Alerta']=='LIBERAR ANTES DEL HORIZONTE':return ['background-color:#FFE2E7;color:#8B1429']*len(row)
        if row['Alerta'] in ('REQUIERE ORDEN','Debajo del objetivo'):return ['background-color:#FFF3D2;color:#85520B']*len(row)
    return ['']*len(row)

def label_tree(value, max_chars=23):
    """Etiquetas de tarjetas con máximo dos líneas, sin cortar códigos de producto."""
    cleaned=html_escape(' '.join(str(value or '').split()))
    chunks=wrap(cleaned,width=max_chars,break_long_words=False,break_on_hyphens=False)
    if len(chunks)>2:
        chunks=[chunks[0],shorten(' '.join(chunks[1:]),width=max_chars,placeholder='…')]
    return '<br>'.join(chunks) if chunks else 'Sin descripción'


def bom_tree_figure(sub,model):
    """Árbol MRP horizontal, raíz→kits→materiales, generado de la BOM EDITABLE.

    La distribución depende de hojas descendientes; sigue siendo válida tras añadir
    componentes o modificar las relaciones padre-hijo.
    """
    if sub.empty:
        raise ValueError('Este modelo no tiene componentes cargados en la BOM.')
    if valid_bom(sub):
        raise ValueError('Revisa los registros: '+'; '.join(valid_bom(sub)[:3]))
    nodes={str(r['Código']):r.to_dict() for _,r in sub.iterrows()}
    kids={k:[] for k in nodes}
    roots=[]
    for code,record in nodes.items():
        parent=str(record.get('Padre','')).strip()
        if parent in nodes:
            kids[parent].append(code)
        elif parent in ('','–','-','nan','None'):
            roots.append(code)
        else:
            raise ValueError(f'Código padre no encontrado: {parent}')
    if not roots:
        raise ValueError('La BOM no tiene producto raíz; registra un nodo de nivel 0.')
    leaf_y={};positions={};visiting=set();leaves=[];depth_max=0
    def layout(code,depth):
        nonlocal depth_max
        if code in visiting:
            raise ValueError(f'BOM con dependencia cíclica: {code}')
        if code in positions:
            return positions[code][1]
        visiting.add(code)
        depth_max=max(depth_max,depth)
        if kids[code]:
            ys=[layout(child,depth+1) for child in kids[code]]
            y=sum(ys)/len(ys)
        else:
            y=float(len(leaves))*1.08
            leaves.append(code)
        visiting.remove(code)
        positions[code]=(float(depth)*2.72,y)
        return y
    for root in roots:
        layout(root,0)
    fig=go.Figure()
    types={
       'Producto':('#183F84','#52CEF4','#FFFFFF'),
       'Ensamble fantasma':('#DDF3FF','#1599C3','#084A72'),
       'Compra':('#E1F8E9','#21A46D','#075D40')}
    card_width=1.75
    card_height=.79
    for code,(x,y) in positions.items():
        rec=nodes[code];parent=str(rec.get('Padre',''))
        if parent in positions:
            px,py=positions[parent]
            ec=types.get(str(rec.get('Tipo')),('#EEF2F8','#A1B2C9','#203D67'))[1]
            st_x=px+card_width/2
            end_x=x-card_width/2
            mid_x=(st_x+end_x)/2
            fig.add_shape(type='path',path=f'M {st_x},{py} L {mid_x},{py} L {mid_x},{y} L {end_x},{y}',
                line=dict(color=ec,width=2.4),layer='below')
    for code,(x,y) in positions.items():
        r=nodes[code];kind=str(r.get('Tipo'))
        fill,line,ink=types.get(kind,('#EDF1F7','#9AB3D0','#19365F'))
        if kind=='Compra' and nonnegative(r.get('Stock inicial'))<nonnegative(r.get('Stock seguridad')):
            line='#E6A33C'
        fig.add_shape(type='rect',x0=x-card_width/2,x1=x+card_width/2,
            y0=y-card_height/2,y1=y+card_height/2,
            line=dict(color=line,width=2),fillcolor=fill,layer='above')
        qty=nonnegative(r.get('Cantidad por padre'),1)
        code_tag=html_escape(str(code))
        label=label_tree(r.get('Descripción'))
        head=f'<b>{code_tag}</b>'
        footer=('Producto terminado' if kind=='Producto' else f'× {qty:g} por padre')
        fig.add_annotation(x=x,y=y,text=f'{head}<br>{label}<br><span style="font-size:10px">{footer}</span>',
                showarrow=False,align='center',font=dict(size=11,color=ink,family='Arial'),
                bgcolor='rgba(0,0,0,0)',borderpad=0)
        desc=html_escape(str(r.get('Descripción','')))
        hover=(f'<b>{desc}</b><br>Código: {code}<br>Tipo: {kind}'
               f'<br>Cantidad por padre: {qty:g} {html_escape(str(r.get("Unidad","u")))}'
               f'<br>Stock inicial: {nonnegative(r.get("Stock inicial")):g}'
               f'<br>Stock seguridad: {nonnegative(r.get("Stock seguridad")):g}'
               f'<br>Lead time: {nonnegative(r.get("Plazo (meses")):g} meses'
               f'<br>Costo unitario: S/ {nonnegative(r.get("Costo unitario (S/)")):,.2f}')
        # Trace transparente para tooltip del nodo, conservando edición fuera de la figura.
        fig.add_trace(go.Scatter(x=[x],y=[y],mode='markers',marker=dict(size=42,opacity=.001),
            hovertemplate=hover+'<extra></extra>',showlegend=False))
    total=max(1,len(leaves))
    max_x=depth_max*2.72
    fig.update_xaxes(range=[-1.30,max_x+1.31],showgrid=False,visible=False,
        fixedrange=False,zeroline=False)
    fig.update_yaxes(range=[total*1.08-.15,-.95],showgrid=False,visible=False,
        fixedrange=False,zeroline=False,scaleanchor=None)
    fig.update_layout(height=max(660,min(1460,int(total*73+110))),
        margin=dict(l=10,r=10,t=42,b=30),dragmode='pan',
        paper_bgcolor='#F7FAFF',plot_bgcolor='#F7FAFF',
        font=dict(family='Arial',color='#1B406E'),
        hoverlabel=dict(bgcolor='#102F5D',font=dict(color='white')),
        title=dict(text=f'<b>ÁRBOL DE DESPIECE MRP · {model}</b>',x=.02,
                   font=dict(size=16,color='#15477E')))
    return fig


def bom_colored_view(frame):
    """Matriz de consulta codificada; el st.data_editor independiente permanece editable."""
    if frame.empty:return frame.style
    view=frame[['Nivel','Código','Padre','Descripción','Tipo','Cantidad por padre','Unidad','Lote múltiplo','Plazo (meses)','Stock inicial','Stock seguridad','Costo unitario (S/)']].copy()
    def colorize(row):
        kind=str(row['Tipo'])
        base={'Producto':('#DAE9FF','#103F91'), 'Ensamble fantasma':('#D9F3FC','#086E9B'),
              'Compra':('#E3F6E8','#186846')}.get(kind,('#F0F3F7','#253D5E'))
        return [('background-color: '+base[0]+';color:'+base[1]+';font-weight:700' if col in ['Código','Tipo','Descripción'] else
                 'background-color:#E8F4FE;color:#17456E' if col in ['Nivel','Padre'] else
                 'background-color:#FEF1D1;color:#67490D' if col in ['Cantidad por padre','Unidad','Lote múltiplo','Plazo (meses)'] else
                 'background-color:#ECE6FC;color:#5A3F88' if col in ['Costo unitario (S/)'] else
                 'background-color:#EFF8EF;color:#23693E') for col in row.index]
    def readable(v, money=False):
        try:
            n=float(v)
            return (f'S/ {n:,.2f}' if money else f'{n:g}') if math.isfinite(n) else '—'
        except (TypeError,ValueError):
            return '—'
    return view.style.apply(colorize,axis=1).format({
        'Cantidad por padre':readable,'Costo unitario (S/)':lambda v:readable(v,True),
        'Stock inicial':readable,'Stock seguridad':readable})


def fig_receipts(m):
    g=m.groupby('Periodo')[['Demanda MPS','Recepción comprometida','Recepción planificada adicional']].sum().reset_index()
    f=go.Figure()
    for col,color in [('Demanda MPS','#1A427D'),('Recepción comprometida','#27B8C6'),('Recepción planificada adicional','#FB5569')]:
        f.add_trace(go.Bar(x=g.Periodo,y=g[col],name=col,marker_color=color))
    f.update_layout(barmode='group',height=355,margin=dict(l=12,r=8,t=18,b=36),
        paper_bgcolor='rgba(0,0,0,0)',plot_bgcolor='rgba(0,0,0,0)',
        legend=dict(orientation='h',y=1.14),font=dict(color='#17355B',size=11))
    return f

def gantt_figure(frame,mode='Fechas previstas'):
    if frame.empty:return None
    d=frame.copy()
    if mode=='Semanas PHVA':
        anchor=pd.Timestamp('2026-09-07')
        stweek=pd.to_numeric(d['Semana inicio'],errors='coerce').fillna(1).clip(lower=1)
        edweek=pd.to_numeric(d['Semana fin'],errors='coerce').fillna(1).clip(lower=1)
        d['Start']=anchor+pd.to_timedelta((stweek-1)*7,unit='D')
        d['Finish']=anchor+pd.to_timedelta((edweek*7-1),unit='D')
    else:
        d['Start']=pd.to_datetime(d['Inicio previsto'],errors='coerce')
        d['Finish']=pd.to_datetime(d['Fin previsto'],errors='coerce')
    d=d[(d.Start.notna())&(d.Finish.notna())&(d.Finish>=d.Start)].copy()
    if d.empty:return None
    d['Tarea']=d['ID'].astype(str)+' · '+d['Actividad'].astype(str).str.slice(0,44)
    d['Finish']=d.Finish+pd.Timedelta(days=1)
    f=px.timeline(d,x_start='Start',x_end='Finish',y='Tarea',color='Etapa PHVA',
           color_discrete_map=STAGES,hover_data=['Responsable','Estado','Avance (%)','Horas previstas'])
    # Barra fina de avance dentro de la programación, calculada por porcentaje registrado.
    haslegend=False
    for _,r in d.iterrows():
        pct=min(100,nonnegative(r.get('Avance (%)',0)))
        if pct<=0:continue
        width=max(1,(r['Finish']-r['Start']).total_seconds()*1000*pct/100)
        f.add_trace(go.Bar(x=[width],y=[r['Tarea']],base=[r['Start']],orientation='h',
          width=.26,marker=dict(color='#08345F'),name='Avance registrado',
          legendgroup='Avance',showlegend=not haslegend,
          hovertemplate=f'Avance: {pct:.0f}%<extra></extra>'))
        haslegend=True
    f.update_yaxes(autorange='reversed')
    f.update_layout(barmode='overlay',height=max(420,min(1450,45*len(d)+145)),margin=dict(l=8,r=8,t=18,b=10),
        paper_bgcolor='rgba(0,0,0,0)',plot_bgcolor='rgba(0,0,0,0)',
        legend=dict(orientation='h',y=1.08),font=dict(color='#16416E',size=11))
    return f

def excel_bytes():
    bio=io.BytesIO()
    calculation_mode={'Referencia TO BE T3':'T3','Recepciones registradas':'REG',
        'Referencia AS IS 2025':'AS IS'}.get(st.session_state.get('mrp_v9_mode'),'T3')
    try:
        demand=get('demanda');receipts=get('recepciones');bom=get('bom')
        mps=calculate_mps(demand,receipts,calculation_mode,
             st.session_state.get('mrp_v9_lot_model',1),st.session_state.get('mrp_v9_lead_model',1))
        components=calculate_materials(demand,bom,receipts,calculation_mode,mps)
        orders=order_plan(mps,components)
        summary=monthly_summary(mps,components)
    except (ValueError,TypeError,KeyError):
        mps=components=orders=summary=pd.DataFrame()
    with pd.ExcelWriter(bio,engine='openpyxl') as writer:
        for sheet,name in TABLES.items():get(name).to_excel(writer,sheet_name=sheet,index=False)
        for sheet,frame in [('MPS Calculo',mps),('MRP por insumo',components),
             ('Plan de Ordenes',orders),('Dashboard mensual',summary)]:
            frame.to_excel(writer,sheet_name=sheet,index=False)
        if st.session_state.get('mrp_v9_workspace')=='Demostración':
            pd.DataFrame([OFFICIAL]).to_excel(writer,sheet_name='REFERENCIA_T3',index=False)
        pd.DataFrame([{'Modo':st.session_state.get('mrp_v9_workspace','Demostración'),
             'Nota':'La información registrada es una captura del usuario; los cálculos derivados son escenarios técnicos, no evidencia de implementación.'}]).to_excel(writer,sheet_name='FUENTES',index=False)
    return bio.getvalue()

def backup_json():
    payload={key:get(key).where(pd.notna(get(key)),None).to_dict('records') for key in TABLES.values()}
    payload['_meta']={'workspace_mode':st.session_state.get('mrp_v9_workspace','Demostración')}
    return json.dumps(payload, ensure_ascii=False, default=str, indent=2).encode('utf-8')

def restore_xlsx(data):
    book=pd.ExcelFile(io.BytesIO(data))
    names=set(book.sheet_names)
    if set(TABLES).issubset(names):
        restored={v:pd.read_excel(book,sheet_name=k).fillna('') for k,v in TABLES.items()}
        for nm,frame in restored.items():
            needed={'demanda':['Periodo','Modelo'],'bom':['Modelo','Código','Padre'],'phva':['ID','Semana inicio','Semana fin']}.get(nm,[])
            parse_editor(frame,nm,needed)
        for nm,frame in restored.items():put(nm,frame)
        return 'Respaldo V9 restaurado: MPS, BOM, recepciones y PHVA.'
    if {'Modelo MRP','BOM motocicletas'}.issubset(names):
        raw_mrp=pd.read_excel(book,sheet_name='Modelo MRP',header=3)
        raw_bom=pd.read_excel(book,sheet_name='BOM motocicletas',header=3)
        defaults=seed_tables();d=defaults['demanda'].copy();b=defaults['bom'].copy()
        translated={}
        for _,r in raw_mrp.iterrows():
            if str(r.get('Mes')) not in __import__('mrp_core').NAME_TO_MONTH:continue
            mod=str(r.get('Modelo'))
            m=__import__('mrp_core').NAME_TO_MONTH[str(r.get('Mes'))]
            translated[(f'2026-{m:02d}',mod)]=r
        for ix,r in d.iterrows():
            key=(r['Periodo'],r['Modelo'])
            if key not in translated:continue
            row=translated[key]
            for a,c in [('Demanda','Pronóstico'),('Stock inicial ASIS','Stock inicial'),('Seguridad','Stock seguridad'),('Stock objetivo','Stock objetivo'),('Recepción ASIS','Recepción AS IS 2025'),('Recepción MRP','Recepción TO BE T3')]:
                if a in row and pd.notna(row[a]):d.at[ix,c]=nonnegative(row[a])
        upd={}
        for _,r in raw_bom.iterrows():
            key=(str(r.get('Modelo')),str(r.get('Código')))
            if key[0] in MODELS and key[1] and key[1]!='nan':upd[key]=r
        for ix,r in b.iterrows():
            key=(r['Modelo'],r['Código'])
            if key not in upd:continue
            row=upd[key]
            for a,c in [('Cant. por padre','Cantidad por padre'),('Plazo (meses)','Plazo (meses)'),('Lote mínimo','Lote múltiplo'),('Stock seguridad','Stock seguridad'),('Saldo inicial','Stock inicial'),('Precio unitario BOM (S/)','Costo unitario (S/)')]:
                if a in row and pd.notna(row[a]):b.at[ix,c]=nonnegative(row[a])
        put('demanda',d);put('bom',b)
        return 'Excel MRP 2.10 importado en la COPIA EDITABLE. Las métricas oficiales T3 siguen protegidas.'
    if 'P2_INVENTARIO' in names:
        origin=pd.read_excel(book,sheet_name='P2_INVENTARIO',header=2)
        d=seed_tables()['demanda'].copy()
        lookup={}
        from mrp_core import NAME_TO_MONTH
        for _,r in origin.iterrows():
            mon=NAME_TO_MONTH.get(str(r.get('Mes')))
            model=str(r.get('Modelo'))
            if mon and model in MODELS:lookup[(f'2026-{mon:02d}',model)]=r
        if not lookup:raise ValueError('La hoja P2_INVENTARIO no contiene meses y modelos válidos')
        for ix,r in d.iterrows():
            x=lookup.get((r['Periodo'],r['Modelo']))
            if x is None:continue
            for old,new in [('Demanda','Pronóstico'),('Recepciones','Recepción AS IS 2025'),
                            ('Stock seguridad','Stock seguridad'),('Stock objetivo','Stock objetivo')]:
                if old in x and pd.notna(x[old]):d.at[ix,new]=nonnegative(x[old])
            if r['Periodo'].endswith('-01') and pd.notna(x.get('Stock inicial')):
                d.at[ix,'Stock inicial']=nonnegative(x['Stock inicial'])
        put('demanda',d)
        return ('Base P2_INVENTARIO cargada en la copia editable. Las recepciones TO BE del T3 '
                'y los indicadores oficiales se conservan como referencias, no se recalibran automáticamente.')
    raise ValueError('Excel no reconocido. Usa V9, simulación 2.10 o base CROSLAND con P2_INVENTARIO.')

def db_init():
    DB.parent.mkdir(parents=True,exist_ok=True)
    with sqlite3.connect(DB,timeout=10) as c:
        c.execute('CREATE TABLE IF NOT EXISTS mrp_workspace_v9 (clave TEXT PRIMARY KEY, contenido TEXT NOT NULL, actualizado TEXT NOT NULL)')

def db_save():
    db_init()
    with sqlite3.connect(DB,timeout=10) as c:
        c.execute('INSERT OR REPLACE INTO mrp_workspace_v9(clave,contenido,actualizado) VALUES(?,?,datetime("now"))',
           (st.session_state.get('mrp_v9_workspace','Demostración'),backup_json().decode('utf-8')))

def db_restore():
    db_init()
    with sqlite3.connect(DB,timeout=10) as c:
        row=c.execute('SELECT contenido FROM mrp_workspace_v9 WHERE clave=?',(st.session_state.get('mrp_v9_workspace','Demostración'),)).fetchone()
    if row is None:return False
    data=json.loads(row[0]);defaults=seed_tables()
    for nm in TABLES.values():
        if nm in data:put(nm,pd.DataFrame(data[nm]).reindex(columns=defaults[nm].columns,fill_value=''))
    return True

def render_mrp_implementation():
    st.markdown(CSS,unsafe_allow_html=True)
    title('PROBLEMA 02 / PLANIFICACIÓN DE REQUERIMIENTOS',
          'MRP CONTROL TOWER <span class="mrp-headword">/ PLANIFICACIÓN 360</span>',
          'Maestro de materiales, árbol BOM, demanda MPS, recepciones, órdenes y avance PHVA conectados en una sola plataforma.')
    steps()
    st.radio('Fuente del tablero de implementación', options=['Demostración','Registro'], horizontal=True, key='mrp_v9_workspace', help='Demostración conserva el ejemplo del tablero; Registro separa una copia editable para documentar el trabajo propio.')
    state_init()  # el selector ya se actualizó; cargar datos únicamente al cambiar de modo
    current_workspace=st.session_state.get('mrp_v9_workspace','Demostración')
    st.markdown(f"<div class='mrp-mode-banner {'reg' if current_workspace=='Registro' else 'demo'}'><b>{'● DEMOSTRACIÓN · REFERENCIAS T3' if current_workspace=='Demostración' else '● REGISTRO · OPERACIÓN DOCUMENTADA'}</b><span>{'Plan de ejemplo: no acredita ejecución ni recepción real.' if current_workspace=='Demostración' else 'Matrices y resultados inicialmente vacíos. Solo tus registros alimentarán el MRP, los gráficos y el seguimiento.'}</span></div>",unsafe_allow_html=True)
    if current_workspace=='Demostración':
        st.markdown('<div class="mrp-note">📌 <b>Protección de resultados:</b> los indicadores oficiales AS IS y TO BE siguen intactos. Los cambios en los editores de demostración no representan implementación real.</div>',unsafe_allow_html=True)
    else:
        st.markdown('<div class="mrp-note">✓ <b>Registro separado:</b> ninguna cifra histórica, orden simulada ni fecha T3 se transfiere automáticamente al cálculo de este espacio.</div>',unsafe_allow_html=True)
    if current_workspace=='Registro':
        with st.expander('Opcional · Cargar plantilla inicial del T3 para editar (no cuenta como ejecución)',expanded=False):
            st.caption('Conserva el modo Registro pero carga la estructura, las demandas y la programación del T3 como base de planificación. Úsalo solo si quieres trabajar a partir de dicha referencia; no genera evidencia de implementación.')
            if st.button('Cargar plantilla T3 en este espacio',key='mrp_v10_import_t3_template'):
                for name,frame in seed_tables().items():
                    if name=='recepciones':continue
                    if name=='phva':
                        frame=frame.copy()
                        if 'Estado' in frame:frame['Estado']='Pendiente'
                        if 'Avance (%)' in frame:frame['Avance (%)']=0
                        if 'Horas ejecutadas' in frame:frame['Horas ejecutadas']=0
                        for col in ['Inicio real','Fin real','Evidencia']:
                            if col in frame:frame[col]=''
                    put(name,frame)
                st.session_state['mrp_v9_mode']='Recepciones registradas'
                st.session_state['mrp_v9_version']+=1
                st.rerun()
    tabs=st.tabs(['◉ Resumen ejecutivo','⚙ Parámetros + Maestro','◫ BOM y estructura','▥ Demanda / MPS',
        '⇄ Recepciones','▤ Motor MRP','≡ Órdenes sugeridas','◷ PHVA / Gantt','↗ Evaluación económica','↓ Guardar / Restaurar'])
    with tabs[0]:
        if current_workspace=='Registro':
            heading('Registros operativos · indicadores que se alimentan automáticamente')
            a,b,c=st.columns(3)
            card(a,'Demanda / MPS',f"{len(get('demanda'))}" if len(get('demanda')) else '—',
                 'Meses y modelos ingresados, no simulados',BLUE)
            card(b,'Componentes en BOM',f"{len(get('bom'))}" if len(get('bom')) else '—',
                 'Estructura ingresada por el usuario',CYAN)
            card(c,'Recepciones registradas',f"{len(get('recepciones'))}" if len(get('recepciones')) else '—',
                 'Ingresos confirmados / programados',GREEN)
            if get('demanda').empty or get('bom').empty:
                st.info('Registro vacío: ingresa al menos una demanda válida y una estructura BOM en sus pestañas; el motor MRP, las órdenes y los gráficos se calcularán con esos datos. Puedes también importar tu Excel desde Guardar / Restaurar.')
            st.caption('Los indicadores históricos y el escenario TO BE del T3 no son datos registrados. Se mantienen separados como referencia.')
        if current_workspace=='Demostración':
            heading('Indicadores oficiales T3 · referencia del informe, no observaciones nuevas')
            cc=st.columns(3)
            card(cc[0],'Sobrestock', '8,87 % → 6,21 %','Mejora 2,66 pp · meta ≤ 5,93 % pendiente',AMBER)
            card(cc[1],'Quiebres de stock','12 → 4','Meta ≤ 4 cumplida en la simulación',GREEN)
            card(cc[2],'Recepciones oportunas','78,33 % → 84,17 %','Mejora 5,83 pp · meta ≥ 94,53 % pendiente',AMBER)
            st.markdown('''<span class="mrp-legend" style="background:#D7F6E9;color:#007453">● META ALCANZADA</span>
             <span class="mrp-legend" style="background:#FFF1C9;color:#99620D">● MEJORÓ, FALTA META</span>
             <span class="mrp-legend" style="background:#DCECFE;color:#2452A2">● ESCENARIO DE TRABAJO</span>''',unsafe_allow_html=True)
            st.caption('Fuente: FINAL CAPSTONE, Tabla 91, p. 163; el libro 2.10 conserva los valores exactos no redondeados.')
            heading('Del MPS a la orden de compra')
            k=st.columns([1.45,1])
            with k[0]:
                st.markdown('**Motor MRP de CROSLAND**')
                st.markdown('''**1. Demanda:** pronóstico y pedidos firmes por NS200, N125 y NS160.

    **2. BOM:** explode 12 insumos críticos por motocicleta.

    **3. Neto:** requerimiento bruto + seguridad − stock disponible − entradas comprometidas.

    **4. Lote y lead time:** cantidad redondeada a múltiplos y fecha de liberación.

    **5. Control:** órdenes, alertas, avance PHVA y nuevas recepciones.''')
            with k[1]:
                st.image(str(Path(__file__).resolve().parent/'assets'/'moto_ns200.png'),use_container_width=True)
            a,b,c=st.columns(3)
            a.metric('Modelos de motocicleta',f"{get('demanda')['Modelo'].nunique()}")
            b.metric('Materiales de compra BOM',f"{len(get('bom')[get('bom')['Tipo']=='Compra'])}")
            c.metric('Actividades PHVA',f"{len(get('phva'))}")
        else:
            heading('Panel de cobertura documental · trazabilidad del registro')
            counts={name:len(get(name)) for name in ('demanda','bom','recepciones','phva')}
            chips=''.join(f'<div class="mrp-stat-chip"><span>{label}</span><strong>{counts[name] if counts[name] else "—"}</strong></div>' for label,name in [('MPS documentado','demanda'),('BOM documentada','bom'),('Recepciones con registro','recepciones'),('Actividades PHVA','phva')])
            st.markdown('<div class="mrp-stat-row">'+chips+'</div>',unsafe_allow_html=True)
            if get('bom').empty:
                heading('Matriz BOM · estructura vacía')
                empty_mrp_matrix('bom','No existen componentes registrados')
            if get('demanda').empty:
                heading('MPS · programa maestro vacío')
                empty_mrp_matrix('demanda','Aún no existe demanda documentada')
            if not get('demanda').empty:
                summary=get('demanda').copy()
                for field in ['Pronóstico','Pedidos firmes']:
                    summary[field]=pd.to_numeric(summary[field],errors='coerce').fillna(0)
                summary['Demanda MPS']=summary[['Pronóstico','Pedidos firmes']].max(axis=1)
                cols=st.columns(3)
                card(cols[0],'Demanda acumulada registrada',f"{summary['Demanda MPS'].sum():,.0f}",'Según meses y modelos ingresados',BLUE)
                card(cols[1],'Modelos documentados',str(summary['Modelo'].nunique()),'Solo registros nuevos',CYAN)
                card(cols[2],'Cobertura BOM',f"{get('bom')['Modelo'].nunique()}/{summary['Modelo'].nunique()}",'Modelos con estructura de materiales',GREEN)
                fig=px.bar(summary.groupby('Modelo',as_index=False)['Demanda MPS'].sum(),x='Modelo',y='Demanda MPS',color='Modelo',color_discrete_sequence=['#0959A4','#13AE9E','#EAAC43'])
                fig.update_layout(height=275,margin=dict(l=5,r=5,t=20,b=12),showlegend=False,paper_bgcolor='rgba(0,0,0,0)',plot_bgcolor='rgba(0,0,0,0)')
                st.plotly_chart(fig,use_container_width=True,key='mrp_reg_summary_mps')
            st.caption('El MRP neteará estos valores contra inventario y recepciones cuando se complete la BOM. Ninguna métrica anterior constituye un resultado T3.')
    with tabs[1]:
        heading('Configuración de planificación')
        aa,bb,cc=st.columns(3)
        with aa:st.selectbox('Horizonte de planificación', ['Enero–diciembre 2026'],key='mrp_v9_horizon',help='La simulación T3 usa 12 meses comparables.')
        with bb:st.number_input('Lote múltiplo para motos',min_value=1,max_value=10000,step=1,key='mrp_v9_lot_model')
        with cc:st.number_input('Lead time de motos (meses)',min_value=0,max_value=12,step=1,key='mrp_v9_lead_model')
        st.info('Los costos de componentes en el Excel 2.10 son **valores internos distribuidos por BOM**; no representan cotizaciones comerciales de proveedores.')
        heading('Maestro editable de productos, insumos y parámetros')
        st.caption('Códigos, tipo, proveedor, unidades, stock, lote, merma, precio y plazos de reposición. Puedes editar la BOM aquí y en el árbol; ambos comparten los registros.')
        cols=['Modelo','Código','Descripción','Tipo','Unidad','Lote múltiplo','Plazo (meses)','Stock inicial','Stock seguridad','Costo unitario (S/)','Proveedor / Proceso']
        if current_workspace=='Registro':
            st.markdown('<div class="mrp-flowhead">✎ MAESTRO EDITABLE · STOCK / COSTOS / PROVEEDORES / LOTES / PLAZOS</div>',unsafe_allow_html=True)
            if get('bom').empty:empty_mrp_matrix('bom','Maestro de componentes vacío')
            editor('bom',height=370,config=dfcols('bom'),placement='maestro')
            st.caption('También puedes completar y editar la misma BOM en «BOM y estructura». Ambas pestañas comparten una única matriz registrada.')
        else:
            st.dataframe(get('bom')[cols],hide_index=True,use_container_width=True,height=370)
            st.markdown('**Ajusta el maestro en la pestaña “BOM y estructura”**: los cambios se reflejan en el motor de cálculo y las órdenes.')
    with tabs[2]:
        heading('BOM multinivel · 3 modelos de motocicleta' if current_workspace=='Demostración' else 'BOM multinivel · registro de estructura de materiales')
        st.markdown('<div class="mrp-note">Los insumos se desagregan por modelo y código, sin suponer que las piezas sean intercambiables. Los conjuntos fantasma agrupan componentes y se explotan al calcular los requerimientos.</div>',unsafe_allow_html=True)
        chosen=st.selectbox('Ver árbol de materiales',MODELS,key='mrp_v9_bom_model')
        sub=get('bom')[get('bom')['Modelo']==chosen].copy()
        st.markdown('''<div class="mrp-legend-pro"><span style="background:#183F84;color:white">■ NIVEL 0 · MOTOCICLETA</span>
            <span style="background:#DDF3FF;color:#06749D;border-color:#27A9CD">■ NIVEL 1 · CONJUNTO / KIT</span>
            <span style="background:#E1F8E9;color:#08704B;border-color:#27A774">■ NIVEL 2 · COMPONENTE</span>
            <span style="background:#FFF0CE;color:#94600B;border-color:#EEB14E">● STOCK BAJO SEGURIDAD</span></div>''',unsafe_allow_html=True)
        if not sub.empty:
            try:
                f=bom_tree_figure(sub,chosen)
                st.plotly_chart(f,use_container_width=True,key='mrp_v9_bom_tree',config={'scrollZoom':True,'displayModeBar':True})
                st.caption('Árbol generado con las relaciones Padre/Código de la BOM. Puedes desplazarlo, acercarte o consultar los nodos. Las cantidades se actualizan después de editar la tabla.')
            except (ValueError,TypeError) as exc:
                st.error('No se pudo dibujar el árbol de materiales: '+str(exc))
        with st.expander('🏍️ Ver plano ilustrativo de despiece del modelo seleccionado',expanded=False):
            ref_path={'NS160':'BOM_REFERENCIA_NS160.png','Pulsar N125':'BOM_REFERENCIA_N125.png','NS200':'BOM_REFERENCIA_NS200.png'}.get(chosen)
            if ref_path:
                st.image(str(Path(__file__).resolve().parent/'assets'/ref_path),use_container_width=True,
                         caption='Ilustración de referencia proporcionada por el usuario. Cantidades y códigos de planificación: BOM editable del Excel 2.10.')
        heading('Matriz BOM · lectura con clasificación cromática')
        st.markdown('<div class="mrp-editor-help">🟦 Azul: producto raíz y jerarquía. 🩵 Celeste: kit de ensamblaje. 🟩 Verde: componente de compra. 🟨 Amarillo: cantidades y condiciones logísticas. 🟪 Violeta: costo referencial.</div>',unsafe_allow_html=True)
        if not sub.empty:
            st.dataframe(bom_colored_view(sub),hide_index=True,use_container_width=True,height=310)
        heading('Editor de BOM · cambios aplicados al cálculo MRP')
        if current_workspace=='Registro' and get('bom').empty:empty_mrp_matrix('bom','Árbol y BOM sin componentes')
        _mrp_add_form('bom')
        st.markdown('<div class="mrp-flowhead">✎ REGISTRO TÉCNICO EDITABLE · MODELO / CÓDIGO / PADRE / UNIDADES / STOCK / COSTOS</div>',unsafe_allow_html=True)
        editor('bom',height=440,config=dfcols('bom'))
        if get('bom').empty:
            st.info('Sin BOM registrada. Añade un producto raíz (Nivel 0), sus kits y componentes, o importa un Excel de estructura para activar el árbol.')
        else:
            try:
                exploded=bom_explosion(get('bom'))
                if not exploded.empty:
                    st.success(f"BOM válida · {len(exploded)} referencias finales de compra.")
                    st.dataframe(exploded[exploded['Modelo']==chosen],hide_index=True,use_container_width=True,height=260)
                else:st.info('La estructura aún no incluye componentes de compra.')
            except ValueError as exc:st.warning('Completa o revisa la BOM: '+str(exc))
    with tabs[3]:
        heading('Programa maestro de producción / demanda comercial')
        if current_workspace=='Registro' and get('demanda').empty:empty_mrp_matrix('demanda','Programa maestro MPS sin demanda')
        st.markdown('<div class="mrp-flowhead">▥ DATOS DE ENTRADA · DEMANDA Y STOCK · EL CÁLCULO SE ACTUALIZA AUTOMÁTICAMENTE</div>',unsafe_allow_html=True)
        st.caption('Cada registro corresponde a un modelo y mes. La demanda MPS se determina con el mayor valor entre pronóstico y pedidos firmes; en ausencia de pedidos comprobados se dejan en cero.')
        _mrp_add_form('demanda')
        editor('demanda',height=420,config=dfcols('demanda'))
        df=get('demanda').copy()
        if not df.empty:
            gg=df.groupby('Modelo',as_index=False)['Pronóstico'].sum()
            st.plotly_chart(px.bar(gg,x='Modelo',y='Pronóstico',color='Modelo',color_discrete_sequence=['#1B438B','#19A9C6','#F15360'],text_auto=True),
                key='mrp_v9_mps_models',use_container_width=True)
        if current_workspace=='Demostración':
            st.info('**Referencia:** el pronóstico inicial replica la demanda del Excel 2.10, pero es editable para experimentar con 2026. Los pedidos firmes no se inventan: ingrésalos cuando dispongas de información.')
        else:
            st.info('**Registro:** cada nueva fila de demanda alimenta el motor MRP. No se precargaron pedidos ni pronósticos de demostración.')
    with tabs[4]:
        heading('Registro operativo de recepciones / órdenes confirmadas')
        if current_workspace=='Registro' and get('recepciones').empty:empty_mrp_matrix('recepciones','Sin órdenes y recepciones registradas')
        st.markdown('<div class="mrp-flowhead">⇄ RECEPCIONES · CONTROL POR ESTADO Y FECHA</div>',unsafe_allow_html=True)
        st.caption('Registra cada compra u orden: ID, periodo AAAA-MM, código (moto o componente), cantidad, fecha prevista, fecha real, estado y documento. Las canceladas no se consideran stock disponible.')
        _mrp_add_form('recepciones')
        editor('recepciones',height=300,config=dfcols('recepciones'))
        received=get('recepciones')
        if not received.empty:
            a=received[received['Estado'].astype(str)=='Recibido'].copy()
            a['Fecha prevista']=pd.to_datetime(a['Fecha prevista'],errors='coerce')
            a['Fecha real']=pd.to_datetime(a['Fecha real'],errors='coerce')
            a=a.dropna(subset=['Fecha prevista','Fecha real'])
            if not a.empty:
                good=int((a['Fecha real']<=a['Fecha prevista']).sum())
                st.metric('Puntualidad OBSERVADA de recepciones registradas',f'{good/len(a)*100:.2f} %',help=f'{good} de {len(a)} recepciones marcadas como recibidas y con dos fechas válidas')
            else:st.info('Sin fechas reales registradas aún. No se calcula puntualidad observada.')
        else:st.info('Aún no existen registros operativos de entregas. Esto es distinto de las 101/120 recepciones del escenario simulado T3.')
    # No simular cuando todavía no hay entradas suficientes.
    incomplete_inputs=get('demanda').empty or get('bom').empty
    if incomplete_inputs:
        mps=materials=orders=monthly=pd.DataFrame()
        calc_error=None
    else:
        try:
            mode=('Recepciones registradas' if current_workspace=='Registro' else st.session_state['mrp_v9_mode'])
            calculation_mode={'Referencia TO BE T3':'T3','Recepciones registradas':'REG','Referencia AS IS 2025':'AS IS'}[mode]
            mps=calculate_mps(get('demanda'),get('recepciones'),calculation_mode,
                    st.session_state['mrp_v9_lot_model'],st.session_state['mrp_v9_lead_model'])
            materials=calculate_materials(get('demanda'),get('bom'),get('recepciones'),calculation_mode,mps)
            if materials.empty:
                raise ValueError('La estructura BOM no contiene componentes de compra vinculados a la demanda. Agrega los componentes y revisa los códigos padre antes de calcular.')
            orders=order_plan(mps,materials)
            monthly=monthly_summary(mps,materials)
            calc_error=None
        except (ValueError,KeyError,TypeError,IndexError) as exc:
            mps=materials=orders=monthly=pd.DataFrame()
            calc_error=str(exc)
    with tabs[5]:
        heading('Motor de requerimientos / órdenes · cálculo en tiempo real')
        if current_workspace=='Registro':
            st.session_state['mrp_v9_mode']='Recepciones registradas'
            st.success('Fuente activa: recepciones registradas. No se permite netear con entregas proyectadas del T3 en este modo.')
        else:
            st.radio('Recepciones base para neteo de motocicletas',
                 ['Referencia TO BE T3','Recepciones registradas','Referencia AS IS 2025'],
                 horizontal=True,key='mrp_v9_mode')
            st.caption('Las recepciones TO BE son simuladas del T3. Solo «Registradas» corresponde a documentos ingresados por el usuario.')
        if incomplete_inputs:st.info('Motor MRP sin datos: registra una demanda y una BOM válidas (o importa una base Excel). No se generan órdenes hasta completar las entradas.')
        elif calc_error:st.error(calc_error)
        else:
            cc=st.columns(4)
            card(cc[0],'MPS mensual acumulado',f"{mps['Demanda MPS'].sum():,.0f}",'Demanda por modelos',BLUE)
            card(cc[1],'Órdenes de componentes',f"{(orders['Tipo']=='Insumo BOM').sum() if not orders.empty else 0}",'Registros de liberación',CYAN)
            card(cc[2],'Costo de órdenes BOM',f"S/ {materials['Costo orden (S/)'].sum():,.0f}",'Valor teórico · no ahorro',AMBER)
            card(cc[3],'Liberaciones anticipadas',f"{(orders['Prioridad']=='Alta').sum() if not orders.empty else 0}",'Antes del horizonte 2026',RED)
            st.plotly_chart(fig_receipts(mps),use_container_width=True,key='mrp_v9_calc_receipts')
            heading('Neteo MRP de motocicletas terminadas')
            st.dataframe(mps.style.apply(style_risk,axis=1).format(precision=1),use_container_width=True,hide_index=True,height=330)
            heading('Explosión y neteo por insumo · 12 meses por código')
            c1,c2,c3=st.columns(3)
            model=c1.selectbox('Modelo', ['Todos']+list(mps['Modelo'].unique()),key='mrp_v9_filter_model')
            codes=materials[materials['Modelo']==model]['Código'].unique().tolist() if model!='Todos' else materials['Código'].unique().tolist()
            code=c2.selectbox('Código de insumo',['Todos']+codes,key='mrp_v9_filter_component')
            month=c3.selectbox('Periodo',['Todos']+sorted(materials['Periodo'].unique()),key='mrp_v9_filter_period')
            show=materials.copy()
            if model!='Todos':show=show[show['Modelo']==model]
            if code!='Todos':show=show[show['Código']==code]
            if month!='Todos':show=show[show['Periodo']==month]
            st.dataframe(show.style.apply(style_risk,axis=1).format(precision=1),height=450,hide_index=True,use_container_width=True)
            st.caption('Fórmula: requerimiento neto = MAX(0; demanda BOM + seguridad − inventario − recepciones comprometidas). Se redondea al lote y se desplaza por el lead time.')
    with tabs[6]:
        heading('Plan sugerido de órdenes de compra, fabricación y liberación')
        if incomplete_inputs:st.info('Aún no existen órdenes calculadas. El plan se genera automáticamente al registrar MPS y estructura BOM.')
        elif calc_error:st.error(calc_error)
        elif orders.empty:st.info('No se requieren nuevas órdenes bajo los parámetros actuales.')
        else:
            cc=st.columns(3)
            c1=cc[0].selectbox('Tipo',['Todos','Insumo BOM','Producto terminado'],key='mrp_v9_orders_type')
            c2=cc[1].selectbox('Prioridad',['Todas','Alta','Normal'],key='mrp_v9_orders_priority')
            c3=cc[2].selectbox('Modelo',['Todos']+MODELS,key='mrp_v9_orders_model')
            filtered=orders
            if c1!='Todos':filtered=filtered[filtered['Tipo']==c1]
            if c2!='Todas':filtered=filtered[filtered['Prioridad']==c2]
            if c3!='Todos':filtered=filtered[filtered['Modelo']==c3]
            st.dataframe(filtered,hide_index=True,use_container_width=True,height=450)
            st.warning('Las órdenes son **sugeridas, no emitidas**. Si una liberación cae antes del horizonte, revisa lead time, stock de cobertura o reprograma el suministro.')
            bymonth=filtered.groupby('Liberación')['Cantidad'].sum().sort_index().reset_index()
            st.plotly_chart(px.bar(bymonth,x='Liberación',y='Cantidad',color_discrete_sequence=[CYAN]),
                            use_container_width=True,key='mrp_v9_orders_plot')
            st.download_button('Exportar órdenes sugeridas a CSV',filtered.to_csv(index=False).encode('utf-8-sig'),
                               'CROSLAND_MRP_ORDENES_SUGERIDAS.csv',mime='text/csv',key='mrp_v9_orders_csv')
    with tabs[7]:
        heading('Plan de implementación PHVA · Gantt vivo')
        st.markdown('<div class="mrp-flowhead">◷ PLAN DE TRABAJO · PLANIFICAR / HACER / VERIFICAR / ACTUAR</div>',unsafe_allow_html=True)
        if current_workspace=='Demostración':
            st.markdown('<div class="mrp-note"><b>Referencia T3:</b> 25 actividades, 242 horas y 478 horas-hombre programadas (Tabla 65). Las fechas son un calendario de ejemplo, no evidencia ejecutada.</div>',unsafe_allow_html=True)
        elif get('phva').empty:
            empty_mrp_matrix('phva','Cronograma PHVA sin actividades documentadas')
        _mrp_add_form('phva')
        editor('phva',height=390,config=dfcols('phva'))
        plan=get('phva').copy()
        if not plan.empty:
            hrs=pd.to_numeric(plan['Horas previstas'],errors='coerce').fillna(0).clip(lower=0)
            prog=pd.to_numeric(plan['Avance (%)'],errors='coerce').fillna(0).clip(lower=0,upper=100)
            done=sum(hrs*prog/100)/max(1,sum(hrs))*100
            cards=st.columns(4)
            card(cards[0],'Actividades',str(len(plan)),'Cargadas en esta sesión' if current_workspace=='Registro' else 'Referencia T3: 25',BLUE)
            card(cards[1],'Horas programadas',f'{sum(hrs):,.0f}','Plan ingresado' if current_workspace=='Registro' else 'Referencia T3: 242 h',CYAN)
            card(cards[2],'Avance ponderado',f'{done:.1f} %','Ponderado según horas de actividad',GREEN)
            card(cards[3],'Horas ejecutadas',f"{pd.to_numeric(plan['Horas ejecutadas'],errors='coerce').fillna(0).sum():,.1f}",'Solo registros ingresados',AMBER)
            view=st.radio('Eje del Gantt',['Fechas previstas','Semanas PHVA'],horizontal=True,key='mrp_v9_gantt_mode')
            gg=gantt_figure(plan,view)
            if gg is not None:st.plotly_chart(gg,use_container_width=True,key='mrp_v9_gantt')
            else:st.warning('No se pudo crear el Gantt: revisa las fechas previstas ISO AAAA-MM-DD')
            phva=plan.groupby('Etapa PHVA',as_index=False).agg({'Horas previstas':'sum','ID':'count','Avance (%)':'mean'}).rename(columns={'ID':'Actividades'})
            st.dataframe(phva,hide_index=True,use_container_width=True)
            st.caption('Selecciona el eje de fechas o semanas: ambos actualizan su Gantt en función de los campos registrados. El avance se superpone como barra oscura. Al modificar estados y horas también cambian los indicadores. Agrega MRP-26 y posteriores desde el editor.')
    with tabs[8]:
        heading('Evaluación económica MRP · ' + ('referencia T3' if current_workspace=='Demostración' else 'costos del registro'))
        if current_workspace=='Registro':
            heading('Análisis de costos · únicamente datos operativos registrados')
            if incomplete_inputs or calc_error or orders.empty:
                st.info('Evaluación pendiente. Los costos y gráficos aparecerán después de registrar demanda, BOM válida y generar órdenes de compra/fabricación.')
                st.dataframe(pd.DataFrame(columns=['Periodo','Modelo','Código','Cantidad','Costo unitario (S/)','Costo estimado (S/)']),hide_index=True,use_container_width=True)
            else:
                total_cost=float(pd.to_numeric(materials['Costo orden (S/)'],errors='coerce').fillna(0).sum())
                investment=st.number_input('Inversión de implementación MRP documentada (S/)',min_value=0.0,value=0.0,step=100.0,key='mrp_reg_investment')
                overhead=st.number_input('Costos adicionales de operación registrados (S/)',min_value=0.0,value=0.0,step=50.0,key='mrp_reg_overhead')
                forecast=total_cost+investment+overhead
                cc=st.columns(3)
                card(cc[0],'Costo estimado de materiales',f'S/ {total_cost:,.2f}','Costo de ordenes según la BOM ingresada',BLUE)
                card(cc[1],'Inversión + otros costos',f'S/ {investment+overhead:,.2f}','Importes editables introducidos por el usuario',AMBER)
                card(cc[2],'Presupuesto total exploratorio',f'S/ {forecast:,.2f}','No representa VAN, TIR ni ahorro demostrado',GREEN)
                st.caption('Estimación de costos según la BOM y las órdenes sugeridas. Los importes ingresados no deben presentarse como facturas sin respaldo documental.')
                order_costs=orders.copy()
                if 'Costo estimado (S/)' in order_costs.columns:
                    fig=px.bar(order_costs.groupby('Modelo',as_index=False)['Costo estimado (S/)'].sum(),x='Modelo',y='Costo estimado (S/)',color_discrete_sequence=['#168DB6'])
                    st.plotly_chart(fig,use_container_width=True,key='mrp_reg_cost_plot')
                st.dataframe(order_costs,hide_index=True,use_container_width=True,height=320)
        else:
            economics={}
            for r in source_rows()['ECO_Resultados 2.11']['values'][4:17]:
                if isinstance(r[1],str) and isinstance(r[2],(float,int)):economics[r[1]]=r[2]
            cc=st.columns(4)
            card(cc[0],'Inversión inicial',f"S/ {economics.get('Inversión inicial PHVA (S/)',0):,.2f}",'25 actividades · presupuesto T3',BLUE)
            card(cc[1],'Costo anual AS IS',f"S/ {economics.get('Costo económico anual As Is (S/)',0):,.2f}",'Base económica 2025',RED)
            card(cc[2],'Costo anual TO BE',f"S/ {economics.get('Costo económico anual To Be (S/)',0):,.2f}",'Escenario oficial simulado',GREEN)
            card(cc[3],'VAN simulado',f"S/ {economics.get('VAN (S/)',0):,.2f}",'Modelo 2.11 · no ganancia realizada',CYAN)
            heading('Sensibilidad de la mejora de inventario · escenario editable')
            a,b=st.columns(2)
            cut=a.slider('Recorte adicional de exceso (%)',0,70,15,5,key='mrp_v9_cost_cut')
            carrying=b.number_input('Costo de posesión por moto excedente (S/)',min_value=0.0,max_value=10000.0,value=5.0,step=0.50,key='mrp_v9_cost_rate')
            original=OFFICIAL['exceso_tobe']
            projected_excess=round(original*(1-cut/100))
            savings=(original-projected_excess)*carrying
            a1,a2,a3=st.columns(3)
            a1.metric('Exceso base TO BE T3',f'{original:,.0f} motos')
            a2.metric('Exceso tras ajuste',f'{projected_excess:,.0f} motos',delta=f'-{original-projected_excess:,.0f} unidades')
            a3.metric('Ahorro simple estimado',f'S/ {savings:,.2f}')
            st.caption('Sensibilidad ilustrativa sobre unidades excedentes. No recalcula el VAN oficial ni incluye urgencias, quiebres, capital inmovilizado u otros costos; nunca sustituye la evaluación 2.11.')
            st.dataframe(pd.DataFrame([{'Indicador':k,'Resultado':v} for k,v in economics.items()]),hide_index=True,use_container_width=True,height=350)
    with tabs[9]:
        heading('Trazabilidad, respaldo y restauración de escenarios MRP')
        st.download_button('⬇ Exportar implementación completa en Excel',excel_bytes(),
               file_name=f'CROSLAND_MRP_V10_10_{_mrp_workspace_suffix().upper()}.xlsx',mime='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
               key='mrp_v9_download_excel',type='primary')
        st.download_button('⬇ Respaldo estructurado JSON',backup_json(),file_name=f'CROSLAND_MRP_V10_10_BACKUP_{_mrp_workspace_suffix().upper()}.json',
               mime='application/json',key='mrp_v9_download_json')
        original=st.file_uploader('Importa Excel: respaldo V9, simulación 2.10 o base CROSLAND (P2_INVENTARIO)',type=['xlsx'],key='mrp_v9_upload')
        if original is not None:
            if st.button('Restaurar Excel en la COPIA EDITABLE',key='mrp_v9_import_btn'):
                try:
                    st.success(restore_xlsx(original.read()))
                    st.session_state['mrp_v9_version']+=1;st.rerun()
                except Exception as exc:st.error(f'No se pudo importar: {exc}')
        json_file=st.file_uploader('Restaurar desde un respaldo JSON V9',type=['json'],key='mrp_v9_json_upload')
        if json_file is not None and st.button('Restaurar respaldo JSON',key='mrp_v9_json_restore'):
            try:
                content=json.loads(json_file.read().decode('utf-8'))
                defaults=seed_tables()
                meta=content.get('_meta',{}) if isinstance(content,dict) else {}
                restored_workspace=str(meta.get('workspace_mode', st.session_state.get('mrp_v9_workspace','Demostración')))
                if restored_workspace != st.session_state.get('mrp_v9_workspace','Demostración'):
                    raise ValueError('El respaldo pertenece al modo '+restored_workspace+'. Cambia el selector Demostración/Registro antes de restaurar.')
                next_tables={}
                for nm in TABLES.values():
                    if nm not in content:raise ValueError('Falta la tabla '+nm)
                    frame=pd.DataFrame(content[nm]).reindex(columns=defaults[nm].columns,fill_value='')
                    validate={'demanda':['Periodo','Modelo'],'bom':['Modelo','Código','Padre'],
                              'phva':['ID','Semana inicio','Semana fin']}.get(nm,[])
                    next_tables[nm]=parse_editor(frame,nm,validate)
                for nm,frame in next_tables.items():put(nm,frame)
                st.session_state['mrp_v9_version']+=1;st.rerun()
            except Exception as exc:st.error(f'Respaldo no válido: {exc}')
        cc=st.columns(3)
        with cc[0]:
            if st.button('💾 Guardar en SQLite local' ,key='mrp_v9_sql_save'):
                try:db_save();st.success('Copia MRP guardada localmente en SQLite.')
                except Exception as exc:st.error(str(exc))
        with cc[1]:
            if st.button('↺ Recuperar desde SQLite',key='mrp_v9_sql_restore'):
                try:
                    if db_restore():st.session_state['mrp_v9_version']+=1;st.rerun()
                    else:st.warning('Aún no hay un escenario guardado.')
                except Exception as exc:st.error(str(exc))
        with cc[2]:
            if st.button('Restaurar la copia MRP de origen',key='mrp_v9_reset'):
                workspace=st.session_state.get('mrp_v9_workspace','Demostración')
                for k,frame in _mrp_workspace_defaults(workspace).items():put(k,frame)
                st.session_state['mrp_v9_version']+=1;st.rerun()
        st.warning('En un servidor gratuito, la base SQLite local puede reiniciarse al redeplegar o reiniciar. Descarga el Excel para conservar los registros fuera de la sesión.')
        st.caption('El módulo AMFE y el apartado original P2 (resultados del T3) permanecen sin modificaciones.')
