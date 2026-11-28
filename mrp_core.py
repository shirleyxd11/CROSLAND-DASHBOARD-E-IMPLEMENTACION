"""Motor MRP CROSLAND V9: cálculos puros, independientes de Streamlit y T3."""
from __future__ import annotations
import calendar, json, math
from pathlib import Path
from datetime import datetime, date
import pandas as pd

HERE=Path(__file__).resolve().parent
MONTH_NAMES=['Enero','Febrero','Marzo','Abril','Mayo','Junio','Julio','Agosto','Septiembre','Octubre','Noviembre','Diciembre']
NAME_TO_MONTH={n:i+1 for i,n in enumerate(MONTH_NAMES)}
MODELS=['NS200','Pulsar N125','NS160']
PERIODS=[f'2026-{i:02d}' for i in range(1,13)]
SOURCE=HERE/'data'/'mrp_source_extract.json'
OFFICIAL={'sobrestock_asis':8.86585202991453,'sobrestock_tobe':6.209101228632478,
          'sobrestock_meta':5.93,'quiebres_asis':12,'quiebres_tobe':4,'quiebres_meta':4,
          'recepciones_asis':78.33333333333333,'recepciones_tobe':84.16666666666667,
          'recepciones_meta':94.53,'demanda_asis':119808,'exceso_asis':10622,'exceso_tobe':7439}

def source_rows():
    return json.loads(SOURCE.read_text(encoding='utf-8'))

def cleanfloat(v, default=0):
    try:
        f=float(v)
        return f if math.isfinite(f) else float(default)
    except (TypeError,ValueError):return float(default)

def nonnegative(v,default=0):return max(0,cleanfloat(v,default))

def month_key(v):
    if isinstance(v,(date,datetime,pd.Timestamp)):return pd.Timestamp(v).strftime('%Y-%m')
    s=str(v or '').strip()
    return s[:7] if len(s)>=7 and s[4]=='-' and s[5:7].isdigit() else ''

