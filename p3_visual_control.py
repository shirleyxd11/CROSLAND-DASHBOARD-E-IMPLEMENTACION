"""CROSLAND P3 V10.5 · Gestión visual operativa (no maquetas).

Los paneles, estados, tarjetas y mapas se construyen desde tablas editables de
5S, herramientas, PDI y acciones. Las fotografías son evidencias cargadas por
el usuario (solo en sesión hasta exportar el respaldo ZIP).
"""
from __future__ import annotations

from datetime import date
from html import escape
from pathlib import Path
import io
import json
import re
import zipfile

import pandas as pd
import streamlit as st

BAYS = [f'E{i}' for i in range(1,8)]
NAMES = ['Seiri','Seiton','Seiso','Seiketsu','Shitsuke']
COLORS = {
    'Seiri':'#3675C9', 'Seiton':'#06A6A0','Seiso':'#2DA76B',
    'Seiketsu':'#765AC8','Shitsuke':'#D69B25'
}
CONTROL_STATES = ['Sin verificar','Pendiente','En proceso','Conforme','Observación','No conforme']
FIELDS = ['Código','Bahía','5S','Acción / verificación','Estándar visible','Frecuencia',
          'Responsable','Fecha objetivo','Estado','Fecha verificación','Evidencia / referencia','Observación']

# Estándares de gestión visual propuestos según los procesos de las siete bahías.
# Son controles editables, no hechos ya ejecutados ni resultados del informe.
LIBRARY = {
 'Seiri': [
    ('Inventario y tarjeta roja','Separar y etiquetar herramientas no necesarias en el puesto','Semanal'),
    ('Zona de materiales útiles','Retirar sobrantes y delimitar repuestos aptos / no aptos','Diaria'),
    ('Disposición de material','Registrar descarte, traslado o devolución de elementos','Semanal')],
 'Seiton': [
    ('Tablero sombra','Siluetas y códigos para torquímetro, galgas y útiles críticos','Diaria'),
    ('Ubicación identificada','Rotular contenedores, zonas y herramientas por código y posición','Diaria'),
    ('Flujo y circulación','Marcar área PDI, paso peatonal, flujo de unidad y zonas de seguridad','Semanal')],
 'Seiso': [
    ('Limpieza e inspección','Revisar y limpiar superficies, equipos, piso y puntos de fuga','Diaria'),
    ('Rutina al cierre','Aplicar checklist de limpieza y firma del responsable','Diaria'),
    ('Anomalías visibles','Señalizar fugas, desgaste o suciedad que puedan provocar fallas','Diaria')],
 'Seiketsu': [
    ('Estándar fotográfico','Mostrar foto del puesto conforme y distribución esperada','Semanal'),
    ('Ficha de torque vigente','Ubicar instructivos aprobados por modelo; no inventar valores','Diaria'),
    ('PDI y calidad visual','Exponer checklist aplicable, criterios y estado de inspección','Diaria')],
 'Shitsuke': [
    ('Auditoría y semáforo','Publicar puntuaciones 5S, hallazgos y tendencias por bahía','Semanal'),
    ('Acciones con responsable','Actualizar fechas, estados, evidencia y cierre verificable','Semanal'),
    ('Refuerzo del estándar','Registrar capacitación y revisión de cumplimiento en el puesto','Mensual')],
}

