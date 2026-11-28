"""Plano SVG reutilizable del P3. Fuente única: registros operativos editables.

No usa una fotografía ni una imagen generada como plano. La distribución es
conceptual y NO debe presentarse como levantamiento real de CROSLAND.
"""
from __future__ import annotations
import json
from pathlib import Path

import p3_digital_twin

HEADINGS = {
    'resumen': ('RESUMEN EJECUTIVO', 'Plano operativo · distribución y seguimiento 5S / PDI',
                'Selecciona una bahía para revisar los controles, alertas, responsables y acciones vinculadas.'),
    'auditoria': ('AUDITORÍA 5S', 'Mapa de evaluación por estación',
                  'El indicador de auditoría corresponde al último registro disponible para cada bahía.'),
    'herramientas': ('SEITON / TABLERO SOMBRA', 'Herramientas, ubicación estándar y estado de verificación',
                     'La selección muestra los instrumentos registrados y la disponibilidad por estación.'),
    'pdi': ('INSPECCIÓN FINAL', 'Mapa de PDI y liberación de unidades',
            'Los checklists se leen del último registro de inspección de cada bahía.'),
    'control': ('GESTIÓN VISUAL', 'Plano de operaciones y controles de planta',
                'Explora el estado de las siete bahías y las zonas de apoyo.'),
}