def seed_tables():
    d=source_rows()
    raw=d['Modelo MRP']['values']; hdr=raw[0]; records=[]
    for a in raw[1:]:
        if a[0] not in NAME_TO_MONTH or a[1] not in MODELS:continue
        records.append({'Periodo':f"2026-{NAME_TO_MONTH[a[0]]:02d}",'Modelo':a[1],
         'Pronóstico':nonnegative(a[4]),'Pedidos firmes':0.0,
         'Stock inicial':nonnegative(a[2]) if a[0]=='Enero' else 0.0,
         'Stock seguridad':nonnegative(a[6]),'Stock objetivo':nonnegative(a[7]),
         'Recepción AS IS 2025':nonnegative(a[3]),'Recepción TO BE T3':nonnegative(a[14]),
         'Responsable':'Planeamiento'})
    demand=pd.DataFrame(records).sort_values(['Modelo','Periodo'],kind='stable').reset_index(drop=True)
    bomrows=[]
    for a in d['BOM motocicletas']['values'][1:]:
        if a[0] not in MODELS or not str(a[2] or '').strip():continue
        bomrows.append({'Modelo':str(a[0]),'Nivel':int(nonnegative(a[1])),
          'Código':str(a[2]),'Padre':str(a[3] or ''),'Descripción':str(a[4] or ''),
          'Tipo':str(a[5] or ''),'Cantidad por padre':nonnegative(a[6],1),
          'Unidad':str(a[7] or 'unidad'),'Plazo (meses)':int(nonnegative(a[8])),
          'Lote múltiplo':max(1, int(nonnegative(a[9],1))),
          'Stock seguridad':nonnegative(a[10]),'Stock inicial':nonnegative(a[11]),
          'Merma (%)':0.0,'Costo unitario (S/)':nonnegative(a[14]),
          'Costo posesión unit. (S/)':nonnegative(a[15]),
          'Proveedor / Proceso':'Por definir' if str(a[5])=='Compra' else 'Ensamblaje',
          'Estado':'Activo'})
    bom=pd.DataFrame(bomrows)
    items=bom[bom['Tipo'].eq('Compra')].copy().reset_index(drop=True)
    deliveries=pd.DataFrame(columns=['ID','Periodo','Código','Modelo','Cantidad','Fecha prevista','Fecha real','Estado','Documento','Responsable','Observación'])
    # PHVA: desglose editable de trabajo alineado a los totales de la Tabla 65 del T3.
    # Transcripción de la Tabla 64 (FINAL CAPSTONE, p. 130): 25 actividades, 8 semanas, 242 h.
    phase=[
      ('Planificar',[
       ('Diagnóstico del inventario',10,1,1,'Analista de inventarios'),
       ('Información histórica',8,1,1,'Analista de inventarios'),
       ('Clasificación de modelos',10,1,2,'Planificación y compras'),
       ('Lista maestra de modelos',12,2,2,'Planificación y compras'),
       ('Tiempos de reposición',12,2,2,'Planificación y compras'),
       ('Diseño de matriz MRP',8,2,3,'Analista y planificación'),
       ('Políticas de inventario',8,3,3,'Planificación')]),
      ('Hacer',[
       ('Capacitación del personal',12,3,3,'Recursos humanos y planificación'),
       ('Registro de inventario inicial',10,3,4,'Almacén y analista de inventarios'),
       ('Carga y verificación de datos',8,4,4,'TI y analista de inventarios'),
       ('Programación de requerimientos',12,4,4,'Planificación y compras'),
       ('Coordinación entre áreas',8,4,4,'Planificación, almacén y comercial'),
       ('Ensayo controlado de planificación',16,4,5,'Analista y planificación')]),
      ('Verificar',[
       ('Monitoreo del inventario proyectado',12,5,5,'Analista de inventarios'),
       ('Medición de sobrestock',8,5,5,'Analista de inventarios'),
       ('Cumplimiento de recepciones',8,5,5,'Planificación y compras'),
       ('Control de rotación y alertas',8,6,6,'Analista de inventarios'),
       ('Evaluación económica',8,6,6,'Finanzas y analista de inventarios'),
       ('Revisión de indicadores',8,6,7,'Analista y planificación')]),
      ('Actuar',[
       ('Ajuste de parámetros MRP',12,7,7,'Analista y planificación'),
       ('Actualización de información',8,7,7,'Almacén y analista de inventarios'),
       ('Revisión de políticas',8,7,7,'Planificación y comercial'),
       ('Estandarización del procedimiento',12,7,8,'Planificación y calidad'),
       ('Retroalimentación',8,8,8,'Planificación y calidad'),
       ('Seguimiento y mejora continua',8,8,8,'Gerencia de operaciones')])]
    tasks=[];num=0
    anchor=pd.Timestamp('2026-09-07')
    for stage, specs in phase:
        for activity,h,s,e,owner in specs:
            num+=1
            tasks.append({'ID':f'MRP-{num:02d}','Etapa PHVA':stage,'Actividad':activity,
             'Responsable':owner,
             'Semana inicio':s,'Semana fin':e,
             'Inicio previsto':(anchor+pd.Timedelta(days=(s-1)*7)).date().isoformat(),
             'Fin previsto':(anchor+pd.Timedelta(days=e*7-1)).date().isoformat(),
             'Horas previstas':h,'Horas ejecutadas':0.0,'Avance (%)':0,
             'Estado':'Pendiente','Inicio real':'','Fin real':'','Evidencia':'',
             'Tipo registro':'Plan editable de referencia'})
    return {'demanda':demand, 'bom':bom, 'items':items, 'recepciones':deliveries, 'phva':pd.DataFrame(tasks)}

def valid_bom(bom):
    messages=[]
    if bom.empty:return ['BOM vacía']
    seen=set()
    for _,r in bom.iterrows():
        k=(str(r.get('Modelo','')),str(r.get('Código','')))
        if k in seen:messages.append(f'Código duplicado {k[0]} / {k[1]}')
        seen.add(k)
        if nonnegative(r.get('Cantidad por padre'))<=0:messages.append(f'Cantidad BOM no positiva: {k[1]}')
        if str(r.get('Padre',''))==k[1]:messages.append(f'Elemento autorreferente {k[1]}')
    for model,g in bom.groupby('Modelo'):
        ids=set(g['Código'].astype(str))
        for _,r in g.iterrows():
            parent=str(r['Padre'])
            if parent not in {'','–','-'} and parent not in ids:messages.append(f'Padre ausente: {parent}, {model}')
    return messages