CSS = '''
<style>
.vc-shell{background:linear-gradient(135deg,#071C39 0%,#123D70 64%,#0A5476 100%);border:1px solid #2F678C;border-radius:20px;padding:22px 25px;margin:12px 0 14px;color:#F1FAFF;box-shadow:0 12px 32px #07274A24}
.vc-shell .eyebrow{font:800 10px/1.5 sans-serif;letter-spacing:2px;color:#84D9E5}.vc-shell h3{margin:6px 0!important;color:#fff!important;font-size:25px}.vc-shell .note{font-size:12px;color:#C5E3F1}
.vc-flow{display:grid;grid-template-columns:repeat(5,1fr);gap:7px;margin:15px 0 2px}.vc-flow .step{border:1px solid #6CA6CA66;background:#ffffff14;border-radius:12px;padding:9px 10px;min-height:51px;font-size:10px}.vc-flow b{font-size:11px;color:#fff}.vc-flow span{display:block;color:#B8DBE8;margin-top:2px}
.vc-kpis{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:10px;margin:12px 0 18px}.vc-kpi{background:#fff;border:1px solid #D8E5F2;border-top:4px solid var(--color);border-radius:14px;padding:12px 15px;box-shadow:0 5px 15px #0C305B12}.vc-kpi small{font-size:10px;font-weight:900;letter-spacing:.5px;color:#54708D;text-transform:uppercase}.vc-kpi b{display:block;font-size:24px;color:#132F5C;margin:5px 0 2px}.vc-kpi em{font-size:10px;color:#6D8299;font-style:normal}
.vc-board{border:1px solid #D9E4F2;border-radius:16px;background:#fff;padding:16px;margin:12px 0;box-shadow:0 5px 24px #0D37600D}.vc-board-title{font-size:14px;font-weight:950;color:#173960;margin-bottom:8px}.vc-board-caption{font-size:11px;color:#657F98;margin-bottom:9px}
.vc-map{display:grid;grid-template-columns:repeat(7,minmax(0,1fr));gap:9px;margin:10px 0}.vc-bay{--light:#E6F7ED;--dark:#16805C;background:var(--light);border:1px solid var(--dark);border-radius:12px;padding:0 0 10px;overflow:hidden;min-height:148px;position:relative;transition:transform .18s,box-shadow .18s}.vc-bay:hover{transform:translateY(-4px);box-shadow:0 8px 16px #173A5E1B}.vc-bay .top{background:var(--dark);color:#fff;padding:8px 10px;font-size:12px;font-weight:950;display:flex;justify-content:space-between}.vc-bay .top small{font-size:9px}.vc-bay .inside{text-align:center;padding:8px 5px 0}.vc-bay .inside strong{font-size:11px;color:#18385C}.vc-bay .inside p{font-size:10px;min-height:24px;color:#426077;margin:6px 0}.vc-bay .ring{height:31px;width:31px;border-radius:50%;display:grid;place-items:center;margin:0 auto 8px;background:#ffffffdd;font-weight:900;font-size:12px;color:var(--dark);border:2px solid var(--dark)}
.vc-bike-line{height:42px;width:100%;max-width:115px;color:var(--dark);display:block;margin:5px auto 6px}.vc-bay.danger:after{content:'';position:absolute;inset:0;pointer-events:none;border:2px solid #DC424E;border-radius:12px;animation:vcPulse 2s ease-in-out infinite}@keyframes vcPulse{0%,100%{opacity:.1}50%{opacity:1}}
.vc-stage-grid{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:9px;margin:10px 0}.vc-stage{background:#F9FCFF;border:1px solid #DFE8F3;border-top:5px solid var(--color);border-radius:13px;padding:12px;min-height:146px}.vc-stage b{font-size:14px;color:#183B65}.vc-stage span{display:block;color:#4F6C8A;font-size:10px;margin-top:4px}.vc-stage .value{font-size:20px;color:#0C3F75;font-weight:950;margin:6px 0}.vc-stage .bar{background:#E8EFF8;height:6px;border-radius:99px;overflow:hidden}.vc-stage .bar i{background:var(--color);width:var(--progress);height:100%;display:block;border-radius:99px;transition:width .3s}
.vc-table{width:100%;border-collapse:collapse;font-size:11px;min-width:780px}.vc-table th{background:#143D74;color:#fff;text-align:left;padding:10px 9px;font-weight:850}.vc-table td{padding:10px 9px;border-bottom:1px solid #E1E8F2;color:#2B486D;vertical-align:top}.vc-table tbody tr:nth-child(even){background:#F6F9FD}.vc-table tbody tr:hover{background:#EEF5FF}.vc-table td.task{max-width:340px;font-weight:750}.vc-table td.sticky{font-weight:950;color:#174A79}.vc-chip{display:inline-block;background:var(--bg);border:1px solid var(--bd);color:var(--fg);border-radius:60px;padding:4px 8px;font-weight:900;font-size:10px;white-space:nowrap}.vc-zone-grid{display:grid;grid-template-columns:1.1fr .9fr;gap:12px;margin-top:12px}.vc-zone-card{background:#FBFDFF;border:1px solid #DCE6F2;border-radius:14px;padding:12px 13px}.vc-zone-card h4{margin:0 0 8px!important;font-size:12px;color:#173960!important}.vc-zone-list{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}.vc-zone-item{border:1px solid #DCE6F2;border-left:4px solid var(--edge);background:#fff;border-radius:10px;padding:9px 10px;font-size:11px;color:#31506F}.vc-zone-item b{display:block;color:#173960}.vc-graph-grid{display:grid;grid-template-columns:1fr 1fr;gap:12px}.vc-mini-note{font-size:10px;color:#68819B} .vc-phase-tag{display:inline-block;padding:3px 8px;border-radius:999px;font-size:10px;font-weight:900;background:#ECF3FB;color:#27517C;margin-right:6px;margin-bottom:4px} 
.vc-list{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px}.vc-lane{background:#F2F6FB;border:1px solid #D8E4F0;border-radius:12px;padding:12px;min-height:100px}.vc-lane h4{font-size:11px!important;margin:0 0 12px!important;color:#173960!important}.vc-ticket{background:#fff;border-left:4px solid var(--edge);border-radius:7px;padding:9px;margin-bottom:7px;box-shadow:0 2px 7px #0B325518}.vc-ticket b{font-size:11px;color:#1B3C60}.vc-ticket p{font-size:10px;color:#6D8198;margin:4px 0}
.vc-shadow{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:8px}.vc-tool{border:1px dashed var(--edge);border-top:4px solid var(--edge);background:#FBFDFF;border-radius:12px;text-align:center;padding:13px 8px;min-height:120px}.vc-tool .sym{height:29px;width:29px;color:var(--edge);display:block;margin:0 auto}.vc-tool .sym svg{height:29px;width:29px}.vc-tool b{display:block;font-size:11px;color:#24456B;margin:6px 0}.vc-tool small{font-size:10px;color:#627B96}.vc-tool .tag{display:block;font-size:10px;font-weight:900;color:var(--edge);margin-top:5px}
.vc-before{border:2px dashed #CBD9E9;border-radius:12px;min-height:185px;display:flex;align-items:center;justify-content:center;text-align:center;background:linear-gradient(135deg,#F5F9FC,#E9F1F9);padding:15px;font-size:12px;color:#637F9A}
.vc-alert{background:#FFF4E5;border-left:4px solid #E8A22C;border-radius:0 9px 9px 0;padding:10px;color:#715020;font-size:11px}
@media(max-width:1200px){.vc-map{grid-template-columns:repeat(4,1fr)}.vc-kpis{grid-template-columns:repeat(3,1fr)}.vc-stage-grid{grid-template-columns:repeat(3,1fr)}}
@media(max-width:760px){.vc-flow,.vc-kpis,.vc-map,.vc-stage-grid,.vc-shadow{grid-template-columns:repeat(2,minmax(0,1fr))}.vc-list{grid-template-columns:1fr}}

/* V10.5 · Plano operacional estilizado y señalización industrial: no es plano a escala. */
.vc-shell{background:linear-gradient(110deg,#071B34 0%,#123965 55%,#164C74 100%);border-radius:18px}
.vc-shell:before{content:"";float:right;width:100px;height:100px;opacity:.12;background:repeating-linear-gradient(45deg,transparent,transparent 11px,#93D7EE 12px,#93D7EE 14px);border-radius:15px}
.vc-kpi{background:linear-gradient(180deg,#fff 0%,#F9FBFF 100%);border-top-width:3px;position:relative;overflow:hidden}
.vc-kpi:after{content:'';display:block;position:absolute;width:32px;height:32px;right:8px;top:8px;border:3px solid var(--color);opacity:.08;border-radius:50%}
.vc-board{border-radius:14px}
.vc-board-title{letter-spacing:.25px}
.vc-stage{position:relative;overflow:hidden;background:linear-gradient(180deg,#fff,#F6FAFF);box-shadow:0 3px 10px #0D335A0A}
.vc-stage-head{display:flex;align-items:center;gap:8px;justify-content:flex-start}
.vc-stage-icon{width:34px;height:34px;display:grid;place-items:center;color:#fff;border-radius:10px;background:var(--color);flex-shrink:0}
.vc-stage-icon svg{width:21px;height:21px;stroke-width:1.9}
.vc-stage .value{font-size:21px}
.vc-stage .bar i{transition:width .45s cubic-bezier(.2,.7,.2,1)}
.vc-stage-actions{margin-top:10px;border-top:1px solid #E3EBF5;padding-top:8px}
.vc-stage-actions .line{font-size:10px;color:#55718D;margin:3px 0;line-height:1.4}
.vc-floor{border:1px solid #D5E4F1;border-radius:15px;padding:16px;background:linear-gradient(0deg,#F0F5FC,#F8FBFF);}
.vc-floor-top{display:flex;align-items:center;justify-content:space-between;gap:10px;margin-bottom:13px;flex-wrap:wrap}
.vc-floor-top h4{color:#132F54!important;font-size:13px!important;margin:0!important;font-weight:900}
.vc-floor-info{font-size:10px;color:#68829F}
.vc-floor-layout{display:grid;grid-template-columns:minmax(0,4fr) minmax(180px,1fr);gap:12px}
.vc-floor-hall{background:repeating-linear-gradient(90deg,#F4F8FD 0px,#F4F8FD 31px,#EAF1F9 32px);border:1px solid #CFDBEA;border-radius:13px;padding:12px;min-width:0}
.vc-floor-row{display:grid;gap:10px;grid-template-columns:repeat(4,minmax(0,1fr))}
.vc-floor-row.bottom{grid-template-columns:repeat(3,minmax(0,1fr))}
.vc-floor-bay{--dot:#8EA2B4;background:#fff;border:1px solid #D9E3ED;border-top:4px solid var(--dot);border-radius:11px;padding:9px;position:relative;min-height:105px;box-shadow:0 3px 8px #102F4A0A;transition:transform .2s ease,box-shadow .2s ease}
.vc-floor-bay.sel{outline:2px solid #236FBB;outline-offset:2px}
.vc-floor-bay:hover{transform:translateY(-2px);box-shadow:0 5px 14px #102F4A1A}
.vc-floor-bay .id{display:flex;justify-content:space-between;color:#17385E;font-size:12px;font-weight:900}
.vc-floor-bay .status{border-radius:5px;background:var(--soft);color:var(--dark);font-size:9px;padding:2px 6px;font-weight:900}
.vc-floor-bay .model{font-size:10px;color:#607996;margin-top:3px}
.vc-floor-bay .foot{font-size:9px;color:#63809E;margin-top:4px;display:flex;align-items:center;justify-content:space-between}
.vc-floor-bay .mini-bike{height:38px;width:70px;color:#37659C;margin:5px auto;display:block}
.vc-floor-bay .mini-bike svg{height:100%;width:100%}.vc-motorcycle{display:block}
.vc-floor-lane{display:flex;align-items:center;justify-content:center;gap:12px;background:repeating-linear-gradient(90deg, #E0F4EB 0px,#E0F4EB 20px,#EDF9F2 21px,#EDF9F2 44px);border-top:2px dashed #41A886;border-bottom:2px dashed #41A886;margin:12px 0;color:#28654F;font-size:10px;font-weight:950;letter-spacing:1.2px;min-height:33px;text-align:center}
.vc-floor-zones{display:grid;gap:8px;grid-template-columns:1fr}
.vc-floor-zone{background:#fff;border:1px solid #D8E4F0;border-left:4px solid var(--zone);padding:9px;border-radius:10px;min-height:54px}
.vc-floor-zone b{display:block;color:#233F60;font-size:10px;margin-bottom:3px}
.vc-floor-zone span{font-size:9px;color:#7185A0}
.vc-floor-legend{display:flex;gap:10px;flex-wrap:wrap;margin-top:11px;font-size:10px;color:#536C83}
.vc-floor-legend span{display:inline-flex;align-items:center;gap:5px}
.vc-floor-legend i{display:inline-block;width:9px;height:9px;border-radius:99px;background:var(--status)}
.vc-floor-bay.critical{animation:vcAlertGlow 3s ease-in-out infinite}
@keyframes vcAlertGlow{0%,100%{box-shadow:0 2px 8px #BD344019}50%{box-shadow:0 4px 12px #BD344044}}
@media(prefers-reduced-motion:reduce){.vc-floor-bay,.vc-stage .bar i,.vc-bay{animation:none!important;transition:none!important}}
@media(max-width:1150px){.vc-floor-layout{grid-template-columns:1fr}.vc-floor-zones{grid-template-columns:repeat(3,1fr)}}
@media(max-width:650px){.vc-floor-row{grid-template-columns:repeat(2,1fr)}.vc-floor-row.bottom{grid-template-columns:repeat(2,1fr)}.vc-floor-zones{grid-template-columns:1fr 1fr}}


/* V10.5 · Tablero ejecutivo, mejoras priorizadas y mayor integración visual */
.vc-kpis{margin-bottom:14px}.vc-kpi b{font-size:28px}.vc-kpi em{font-size:10.5px}
.vc-priority-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;margin:12px 0}
.vc-priority-card{background:#FFFFFF;border:1px solid #DCE6F1;border-radius:14px;padding:12px 13px;box-shadow:0 4px 12px rgba(13,55,96,.06)}
.vc-priority-card .num{display:inline-grid;place-items:center;width:24px;height:24px;border-radius:50%;background:#143D74;color:#fff;font-size:11px;font-weight:900;margin-bottom:8px}
.vc-priority-card b{display:block;color:#173A61;font-size:12px;margin-bottom:5px}.vc-priority-card span{display:block;color:#617B96;font-size:10px;line-height:1.45}
.vc-ops-grid{display:grid;grid-template-columns:1.15fr .85fr;gap:12px;margin:10px 0 14px}
.vc-mini-kpis{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}.vc-mini-kpi{background:#F8FBFF;border:1px solid #DCE7F2;border-radius:12px;padding:10px 11px}.vc-mini-kpi small{display:block;font-size:9.5px;color:#6A839D;font-weight:850;text-transform:uppercase;letter-spacing:.4px}.vc-mini-kpi b{display:block;font-size:20px;color:#14385F;margin:3px 0}.vc-mini-kpi span{font-size:10px;color:#70869E}
.vc-brief{background:#F6FAFF;border:1px solid #DDE7F3;border-radius:14px;padding:13px 14px}.vc-brief h4{margin:0 0 8px!important;color:#15375E!important;font-size:12px}.vc-brief ul{margin:0;padding-left:18px}.vc-brief li{font-size:10.5px;color:#5F7893;margin-bottom:5px;line-height:1.45}
.vc-photo-pair{display:grid;grid-template-columns:1fr 1fr;gap:10px}.vc-photo-slot{border:1px solid #DDE6F0;background:#FBFDFF;border-radius:12px;padding:10px}.vc-photo-slot b{display:block;color:#173960;font-size:11px;margin-bottom:7px}.vc-photo-slot .empty{min-height:126px;display:grid;place-items:center;text-align:center;border:2px dashed #D5E2EF;border-radius:10px;background:linear-gradient(135deg,#F8FBFF,#EDF4FA);color:#6F88A2;font-size:10px;padding:14px}
.vc-photo-slot img{width:100%;border-radius:10px;border:1px solid #DCE6F0;display:block}.vc-photo-note{font-size:10px;color:#6D8197;margin-top:8px;line-height:1.45}
.vc-ref-thumb{width:100%;border-radius:10px;border:1px solid #DCE6F0;margin-top:8px;display:block}
.vc-strip{display:flex;flex-wrap:wrap;gap:8px;margin-top:9px}.vc-strip span{background:#F3F7FC;border:1px solid #DCE6F0;border-radius:999px;padding:5px 10px;font-size:10px;font-weight:850;color:#43607E}
@media(max-width:1100px){.vc-priority-grid{grid-template-columns:repeat(2,minmax(0,1fr))}.vc-ops-grid{grid-template-columns:1fr}.vc-mini-kpis{grid-template-columns:repeat(4,minmax(0,1fr))}}
@media(max-width:760px){.vc-priority-grid,.vc-photo-pair,.vc-mini-kpis{grid-template-columns:1fr 1fr}}
@media(max-width:560px){.vc-priority-grid,.vc-photo-pair,.vc-mini-kpis{grid-template-columns:1fr}}

</style>
'''