# Standalone HTML, suitable both for Streamlit and offline browser inspection.
TEMPLATE = r'''<!doctype html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>CROSLAND · Plano visual 5S/PDI</title>
<style>
:root{--navy:#082344;--blue:#145a94;--cyan:#1bb4d6;--green:#13956b;--amber:#dda12a;--red:#d9475b;--slate:#8ea4bb;--border:#cddcea;--ink:#153558}
*{box-sizing:border-box}body{margin:0;background:#edf3f9;color:var(--ink);font:13px/1.46 Inter,"Segoe UI",Arial,sans-serif}
button{font:inherit;cursor:pointer}button:focus-visible,.station:focus-visible{outline:3px solid #13b9e3;outline-offset:3px}
.shell{padding:11px;background:linear-gradient(160deg,#f9fcff,#e9f2fa);border:1px solid var(--border);border-radius:17px;margin:0 auto;max-width:1750px;box-shadow:0 8px 35px #26476412}
.header{background:linear-gradient(115deg,#092443,#124576 74%,#1a6a91);border-radius:12px;padding:16px 20px;color:#fff;display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap}
.header .eyebrow{font-size:10px;color:#85d7f7;font-weight:900;letter-spacing:1.4px}
.header h1{font-size:22px;margin:4px 0 2px;font-weight:950;line-height:1.18;letter-spacing:-.4px}.header p{margin:3px 0 0;color:#d5e9fa;font-size:12px;max-width:800px}
.statechip{border:1px solid #6594b9;border-radius:30px;padding:8px 12px;font-size:11px;font-weight:850;background:#1f4f79;white-space:nowrap}.statechip i{display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:7px;background:#ffd065}
.summary{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:9px;margin:11px 0 12px}
.stat{background:white;border:1px solid #d7e3ee;border-left:4px solid var(--accent);border-radius:11px;padding:10px 13px;min-width:0;box-shadow:0 3px 11px #143e6510;display:flex;align-items:center;justify-content:space-between;gap:9px}
.stat .val{font-size:25px;letter-spacing:-1px;font-weight:950;white-space:nowrap;color:#15395e}.stat .title{font-size:11px;color:#55708a;font-weight:850}.stat .note{font-size:9.5px;color:#8296a9;margin-top:2px}.stat .glyph{background:color-mix(in srgb,var(--accent) 10%,white);border-radius:10px;color:var(--accent);font-size:22px;width:36px;height:36px;display:grid;place-items:center;flex-shrink:0}
.toolbar{display:flex;align-items:center;justify-content:space-between;gap:10px;margin:12px 1px 8px;flex-wrap:wrap}
.toolbar strong{font-size:13px;color:#16385d}.toolbar .btns{display:flex;gap:5px;flex-wrap:wrap}
.btn{padding:6px 10px;background:#fff;color:#316080;border:1px solid #ceddea;border-radius:8px;font-size:11px;font-weight:800}.btn.active{background:#155d9c;color:#fff;border-color:#155d9c}.btn:hover{border-color:#16a9d2}.btn:disabled{opacity:.6;cursor:default}
.content{display:grid;grid-template-columns:minmax(0,1fr) 290px;gap:11px;align-items:start}
.canvas{background:#fff;border-radius:12px;border:1px solid #cadbea;overflow:hidden;position:relative;min-width:0;box-shadow:0 3px 9px #0e365615}
.canvas .stamp{position:absolute;top:10px;left:10px;z-index:2;background:#0d3557e8;color:#e9f8ff;padding:5px 9px;border-radius:6px;font-size:9px;font-weight:850;letter-spacing:.4px;pointer-events:none}
#floor{width:100%;display:block;height:auto;aspect-ratio:1280/725;max-height:710px;transition:transform .25s;transform-origin:top center}
.canvas.persp #floor{transform:perspective(1100px) rotateX(9deg) scale(.985);transform-origin:top center}
.station{cursor:pointer;transition:opacity .2s}.station .outer{fill:#fff;stroke:var(--station-color);stroke-width:3.2;filter:drop-shadow(0 4px 5px #224d7023)}
.station .headerband{fill:var(--station-color)}.station .stitle{font-size:18px;font-weight:950;fill:#fff}.station .stmodel{fill:#537393;font-size:13px;font-weight:900}
.station .statusdot{fill:white;stroke:#ffffff;stroke-width:2}.station .stationprogress{fill:#ecf2f8}.station .stationprogressfill{fill:var(--station-color)}
.station.selected .outer{stroke:#1eafe9;stroke-width:6;filter:drop-shadow(0 0 10px #14aee28e)}
.station.selected[data-state="Crítico"] .outer{stroke:#f0335a;filter:drop-shadow(0 0 10px #e83759c9)}
.station:hover .outer{stroke-width:5.5}.station.dim{opacity:.22}.station .hint{fill:#67809a;font-size:11px;font-weight:800}
.zone{cursor:default}.zone .bg{fill:var(--zone-soft);stroke:var(--zone);stroke-width:2.5;filter:drop-shadow(0 2px 2px #173f6622)}.zone .band{fill:var(--zone)}.zone .name{fill:white;font-size:14px;font-weight:900}.zone .sub{fill:#376483;font-size:11px;font-weight:750}
.bikelane{fill:#5e6f80}.lane-center{stroke:#fff;stroke-width:3;stroke-dasharray:16 14;opacity:.82}.mark{font-size:18px;fill:#ffda61;font-weight:950}.lane-note{fill:#fff;font-size:14px;font-weight:850;letter-spacing:.8px}.walk-lane{fill:#b2efd2;stroke:#169c75;stroke-width:2;stroke-dasharray:9 6}.walk-text{fill:#0e7055;font-size:14px;font-weight:900;letter-spacing:.9px}
.footkey{display:flex;flex-wrap:wrap;align-items:center;gap:13px;padding:11px 15px;border-top:1px solid #d9e5f0;background:#f8fbff;font-size:11px;color:#55718f}
.footkey span{display:inline-flex;align-items:center;gap:6px}.footkey i{width:9px;height:9px;background:var(--color);border-radius:100%}.footkey .note{margin-left:auto;font-weight:800;color:#7990a6}
.detail{background:#fff;border:1px solid #d1e0ed;border-radius:12px;overflow:hidden;display:flex;flex-direction:column;box-shadow:0 4px 14px #14375b17;min-width:0}
.detailhead{padding:12px 14px;background:linear-gradient(100deg,#0b4a80,#237ac1);color:#fff;display:flex;justify-content:space-between;align-items:center}
.detailhead b{font-size:17px}.detailhead .arrows{display:flex;gap:5px}.arrow{background:#e7f5ff;border:1px solid #9cc6ea;color:#144d79;border-radius:6px;font-size:16px;font-weight:900;width:28px;height:27px}
.detailbody{padding:10px 13px 15px;min-height:0;overflow:auto}.row{display:flex;align-items:flex-start;justify-content:space-between;border-bottom:1px solid #e6edf4;padding:8px 0;gap:9px;font-size:11px}.row .key{color:#6f859e}.row .value{text-align:right;font-weight:850;color:#163759;max-width:66%;overflow-wrap:anywhere}
.pill{display:inline-block;padding:4px 8px;background:var(--bg);border:1px solid var(--accent);border-radius:99px;color:var(--accent);font-size:10px;font-weight:950}
.group{border-top:1px solid #d9e5ee;padding-top:10px;margin-top:9px}.group h4{font-size:12px;color:#17385b;margin:0 0 8px}.item{display:flex;align-items:flex-start;justify-content:space-between;gap:8px;margin-bottom:5px;font-size:11px;border-bottom:1px dotted #e1eaf2;padding:5px 0}.item span{max-width:70%;overflow-wrap:anywhere}.item b{font-size:10px;font-weight:900;color:var(--accent)}.empty{padding:10px 11px;border-radius:8px;background:#f3f7fb;font-size:11px;color:#7189a3}
.alert{color:#a43549;background:#ffedf0;border-left:3px solid #d9475b;padding:7px 9px;margin-bottom:6px;font-size:11px;border-radius:4px;line-height:1.3}
.progress{height:7px;border-radius:7px;background:#e5edf4;overflow:hidden;margin:7px 0}.progress i{display:block;background:#15966c;height:100%;width:0}
.slist{display:grid;grid-template-columns:repeat(5,1fr);gap:3px}.sitem{text-align:center;background:#f0f6fc;padding:5px 1px;border-radius:6px;font-size:9px;color:#54718e}.sitem b{display:block;color:#1c426a;font-size:13px}
.btm{font-size:10px;color:#5f7992;padding:9px 4px 1px;line-height:1.45}
.photos{display:grid;grid-template-columns:1fr 1fr;gap:6px}.photos img{width:100%;height:79px;object-fit:cover;border-radius:6px;border:1px solid #d0e0ea}.photos .placeholder{background:#eef4f9;border:1px dashed #bbcddd;height:75px;border-radius:6px;display:grid;place-items:center;font-size:10px;color:#738aa1;text-align:center}
@media(max-width:1200px){.content{grid-template-columns:1fr 268px}.detailbody{max-height:605px}.header h1{font-size:19px}.stat .val{font-size:22px}}
@media(max-width:990px){.content{grid-template-columns:1fr}.detailbody{max-height:none;display:grid;grid-template-columns:1fr 1fr;gap:0 15px}.detailbody>.group{grid-column:span 1}.content{gap:9px}}
@media(max-width:620px){.summary{grid-template-columns:1fr 1fr}.stat{padding:8px 9px}.stat .val{font-size:20px}.toolbar{align-items:start}.detailbody{display:block}.header{padding:12px 13px}.header h1{font-size:17px}.statechip{white-space:normal}.footkey{gap:8px}.footkey .note{margin-left:0}}
@media(prefers-reduced-motion:reduce){*{transition:none!important;animation:none!important}}
</style></head><body>
<div class="shell" id="panel">
  <header class="header"><div><div class="eyebrow">CROSLAND · INSIGHT 360 · __KICKER__</div><h1>__TITLE__</h1><p>__SUBTITLE__</p></div><div class="statechip" id="mode"><i></i> __MODE__</div></header>
  <div class="summary" id="summary"></div>
  <div class="toolbar"><strong>◈ Distribución industrial · 7 bahías y zonas de apoyo</strong><div class="btns"><button class="btn active" id="all" type="button">Todas</button><button class="btn" id="alerts" type="button">Alertas</button><button class="btn" id="untested" type="button">Sin evaluar</button><button class="btn active" id="twoD" type="button">2D</button><button class="btn" id="perspective" type="button">Perspectiva</button><button class="btn" id="fullscreen" type="button">⛶ Ampliar</button></div></div>
  <div class="content"><div class="canvas" id="canvas"><div class="stamp">CROQUIS CONCEPTUAL · DISTRIBUCIÓN NO VERIFICADA A ESCALA</div>
  <svg id="floor" role="img" aria-label="Plano interactivo de las siete bahías, rutas de circulación y áreas auxiliares" viewBox="0 0 1280 730" xmlns="http://www.w3.org/2000/svg">
   <defs>
    <pattern id="grid" width="28" height="28" patternUnits="userSpaceOnUse"><rect width="28" height="28" fill="#f1f6fa"/><path d="M28 0H0V28" fill="none" stroke="#d8e5f0" stroke-width="1"/></pattern>
    <pattern id="stripe" width="12" height="12" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="12" height="12" fill="#f6ca43"/><path d="M0 0V12" stroke="#1a3855" stroke-width="7"/></pattern>
    <g id="moto"><ellipse cy="2" rx="18" ry="48" fill="#153e5c" opacity=".18"/><rect x="-10" y="-46" width="20" height="21" rx="9" fill="#11283c"/><rect x="-8" y="-42" width="16" height="10" rx="5" fill="#a7d9f0"/><path d="M-26 -25L-10 -21M26 -25L10 -21" stroke="#153047" stroke-width="5" stroke-linecap="round"/><path d="M-29 -34Q-31 -21 -22 -16M29 -34Q31 -21 22 -16" stroke="#426987" stroke-width="3" fill="none"/><path d="M-10 -26h20l5 12-4 23-11 9-11-9-4-23z" fill="#075da3" stroke="#133955" stroke-width="2"/><path d="M-10 -15h20l-1 15-9 5-9-5z" fill="#23a9e4"/><path d="M-14 8h28v22q-14 13-28 0z" fill="#0f2b46"/><path d="M-12 12h24v17h-24z" fill="#263f56"/><rect x="-9" y="33" width="18" height="25" rx="8" fill="#132b40"/><path d="M-16 13l-6 8m38-8 6 8" stroke="#7b96aa" stroke-width="4" stroke-linecap="round"/></g>
    <g id="wrench"><circle cy="-21" r="6" fill="none" stroke="#afdff8" stroke-width="3"/><path d="M0 -15V24M-10 28H10" stroke="#afdff8" stroke-width="4" stroke-linecap="round"/></g>
    <g id="stack"><rect x="-17" y="-18" width="34" height="22" rx="2" fill="#d5a05d" stroke="#97713d"/><rect x="-17" y="6" width="34" height="22" rx="2" fill="#c88d41" stroke="#97713d"/><path d="M0 -18V4M0 6V28" stroke="#ad7c42" stroke-width="2"/></g>
    <g id="shield"><path d="M0 -25l19 7v14q-1 22-19 30-18-8-19-30v-14z" fill="#f4fbf8" stroke="#5ec59c" stroke-width="3"/><path d="M-8 0l6 7 12-17" fill="none" stroke="#12986a" stroke-width="5" stroke-linecap="round"/></g>
   </defs>
   <rect x="3" y="3" width="1274" height="724" rx="16" fill="url(#grid)" stroke="#6f91ad" stroke-width="4"/>
   <rect x="22" y="31" width="1237" height="675" rx="11" fill="none" stroke="#8ba6bd" stroke-width="2" stroke-dasharray="7 7"/>
   <g opacity=".5" fill="#5a7b98"><rect x="12" y="10" width="1254" height="14"/><rect x="210" y="10" width="9" height="18"/><rect x="630" y="10" width="9" height="18"/><rect x="1036" y="10" width="9" height="18"/></g>
   <g id="stations"></g>
   <rect class="walk-lane" x="30" y="299" width="1215" height="45" rx="7"/>
   <text class="walk-text" x="642" y="327" text-anchor="middle">←   TRÁNSITO PEATONAL / RUTA SEÑALIZADA   →</text>
   <rect class="bikelane" x="30" y="356" width="1215" height="71" rx="9"/>
   <path class="lane-center" d="M48 390H1230"/>
   <text class="mark" x="120" y="397">➜</text><text class="lane-note" x="635" y="396" text-anchor="middle">MOVIMIENTO DE MOTOCICLETAS / TRÁNSITO INTERNO</text><text class="mark" x="1115" y="397">➜</text>
   <g fill="#fff" opacity=".92" id="crossings"><rect x="180" y="356" width="8" height="71"/><rect x="195" y="356" width="8" height="71"/><rect x="210" y="356" width="8" height="71"/><rect x="1050" y="356" width="8" height="71"/><rect x="1065" y="356" width="8" height="71"/><rect x="1080" y="356" width="8" height="71"/></g>
   <g class="zone" style="--zone:#1662a1;--zone-soft:#e4f2fc" transform="translate(822 90)"><rect class="bg" width="188" height="193" rx="11"/><rect class="band" width="188" height="38" rx="10"/><text class="name" x="12" y="25">⚒ HERRAMIENTAS</text><rect x="18" y="53" width="152" height="92" rx="6" fill="#114574"/><use href="#wrench" transform="translate(53 100)"/><use href="#wrench" transform="translate(94 100)"/><use href="#wrench" transform="translate(135 100)"/><text class="sub" x="94" y="167" text-anchor="middle">TABLERO SOMBRA</text><text x="94" y="183" font-size="10" text-anchor="middle" fill="#6788a4">Controles e instrumentos</text></g>
   <g class="zone" style="--zone:#17946b;--zone-soft:#e0f6eb" transform="translate(1023 90)"><rect class="bg" width="220" height="193" rx="11"/><rect class="band" width="220" height="38" rx="10"/><text class="name" x="13" y="25">✚ SEGURIDAD / EPP</text><use href="#shield" transform="translate(61 103) scale(1.15)"/><g fill="#ef455b"><rect x="123" y="79" width="35" height="48" rx="4"/><rect x="132" y="70" width="17" height="14" rx="3"/></g><text class="sub" x="108" y="163" text-anchor="middle">EPP · EXTINTOR · SALIDA</text><text x="108" y="182" text-anchor="middle" fill="#5c887b" font-size="11">Riesgos y señalización</text></g>
   <g class="zone" style="--zone:#1776b8;--zone-soft:#e1f1ff" transform="translate(630 442)"><rect class="bg" width="222" height="198" rx="11"/><rect class="band" width="222" height="39" rx="10"/><text class="name" x="16" y="26">☑ PDI / CALIDAD</text><use href="#moto" transform="translate(40 111) scale(.6)"/><use href="#moto" transform="translate(89 111) scale(.6)"/><use href="#moto" transform="translate(137 111) scale(.6)"/><use href="#moto" transform="translate(185 111) scale(.6)"/><text class="sub" x="111" y="184" text-anchor="middle">INSPECCIÓN FINAL</text></g>
   <g class="zone" style="--zone:#7460b2;--zone-soft:#efeafe" transform="translate(867 442)"><rect class="bg" width="376" height="198" rx="11"/><rect class="band" width="376" height="39" rx="10"/><text class="name" x="18" y="26">▣ ALMACÉN / REPUESTOS</text><g><use href="#stack" transform="translate(70 101) scale(1.2)"/><use href="#stack" transform="translate(137 101) scale(1.2)"/><use href="#stack" transform="translate(204 101) scale(1.2)"/><use href="#stack" transform="translate(271 101) scale(1.2)"/></g><text x="186" y="173" text-anchor="middle" class="sub">RACKS · KITS · MATERIALES</text></g>
   <g><rect x="29" y="657" width="197" height="43" rx="8" fill="#138d65"/><text x="128" y="684" fill="white" font-size="16" text-anchor="middle" font-weight="900">ENTRADA ↑</text><rect x="240" y="657" width="248" height="43" rx="8" fill="#276998"/><text x="364" y="683" fill="white" font-size="13" text-anchor="middle" font-weight="900">RECEPCIÓN / MATERIALES</text><rect x="501" y="657" width="260" height="43" rx="8" fill="#765cb4"/><text x="631" y="684" fill="white" font-size="13" text-anchor="middle" font-weight="900">RESIDUOS / DESCARTE</text><rect x="1002" y="657" width="241" height="43" rx="8" fill="#d94959"/><text x="1122" y="684" fill="white" font-size="16" text-anchor="middle" font-weight="900">SALIDA →</text></g>
  </svg>
  <div class="footkey"><span><i style="--color:#13956b"></i>Conforme</span><span><i style="--color:#dda12a"></i>Atención</span><span><i style="--color:#d9475b"></i>Crítico</span><span><i style="--color:#8ea4bb"></i>Sin evaluar</span><span class="note">Selecciona E1–E7 para ver la ficha</span></div>
  </div>
  <aside class="detail"><div class="detailhead"><b id="detail-title">Bahía E1</b><div class="arrows"><button class="arrow" id="prev" title="Bahía anterior">‹</button><button class="arrow" id="next" title="Bahía siguiente">›</button></div></div><div id="detail" class="detailbody"></div></aside>
  </div><div class="btm">Los colores se calculan a partir de los registros de la aplicación. Croquis conceptual (no es plano a escala, no representa sensores conectados ni seguimiento físico en tiempo real). <span id="last-note"></span></div>
</div>
<script>
const DATA=__DATA__;
const STATIONS=DATA.stations, byId=Object.fromEntries(STATIONS.map(x=>[x.id,x]));
const COLORS={'Conforme':['#15996d','#e9f9f0'],'Atención':['#dc9e28','#fff5df'],'Crítico':['#df465b','#fff0f2'],'Sin evaluar':['#8da4be','#f0f5fa']};
const esc=(x)=>String(x==null?'':x).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const fmt=(x)=>typeof x==='number'&&Number.isFinite(x)?Number(x).toFixed(1).replace(/\.0$/,''):'—';
const n=(a)=>Math.max(0,Number(a)||0);
const pct=(a,b)=>n(b)?Math.max(0,Math.min(100,100*n(a)/n(b))):0;
let selected=DATA.demo?'E4':'E1',filter='all';
function renderSummary(){
 const d=DATA.summary;
 const cards=[['Cumplimiento 5S',d.compliance==null?'—':fmt(d.compliance)+' %','Últimas auditorías','#15996d','✦'],
 ['PDI conforme',d.fpy==null?'—':fmt(d.fpy)+' %',String(n(d.pdi_completed))+' inspecciones evaluadas','#2276bb','☑'],
 ['Bahías en alerta',String(n(d.bays_alert))+' / 7','Según registros de estaciones','#df9f2a','⚠'],
 ['Acciones cerradas',String(n(d.actions_closed))+' / '+String(n(d.actions_total)),'Fecha y evidencia verificadas','#159eaa','✓']];
 document.getElementById('summary').innerHTML=cards.map(x=>`<div class="stat" style="--accent:${x[3]}"><div><div class="title">${esc(x[0])}</div><div class="val">${esc(x[1])}</div><div class="note">${esc(x[2])}</div></div><div class="glyph">${x[4]}</div></div>`).join('');
}
function stationSvg(s,x,y,w,h){
 const c=COLORS[s.status]||COLORS['Sin evaluar'];
 const ok=n(s.controls.ok),total=n(s.controls.total),progress=pct(ok,total);
 let shortZone=String(s.zone||'').replace(/^Bahía\s*\d+\s*[·-]\s*/,'').slice(0,26);
 let model=String(s.model||'SIN MODELO');
 return `<g class="station" data-id="${esc(s.id)}" data-state="${esc(s.status)}" style="--station-color:${c[0]}" role="button" tabindex="0" aria-label="${esc(s.id+' · '+s.status)}" transform="translate(${x} ${y})">
 <rect class="outer" width="${w}" height="${h}" rx="11"/>
 <path class="headerband" d="M11 0H${w-11}Q${w} 0 ${w} 11V36H0V11Q0 0 11 0"/>
 <text class="stitle" x="13" y="25">BAHÍA ${esc(s.id)}</text><circle class="statusdot" cx="${w-17}" cy="18" r="6"/>
 <rect x="${w/2-27}" y="44" width="54" height="100" rx="6" fill="#b9dcf4" stroke="#79afd5" stroke-width="2"/>
 <use href="#moto" transform="translate(${w/2} 94) scale(.76)"/>
 <rect x="9" y="48" width="27" height="43" rx="4" fill="#174a76"/><use href="#wrench" transform="translate(23 69) scale(.35)"/>
 <text class="stmodel" x="${w-11}" y="163" text-anchor="end">${esc(model)}</text>
 <text class="hint" x="11" y="178">${esc(shortZone)}</text>
 <rect class="stationprogress" x="11" y="188" width="${w-22}" height="5" rx="3"/><rect class="stationprogressfill" x="11" y="188" width="${(w-22)*progress/100}" height="5" rx="3"/>
 <text class="hint" x="11" y="209">Control 5S: ${ok}/${total}</text>
 </g>`;
}
function renderFloor(){
 const positions={E1:[30,85,183,215],E2:[225,85,183,215],E3:[420,85,183,215],E4:[615,85,183,215],E5:[30,442,183,198],E6:[225,442,183,198],E7:[420,442,183,198]};
 // Keep a common height for station content by using 215 at bottom too, ending in 657.
 positions.E5[3]=215;positions.E6[3]=215;positions.E7[3]=215;
 document.getElementById('stations').innerHTML=STATIONS.map(s=>stationSvg(s,...positions[s.id])).join('');
 document.querySelectorAll('.station').forEach(el=>{
  el.addEventListener('click',()=>select(el.dataset.id));
  el.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();select(el.dataset.id)}});
 });
 updateFloor();
}
function row(label,value){return `<div class="row"><span class="key">${esc(label)}</span><span class="value">${esc(value)}</span></div>`;}
function statePill(s){const c=COLORS[s]||COLORS['Sin evaluar'];return `<span class="pill" style="--accent:${c[0]};--bg:${c[1]}">${esc(s)}</span>`;}
function resultStatus(v){return v==='Conforme'||v==='No aplica'?'#15966a':v==='No conforme'?'#d8495a':'#d99b29';}
function details(){
 const s=byId[selected];if(!s)return;
 document.getElementById('detail-title').textContent='Bahía '+selected;
 let h=row('Modelo Bajaj',s.model||'No asignado')+row('Responsable',s.owner||'No asignado')+
 `<div class="row"><span class="key">Semáforo</span><span class="value">${statePill(s.status)}</span></div>`+
 row('Área / operación',s.zone||'Sin asignar')+row('Auditoría 5S',s.audit==null?'Sin datos':fmt(s.audit)+' %')+
 row('Último PDI',s.pdi||'Sin inspección');
 let ok=n(s.controls.ok),total=n(s.controls.total);
 h+=`<div class="group"><h4>✓ Seguimiento 5S</h4><div style="font-size:11px;color:#607f99">${ok} de ${total} controles validados con evidencia</div><div class="progress"><i style="width:${pct(ok,total)}%"></i></div></div>`;
 h+='<div class="group"><h4>☑ Checklist PDI</h4>'+(s.checks||[]).map(c=>`<div class="item"><span>${esc(c.name)}</span><b style="--accent:${resultStatus(c.status)}">${esc(c.status)}</b></div>`).join('')+'</div>';
 h+='<div class="group"><h4>⚠ Alertas y hallazgos</h4>'+(s.flags.length?s.flags.slice(0,5).map(f=>`<div class="alert">${esc(f)}</div>`).join(''):'<div class="empty">Sin alertas registradas; verificar evaluaciones pendientes.</div>')+'</div>';
 h+='<div class="group"><h4>⚒ Herramientas</h4>'+(s.tools.length?s.tools.slice(0,6).map(t=>`<div class="item"><span>${esc(t.name)}</span><b style="--accent:${t.status==='Disponible'?'#15966a':t.status==='Faltante'?'#d8495a':'#ca952e'}">${esc(t.status)}</b></div>`).join(''):'<div class="empty">Sin herramientas registradas</div>')+'</div>';
 h+='<div class="group"><h4>▤ Acciones correctivas abiertas</h4>'+(s.actions.length?s.actions.slice(0,5).map(a=>`<div class="item"><span>${esc(a.text||a.id)}<br><small style="color:#8096a7">${esc(a.owner||'Responsable pendiente')} · ${esc(a.date||'Sin fecha')}</small></span><b style="--accent:#c38419">${esc(a.state)}</b></div>`).join(''):'<div class="empty">Sin acciones abiertas registradas</div>')+'</div>';
 h+='<div class="group"><h4>▧ Evidencias fotográficas</h4><div class="photos">'+(s.beforeThumb?`<img src="${s.beforeThumb}" alt="Foto de evidencia de condición inicial"/>`:'<div class="placeholder">ANTES<br>Sin foto cargada</div>')+(s.afterThumb?`<img src="${s.afterThumb}" alt="Foto de verificación posterior"/>`:'<div class="placeholder">DESPUÉS<br>Sin foto cargada</div>')+'</div></div>';
 document.getElementById('detail').innerHTML=h;
}
function select(id){if(!byId[id])return;selected=id;updateFloor();details();try{sessionStorage.setItem('crosland_p3_station',id)}catch(e){}}
function updateFloor(){document.querySelectorAll('.station').forEach(el=>{const id=el.dataset.id;el.classList.toggle('selected',id===selected);el.classList.toggle('dim',filter==='alerts'&&!['Crítico','Atención'].includes(el.dataset.state)||filter==='untested'&&el.dataset.state!=='Sin evaluar')});}
function changeFilter(key){filter=key;['all','alerts','untested'].forEach(id=>document.getElementById(id).classList.toggle('active',id===key));updateFloor();}
function changeView(is3d){document.getElementById('canvas').classList.toggle('persp',is3d);document.getElementById('twoD').classList.toggle('active',!is3d);document.getElementById('perspective').classList.toggle('active',is3d)}
['all','alerts','untested'].forEach(id=>document.getElementById(id).addEventListener('click',()=>changeFilter(id)));
document.getElementById('twoD').addEventListener('click',()=>changeView(false));document.getElementById('perspective').addEventListener('click',()=>changeView(true));
document.getElementById('fullscreen').addEventListener('click',()=>{const el=document.getElementById('panel');if(document.fullscreenElement)document.exitFullscreen();else if(el.requestFullscreen)el.requestFullscreen()});
document.getElementById('prev').addEventListener('click',()=>select(STATIONS[(STATIONS.findIndex(x=>x.id===selected)+STATIONS.length-1)%STATIONS.length].id));
document.getElementById('next').addEventListener('click',()=>select(STATIONS[(STATIONS.findIndex(x=>x.id===selected)+1)%STATIONS.length].id));
function syncPanelHeight(){const a=document.getElementById('canvas'),d=document.querySelector('.detail');if(window.innerWidth<=990){d.style.height='auto'}else{d.style.height=Math.max(420,a.offsetHeight)+'px'}}
renderSummary();renderFloor();try{const prev=sessionStorage.getItem('crosland_p3_station');if(byId[prev])selected=prev}catch(e){}details();updateFloor();
requestAnimationFrame(syncPanelHeight);window.addEventListener('resize',syncPanelHeight);
</script></body></html>'''


def build_html(d, mode, state_func, indicator_func, photos=None, section='resumen'):
    from html import escape
    p=p3_digital_twin.payload(d, mode, state_func, indicator_func, photos)
    kicker, heading, sub=HEADINGS.get(section, HEADINGS['resumen'])
    rendered=TEMPLATE
    for what, value in [('__KICKER__',kicker),('__TITLE__',heading),('__SUBTITLE__',sub),('__MODE__', 'DATOS DEMO · ILUSTRATIVOS' if p['demo'] else 'REGISTROS DEL USUARIO')]:
        rendered=rendered.replace(what,escape(value))
    serial=json.dumps(p,ensure_ascii=False,allow_nan=False,separators=(',',':')).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')
    return rendered.replace('__DATA__',serial)


def render(d,mode,state_func,indicator_func,photos=None,section='resumen',height=940):
    import streamlit.components.v1 as components
    components.html(build_html(d,mode,state_func,indicator_func,photos,section=section),height=height,scrolling=True)

if __name__=='__main__':
    print('Llama a render desde p3_impl')
