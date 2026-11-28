"""V10.7 · Digital Twin interactivo conceptual para CROSLAND P3.

Interfaz SVG original, dibujada con elementos HTML/SVG; nunca incrusta la
imagen de referencia del usuario. Los indicadores provienen EXCLUSIVAMENTE
de los datos del registro P3 suministrados por la aplicación. Las zonas son
conceptuales (requieren croquis real para precisión física).
"""
from __future__ import annotations

import base64
import io
import html
import json
from pathlib import Path
import pandas as pd

BAYS = [f'E{i}' for i in range(1, 8)]
CHECKS = ['Frenos','Luces','Batería','Espejos','Suspensión','Torque','Limpieza final']


def _txt(v):
    if v is None: return ''
    try:
        if pd.isna(v): return ''
    except (ValueError,TypeError): pass
    return str(v)


def _frame(d, key):
    v=d.get(key)
    return v if isinstance(v,pd.DataFrame) else pd.DataFrame()


def _thumbnail(store, key):
    """Genera la miniatura solo de una foto realmente cargada por el usuario."""
    entry=store.get(key) if store else None
    if not entry or not isinstance(entry,dict):
        return ''
    content=entry.get('bytes')
    if not content or not isinstance(content,bytes):
        return ''
    try:
        from PIL import Image,ImageOps
        with Image.open(io.BytesIO(content)) as im:
            im=ImageOps.exif_transpose(im).convert('RGB')
            im.thumbnail((400,240))
            output=io.BytesIO()
            im.save(output,format='JPEG',quality=72,optimize=True)
            return 'data:image/jpeg;base64,'+base64.b64encode(output.getvalue()).decode('ascii')
    except Exception:
        return ''


def payload(d, mode, state_func, indicator_func, photos=None):
    """Source-bound data; no fabricated telemetry, KPIs, timestamps or status."""
    from p3_impl import pdi_evaluated, latest_station_scores
    st_df=_frame(d,'stations'); tools=_frame(d,'tools'); pdi=_frame(d,'pdi')
    actions=_frame(d,'actions'); audits=_frame(d,'audits'); controls=_frame(d,'controls')
    states=state_func(d); summary=indicator_func(d); scores=latest_station_scores(audits)
    latest_pdi=pdi_evaluated(pdi)
    rows=[]
    for code in BAYS:
        s=st_df.loc[st_df['Bahía']==code].tail(1) if not st_df.empty and 'Bahía' in st_df else pd.DataFrame()
        station=s.iloc[0].to_dict() if len(s) else {}
        t=tools.loc[tools['Bahía']==code] if not tools.empty and 'Bahía' in tools else pd.DataFrame()
        a=actions.loc[actions['Bahía']==code] if not actions.empty and 'Bahía' in actions else pd.DataFrame()
        p=latest_pdi.loc[latest_pdi['Bahía']==code].sort_values('Fecha').tail(1) if not latest_pdi.empty else pd.DataFrame()
        cr=controls.loc[controls['Bahía']==code] if not controls.empty and 'Bahía' in controls else pd.DataFrame()
        current_pdi=p.iloc[0].to_dict() if len(p) else {}
        tool_list=[]
        for _,item in t.iterrows():
            tool_list.append({'name':_txt(item.get('Elemento')), 'status':_txt(item.get('Estado')),
                              'standard':_txt(item.get('Ubicación estándar'))})
        a_list=[]
        for _,act in a.iterrows():
            state=_txt(act.get('Estado'))
            if state == 'Cerrada' and _txt(act.get('Cierre')) and _txt(act.get('Evidencia')):
                continue
            a_list.append({'id':_txt(act.get('ID')), 'text':_txt(act.get('Acción')),
                            'priority':_txt(act.get('Prioridad')), 'owner':_txt(act.get('Responsable')),
                            'date':_txt(act.get('Fecha objetivo')),'state':state})
        cr_count=len(cr); cr_conforms=0
        if cr_count and 'Estado' in cr:
            cr_conforms=int((cr['Estado'].eq('Conforme') &
                cr['Evidencia / referencia'].fillna('').astype(str).str.strip().ne('') &
                cr['Fecha verificación'].fillna('').astype(str).str.strip().ne('')).sum())
        rows.append({
            'id':code,'model':_txt(station.get('Modelo')),'owner':_txt(station.get('Responsable')),
            'zone':_txt(station.get('Zona')),'note':_txt(station.get('Observación')),
            'status':states[code]['status'],'flags':[str(x) for x in states[code]['flags']],
            'audit':round(float(scores[code]),2) if code in scores else None,
            'pdi':_txt(current_pdi.get('Resultado') or states[code]['pdi']),
            'pdiRecord':_txt(current_pdi.get('Registro')),'pdiDate':_txt(current_pdi.get('Fecha')),
            'checks':[{'name':c,'status':_txt(current_pdi.get(c,'Sin registro'))} for c in CHECKS],
            'tools':tool_list,'actions':a_list,
            'controls':{'ok':cr_conforms,'total':cr_count},
            'auditDate':_txt(audits.loc[audits['Bahía']==code,'Fecha'].max()) if not audits.empty else '',
            'evidenceBefore':bool(photos and f'{code}/antes' in photos),
            'evidenceAfter':bool(photos and f'{code}/despues' in photos),
            'beforeThumb':_thumbnail(photos,f'{code}/antes'),
            'afterThumb':_thumbnail(photos,f'{code}/despues'),
        })
    # Official module summary from existing engine; not from the infographic.
    values={key:(round(float(value),2) if isinstance(value,float) else value)
            for key,value in summary.items()}
    return {'version':'10.7','mode':mode,'demo':mode=='Demostración',
            'stations':rows,'summary':values,'source':'Registros de P3 editables en la aplicación',
            'mapDisclaimer':'Distribución ilustrativa, no plano validado ni a escala.'}