def seed_controls(demo=False):
    records=[]
    for bay in BAYS:
        for idx, phase in enumerate(NAMES):
            for seq,(task,standard,frequency) in enumerate(LIBRARY[phase],start=1):
                code=f'{bay}-S{idx+1}-{seq:02d}'
                state='Sin verificar';evidence='';verified='';obs=''
                if demo:
                    state='Conforme'
                    evidence='EJEMPLO — Verificación ilustrativa'; verified='2026-10-28'
                    if (bay,phase,seq)==('E4','Seiton',1):
                        state='No conforme';evidence='DEMO: falta torquímetro';verified='2026-10-28';obs='Tablero sin herramienta crítica'
                    elif (bay,phase,seq) in [('E2','Seiketsu',2),('E6','Seiso',3)]:
                        state='Observación';evidence='DEMO: control observado';verified='2026-10-28'
                    elif (bay,phase,seq) in [('E4','Seiri',1),('E2','Shitsuke',2),('E6','Seiton',2)]:
                        state='Pendiente';evidence='';verified=''
                records.append([code,bay,phase,task,standard,frequency,'Por asignar','',state,verified,evidence,obs])
    return pd.DataFrame(records,columns=FIELDS)


def metrics(df):
    if not isinstance(df,pd.DataFrame) or df.empty:
        return {'total':0,'verified':0,'compliant':0,'issues':0,'progress':None,'pending':0}
    status=df['Estado'].fillna('Sin verificar').astype(str)
    evidence=df['Evidencia / referencia'].fillna('').astype(str).str.strip().ne('')
    signed=df['Fecha verificación'].fillna('').astype(str).str.strip().ne('')
    validated=(status.eq('Conforme') & evidence & signed)
    issues=int(status.isin(['No conforme','Observación']).sum())
    count=len(df)
    return dict(total=count,compliant=int(validated.sum()),verified=int((evidence & signed).sum()),issues=issues,
                pending=int((~validated).sum()),progress=round(100*validated.sum()/count,1) if count else None)


def bay_metrics(d,bay):
    controls=d.get('controls')
    if not isinstance(controls,pd.DataFrame) or controls.empty:return metrics(pd.DataFrame(columns=FIELDS))
    return metrics(controls[controls['Bahía']==bay])


def bay_flags(d,bay):
    controls=d.get('controls')
    if not isinstance(controls,pd.DataFrame) or controls.empty:return [],False
    c=controls[controls['Bahía']==bay]
    if c.empty:return [],False
    flags=[]
    if c['Estado'].eq('No conforme').any():flags.append('Control visual no conforme')
    elif c['Estado'].eq('Observación').any():flags.append('Control 5S observado')
    claimed=c['Estado'].eq('Conforme') & (c['Evidencia / referencia'].fillna('').astype(str).str.strip().eq('') | c['Fecha verificación'].fillna('').astype(str).str.strip().eq(''))
    if claimed.any():flags.append('Conformidad sin evidencia')
    remaining=metrics(c)['pending']
    if remaining and not claimed.any():
        flags.append(f'{remaining} controles 5S por validar')
    return flags, bool((c['Estado']!='Sin verificar').any())


def _chip(status):
    pal={
        'Conforme':('#E2F7E9','#187D55','#9BD9AF'),
        'Observación':('#FFF2D8','#916010','#F5CC85'),
        'No conforme':('#FFE4E7','#A92941','#F2A9B5'),
        'Pendiente':('#F2F5FB','#526F93','#DCE5EF'),
        'En proceso':('#E3F4FC','#146A91','#97D7EC'),
        'Sin verificar':('#EFF3F7','#6F8399','#D3DFEB'),
        'Cerrada':('#E0F7E9','#0E7953','#92D6B4'),
        'Bloqueada':('#F3EAFE','#6C48AC','#CDB7F0'),
        'Crítico':('#FFE4E7','#A92941','#F2A9B5'),
        'Atención':('#FFF2D8','#916010','#F5CC85'),
        'Sin evaluar':('#EFF3F7','#6F8399','#D3DFEB'),
    }
    bg,fg,bd=pal.get(str(status),pal['Sin verificar'])
    return f"<span class='vc-chip' style='--bg:{bg};--fg:{fg};--bd:{bd}'>{escape(str(status))}</span>"