def bom_explosion(bom):
    """Multiplicadores efectivos de materiales comprados por moto, expandiendo ensambles fantasma."""
    if valid_bom(bom):raise ValueError('; '.join(valid_bom(bom)[:5]))
    out=[]
    for model,grp in bom.groupby('Modelo',sort=False):
        children={}
        for _,row in grp.iterrows():children.setdefault(str(row['Padre']),[]).append(row.to_dict())
        roots=grp[grp['Nivel'].fillna(0).astype(float).eq(0)]
        if roots.empty:continue
        def walk(code,mult,trail):
            if code in trail:raise ValueError(f'Ciclo encontrado en la BOM: {code}')
            for x in children.get(code,[]):
                q=nonnegative(x['Cantidad por padre'])*mult
                scrap=min(.95,nonnegative(x.get('Merma (%)',0))/100)
                if str(x['Tipo'])=='Compra':out.append({'Modelo':model,'Código':x['Código'],
                    'Descripción':x['Descripción'],'Unidades por moto':q/(1-scrap),
                    'Merma (%)':scrap*100})
                else:walk(str(x['Código']),q,trail+[code])
        for _,root in roots.iterrows():walk(str(root['Código']),1,[])
    return pd.DataFrame(out)

def known_receipts(deliveries,code,period):
    if deliveries is None or deliveries.empty:return 0.0
    a=deliveries.copy()
    # only scheduled / arrived stock; canceled records are excluded.
    a=a[a['Estado'].astype(str).isin(['Confirmado','Programado','Recibido'])]
    if a.empty:return 0.0
    a=a[(a['Código'].astype(str)==str(code))&(a['Periodo'].astype(str)==period)]
    return sum(nonnegative(v) for v in a['Cantidad'])

def _lot_round(q,lot):
    return math.ceil(max(0,q-1e-9)/max(1,int(nonnegative(lot,1))))*max(1,int(nonnegative(lot,1)))

def _subtract_month(period,n):
    return (pd.Period(period,freq='M')-int(n)).strftime('%Y-%m')

def calculate_mps(demand,deliveries,mode='T3',lot=1,lead=1):
    """MRP neteo secuencial terminado, preserva referencias TO BE pero calcula órdenes nuevas."""
    out=[]
    for model,grp in demand.groupby('Modelo',sort=False):
        prev=None
        for _,r in grp.sort_values('Periodo').iterrows():
            period=str(r['Periodo']);gross=max(nonnegative(r['Pronóstico']),nonnegative(r['Pedidos firmes']))
            initial=nonnegative(r['Stock inicial']) if prev is None else prev
            if mode=='T3':scheduled=nonnegative(r['Recepción TO BE T3'])
            elif mode=='AS IS':scheduled=nonnegative(r['Recepción AS IS 2025'])
            else:scheduled=known_receipts(deliveries,model,period)
            safety=nonnegative(r['Stock seguridad']);goal=max(safety,nonnegative(r['Stock objetivo']))
            need=max(0,gross+goal-initial-scheduled)
            planned=_lot_round(need,lot)
            final=initial+scheduled+planned-gross
            out.append({'Periodo':period,'Modelo':model,'Pronóstico':nonnegative(r['Pronóstico']),
                'Pedidos firmes':nonnegative(r['Pedidos firmes']),'Demanda MPS':gross,'Stock inicial':initial,
                'Recepción comprometida':scheduled,'Stock seguridad':safety,'Stock objetivo':goal,
                'Requerimiento neto':need,'Recepción planificada adicional':planned,
                'Inventario proyectado':final,'Liberación':_subtract_month(period,lead),
                'Alerta':'Debajo del objetivo' if final+1e-7<goal else 'OK'})
            prev=final
    return pd.DataFrame(out).sort_values(['Periodo','Modelo']).reset_index(drop=True)