TEMPLATE = r'''<!doctype html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<style>
*{box-sizing:border-box}html,body{margin:0;background:#E7F0FA;color:#122A49;font:12px/1.4 Inter,"Segoe UI",Arial,sans-serif}button{font:inherit;cursor:pointer}button:focus-visible, .bay:focus-visible{outline:4px solid #36C3ED;outline-offset:2px}
:root{--navy:#061C38;--navy2:#103E72;--blue:#1769B3;--teal:#00A6AF;--red:#D93D50;--amber:#E4A12F;--green:#17A174;--grey:#8095AF;--edge:#D7E2EF;--text:#153659}
.shell{padding:12px 13px 14px;max-width:1800px;margin:auto}.top{background:linear-gradient(112deg,#041830,#0A3760 68%,#124B75);border-radius:16px 16px 0 0;color:#fff;padding:13px 18px;display:flex;align-items:center;gap:16px;justify-content:space-between;box-shadow:0 5px 24px #13355E25}.identity{display:flex;align-items:center;gap:15px;flex-wrap:wrap}.logo{font-size:22px;font-weight:950;letter-spacing:-.5px}.logo b{color:#FF4059}.divider{height:30px;width:1px;background:#4C7EAB}.brand{font-size:18px;font-weight:900;color:#CBECFF}.brand em{font-style:normal;color:#27D0F0}.headline{font-size:18px;font-weight:900}.signal{border:1px solid #4C819E;background:#0B426B;padding:7px 12px;border-radius:20px;font-size:11px;font-weight:800;white-space:nowrap}.signal i{display:inline-block;background:#12D79B;width:9px;height:9px;border-radius:100%;margin-right:7px}.signal.demo{border-color:#E5B76A;color:#FFE8B6}.signal.demo i{background:#E8AB39}
.layout{display:grid;grid-template-columns:210px minmax(520px,1fr) 272px;gap:10px;background:#F0F5FA;border:1px solid var(--edge);border-top:0;padding:12px;border-radius:0 0 15px 15px}.left,.center,.right{min-width:0}.card{background:#fff;border:1px solid #D5E2EE;border-radius:12px;box-shadow:0 2px 9px #0B335410}.railhead{font-size:11px;letter-spacing:.8px;color:#587492;font-weight:950;text-transform:uppercase;margin:4px 2px 10px}.kpi{border-left:4px solid var(--accent);padding:10px 12px;margin-bottom:8px;position:relative;overflow:hidden}.kpi:after{content:'';position:absolute;right:10px;top:10px;width:22px;height:22px;border-radius:100%;background:var(--accent);opacity:.09}.kpi b{display:block;font-size:12px;margin-bottom:6px}.kpi strong{font-size:26px;letter-spacing:-1px;color:#132B47;display:inline-block}.kpi small{display:block;color:#758BA0;font-size:10px;margin:2px 0 8px}.bar{height:7px;border-radius:9px;background:#E9F0F7;overflow:hidden}.bar i{display:block;height:100%;background:var(--accent);border-radius:9px;transition:width .4s}.tinybox{margin-top:10px;padding:11px}.tinybox h3{margin:0 0 9px;font-size:12px;color:#16395E}.toolmini{display:grid;grid-template-columns:repeat(4,1fr);gap:4px}.toolmini span{background:#0D4D8D;color:white;text-align:center;border-radius:5px;padding:10px 2px;font-size:18px}.tinybox p{margin:8px 0 0;font-size:10px;color:#607994}.legendmini{display:flex;gap:8px;flex-wrap:wrap;font-size:10px}.legendmini span{display:flex;align-items:center;gap:4px}.legendmini i{width:8px;height:8px;border-radius:100%;display:inline-block;background:var(--accent)}
.toolbar{display:flex;align-items:center;justify-content:space-between;gap:6px;padding:0 0 9px;flex-wrap:wrap}.toolbar .text{font-size:13px;font-weight:950;color:#17375D}.toolbar .group{display:flex;align-items:center;gap:5px;flex-wrap:wrap}.ctl{border:1px solid #C8D8E8;background:white;color:#25446C;border-radius:7px;padding:6px 9px;font-size:11px;font-weight:750;transition:.15s}.ctl:hover{background:#F1F8FF;border-color:#68A5CE}.ctl.active{background:#175FB0;border-color:#175FB0;color:white}.ctl.warn.active{background:#E6A330;border-color:#E6A330}.ctl .dot{display:inline-block;width:7px;height:7px;border-radius:100%;background:currentColor;margin-right:3px}.floor{background:#fff;border:1px solid #CDDBE8;border-radius:11px;overflow:hidden;position:relative}.floortag{position:absolute;top:12px;left:12px;z-index:3;background:#062B53D9;color:#ECF8FF;border:1px solid #31729D;border-radius:7px;padding:5px 9px;font-weight:850;font-size:10px;pointer-events:none}.floor svg{display:block;width:100%;height:auto;min-height:350px;max-height:650px}.floor.perspective svg{transform:perspective(900px) rotateX(10deg);transform-origin:top center;transition:transform .35s}
.floor .bay{cursor:pointer;transition:opacity .2s}.floor .bay .base{fill:#E6EFF8;stroke:#6686A5;stroke-width:2.3}.floor .bay:focus .base,.floor .bay:hover .base{stroke:#135EBC;stroke-width:4}.floor .bay.selected .base{stroke:#31D3F5;stroke-width:5;filter:drop-shadow(0 0 7px #23BCFC)}.floor .bay.selected .titlebg{filter:drop-shadow(0 1px 3px #143B6245)}.floor .bay.dim{opacity:.22}.floor .bay[data-state="Crítico"] .base{fill:#FFF0F2;stroke:#EA5364}.floor .bay[data-state="Atención"] .base{fill:#FFF5E4;stroke:#DEA233}.floor .bay[data-state="Sin evaluar"] .base{fill:#F2F6FA;stroke:#9BACBE}.floor .bay[data-state="Crítico"].selected .base{stroke:#ED324C;filter:drop-shadow(0 0 9px #F04461AA)}.floor .bay .title{font-size:15px;fill:white;font-weight:950}.floor .bay .sublabel{font-size:11px;fill:#3D668C;font-weight:900}.floor .bay .statusdot{stroke:#FFF;stroke-width:2}.floor .bay:hover{opacity:.95}
.zonebox{fill:#DAEAF7;stroke:#4276A6;stroke-width:2;rx:10}.zonetitle{fill:#FFF;font-weight:850;font-size:15px}.floorlabel{font-size:15px;fill:#255A78;font-weight:900}.flowpath{stroke:#16B77F;stroke-width:32;stroke-opacity:.18;fill:none}.lane{fill:#8097A7;opacity:.30}.roadline{stroke:#FFF;stroke-width:2.7;stroke-dasharray:14 13}.pedline{stroke:#00A77C;stroke-width:5;stroke-dasharray:15 9;fill:none}.floor .light{opacity:.5}.footlegend{display:flex;align-items:center;gap:14px;flex-wrap:wrap;padding:10px 11px;border-top:1px solid var(--edge);color:#496782;font-size:10px}.footlegend i{display:inline-block;background:var(--accent);height:10px;width:10px;border-radius:50%;margin-right:5px}.summaryrow{display:grid;grid-template-columns:1fr 1fr 1fr;gap:8px;margin-top:9px}.chart{padding:10px 11px;min-height:150px}.chart h4{font-size:11px;margin:0 0 11px;color:#143759}.bars{height:98px;display:flex;align-items:end;gap:6px;padding:0 2px;border-bottom:1px solid #CEDBE8}.bitem{flex:1;text-align:center;min-width:0}.bitem .val{display:block;font-size:9px;font-weight:850;margin-bottom:2px}.bitem .column{margin:0 auto;width:76%;background:var(--accent);height:2px;min-height:2px;border-radius:4px 4px 0 0}.bitem .name{font-size:10px;font-weight:800;color:#537191;margin:3px 0}.donutrow{display:flex;align-items:center;gap:12px;margin-top:16px}.donut{width:80px;height:80px;border-radius:50%;background:conic-gradient(#19A375 0 var(--angle),#E2EAF2 var(--angle) 100%);display:grid;place-items:center;flex-shrink:0}.donut .hole{width:59px;height:59px;display:flex;align-items:center;justify-content:center;flex-direction:column;background:white;border-radius:50%;line-height:1.25}.donut .hole b{font-size:18px}.smalllegend{font-size:10px;color:#617995}.smalllegend div{padding:3px 0}.smalllegend b{color:#1E3C59}.smalllegend .bullet{display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:4px;background:var(--accent)}
.right{background:#fff;border:1px solid #D3E2F0;border-radius:11px;overflow:hidden;box-shadow:0 3px 15px #0F407018}.detailshead{background:linear-gradient(105deg,#0C497F,#1872BA);padding:13px 15px;display:flex;align-items:center;justify-content:space-between;color:white}.detailshead h3{margin:0;font-size:19px}.navarrow{border:1px solid #9BC2E7;border-radius:6px;background:#E2F3FE;color:#124D7E;padding:2px 8px;font-weight:950}.detailcontent{padding:11px 12px}.drow{display:flex;justify-content:space-between;gap:12px;border-bottom:1px solid #E5EDF5;padding:9px 0;font-size:11px}.drow small{color:#697E97}.drow b{text-align:right;color:#17385D}.badge{display:inline-block;font-size:10px;border:1px solid var(--status);background:var(--soft);color:var(--dark);border-radius:20px;padding:4px 10px;font-weight:950}.dblock{padding:11px 0;border-bottom:1px solid #DFE9F2}.dblock h4{margin:0 0 8px;font-size:12px;color:#193E67}.check{display:flex;align-items:center;justify-content:space-between;padding:4px 0;gap:6px;font-size:10.5px}.check span{min-width:0;flex:1}.check i{border:1px solid #CAD8E6;width:17px;height:17px;display:inline-grid;place-items:center;border-radius:4px;background:var(--soft);color:var(--dark);font-style:normal;font-size:12px;font-weight:900}.alert{padding:8px;border-radius:7px;background:#FFF0F0;color:#AB334A;font-size:10px;margin:5px 0}.alert.gray{background:#F2F6FB;color:#627B93}.toolentry,.actionentry{font-size:10px;padding:6px 0;border-top:1px dashed #D4E0ED}.toolentry b,.actionentry b{color:#183B60}.toolentry small,.actionentry small{float:right;color:#5D7B96}.emptystate{font-size:11px;color:#7D91A8;background:#F6F9FD;border:1px dashed #DCE5F0;border-radius:8px;text-align:center;padding:12px 7px}.hint{font-size:10px;color:#6F8098;padding:10px 0 2px;line-height:1.45}.eyebrow{font-size:9px;color:#587C9A;font-weight:950;letter-spacing:1.1px;text-transform:uppercase}.foot{padding:8px 12px;color:#5C7591;font-size:10px;background:#EAF1F9;border-radius:0 0 12px 12px}
@media(max-width:1350px){.layout{grid-template-columns:174px minmax(475px,1fr) 242px;gap:7px}.headline{font-size:16px}.brand{font-size:15px}.logo{font-size:18px}.kpi strong{font-size:22px}.detailcontent{padding:9px}.chart{padding:8px}.summaryrow{gap:6px}}
@media(max-width:1040px){.layout{grid-template-columns:180px minmax(430px,1fr)}.right{grid-column:1 / -1;display:block}.right .detailcontent{display:grid;grid-template-columns:1fr 1fr;gap:0 20px}.right .drow{grid-column:span 1}.top{flex-wrap:wrap}.signal{white-space:normal}}
@media(max-width:740px){.layout{grid-template-columns:1fr}.left{display:grid;grid-template-columns:repeat(2,1fr);gap:7px}.left .railhead{grid-column:1/-1}.kpi{margin:0}.tinybox{margin:0}.right{grid-column:auto}.right .detailcontent{display:block}.summaryrow{grid-template-columns:1fr}.floor svg{min-height:240px}}
@media(prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}
</style></head>
<body><div class="shell" id="application"><div class="top"><div class="identity"><div class="logo"><b>◉</b> CROSLAND</div><div class="divider"></div><div class="brand">INSIGHT <em>360</em></div><div class="divider"></div><div class="headline">P3 · 5S / PDI Control Tower</div></div><div class="signal" id="envlabel"><i></i> Modo demostración</div></div>
<div class="layout"><aside class="left"><div class="railhead">Indicadores del P3 · registros cargados</div><div id="kpi-area"></div><div class="tinybox card"><h3>▤ Tablero sombra</h3><div class="toolmini"><span>🔧</span><span>⚙</span><span>🛠</span><span>▣</span></div><p id="tool-summary"></p></div><div class="tinybox card"><h3>⚑ Señalización y seguridad</h3><div class="legendmini"><span style="--accent:#13A06F"><i></i>Conforme</span><span style="--accent:#E4A12F"><i></i>Atención</span><span style="--accent:#DF4051"><i></i>Crítico</span><span style="--accent:#8FA2B7"><i></i>Sin evaluar</span></div><p>El semáforo depende de auditorías, PDI, herramientas y acciones.</p></div></aside>
<main class="center"><div class="toolbar"><span class="text">◈ Plano operacional de siete bahías</span><div class="group"><button class="ctl active" id="view2d" onclick="switchView(false)">2D</button><button class="ctl" id="view3d" onclick="switchView(true)">Perspectiva</button><button class="ctl active" id="filterall" onclick="applyFilter('all')">Todas</button><button class="ctl" id="filterattention" onclick="applyFilter('attention')">Alertas</button><button class="ctl" id="fullscreen" onclick="screenMode()">⛶ Ampliar</button></div></div>
<div class="floor" id="floor"><div class="floortag">Distribución conceptual · NO a escala</div><svg viewBox="0 0 1100 680" role="img" aria-label="Mapa interactivo esquemático de siete bahías, PDI, herramientas, almacén, circulación y seguridad" xmlns="http://www.w3.org/2000/svg">
<defs><pattern id="tiles" width="28" height="28" patternUnits="userSpaceOnUse"><rect width="28" height="28" fill="#F0F5FA"/><path d="M28 0H0V28" fill="none" stroke="#D7E5F1" stroke-width="1"/></pattern><pattern id="hazard" width="12" height="12" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="12" height="12" fill="#FFCD59"/><rect width="5" height="12" fill="#314156"/></pattern><linearGradient id="steel" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#D7E8F4"/><stop offset="1" stop-color="#F8FBFE"/></linearGradient><filter id="shadow"><feDropShadow dx="0" dy="3" stdDeviation="4" flood-opacity=".14"/></filter>
<g id="bike-icon"><ellipse cx="0" cy="0" rx="17" ry="41" fill="#1B3C5E" opacity=".16"/><rect x="-8" y="-36" width="16" height="16" rx="7" fill="#142C48"/><ellipse cx="0" cy="-29" rx="6" ry="8" fill="#2EA4EE"/><path d="M0 -22L0 -8" stroke="#101E33" stroke-width="12" stroke-linecap="round"/><path d="M-14 -15L14 -15" stroke="#152B48" stroke-width="7" stroke-linecap="round"/><path d="M-14 -18L-18 -13M14 -18L18 -13" fill="none" stroke="#1D4364" stroke-width="5"/><path d="M-12 -8Q-17 5-12 17Q-7 27 0 24Q7 27 12 17Q17 5 12 -8Z" fill="#087BCC" stroke="#162A46" stroke-width="2"/><path d="M-6 -8Q-8 1-7 11L7 11Q8 1 6 -8Z" fill="#D1EDFF" opacity=".85"/><rect x="-12" y="20" width="24" height="19" rx="9" fill="#0B243D"/><rect x="-7" y="37" width="14" height="17" rx="6" fill="#132D44"/><path d="M-13 1L-20 10M13 1L20 10" stroke="#7B93A8" stroke-width="5" stroke-linecap="round"/></g>
<g id="tool-svg"><rect x="0" y="0" width="46" height="48" rx="4" fill="#123F70" stroke="#2E80AE"/><path d="M10 7V38M20 7V38M30 7V38" stroke="#A3D7FA" stroke-width="3" stroke-linecap="round"/><circle cx="10" cy="15" r="4" fill="none" stroke="#A3D7FA" stroke-width="2"/><circle cx="20" cy="14" r="4" fill="none" stroke="#A3D7FA" stroke-width="2"/><circle cx="30" cy="16" r="4" fill="none" stroke="#A3D7FA" stroke-width="2"/></g>
</defs>
<rect x="2" y="2" width="1096" height="676" rx="15" fill="url(#tiles)" stroke="#698EAE" stroke-width="4"/><g class="light"><rect x="24" y="20" width="1049" height="22" fill="#35618B"/><path d="M112 0V680 M354 0V680 M600 0V680 M856 0V680" stroke="#B8CEDF" stroke-width="10" opacity=".45"/></g>
<rect x="21" y="78" width="1050" height="568" rx="12" fill="none" stroke="#6585A0" stroke-width="2" stroke-dasharray="8 8"/>
<rect x="30" y="282" width="1038" height="74" rx="17" fill="#60717D" opacity=".58"/><path class="roadline" d="M70 318H1033"/>
<path class="flowpath" d="M40 262H1040V387H40"/><path class="pedline" d="M40 262H1040V387H40"/>
<text class="floorlabel" x="520" y="254">CIRCULACIÓN PEATONAL →</text><text x="420" y="325" font-size="17" font-weight="850" fill="#FFF">RUTA DE MOVIMIENTO DE MOTOCICLETAS</text><text x="150" y="325" font-size="26" fill="#FFD566">➜</text><text x="850" y="325" font-size="26" fill="#FFD566">➜</text>
<g stroke="#F8FCFF" stroke-width="5" opacity=".8"><path d="M128 282v74 M141 282v74 M154 282v74 M876 282v74 M889 282v74 M902 282v74" stroke-dasharray="5 5"/></g>
<g id="bay-container"></g>
<g class="zone" id="zone-tools" transform="translate(843 104)"><rect class="zonebox" width="210" height="145"/><rect width="210" height="33" rx="8" fill="#145D9E"/><text class="zonetitle" x="16" y="23">⚒ HERRAMIENTAS</text><use href="#tool-svg" x="16" y="54"/><use href="#tool-svg" x="71" y="54"/><use href="#tool-svg" x="126" y="54"/><text x="22" y="128" font-size="10" fill="#3A6082" font-weight="900">TABLERO SOMBRA / 5S</text></g>
<g class="zone" transform="translate(841 412)"><rect class="zonebox" width="212" height="131" fill="#E6E3FA" stroke="#7057B7"/><rect width="212" height="33" rx="8" fill="#624A9E"/><text class="zonetitle" x="18" y="23">▣ ALMACÉN</text><g fill="#C78E48" stroke="#916633" stroke-width="2"><rect x="22" y="59" width="46" height="30" rx="4"/><rect x="72" y="59" width="46" height="30" rx="4"/><rect x="122" y="59" width="46" height="30" rx="4"/><rect x="38" y="92" width="50" height="30" rx="4"/><rect x="94" y="92" width="50" height="30" rx="4"/></g></g>
<g class="zone" transform="translate(663 412)"><rect class="zonebox" width="166" height="131" fill="#D9EEFB"/><rect width="166" height="33" rx="8" fill="#146BBD"/><text class="zonetitle" x="18" y="23">☑ PDI / CALIDAD</text><use href="#bike-icon" transform="translate(39 80) scale(.52)"/><use href="#bike-icon" transform="translate(80 80) scale(.52)"/><use href="#bike-icon" transform="translate(121 80) scale(.52)"/><text x="25" y="117" fill="#2B5886" font-size="10" font-weight="950">INSPECCIÓN FINAL</text></g>
<g transform="translate(843 558)"><rect width="210" height="75" rx="10" fill="#E9F8F0" stroke="#4EA57D" stroke-width="2"/><rect width="210" height="29" rx="8" fill="#12885D"/><text x="14" y="20" class="zonetitle">⬡ SEGURIDAD / EPP</text><text x="17" y="51" font-size="11" fill="#27674B" font-weight="900">SALIDAS · EXTINTORES · EPP</text><text x="17" y="65" font-size="9" fill="#598A73">Señalización, zonas y controles</text></g>
<g font-size="13" font-weight="900"><rect x="38" y="595" width="118" height="32" rx="7" fill="#15976B"/><text x="51" y="617" fill="white">ENTRADA ↑</text><rect x="690" y="595" width="120" height="32" rx="7" fill="#D94156"/><text x="705" y="617" fill="white">SALIDA →</text></g>
<text x="39" y="64" font-size="11" fill="#567B9D" font-weight="950" letter-spacing="1.3">ENSAMBLAJE / CONTROL DE EQUIPOS · ESQUEMA OPERATIVO</text>
</svg><div class="footlegend"><span><i style="--accent:#179B71"></i>Conforme</span><span><i style="--accent:#E4A32F"></i>Atención</span><span><i style="--accent:#E24B5A"></i>Crítico</span><span><i style="--accent:#98A8BC"></i>Sin evaluar</span><span style="margin-left:auto">Haz clic en una bahía para ver sus registros</span></div></div>
<div class="summaryrow"><div class="chart card"><h4>▥ Cumplimiento de auditoría 5S por bahía</h4><div class="bars" id="audit-bars"></div></div><div class="chart card"><h4>◉ Inspecciones PDI cargadas</h4><div id="pdi-chart"></div></div><div class="chart card"><h4>☑ Acciones correctivas</h4><div id="actions-chart"></div></div></div>
</main><aside class="right"><div class="detailshead"><h3 id="d-title">Bahía E4</h3><div><button class="navarrow" onclick="step(-1)" aria-label="Bahía anterior">‹</button> <button class="navarrow" onclick="step(1)" aria-label="Bahía siguiente">›</button></div></div><div class="detailcontent" id="detail"></div></aside></div>
<div class="foot">Vista interactiva construida con SVG, HTML, CSS y JavaScript. No se utiliza la imagen de ejemplo como fondo. Los datos se actualizan al cambiar el registro en las tablas de la aplicación. Digital Twin conceptual: no contiene sensores ni telemetría en vivo y su distribución no está validada a escala.</div></div>
<script>
const DATA = __PAYLOAD__;
const BAYS = DATA.stations;
const byId = Object.fromEntries(BAYS.map(s => [s.id,s]));
const palette = {'Conforme':['#138C61','#DDF6E9','#0D6A4D'],'Atención':['#E0A029','#FFF0CA','#99600B'],'Crítico':['#DA4157','#FFE4E9','#A82D41'],'Sin evaluar':['#8197AD','#EFF3F7','#5D738C']};
let selected = 'E4', filter='all';
const esc = x => String(x == null ? '' : x).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const percent = (n,d) => d>0 ? Math.max(0,Math.min(100,n*100/d)) : 0;
const num = x => typeof x === 'number' && Number.isFinite(x) ? x.toFixed(1).replace(/\.0$/,'') : '—';
const format = x => Number.isFinite(x) ? (num(x)+' %') : '—';
function rectNode(s,x,y,w,h){
 const pc=palette[s.status]||palette['Sin evaluar'];
 let bg = pc[0];
 return `<g class="bay ${s.id===selected?'selected':''}" id="floor-${s.id}" data-id="${s.id}" data-state="${esc(s.status)}" role="button" tabindex="0" aria-label="${esc(s.id+': '+s.status)}" onclick="selectBay('${s.id}')" onkeydown="if(event.key==='Enter'||event.key===' '){event.preventDefault();selectBay('${s.id}')}" transform="translate(${x} ${y})">
 <rect class="base" width="${w}" height="${h}" rx="10"/><rect class="titlebg" width="${w}" height="32" rx="8" fill="${bg}"/><text class="title" x="11" y="22">BAHÍA ${s.id}</text><circle cx="${w-14}" cy="16" r="6" fill="white" class="statusdot"/><rect x="${w/2-22}" y="43" width="44" height="${h-56}" rx="5" fill="#BDD9ED" stroke="#4F9CCB" stroke-width="2"/><use href="#bike-icon" transform="translate(${w/2} ${h/2+18}) scale(.69)"/><use href="#tool-svg" transform="translate(9 ${h-65}) scale(.52)"/><text class="sublabel" x="${w-10}" y="${h-13}" text-anchor="end">${esc(s.model||'—')}</text></g>`;
}
function drawFloor(){
 const points={E1:[42,100,179,145],E2:[242,100,179,145],E3:[442,100,179,145],E4:[642,100,179,145],E5:[42,415,191,145],E6:[249,415,191,145],E7:[456,415,191,145]};
 document.getElementById('bay-container').innerHTML=BAYS.map(s=>rectNode(s,...points[s.id])).join('');
 applyFilter(filter);
}
function scoreText(v){return v===null?'Sin auditoría':format(v)}
function kpitem(label,value,sub,color,frac){return `<div class="kpi card" style="--accent:${color}"><b>${label}</b><strong>${value}</strong><small>${esc(sub)}</small><div class="bar"><i style="width:${Math.round(frac)}%"></i></div></div>`;}
function renderKpis(){
 const x=DATA.summary, pct=x.compliance, fpy=x.fpy, pdi=x.pdi_completed, closed=x.actions_closed, acts=x.actions_total;
 document.getElementById('envlabel').className='signal '+(DATA.demo?'demo':'');
 document.getElementById('envlabel').innerHTML='<i></i>'+(DATA.demo?'DEMO · registros ilustrativos':'REGISTRO · datos de usuario');
 document.getElementById('kpi-area').innerHTML=
 kpitem('✦ Cumplimiento 5S',format(pct),'Última auditoría registrada por bahía','#17A174',pct||0)+
 kpitem('▣ PDI conforme',format(fpy),`${pdi} inspección(es) con resultado evaluado`,'#1779CB',fpy||0)+
 kpitem('⚠ No conformidades',String(x.pdi_nc),'Inspecciones PDI no conformes','#D93D50',percent(x.pdi_nc,pdi))+
 kpitem('◈ Bahías en alerta',`${x.bays_alert}/7`,`${x.bays_unknown} bahía(s) sin evaluación`,'#E6A334',percent(x.bays_alert,7))+
 kpitem('✓ Acciones cerradas',`${closed}/${acts}`,'Con fecha y evidencia registradas','#0D9B85',percent(closed,acts));
 const allTools=BAYS.flatMap(b=>b.tools);const available=allTools.filter(t=>t.status==='Disponible').length;
 document.getElementById('tool-summary').textContent=`${available} de ${allTools.length} instrumentos y controles disponibles según registro`;
}
function chart2(id,count,total,color,legend){const angle=percent(count,total);return `<div class="donutrow"><div class="donut" style="--angle:${angle}%"><div class="hole"><b>${count}</b><span style="font-size:9px">de ${total}</span></div></div><div class="smalllegend"><div style="--accent:${color}"><span class="bullet"></span><b>${legend}:</b> ${count}</div><div>Otros registros: ${Math.max(0,total-count)}</div><div style="color:#7390AA">${num(angle)} % de los registrados</div></div></div>`}
function renderCharts(){
 document.getElementById('audit-bars').innerHTML=BAYS.map(b=>{const v=b.audit;const col=palette[b.status][0];return `<div class="bitem"><div class="val">${v===null?'—':num(v)+'%'}</div><div class="column" style="height:${v===null?2:Math.max(2,Math.min(70,v*.72))}px ;--accent:${col};opacity:${v===null?.24:1}"></div><div class="name">${b.id}</div></div>`}).join('');
 const e=DATA.summary;document.getElementById('pdi-chart').innerHTML=chart2('pdi',e.pdi_conforme,e.pdi_completed,'#159D6C','Conforme');
 document.getElementById('actions-chart').innerHTML=chart2('actions',e.actions_closed,e.actions_total,'#159D6C','Cerrada');
}
function label(status){const p=palette[status]||palette['Sin evaluar'];return `<span class="badge" style="--status:${p[0]};--soft:${p[1]};--dark:${p[2]}">${esc(status)}</span>`}
function checkLabel(s){let ok=s==='Conforme'||s==='No aplica',risk=s==='No conforme',p=risk?palette['Crítico']:ok?palette['Conforme']:palette['Atención'];return `<i style="--dark:${p[2]};--soft:${p[1]}">${ok?'✓':risk?'×':'·'}</i>`}
function renderDetail(){
 const s=byId[selected];if(!s)return;
 document.getElementById('d-title').textContent='Bahía '+selected;
 const done=s.checks.filter(x=>x.status==='Conforme'||x.status==='No aplica').length;
 let sum=`<div class="eyebrow">Registro operativo por estación</div>
 <div class="drow"><small>Modelo</small><b>${esc(s.model||'No asignado')}</b></div>
 <div class="drow"><small>Responsable</small><b>${esc(s.owner||'No asignado')}</b></div>
 <div class="drow"><small>Estado</small><b>${label(s.status)}</b></div>
 <div class="drow"><small>Última auditoría 5S</small><b>${scoreText(s.audit)}<br><small>${esc(s.auditDate)}</small></b></div>
 <div class="drow"><small>PDI registrado</small><b>${esc(s.pdi)}<br><small>${esc(s.pdiDate)}</small></b></div>
 <div class="drow"><small>Controles visuales validados</small><b>${s.controls.ok}/${s.controls.total}</b></div>`;
 sum += `<div class="dblock"><h4>☑ Checklist PDI (${done}/${s.checks.length})</h4><div class="bar" style="--accent:#17A174"><i style="width:${percent(done,s.checks.length)}%"></i></div>` + s.checks.map(c=>`<div class="check">${checkLabel(c.status)}<span>${esc(c.name)}</span><small>${esc(c.status)}</small></div>`).join('')+'</div>';
 sum += `<div class="dblock"><h4>⚠ Alertas operativas (${s.flags.length})</h4>`+(s.flags.length?s.flags.map(f=>`<div class="alert">⚠ ${esc(f)}</div>`).join(''):'<div class="alert gray">Sin alertas registradas; verificar evaluaciones pendientes.</div>')+'</div>';
 sum += `<div class="dblock"><h4>⚒ Herramientas y shadow board</h4>`+(s.tools.length?s.tools.map(t=>`<div class="toolentry"><b>${esc(t.name)}</b><small>${esc(t.status)}</small><div style="color:#778DA3">${esc(t.standard)}</div></div>`).join(''):'<div class="emptystate">Sin herramientas registradas</div>')+'</div>';
 sum += `<div class="dblock"><h4>▣ Acciones abiertas (${s.actions.length})</h4>`+(s.actions.length?s.actions.map(a=>`<div class="actionentry"><b>${esc(a.id)}: ${esc(a.text)}</b><small>${esc(a.priority)}</small><div>${esc(a.owner)} · ${esc(a.state)} · ${esc(a.date)}</div></div>`).join(''):'<div class="emptystate">Sin acciones abiertas registradas</div>')+'</div>';
 sum += `<div class="dblock"><h4>▤ Evidencia fotográfica</h4><div class="drow"><small>Antes</small><b>${s.evidenceBefore?'Cargada':'Sin archivo'}</b></div><div class="drow"><small>Después</small><b>${s.evidenceAfter?'Cargada':'Sin archivo'}</b></div>${s.beforeThumb?`<img alt="Evidencia antes registrada" src="${s.beforeThumb}" style="width:100%;max-height:120px;object-fit:cover;border-radius:8px;margin:6px 0">`:''}${s.afterThumb?`<img alt="Evidencia después registrada" src="${s.afterThumb}" style="width:100%;max-height:120px;object-fit:cover;border-radius:8px;margin:6px 0">`:''}</div>`;
 sum += '<div class="hint">Para editar auditorías, herramientas, checklists, fotos y acciones usa los formularios que aparecen debajo del mapa en Streamlit. Las modificaciones se muestran al actualizar la aplicación.</div>';
 document.getElementById('detail').innerHTML=sum;
 document.querySelectorAll('.bay').forEach(node=>node.classList.toggle('selected',node.dataset.id===selected));
}
function selectBay(id){selected=id;renderDetail();try{sessionStorage.setItem('crosland_v106_bay',id)}catch(e){}}
function step(delta){let i=BAYS.findIndex(x=>x.id===selected);selectBay(BAYS[(i+delta+BAYS.length)%BAYS.length].id)}
function applyFilter(value){filter=value;document.getElementById('filterall').classList.toggle('active',value==='all');document.getElementById('filterattention').classList.toggle('active',value==='attention');document.querySelectorAll('.bay').forEach(x=>x.classList.toggle('dim',value==='attention' && !['Atención','Crítico'].includes(x.dataset.state)))}
function switchView(p){document.getElementById('floor').classList.toggle('perspective',p);document.getElementById('view2d').classList.toggle('active',!p);document.getElementById('view3d').classList.toggle('active',p)}
function screenMode(){const el=document.getElementById('application');if(document.fullscreenElement)document.exitFullscreen();else if(el.requestFullscreen)el.requestFullscreen()}
renderKpis();drawFloor();renderCharts();try{const previous=sessionStorage.getItem('crosland_v106_bay');if(byId[previous])selected=previous}catch(e){}renderDetail();
</script></body></html>'''


def build_html(d, mode, state_func, indicator_func, photos=None):
    p=payload(d,mode,state_func,indicator_func,photos)
    # Escape HTML-like input in JS serialization as well as literal '</script>'.
    serialized=json.dumps(p,ensure_ascii=False,separators=(',',':'),allow_nan=False)
    serialized=serialized.replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')
    return TEMPLATE.replace('__PAYLOAD__', serialized)


def render(d,mode,state_func,indicator_func,photos=None):
    import streamlit.components.v1 as components
    result=build_html(d,mode,state_func,indicator_func,photos)
    components.html(result,height=1190,scrolling=True)


if __name__=='__main__':
    print('Import from p3_impl; use build_html or render.')