def _safe(s):return escape(str(s) if s is not None else '')


BIKE_SVG = '''<svg class="vc-motorcycle" viewBox="0 0 160 90" fill="none" stroke="currentColor" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round" aria-label="Motocicleta en bahía">
<circle cx="29" cy="64" r="20"/><circle cx="129" cy="64" r="20"/>
<circle cx="29" cy="64" r="8" stroke-width="2" opacity=".55"/><circle cx="129" cy="64" r="8" stroke-width="2" opacity=".55"/>
<path d="M37 63 51 46 77 63 108 42 124 63M53 46l-7-10h32M80 63l17-26h20l6 8M109 41l10-18 17 1"/>
<path d="M57 39q12-16 39-3l7 7-39 2z" fill="currentColor" stroke="none" opacity=".36"/>
<path d="M101 37h17l-7 10-16-3z" fill="currentColor" stroke="none" opacity=".45"/>
<path d="M48 35H70M44 35l-12 6M115 23h17l7 6M118 20l-2-4"/>
<path d="M64 48h25v18H66z" fill="currentColor" stroke="none" opacity=".25"/>
<path d="M60 70h41l17 5" stroke-width="4"/>
</svg>'''

TOOL_ICONS = {
    'Torquímetro':'<path d="m14 4 6 6-6 6-4-4-7 7-2-2 7-7-4-4 6-6"/>',
    'Manual de torque':'<path d="M3 4q5-2 9 1v16q-4-3-9-1zM12 5q4-3 9-1v16q-5-2-9 1z"/>',
    'Herramientas críticas':'<path d="M3 9h18v12H3zM8 9V5h8v4M3 13h18M10 15h4"/>',
    'Checklist PDI':'<rect x="5" y="4" width="14" height="18" rx="2"/><path d="M9 4V2h6v2M9 11l2 2 4-4M9 17h7"/>',
    'Instrumentos de medición':'<path d="M5 20 19 4M8 17l-2-2M12 13l-2-2M16 9l-2-2M3 20h5"/>',
}


PHASE_PICTOGRAMS={
'Seiri':'''<path d="M4 7h16M7 7V5h10v2M6 7l1 13h10l1-13M10 10v7M14 10v7"/>''',
'Seiton':'''<rect x="3" y="3" width="18" height="18" rx="2"/><path d="M3 9h18M9 3v18M13 13h5M13 17h5"/>''',
'Seiso':'''<path d="M7 20V5l4-2 1 7M4 20h11M3 16l10-6M17 4l1 2 2 1-2 1-1 2-1-2-2-1 2-1z"/>''',
'Seiketsu':'''<rect x="5" y="4" width="14" height="18" rx="2"/><path d="M9 4V2h6v2M8 10l2 2 3-3M8 17h8"/>''',
'Shitsuke':'''<circle cx="12" cy="7" r="3"/><path d="M5 21v-2a7 7 0 0 1 14 0v2M3 15l2-2M19 13l2 2"/>''',
}


def stage_icon(phase):
    shape=PHASE_PICTOGRAMS.get(phase,'<circle cx="12" cy="12" r="8"/>')
    return f'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" xmlns="http://www.w3.org/2000/svg">{shape}</svg>'

def tool_svg(label):
    path=TOOL_ICONS.get(label,'<path d="M4 20h16M12 4v16"/>')
    return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">'+path+'</svg>'


def draw_control_table(frame, max_rows=25):
    if not isinstance(frame,pd.DataFrame) or frame.empty:
        st.info('No existen controles para esta selección.');return
    head='<tr><th>Código</th><th>5S</th><th>Acción que se verifica</th><th>Señal / estándar visible</th><th>Estado</th><th>Evidencia</th></tr>'
    body=[]
    for _,r in frame.head(max_rows).iterrows():
        body.append('<tr>'+f"<td class='sticky'>{_safe(r.get('Código'))}</td><td>{_safe(r.get('5S'))}</td>"+
            f"<td class='task'>{_safe(r.get('Acción / verificación'))}</td><td>{_safe(r.get('Estándar visible'))}</td>"+
            f"<td>{_chip(r.get('Estado'))}</td><td>{_safe(r.get('Evidencia / referencia'))[:110]}</td></tr>")
    st.markdown("<div class='vc-board' style='overflow-x:auto'><div class='vc-board-title'>Matriz visual 5S · Estado y evidencia de cada control</div><table class='vc-table'><thead>"+head+"</thead><tbody>"+''.join(body)+"</tbody></table></div>",unsafe_allow_html=True)


def render_map(d,selected,station_statuses):
    states=station_statuses(d)
    stations=d['stations'].set_index('Bahía')
    tools=d.get('tools',pd.DataFrame())
    cards=[]
    for bay in BAYS:
        stt=states[bay]['status']
        palette={'Conforme':('#DFF8EA','#148C63'),'Atención':('#FFF4D5','#C58B19'), 'Crítico':('#FFE8EC','#D64151'),'Sin evaluar':('#EFF4F8','#7C92AB')}
        bg,dark=palette.get(stt,palette['Sin evaluar'])
        m=bay_metrics(d,bay)
        model=stations.loc[bay]['Modelo'] if bay in stations.index else '—'
        owner=stations.loc[bay]['Responsable'] if bay in stations.index else 'Por asignar'
        zone=stations.loc[bay]['Zona'] if bay in stations.index else 'Sin zona'
        t=tools[tools['Bahía']==bay] if isinstance(tools,pd.DataFrame) else pd.DataFrame()
        avail=int(t['Estado'].eq('Disponible').sum()) if not t.empty else 0
        obs=int(t['Estado'].eq('Observación').sum()) if not t.empty else 0
        miss=int(t['Estado'].eq('Faltante').sum()) if not t.empty else 0
        flag=' · '.join(states[bay]['flags'][:1]) or ('Controles sin verificar' if m['compliant']==0 else 'Controles conformes')
        extra='danger' if stt=='Crítico' else ''
        selected_outline='outline:3px solid #2F70CF;outline-offset:2px;' if bay==selected else ''
        cards.append(f"<div class='vc-bay {extra}' style='--light:{bg};--dark:{dark};{selected_outline}'><div class='top'>{bay}<small>{_safe(stt.upper())}</small></div><div class='inside'>{BIKE_SVG}<strong>{_safe(model)}</strong><p>{_safe(flag[:52])}</p><small style='color:{dark};font-weight:900'>5S {m['compliant']}/{m['total']} · Htas {avail}/{len(t) if len(t) else 0}</small><div class='vc-mini-note'>{_safe(owner)}<br>{_safe(zone)}</div><div class='vc-mini-note'>Obs: {obs} · Falt.: {miss}</div></div></div>")
    st.markdown("<div class='vc-board'><div class='vc-board-title'>Mapa operativo · 7 bahías de ensamblaje y PDI</div>"+
                "<div class='vc-board-caption'>Cada color se calcula con auditorías, herramientas, controles 5S, inspecciones PDI y acciones abiertas. El borde azul marca la bahía activa.</div>"+
                "<div class='vc-map'>"+''.join(cards)+"</div></div>",unsafe_allow_html=True)