def calculate_materials(demand,bom,deliveries,mode='T3',mps_schedule=None):
    """Explosión BOM + neteo por insumo; MPS es programa comercial de motos (unidades por mes)."""
    exploded=bom_explosion(bom)
    if exploded.empty:return pd.DataFrame()
    if mps_schedule is None:mps_schedule=calculate_mps(demand,deliveries,mode)
    programmed={(str(r['Periodo']),str(r['Modelo'])):
        nonnegative(r['Recepción comprometida'])+nonnegative(r['Recepción planificada adicional'])
        for _,r in mps_schedule.iterrows()}
    raws=[]
    for _,item in exploded.iterrows():
        model,code=item['Modelo'],item['Código'];rr=bom[(bom['Modelo']==model)&(bom['Código']==code)].iloc[0]
        prev=None
        for _,m in demand[demand['Modelo']==model].sort_values('Periodo').iterrows():
            period=str(m['Periodo']);mps=max(nonnegative(m['Pronóstico']),nonnegative(m['Pedidos firmes']))
            # Explosión según motos programadas a recibir/fabricar, no solo ventas.
            # En la referencia T3 esto reproduce 3852 motores NS200 en enero, no 2880.
            production=programmed.get((period,model),mps)
            gross=production*item['Unidades por moto']
            start=nonnegative(rr['Stock inicial']) if prev is None else prev
            receipts=known_receipts(deliveries,code,period)
            safety=nonnegative(rr['Stock seguridad'])
            net=max(0,gross+safety-start-receipts)
            lot=max(1,int(nonnegative(rr['Lote múltiplo'],1)))
            plan=_lot_round(net,lot)
            final=start+receipts+plan-gross
            release=_subtract_month(period,int(nonnegative(rr['Plazo (meses)'])))
            raws.append({'Periodo':period,'Modelo':model,'Código':code,'Componente':rr['Descripción'],
              'Tipo':'Comprar','Unidad':rr['Unidad'],'MPS motocicletas':production,
              'Unidades por moto':item['Unidades por moto'],'Requerimiento bruto':gross,
              'Stock inicial':start,'Recepción comprometida':receipts,'Stock seguridad':safety,
              'Requerimiento neto':net,'Recepción planificada':plan,'Inventario proyectado':final,
              'Plazo (meses)':int(nonnegative(rr['Plazo (meses)'])),'Liberación':release,
              'Lote múltiplo':lot,'Costo unitario (S/)':nonnegative(rr['Costo unitario (S/)']),
              'Costo orden (S/)':plan*nonnegative(rr['Costo unitario (S/)']),
              'Proveedor':rr['Proveedor / Proceso'],
              'Alerta':('LIBERAR ANTES DEL HORIZONTE' if plan>0 and release<PERIODS[0] else
                       'REQUIERE ORDEN' if plan>0 else 'CUBIERTO')})
            prev=final
    return pd.DataFrame(raws).sort_values(['Periodo','Modelo','Código']).reset_index(drop=True)

def order_plan(mps,materials):
    rows=[]
    for _,r in mps[mps['Recepción planificada adicional']>0].iterrows():
        rows.append({'Liberación':r['Liberación'],'Recepción requerida':r['Periodo'],
         'Código':r['Modelo'],'Descripción':f"Motocicleta {r['Modelo']}",'Modelo':r['Modelo'],
         'Acción':'Programar/recibir motos','Cantidad':r['Recepción planificada adicional'],
         'Costo estimado (S/)':0.0,'Prioridad':'Alta' if r['Liberación']<PERIODS[0] else 'Normal',
         'Proveedor':'Importaciones / Logística','Tipo':'Producto terminado'})
    if not materials.empty:
        for _,r in materials[materials['Recepción planificada']>0].iterrows():
            rows.append({'Liberación':r['Liberación'],'Recepción requerida':r['Periodo'],
             'Código':r['Código'],'Descripción':r['Componente'],'Modelo':r['Modelo'],
             'Acción':'Comprar / abastecer','Cantidad':r['Recepción planificada'],
             'Costo estimado (S/)':r['Costo orden (S/)'],
             'Prioridad':'Alta' if r['Liberación']<PERIODS[0] else 'Normal',
             'Proveedor':r['Proveedor'],'Tipo':'Insumo BOM'})
    return pd.DataFrame(rows)

def monthly_summary(mps,materials):
    out=mps.groupby('Periodo')[['Demanda MPS','Recepción comprometida','Recepción planificada adicional','Inventario proyectado']].sum().reset_index()
    if not materials.empty:
        ext=materials.groupby('Periodo').agg({'Costo orden (S/)':'sum','Recepción planificada':'sum'}).reset_index()
        out=out.merge(ext,on='Periodo',how='left')
    return out

if __name__=='__main__':
 d=seed_tables(); print({k:len(v) for k,v in d.items()}); print('errors:',valid_bom(d['bom'])[:5]);
 m=calculate_mps(d['demanda'],d['recepciones']);c=calculate_materials(d['demanda'],d['bom'],d['recepciones']);print(len(m),len(c),m['Inventario proyectado'].min()); print(d['phva'].groupby('Etapa PHVA')['Horas previstas'].agg(['sum','count']));print('purchases',c['Código'].nunique());print('orders',len(order_plan(m,c)))