def render_stage_summary(d,bay):
    x=d['controls'][d['controls']['Bahía']==bay]
    parts=[]
    for phase in NAMES:
        selection=x[x['5S']==phase]
        m=metrics(selection)
        progress=m['progress'] or 0
        actions=''.join(f"<div class='line'>• {_safe(row.get('Acción / verificación',''))}</div>" for _,row in selection.head(3).iterrows())
        parts.append(f"<div class='vc-stage' style='--color:{COLORS[phase]};--progress:{progress}%'>"
                     f"<div class='vc-stage-head'><div class='vc-stage-icon'>{stage_icon(phase)}</div><b>{_safe(phase)}</b></div>"
                     f"<span>{m['compliant']} de {m['total']} controles validados</span>"
                     f"<div class='value'>{progress:.0f}%</div><div class='bar'><i></i></div>"
                     f"<span>{m['issues']} hallazgos · {m['pending']} por verificar</span>"
                     f"<div class='vc-stage-actions'>{actions}</div></div>")
    st.markdown("<div class='vc-board'><div class='vc-board-title'>Las cinco S · Acciones, estándar y avance validado</div>"
        "<div class='vc-board-caption'>Colores identifican las cinco metodologías. El resultado requiere estado Conforme + fecha + referencia de evidencia; ningún color representa un logro sin validación.</div>"
        "<div class='vc-stage-grid'>"+''.join(parts)+"</div></div>",unsafe_allow_html=True)


def render_industrial_floorplan(d,selected,station_statuses):
    """Planta conceptual, no escala; la condición viene de registros de la app."""
    statuses=station_statuses(d)
    stations=d['stations'].set_index('Bahía') if not d['stations'].empty else pd.DataFrame()
    palettes={'Conforme':('#17956D','#E7F7EF','#126B4E'),
              'Atención':('#D8A12B','#FFF5DB','#966313'),
              'Crítico':('#DD475C','#FFE9ED','#A9273B'),
              'Sin evaluar':('#8AA2BD','#EFF3F7','#5E738A')}
    rows=[]
    for bay in BAYS:
        state=statuses[bay]['status']
        edge,soft,dark=palettes.get(state,palettes['Sin evaluar'])
        rec=stations.loc[bay] if bay in stations.index else pd.Series(dtype=object)
        bm=bay_metrics(d,bay)
        model=_safe(rec.get('Modelo','—'))
        label=_safe(rec.get('Zona','—'))
        cls='critical' if state=='Crítico' else ''
        chosen='sel' if selected==bay else ''
        rows.append(f"<div class='vc-floor-bay {cls} {chosen}' style='--dot:{edge};--soft:{soft};--dark:{dark}' title='{_safe(label)}'>"
                    f"<div class='id'>{bay}<span class='status'>{_safe(state)}</span></div>"
                    f"<div class='mini-bike'>{BIKE_SVG}</div>"
                    f"<div class='model'>{model} · {label}</div>"
                    f"<div class='foot'><span>5S validados</span><strong>{bm['compliant']}/{bm['total']}</strong></div></div>")
    zone_items=[('RECEPCIÓN / MATERIALES','Ingreso de unidades y repuestos','#2B76B8'),
                ('TABLERO SOMBRA','Torquímetro, galgas y herramientas','#20A7A7'),
                ('CONTROL PDI','Checklist, manuales y liberación','#28A16F'),
                ('EPP Y SEGURIDAD','Elementos de protección, extintor y salidas','#D8A12B'),
                ('RESIDUOS / DESCARTE','Separación y contenedores rotulados','#855AC4')]
    zones=''.join(f"<div class='vc-floor-zone' style='--zone:{color}'><b>{name}</b><span>{desc}</span></div>" for name,desc,color in zone_items)
    legend=''.join(f"<span><i style='--status:{c}'></i>{s}</span>" for s,(c,*_) in palettes.items())
    st.markdown("<div class='vc-board'><div class='vc-floor'>"
                "<div class='vc-floor-top'><h4>Layout visual de planta · 7 bahías + zonas de control</h4>"
                "<span class='vc-floor-info'>Esquema conceptual; no constituye plano a escala ni levantamiento topográfico</span></div>"
                "<div class='vc-floor-layout'><div class='vc-floor-hall'>"
                "<div class='vc-floor-row'>"+''.join(rows[:4])+"</div>"
                "<div class='vc-floor-lane'><span>← INGRESO</span><span>RUTA SEÑALIZADA / TRÁNSITO</span><span>CONTROL PDI →</span></div>"
                "<div class='vc-floor-row bottom'>"+''.join(rows[4:])+"</div></div>"
                "<div class='vc-floor-zones'>"+zones+"</div></div>"
                "<div class='vc-floor-legend'>"+legend+"</div>"
                "<div class='vc-board-caption' style='margin-top:10px'>La ubicación de zonas es referencial y debe contrastarse con el plano real de CROSLAND. Los estados se actualizan al editar auditorías, PDI, controles y herramientas.</div>"
                "</div></div>",unsafe_allow_html=True)

def render_station_visual_map(d,bay):
    stations=d['stations'].set_index('Bahía')
    row=stations.loc[bay] if bay in stations.index else pd.Series(dtype=object)
    tools=d['tools'][d['tools']['Bahía']==bay].copy() if 'tools' in d else pd.DataFrame()
    controls=d['controls'][d['controls']['Bahía']==bay].copy() if 'controls' in d else pd.DataFrame()
    phva=d['phva'].copy() if 'phva' in d else pd.DataFrame()
    top_actions=[]
    if not phva.empty:
        show=phva.head(6)
        for _,r in show.iterrows():
            phase=str(r.get('Fase',''))
            edge={'Planificar':'#1F5EAF','Hacer':'#1BABB8','Verificar':'#E5A128','Actuar':'#775AC8'}.get(phase,'#7A8DA7')
            top_actions.append(f"<div class='vc-zone-item' style='--edge:{edge}'><b>{_safe(r.get('Actividad',''))}</b>{_safe(phase)} · {_safe(r.get('Estado','Pendiente'))}</div>")
    if tools.empty:
        tool_boxes = "<div class='vc-zone-item' style='--edge:#7A8DA7'><b>Sin herramientas registradas</b>Agrega tableros sombra para esta bahía.</div>"
    else:
        pal={'Disponible':'#198D62','Observación':'#CA8B26','Faltante':'#D64355','Sin verificar':'#8B9CAE'}
        tool_boxes=[]
        for _,r in tools.iterrows():
            tool_boxes.append(f"<div class='vc-zone-item' style='--edge:{pal.get(str(r['Estado']),'#8B9CAE')}'><b>{_safe(r['Elemento'])}</b>{_safe(r['Ubicación estándar'])} · {_safe(r['Estado'])}</div>")
        tool_boxes=''.join(tool_boxes)
    zones = f"<div class='vc-zone-item' style='--edge:#1F5EAF'><b>Responsable</b>{_safe(row.get('Responsable','Por asignar'))}</div><div class='vc-zone-item' style='--edge:#1BABB8'><b>Zona</b>{_safe(row.get('Zona','Sin definir'))}</div><div class='vc-zone-item' style='--edge:#775AC8'><b>Modelo</b>{_safe(row.get('Modelo','—'))}</div><div class='vc-zone-item' style='--edge:#E5A128'><b>Observación</b>{_safe(row.get('Observación','Sin observaciones'))}</div>"
    st.markdown("<div class='vc-board'><div class='vc-board-title'>Mapa de gestión visual de la bahía seleccionada</div><div class='vc-board-caption'>Aquí se evidencian responsable, zona, herramientas ordenadas y actividades PHVA ligadas a la implementación.</div><div class='vc-zone-grid'><div class='vc-zone-card'><h4>Estándar de estación y señalización</h4><div class='vc-zone-list'>"+zones+"</div><h4 style='margin-top:10px!important'>Herramientas y documentos ordenados</h4><div class='vc-zone-list'>"+tool_boxes+"</div></div><div class='vc-zone-card'><h4>Actividades PHVA asociadas a la implementación</h4><div class='vc-zone-list'>"+(''.join(top_actions) if top_actions else "<div class='vc-zone-item' style='--edge:#7A8DA7'><b>Sin actividades</b>No hay actividades PHVA cargadas.</div>")+"</div><div class='vc-mini-note' style='margin-top:10px'>Estas actividades provienen del cronograma editable de la pestaña PHVA / Gantt.</div></div></div></div>",unsafe_allow_html=True)


def render_visual_charts(d,bay):
    import plotly.graph_objects as go
    controls=d['controls'][d['controls']['Bahía']==bay].copy() if 'controls' in d else pd.DataFrame()
    tools=d['tools'][d['tools']['Bahía']==bay].copy() if 'tools' in d else pd.DataFrame()
    left,right=st.columns(2)
    with left:
        if not controls.empty:
            summary=controls.groupby(['5S','Estado']).size().reset_index(name='Cantidad')
            fig=go.Figure()
            for state,color in [('Conforme','#1C9E72'),('Observación','#E0A13A'),('No conforme','#D9485B'),('Pendiente','#8B9CAE'),('Sin verificar','#BFCBDA'),('En proceso','#1F9BA6')]:
                part=summary[summary['Estado']==state]
                if len(part):
                    fig.add_bar(x=part['5S'],y=part['Cantidad'],name=state,marker_color=color)
            fig.update_layout(barmode='stack',title='Controles 5S por etapa y estado',height=320,margin=dict(l=10,r=10,t=50,b=10),paper_bgcolor='rgba(0,0,0,0)',plot_bgcolor='rgba(0,0,0,0)')
            st.plotly_chart(fig,use_container_width=True,config={'displayModeBar':False})
        else:
            st.info('Sin controles 5S para graficar en esta bahía.')
    with right:
        if not tools.empty:
            t=tools['Estado'].value_counts()
            fig=go.Figure(go.Pie(labels=t.index,values=t.values,hole=.55,marker_colors=['#1C9E72','#E0A13A','#D9485B','#8B9CAE']))
            fig.update_layout(title='Disponibilidad de herramientas / documentos',height=320,margin=dict(l=10,r=10,t=50,b=10),paper_bgcolor='rgba(0,0,0,0)',plot_bgcolor='rgba(0,0,0,0)')
            st.plotly_chart(fig,use_container_width=True,config={'displayModeBar':False})
        else:
            st.info('Sin herramientas registradas para graficar.')

def render_action_kanban(actions):
    specs=[('Pendiente','#D9485B'),('En proceso','#E0A13A'),('Cerrada','#1C9E72')]
    lanes=[]
    for label,col in specs:
        x=actions[actions['Estado']==label] if not actions.empty else actions
        tickets=[]
        for _,r in x.head(8).iterrows():
            tickets.append(f"<div class='vc-ticket' style='--edge:{col}'><b>{_safe(r.get('Acción',''))}</b>"+
                f"<p>{_safe(r.get('Bahía',''))} · {_safe(r.get('Responsable',''))}</p><p>Meta: {_safe(r.get('Fecha objetivo',''))}</p></div>")
        lanes.append(f"<div class='vc-lane'><h4>{label.upper()} · {len(x)}</h4>"+(''.join(tickets) or '<p class="vc-board-caption">Sin acciones registradas</p>')+'</div>')
    st.markdown("<div class='vc-board'><div class='vc-board-title'>Gestión visual de hallazgos · Kanban trazable</div>"+
                "<div class='vc-list'>"+''.join(lanes)+"</div></div>",unsafe_allow_html=True)


def render_shadow(d,bay):
    x=d['tools'][d['tools']['Bahía']==bay]
    palette={'Disponible':'#198D62','Observación':'#CA8B26','Faltante':'#D64355','Sin verificar':'#8B9CAE'}
    cards=[]
    for _,r in x.iterrows():
        state=str(r['Estado']);col=palette.get(state,'#7C92AA')
        cards.append(f"<div class='vc-tool' style='--edge:{col}'><div class='sym'>{tool_svg(str(r['Elemento']))}</div>"+
            f"<b>{_safe(r['Elemento'])}</b><small>{_safe(r['Ubicación estándar'])}</small><div class='tag'>{_safe(state.upper())}</div></div>")
    st.markdown("<div class='vc-board'><div class='vc-board-title'>Shadow board · Control de disponibilidad por bahía</div>"+
        "<div class='vc-board-caption'>Faltante ≠ Conforme. El tablero se actualiza cuando se modifica el registro de la herramienta.</div><div class='vc-shadow'>"+''.join(cards)+"</div></div>",unsafe_allow_html=True)


def _photo_key(mode):return 'p3v105_photos_demo' if mode=='Demostración' else 'p3v105_photos_live'


def photo_store(mode):return st.session_state.setdefault(_photo_key(mode),{})


def photo_coverage(mode):
    store=photo_store(mode)
    before=sum(1 for bay in BAYS if f'{bay}/antes' in store)
    after=sum(1 for bay in BAYS if f'{bay}/despues' in store)
    pairs=sum(1 for bay in BAYS if f'{bay}/antes' in store and f'{bay}/despues' in store)
    return {'before':before,'after':after,'pairs':pairs}


def render_priority_cards():
    cards=[
        ('1','Plano tipo planta','Bahías conectadas con flujo, PDI, seguridad y zonas visibles.'),
        ('2','Panel ejecutivo','KPIs con meta, tendencia y lectura rápida para sustentación.'),
        ('3','5S verificable','Cada S se valida con responsable, fecha y evidencia.'),
        ('4','Shadow boards','Herramientas, documentos y ubicación estándar por estación.'),
        ('5','Historial operativo','Seguimiento de auditorías, PDI y acciones por fecha.'),
        ('6','Fotos reales','Antes/después por bahía con trazabilidad de evidencia.')
    ]
    body=''.join(f"<div class='vc-priority-card'><div class='num'>{n}</div><b>{_safe(title)}</b><span>{_safe(desc)}</span></div>" for n,title,desc in cards)
    st.markdown("<div class='vc-board'><div class='vc-board-title'>Mejoras integradas en la V10.5</div><div class='vc-board-caption'>Se refuerza la lectura ejecutiva, la conexión con la planta y la trazabilidad de la implementación 5S.</div><div class='vc-priority-grid'>"+body+"</div></div>",unsafe_allow_html=True)


def render_operational_history(d):
    import plotly.graph_objects as go
    from p3_impl import audit_scores, pdi_evaluated
    left,right=st.columns(2)
    audits=audit_scores(d.get('audits',pd.DataFrame()))
    with left:
        if not audits.empty:
            hist=audits.groupby('Fecha',as_index=False)['Cumplimiento (%)'].mean().sort_values('Fecha')
            fig=go.Figure()
            fig.add_trace(go.Scatter(x=hist['Fecha'],y=hist['Cumplimiento (%)'],mode='lines+markers+text',text=[f"{v:.0f}%" for v in hist['Cumplimiento (%)']],textposition='top center',name='Cumplimiento 5S'))
            fig.add_trace(go.Scatter(x=hist['Fecha'],y=[90]*len(hist),mode='lines',name='Meta referencial 90 %',line=dict(dash='dash')))
            fig.update_layout(title='Tendencia de cumplimiento 5S por fecha de auditoría',height=315,margin=dict(l=15,r=15,t=48,b=15),paper_bgcolor='rgba(0,0,0,0)',plot_bgcolor='rgba(0,0,0,0)')
            st.plotly_chart(fig,use_container_width=True,config={'displayModeBar':False})
        else:
            st.info('Aún no hay fechas de auditoría suficientes para mostrar tendencia 5S.')
    with right:
        actions=d.get('actions',pd.DataFrame())
        pdi=pdi_evaluated(d.get('pdi',pd.DataFrame()))
        fig=go.Figure()
        if isinstance(actions,pd.DataFrame) and not actions.empty:
            a=actions['Estado'].value_counts()
            fig.add_bar(x=a.index.tolist(),y=a.values.tolist(),name='Acciones',marker_color=['#D9485B','#E0A13A','#1C9E72','#855AC4'][:len(a)])
        if isinstance(pdi,pd.DataFrame) and not pdi.empty:
            r=pdi['Resultado'].value_counts()
            fig.add_scatter(x=r.index.tolist(),y=r.values.tolist(),mode='lines+markers',name='PDI',line=dict(width=3))
        if len(fig.data):
            fig.update_layout(title='Evolución de acciones y resultados PDI registrados',height=315,margin=dict(l=15,r=15,t=48,b=15),paper_bgcolor='rgba(0,0,0,0)',plot_bgcolor='rgba(0,0,0,0)')
            st.plotly_chart(fig,use_container_width=True,config={'displayModeBar':False})
        else:
            st.info('No hay acciones ni PDI cargados para graficar todavía.')


def render_photo_summary(mode,bay):
    store=photo_store(mode)
    ref=Path(__file__).resolve().parent/'assets'/'p3_5s_antes_despues_referencia.png'
    slots=[]
    for stage,label in [('antes','Antes · condición inicial'),('despues','Después · condición verificada')]:
        key=f'{bay}/{stage}'
        saved=store.get(key)
        if saved:
            body=f"<img src='data:image/png;base64,{{}}'>"
        else:
            body=""
        slots.append((label,saved))
    cols=st.columns(2)
    for col,(label,saved) in zip(cols,slots):
        with col:
            st.markdown(f"<div class='vc-photo-slot'><b>{label}</b>",unsafe_allow_html=True)
            if saved:
                st.image(saved['bytes'],caption=f"{saved.get('name','evidencia')} · {saved.get('date','')}",use_container_width=True)
            else:
                st.markdown("<div class='empty'>Sin fotografía cargada<br>La bahía aún no cuenta con evidencia visual real.</div>",unsafe_allow_html=True)
            st.markdown("</div>",unsafe_allow_html=True)
    st.markdown("<div class='vc-photo-note'>Las imágenes cargadas por el usuario son la evidencia válida para el seguimiento. La referencia conceptual se mantiene solo como apoyo visual de diseño.</div>",unsafe_allow_html=True)
    if ref.exists():
        st.image(str(ref),caption='Referencia conceptual de ordenamiento 5S para la exposición',use_container_width=True)


def photo_upload(mode,bay):
    st.markdown('#### Evidencia fotográfica · Antes y después')
    st.caption('Las fotos corresponden exclusivamente a registros que cargues. Las ilustraciones de diseño no se consideran evidencia de implementación.')
    store=photo_store(mode)
    cols=st.columns(2)
    for col,stage,label in zip(cols,('antes','despues'),('Antes · condición inicial','Después · condición verificada')):
        key=f'{bay}/{stage}'
        with col:
            st.markdown(f'**{label}**')
            saved=store.get(key)
            if saved:
                st.image(saved['bytes'],caption=f"{saved['name']} · {saved.get('date','')}",use_container_width=True)
            else:
                st.markdown("<div class='vc-before'>📷<br>Sin fotografía cargada<br>El estado queda sin evidencia visual</div>",unsafe_allow_html=True)
            f=st.file_uploader(f'Cargar foto {stage} · {bay}',type=['png','jpg','jpeg','webp'],key=f'vc_photo_{mode}_{bay}_{stage}')
            if f and st.button(f'Guardar imagen {stage}',key=f'vc_save_{mode}_{bay}_{stage}'):
                content=f.getvalue()
                if len(content)>5*1024*1024:
                    st.error('La imagen debe pesar menos de 5 MB.')
                else:
                    store[key]={'name':Path(f.name).name,'bytes':content,'date':date.today().isoformat()}
                    st.rerun()
            if saved and st.button(f'Quitar imagen {stage}',key=f'vc_remove_{mode}_{bay}_{stage}'):
                store.pop(key,None);st.rerun()


def render_control_center(d,mode,station_statuses,operational_indicators):
    from p3_impl import BAYS as REAL_BAYS, editor
    import p3_digital_twin as twin
    st.markdown(CSS,unsafe_allow_html=True)
    st.markdown("""<div class="vc-shell"><div class="eyebrow">CROSLAND / CONTROL DE CALIDAD / IMPLEMENTACIÓN 5S</div>
    <h3>Control Tower V10.7 · Digital Twin interactivo</h3>
    <div class="note">Plano conceptual con siete bahías, circulación peatonal y de motocicletas, zona PDI, almacén, herramientas y seguridad. Al seleccionar una bahía se presentan sus controles, alertas, responsables, registros PDI y acciones. Los indicadores proceden de los datos editables; no son telemetría en tiempo real.</div></div>""",unsafe_allow_html=True)
    twin.render(d,mode,station_statuses,operational_indicators,photo_store(mode))
    st.markdown('#### Actualización y trazabilidad operativa')
    st.caption('El plano superior permite explorar las siete estaciones. Aquí seleccionas la bahía cuyos controles y acciones deseas editar. Tras guardar, los indicadores y semáforos del plano se recalculan.')
    choice_key=f'vc_selected_{mode}'
    station_default=st.session_state.get(choice_key,'E4' if mode=='Demostración' else 'E1')
    selected=st.selectbox('Bahía para editar y verificar',REAL_BAYS,index=REAL_BAYS.index(station_default) if station_default in REAL_BAYS else 0,key=f'vc_edit_bay_{mode}')
    st.session_state[choice_key]=selected
    ss=station_statuses(d)[selected]
    st.markdown(f"<div class='vc-board'><div class='vc-board-title'>Bahía {selected} · Registro de seguimiento</div>"
        f"<div class='vc-board-caption'>Estado: {_chip(ss['status'])} · Auditoría 5S: {_safe(ss['audit']) if ss['audit'] is not None else 'Sin registro'} · PDI: {_safe(ss['pdi'])}</div>"
        f"<div class='vc-alert'>{_safe(' · '.join(ss['flags'])) if ss['flags'] else 'Sin alertas registradas. Verificar los controles pendientes.'}</div></div>",unsafe_allow_html=True)
    with st.expander('Abrir panel técnico V10.5 y análisis visual adicional (conservado)',expanded=False):
        total=metrics(d['controls'])
        o=operational_indicators(d)
        cov=photo_coverage(mode)
        measured=[
            ('Controles 5S validados',f"{total['compliant']}/{total['total']}",f"Progreso: {total['progress']:.1f}%" if total['progress'] is not None else 'Sin avance registrado','#218A6F'),
            ('Bahías en alerta',str(o['bays_alert']),'Semáforo de siete estaciones','#E6A12E'),
            ('Acciones cerradas',f"{o['actions_closed']}/{o['actions_total']}",'Acciones verificadas','#0F9C9F'),
            ('PDI conformes',f"{o['pdi_conforme']}/{o['pdi_completed']}",'Inspecciones cargadas','#2376C8'),
            ('Cobertura fotográfica',f"{cov['pairs']}/7",'Antes/después completos','#775AC8'),
        ]
        st.markdown('<div class="vc-kpis">'+''.join(f"<div class='vc-kpi' style='--color:{color}'><small>{_safe(k)}</small><b>{_safe(v)}</b><em>{_safe(note)}</em></div>" for k,v,note,color in measured)+'</div>',unsafe_allow_html=True)
        render_priority_cards()
        import p3_layout_unificado as layout
        layout.render(d,mode,station_statuses,operational_indicators,photo_store(mode),section='control',height=925)
        render_stage_summary(d,selected)
        render_station_visual_map(d,selected)
        render_operational_history(d)
        render_visual_charts(d,selected)
        render_photo_summary(mode,selected)
    current=d['controls'][d['controls']['Bahía']==selected].copy()
    phase_filter=st.selectbox('Verificar una etapa de las 5S',options=['Todas']+NAMES,key=f'vc_filter_{mode}')
    subset=current if phase_filter=='Todas' else current[current['5S']==phase_filter]
    draw_control_table(subset)
    st.markdown('#### Actualizar control 5S y evidencia')
    st.caption('Al guardar, el mapa, el semáforo y el avance de cada S se actualizan. Un control en verde requiere fecha y evidencia.')
    with st.form(f'vc_control_form_{mode}_{selected}'):
        candidates=subset['Código'].astype(str).tolist()
        code=st.selectbox('Control / actividad',candidates,format_func=lambda x:x+' · '+str(d['controls'].loc[d['controls']['Código']==x,'Acción / verificación'].iloc[0]) if x in d['controls']['Código'].values else x)
        record=d['controls'].loc[d['controls']['Código']==code].iloc[0] if code else None
        c1,c2,c3=st.columns(3)
        status=c1.selectbox('Estado de verificación',CONTROL_STATES,index=CONTROL_STATES.index(str(record['Estado'])) if record is not None and str(record['Estado']) in CONTROL_STATES else 0)
        responsible=c2.text_input('Responsable',value=str(record['Responsable']) if record is not None else '')
        verified=c3.date_input('Fecha de verificación',value=date.today())
        evidence=st.text_input('Evidencia / documento / foto de referencia',value='' if record is None else str(record['Evidencia / referencia']))
        observation=st.text_area('Hallazgo o comentario',value='' if record is None else str(record['Observación']),height=70)
        if st.form_submit_button('Guardar verificación',type='primary'):
            if status=='Conforme' and not evidence.strip():
                st.error('Para registrar Conforme debes indicar una evidencia verificable.')
            elif code:
                idx=d['controls'].index[d['controls']['Código']==code]
                if len(idx):
                    i=idx[0]
                    d['controls'].loc[i,['Estado','Responsable','Fecha verificación','Evidencia / referencia','Observación']]=[status,responsible,verified.isoformat(),evidence,observation]
                    st.rerun()
    with st.expander('Matriz completa de controles editable · Todas las bahías',expanded=False):
        editor('controls','Acciones, responsables, fechas, estados y evidencias',FIELDS,height=390,add=False,
            disabled=['Código','Bahía','5S','Acción / verificación','Estándar visible','Frecuencia'],
            column_config={'Estado':st.column_config.SelectboxColumn(options=CONTROL_STATES),
                'Bahía':st.column_config.SelectboxColumn(options=REAL_BAYS),
                '5S':st.column_config.SelectboxColumn(options=NAMES)})
        st.caption('Para agregar controles personalizados usa el formulario siguiente; la matriz se sincroniza con el mapa.')
    with st.expander('Añadir nuevo control visual a una S',expanded=False):
        with st.form(f'vc_new_control_{mode}_{selected}',clear_on_submit=True):
            phase=st.selectbox('Etapa',NAMES)
            action=st.text_input('Acción verificable')
            standard=st.text_input('Qué señal, ubicación, foto o estándar debe verse')
            frequency=st.selectbox('Frecuencia',['Diaria','Semanal','Mensual','Por lote','Por turno'])
            owner=st.text_input('Responsable')
            if st.form_submit_button('Agregar control'):
                if not action.strip() or not standard.strip():
                    st.error('Completa acción y estándar visual.')
                else:
                    existing=d['controls']['Código'].astype(str).tolist()
                    nextid=max([int(v[-4:]) for v in existing if re.fullmatch(r'VC\d{4}',v)]+[0])+1
                    row=[f'VC{nextid:04d}',selected,phase,action.strip(),standard.strip(),frequency,owner,'','Sin verificar','','','']
                    d['controls']=pd.concat([d['controls'],pd.DataFrame([row],columns=FIELDS)],ignore_index=True)
                    st.rerun()
    st.markdown('#### Tablero sombra y verificación de herramientas')
    render_shadow(d,selected)
    with st.form(f'vc_tool_update_{mode}_{selected}'):
        available=d['tools'][d['tools']['Bahía']==selected]['Elemento'].astype(str).tolist()
        if available:
            target=st.selectbox('Herramienta / documento a verificar',available)
            idxs=d['tools'].index[(d['tools']['Bahía']==selected)&(d['tools']['Elemento']==target)].tolist()
            ix=idxs[0]
            state=str(d['tools'].loc[ix,'Estado'])
            x,y,z=st.columns(3)
            new_status=x.selectbox('Estado', ['Sin verificar','Disponible','Observación','Faltante'],index=['Sin verificar','Disponible','Observación','Faltante'].index(state) if state in ['Sin verificar','Disponible','Observación','Faltante'] else 0)
            owner=y.text_input('Verificado por',value=str(d['tools'].loc[ix,'Responsable']))
            day=z.date_input('Fecha de revisión',value=date.today())
            note=st.text_input('Nota de herramienta / ubicación',value=str(d['tools'].loc[ix,'Observación']))
            if st.form_submit_button('Guardar estado de herramienta'):
                d['tools'].loc[ix,['Estado','Responsable','Última revisión','Observación']]=[new_status,owner,day.isoformat(),note]
                st.rerun()
    render_action_kanban(d['actions'])
    st.markdown('#### Generar acción correctiva con seguimiento')
    with st.form(f'vc_new_action_{mode}_{selected}',clear_on_submit=True):
        c1,c2,c3=st.columns(3)
        phase=c1.selectbox('Origen 5S',NAMES)
        priority=c2.selectbox('Prioridad',['Baja','Media','Alta'])
        deadline=c3.date_input('Fecha límite',date.today())
        text=st.text_input('Qué se debe corregir')
        owner=st.text_input('Responsable de la acción')
        if st.form_submit_button('Enviar al Kanban',type='primary'):
            if not text.strip() or not owner.strip():
                st.error('Completa la acción y el responsable.')
            else:
                existing=d['actions']['ID'].astype(str).tolist() if not d['actions'].empty else []
                n=max([int(x[2:]) for x in existing if re.fullmatch(r'GV\d+',x)]+[0])+1
                cols=list(d['actions'].columns)
                row=[f'GV{n:03d}',selected,text.strip(),f'5S · {phase}',priority,owner.strip(),deadline.isoformat(),'Pendiente','','']
                d['actions']=pd.concat([d['actions'],pd.DataFrame([row],columns=cols)],ignore_index=True)
                st.rerun()
    editor('actions','Cambiar estado, responsable, fecha y evidencia para cerrar acciones',list(d['actions'].columns),height=285,
        column_config={'Estado':st.column_config.SelectboxColumn(options=['Pendiente','En proceso','Cerrada','Bloqueada']),
                       'Bahía':st.column_config.SelectboxColumn(options=REAL_BAYS)})
    bad_closed=d['actions'][(d['actions']['Estado']=='Cerrada') &
        ((d['actions']['Evidencia'].fillna('').astype(str).str.strip()=='') |
         (d['actions']['Cierre'].fillna('').astype(str).str.strip()==''))]
    if len(bad_closed):
        st.warning(f'{len(bad_closed)} acción(es) marcadas como cerradas pero sin fecha y evidencia. Su cierre está pendiente de validar.')
    photo_upload(mode,selected)
    st.markdown("<div class='vc-alert'>Interpretación: la animación del semáforo es una señal de alerta del navegador, no un sensor IoT. Las mejoras del AS IS / TO BE del T3 permanecen invariables y separadas de estos registros.</div>",unsafe_allow_html=True)



def zip_bytes(excel_bytes,mode):
    store=photo_store(mode)
    out=io.BytesIO()
    manifest=[]
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('CROSLAND_P3_Control_5S.xlsx',excel_bytes)
        for key,entry in store.items():
            if '/' not in key:continue
            bay,phase=key.split('/',1)
            if bay not in BAYS or phase not in ('antes','despues'):continue
            name=str(entry.get('name','foto.jpg'));ext=Path(name).suffix.lower()
            if ext not in ('.png','.jpg','.jpeg','.webp'):ext='.jpg'
            arc=f'evidencias/{bay}/{phase}{ext}'
            body=entry.get('bytes',b'')
            if isinstance(body,bytes) and len(body)<=5*1024*1024:
                z.writestr(arc,body)
                manifest.append({'key':key,'file':arc,'original':name,'date':entry.get('date','')})
        z.writestr('manifest.json',json.dumps({'mode':mode,'version':'V10.5','photos':manifest},ensure_ascii=False,indent=2))
    return out.getvalue()


def restore_photos_from_zip(content,mode):
    if len(content)>35*1024*1024:raise ValueError('El archivo supera 35 MB.')
    with zipfile.ZipFile(io.BytesIO(content)) as z:
        if 'manifest.json' not in z.namelist() or 'CROSLAND_P3_Control_5S.xlsx' not in z.namelist():
            raise ValueError('No es un respaldo válido de gestión visual.')
        manifest=json.loads(z.read('manifest.json'))
        if manifest.get('mode')!=mode:raise ValueError('Respaldo de otro modo (Demo o Registro).')
        ret={}
        for item in manifest.get('photos',[]):
            key=item.get('key','');name=item.get('file','')
            if key not in [f'{bay}/{stage}' for bay in BAYS for stage in ('antes','despues')]:continue
            if not name.startswith('evidencias/') or '..' in Path(name).parts:continue
            if name not in z.namelist() or z.getinfo(name).file_size>5*1024*1024:continue
            ret[key]={'name':str(item.get('original','foto'))[:150], 'bytes':z.read(name),'date':str(item.get('date',''))}
        return z.read('CROSLAND_P3_Control_5S.xlsx'),ret
