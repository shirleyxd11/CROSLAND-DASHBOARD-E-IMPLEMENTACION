"""Visual-only CROSLAND studio layer. It does not calculate or mutate business data."""
from __future__ import annotations

from pathlib import Path

import streamlit as st

from design import BASE, img_uri, safe


def apply_visuals() -> None:
    """Premium responsive shell layered over the existing Streamlit application."""
    st.markdown("""<style>
    @import url('https://fonts.googleapis.com/css2?family=Outfit:wght@400;500;600;700;800;900&family=Manrope:wght@400;500;600;700;800&display=swap');
    :root{--v4-ink:#0a234c;--v4-navy:#071b37;--v4-blue:#0b48a4;--v4-red:#e92644;--v4-paper:#f4f7fb;--v4-frost:#eef3fa;--v4-bdr:#dfe7f3;--v4-ease:cubic-bezier(.2,.72,.16,1)}
    html,body,.stApp,[data-testid='stAppViewContainer']{font-family:'Outfit','Segoe UI',sans-serif!important;color:var(--v4-ink)}
    .stApp{background:radial-gradient(ellipse at 88% 0%,#e4edfa 0%,transparent 41%),linear-gradient(160deg,#f7f9fd 0%,#edf3fa 100%)!important}
    .block-container{max-width:1660px;padding:1.9rem clamp(1.1rem,3.2vw,3.5rem) 3.6rem!important}
    h1,h2,h3,h4,.hero-title{font-family:'Manrope','Segoe UI',sans-serif!important;letter-spacing:-.042em}
    [data-testid='stSidebar']{background:linear-gradient(165deg,#061328 0%,#091d42 61%,#112c61 100%)!important;border-right:1px solid #244b87!important}
    [data-testid='stSidebar']::before{content:'';position:absolute;top:0;right:0;height:100%;width:2px;background:linear-gradient(180deg,transparent,#e92644 29%,#2865b8 66%,transparent);opacity:.8;pointer-events:none}
    [data-testid='stSidebar'] [data-testid='stImage']{padding:10px!important;border-radius:16px!important;background:#fff!important;width:108px!important;box-shadow:0 9px 27px #0002}
    [data-testid='stSidebar'] .stRadio [role='radiogroup']{display:grid;gap:5px!important}
    [data-testid='stSidebar'] .stRadio [role='radiogroup'] label{margin:0!important;min-height:44px;padding:10px 13px 10px 14px!important;border-radius:10px!important;background:transparent!important;border:1px solid transparent!important;transition:background .33s var(--v4-ease),transform .33s var(--v4-ease),border-color .33s var(--v4-ease)!important}
    [data-testid='stSidebar'] .stRadio [role='radiogroup'] label:hover{background:#1e3f73!important;transform:translateX(3px)}
    [data-testid='stSidebar'] .stRadio [role='radiogroup'] label:has(input:checked){background:linear-gradient(90deg,#153d83,#112e62)!important;border-color:#4269a5!important;box-shadow:inset 3px 0 #ff3856,0 5px 14px #0002!important}
    [data-testid='stSidebar'] [data-baseweb='radio']{display:none!important}
    [data-testid='stSidebar'] .stRadio [role='radiogroup'] label [data-testid='stMarkdownContainer'] p{font-family:'Outfit',sans-serif!important;font-size:.83rem!important;font-weight:600!important;letter-spacing:.012em;color:#e9f2ff!important}
    [data-testid='stSidebar'] h3{font-size:.75rem!important;letter-spacing:.14em!important;color:#7ca8e9!important;text-transform:uppercase!important;margin-top:16px!important}
    [data-testid='stSidebar'] [data-testid='stSelectbox']{margin-top:14px}
    [data-testid='stSidebar'] [data-testid='stSelectbox'] label p{font-size:.73rem!important;letter-spacing:.06em!important;text-transform:uppercase}
    [data-testid='stSidebar'] [data-baseweb='select']>div{border-radius:10px!important;border-color:#5882b4!important;background:#f8fbff!important}
    .hero{border-radius:20px!important;min-height:294px!important;margin-bottom:23px!important;padding:clamp(1.6rem,3vw,2.7rem) clamp(1.6rem,3vw,3rem)!important;border:1px solid #21477d!important;box-shadow:0 25px 45px rgba(8,33,74,.14)!important;animation:v4-appear .7s var(--v4-ease) both}
    .hero::before{content:'';position:absolute;right:0;top:0;width:44%;height:100%;background:repeating-linear-gradient(90deg,transparent 0,transparent 46px,rgba(177,213,255,.1) 47px,transparent 48px);pointer-events:none}
    .hero::after{left:auto!important;right:-95px!important;bottom:-180px!important;width:470px!important;height:470px!important;border:1px solid rgba(255,255,255,.19)!important;box-shadow:0 0 0 37px rgba(128,183,255,.025),0 0 0 76px rgba(128,183,255,.025)!important}
    .hero-label{font-size:.67rem!important;letter-spacing:.18em!important;color:#a8c9ef!important;margin-bottom:16px!important}
    .hero-title{font-size:clamp(2rem,3.1vw,3rem)!important;max-width:min(890px,75%)!important;line-height:1.13!important;letter-spacing:-.045em!important;font-weight:800!important}
    .hero-sub{max-width:min(740px,70%)!important;font-size:.94rem!important;line-height:1.55!important;color:#dae7fc!important}
    .hero-line{width:82px!important;height:3px!important;margin-top:22px!important;box-shadow:24px 0 0 #62a0e6}
    .section-label{font-family:'Outfit',sans-serif!important;font-size:.72rem!important;font-weight:800!important;letter-spacing:.15em!important;color:#516c96!important;margin:32px 0 14px!important;display:flex;align-items:center;gap:13px}
    .section-label::before{content:'';width:23px;height:2px;background:#ed2949;display:inline-block;flex:0 0 23px}
    .section-label::after{content:'';height:1px;background:linear-gradient(90deg,#dbe4f0,transparent);flex:1;max-width:150px}
    div[data-testid='stMetric']{min-height:110px!important;border-radius:15px!important;border:1px solid #e1e8f1!important;background:linear-gradient(145deg,#fff,#fafcff)!important;box-shadow:0 13px 31px #133b6910!important;position:relative;overflow:hidden}
    div[data-testid='stMetric']::before{content:'';position:absolute;inset:0 auto auto 0;width:33px;height:3px;background:#e92644}
    div[data-testid='stMetricValue']{font-family:'Manrope',sans-serif!important;letter-spacing:-.04em!important}
    div[data-testid='stPlotlyChart']{border:1px solid #e2eaf4!important;border-radius:16px!important;box-shadow:0 12px 32px #193e6710!important}
    div[data-testid='stDataFrame']{border-radius:14px!important;box-shadow:0 8px 24px #193e670a!important}
    .goal-card,.kpi-stat,.glass-card,.media-main,.media-side,.advice-card,.action-card{border-radius:15px!important;box-shadow:0 14px 27px rgba(16,46,91,.055)!important;transition:transform .55s var(--v4-ease),box-shadow .55s var(--v4-ease)!important;animation:v4-appear .75s var(--v4-ease) both}
    .goal-card:hover,.kpi-stat:hover,.glass-card:hover,.media-main:hover,.advice-card:hover,.action-card:hover{transform:translateY(-4px)!important;box-shadow:0 21px 38px rgba(16,46,91,.115)!important}
    .kpi-stat{min-height:139px!important;padding:19px!important;background:linear-gradient(150deg,#fff,#f9fbff)!important}
    .kpi-stat strong{font-size:clamp(1.14rem,1.55vw,1.6rem)!important}
    .goal-card{min-height:196px!important;padding:20px!important}
    .status-label{letter-spacing:.015em!important}
    .media-mosaic{gap:13px!important;grid-template-columns:minmax(0,1.7fr) minmax(0,1fr)!important}
    .media-main{min-height:252px!important}
    .media-side{background:linear-gradient(135deg,#07172d,#11346f)!important}
    [data-testid='stFileUploader']{background:#fff!important}
    [data-testid='stExpander']{border-radius:13px!important}
    [data-testid='stTabs']{background:transparent}
    button,.stButton>button{transition:transform .35s var(--v4-ease),background .35s var(--v4-ease),box-shadow .35s var(--v4-ease)!important}
    button:focus-visible,[role='radio']:focus-visible{outline:3px solid #4d9cff!important;outline-offset:2px!important}
    .stButton>button:hover{transform:translateY(-2px);box-shadow:0 10px 24px #153c751f!important}
    .v4-eyebrow{display:inline-flex;gap:8px;align-items:center;letter-spacing:.15em;text-transform:uppercase;color:#a8c6ea;font-size:.64rem;font-weight:800}
    .v4-eyebrow:before{content:'';width:7px;height:7px;background:#ff3654;border-radius:2px;transform:rotate(45deg)}
    .v4-gallery{display:grid;grid-template-columns:minmax(0,1.72fr) minmax(0,1fr);grid-template-rows:190px 190px;gap:12px;margin:18px 0 30px}
    .v4-gallery-tile{position:relative;overflow:hidden;border-radius:17px;background:#0d2952;box-shadow:0 16px 31px #0b315c19;isolation:isolate;transition:transform .6s var(--v4-ease),box-shadow .6s var(--v4-ease)}
    .v4-gallery-tile:hover{transform:translateY(-4px);box-shadow:0 25px 43px #0b315c29}
    .v4-gallery-tile:after{content:'';position:absolute;inset:0;background:linear-gradient(0deg,#06152be6,transparent 67%);z-index:0}
    .v4-gallery-image{position:absolute;inset:0;background-size:cover;background-position:center;transition:transform 1.1s var(--v4-ease)}
    .v4-gallery-tile:hover .v4-gallery-image{transform:scale(1.045)}
    .v4-gallery-tile.large{grid-row:span 2}
    .v4-gallery-tile.large .v4-gallery-image{background-position:center 64%}
    .v4-gallery-copy{position:absolute;left:22px;bottom:21px;z-index:1;right:16px;color:#fff}
    .v4-gallery-copy small{display:block;color:#a7c6ed;font-size:.67rem;letter-spacing:.13em;font-weight:800;text-transform:uppercase;margin-bottom:5px}
    .v4-gallery-copy b{font-family:'Manrope',sans-serif;letter-spacing:-.035em;font-size:1.2rem;line-height:1.25}
    .v4-gallery-tile.large .v4-gallery-copy b{font-size:1.85rem}
    .v4-studio-head{display:flex;align-items:baseline;justify-content:space-between;gap:14px;margin:18px 0 12px}
    .v4-studio-head h2{font-size:1.38rem!important;color:#0b2a58!important;margin:0!important}
    .v4-studio-head span{font-size:.74rem;color:#6682a7;font-weight:700}
    .v4-schematic{border-radius:17px;overflow:hidden;background:#071a35;padding:6px;box-shadow:0 18px 35px #09244e18;margin:11px 0 22px}
    .v4-schematic img{width:100%;height:auto;display:block;border-radius:11px}
    .v4-schematic-note{color:#70849f;font-size:.76rem;margin:8px 0 20px}
    .v4-story{display:grid;grid-template-columns:1.1fr 1.15fr .76fr;gap:13px;margin:17px 0 22px;align-items:stretch}
    .v4-story-art{position:relative;overflow:hidden;border-radius:17px;background:#0b2248;min-height:245px;isolation:isolate}
    .v4-story-art img{height:100%;width:100%;object-fit:cover;position:absolute;inset:0;transition:transform .9s var(--v4-ease)}
    .v4-story-art:hover img{transform:scale(1.05)}
    .v4-story-art:after{content:'';position:absolute;inset:0;background:linear-gradient(0deg,#06152bee,transparent 63%)}
    .v4-story-copy{position:absolute;bottom:20px;left:19px;right:14px;color:#fff;z-index:1}
    .v4-story-copy b{display:block;font-family:'Manrope',sans-serif;font-size:1.14rem;letter-spacing:-.03em}
    .v4-story-copy span{display:block;font-size:.73rem;color:#c1d5ed;margin-top:5px}
    .v4-story-info{background:linear-gradient(145deg,#0c2349,#0c3976);border-radius:17px;padding:20px 18px;color:#fff;display:flex;flex-direction:column;justify-content:space-between;min-height:245px}
    .v4-story-info h3{color:#fff!important;font-size:1.23rem!important;line-height:1.3;margin:7px 0 0}
    .v4-story-info p{color:#b4cbea;font-size:.8rem;line-height:1.6;margin:0}
    .v4-story-line{width:38px;height:3px;background:#ff3654;margin-top:14px}
    .v4-visual-note{margin:7px 0 17px;color:#657c9a;font-size:.75rem;line-height:1.5}
    .v4-model-frame{background:linear-gradient(145deg,#071a38,#102e61);border-radius:19px;padding:7px;box-shadow:0 16px 39px #09244e18;margin:13px 0 19px}
    .v4-model-inner{display:grid;grid-template-columns:1fr 1fr;min-height:265px;overflow:hidden;border-radius:13px}
    .v4-model-art{background-size:cover;background-position:center 62%;position:relative;min-height:265px}
    .v4-model-info{background:linear-gradient(160deg,#0b244e,#102e59);padding:33px 33px;color:#fff;display:flex;flex-direction:column;justify-content:center}
    .v4-model-info h3{font-family:'Manrope',sans-serif;font-size:clamp(1.4rem,2.2vw,2.1rem)!important;letter-spacing:-.04em;color:#fff!important;margin:10px 0!important}
    .v4-model-info p{color:#bad2ed;font-size:.88rem;line-height:1.65}
    .v4-model-tag{display:inline-flex;border:1px solid #486b9a;padding:8px 12px;border-radius:90px;color:#d6e9ff;font-weight:800;font-size:.68rem;letter-spacing:.06em;align-self:flex-start}
    .v4-visual-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:11px;margin:11px 0 20px}
    .v4-mini-plate{border-radius:14px;background:#fff;padding:10px;box-shadow:0 9px 24px #0d315912;border:1px solid #e5ecf5}
    .v4-mini-plate .frame{height:110px;border-radius:9px;background-size:cover;background-position:center 54%}
    .v4-mini-plate strong{font-size:.87rem;color:#123361;display:block;margin:9px 7px 1px}
    .v4-mini-plate span{font-size:.7rem;color:#6d809d;display:block;margin:0 7px 5px}
    @keyframes v4-appear{from{opacity:0;transform:translateY(12px)}to{opacity:1;transform:translateY(0)}}
    @media(max-width:1100px){.v4-story{grid-template-columns:1fr 1fr}.v4-story-info{grid-column:span 2;min-height:155px}.v4-gallery{grid-template-rows:165px 165px}}
    @media(max-width:820px){.hero{min-height:256px!important}.hero-title{max-width:100%!important;font-size:clamp(1.65rem,6vw,2.5rem)!important}.hero-sub{max-width:95%!important}.v4-gallery{grid-template-columns:1fr 1fr;grid-template-rows:220px 160px}.v4-gallery-tile.large{grid-column:span 2;grid-row:span 1}.v4-story{grid-template-columns:1fr 1fr}.v4-model-inner{grid-template-columns:1fr}.v4-model-art{min-height:270px}.v4-visual-grid{grid-template-columns:repeat(3,1fr)}}
    @media(max-width:600px){.block-container{padding:1rem 1rem 2.8rem!important}.hero{padding:1.45rem!important;min-height:250px!important}.hero-sub{max-width:100%!important}.v4-gallery{grid-template-columns:1fr;grid-template-rows:230px 165px 165px}.v4-gallery-tile.large{grid-column:span 1}.v4-story{grid-template-columns:1fr}.v4-story-info{grid-column:auto}.v4-visual-grid{grid-template-columns:1fr}.v4-studio-head{display:block}.v4-studio-head span{display:block;margin-top:4px}.media-mosaic{grid-template-columns:1fr!important}.goal-card{min-height:180px!important}}
    @media(prefers-reduced-motion:reduce){*,*:before,*:after{animation-duration:.01ms!important;transition-duration:.01ms!important;scroll-behavior:auto!important}}
    </style>""", unsafe_allow_html=True)


def _photo(name: str) -> str:
    return img_uri(name)


def _photo_tile(name: str, title: str, kicker: str, *, large: bool = False) -> str:
    photo = _photo(name)
    return (f'<div class="v4-gallery-tile{" large" if large else ""}">'
            f'<div class="v4-gallery-image" style="background-image:url(\'{photo}\')"></div>'
            f'<div class="v4-gallery-copy"><small>{safe(kicker)}</small><b>{safe(title)}</b></div></div>')


def overview_gallery() -> None:
    st.markdown('<div class="v4-studio-head"><h2>Una operación, tres frentes de mejora.</h2><span>CROSLAND / BAJAJ · EXPOSICIÓN VISUAL</span></div>', unsafe_allow_html=True)
    blocks = "".join([
        _photo_tile("moto_ns200.png", "De la línea de ensamblaje al desempeño", "CONFIABILIDAD · NS200", large=True),
        _photo_tile("ensamblaje_referencia.png", "Estaciones, equipo y talento", "ILUSTRACIÓN DE PLANTA"),
        _photo_tile("moto_n125.png", "Pulsar N125 · abastecimiento", "PLANEAMIENTO MRP"),
    ])
    st.markdown(f'<div class="v4-gallery">{blocks}</div>', unsafe_allow_html=True)
    st.caption('La fotografía de taller es una referencia conceptual, no una imagen verificada de la planta CROSLAND.')


def technical_blueprint() -> None:
    svg = BASE / "assets" / "moto_blueprint_v4.svg"
    if svg.exists():
        st.markdown('<div class="v4-studio-head"><h2>Ingeniería visible en cada estación.</h2><span>DIAGRAMA CONCEPTUAL DEL PRODUCTO</span></div>', unsafe_allow_html=True)
        st.image(str(svg), width="stretch")
        st.markdown('<div class="v4-schematic-note">Esquema ilustrativo de una motocicleta. Representa puntos de armado, torque e inspección; no es un plano oficial ni un modelo específico de Bajaj.</div>', unsafe_allow_html=True)


STORIES = {
    "P1": {
        "first": ("moto_ns200.png", "El producto", "Motocicleta y componentes de ensamblaje"),
        "second": ("ensamblaje_referencia.png", "El puesto de trabajo", "Mantenimiento y confiabilidad del equipo"),
        "title": "AMFE aplicado al proceso",
        "detail": "El enfoque visual conecta equipos críticos, estaciones y puntos donde la prevención reduce interrupciones.",
    },
    "P2": {
        "first": ("moto_n125.png", "Demanda por modelo", "Pulsar N125 y planificación MRP"),
        "second": ("moto_n160.png", "Abastecimiento coordinado", "Materiales disponibles en el momento previsto"),
        "title": "El material correcto",
        "detail": "El MRP relaciona demanda, recepciones y disponibilidad de componentes para las líneas Bajaj.",
    },
    "P3": {
        "first": ("ensamblaje_referencia.png", "Orden en las estaciones", "Estandarización visual del puesto"),
        "second": ("moto_ns200.png", "Inspección de calidad", "Producto terminado y controles PDI"),
        "title": "Calidad desde el origen",
        "detail": "Las 5S y la gestión visual convierten el orden, la identificación y la verificación en una rutina de calidad.",
    },
}


def problem_story(problem: str) -> None:
    """Purely decorative context; metrics continue to use the original T3 pipeline."""
    s = STORIES[problem]
    art = []
    for filename, title, subtitle in (s["first"], s["second"]):
        art.append(f'<div class="v4-story-art"><img src="{_photo(filename)}" alt="Fotografía ilustrativa: {safe(title)}" loading="lazy"/>'
                   f'<div class="v4-story-copy"><b>{safe(title)}</b><span>{safe(subtitle)}</span></div></div>')
    card = (f'<div class="v4-story-info"><div><span class="v4-eyebrow">CROSLAND · {safe(problem)}</span>'
            f'<h3>{safe(s["title"])}</h3><div class="v4-story-line"></div></div>'
            f'<p>{safe(s["detail"])}</p></div>')
    st.markdown(f'<div class="v4-story">{"".join(art)}{card}</div>', unsafe_allow_html=True)
    if problem in ("P1", "P3"):
        st.markdown('<div class="v4-visual-note">El taller mostrado es material gráfico de referencia. Su uso es ilustrativo y no acredita instalaciones o equipos concretos de CROSLAND.</div>', unsafe_allow_html=True)


def model_explorer(key: str = "models") -> None:
    """Interactive photo showcase, independent from the KPIs and their database."""
    st.markdown('<div class="v4-studio-head"><h2>Conoce la línea de motocicletas.</h2><span>GALERÍA DE PRODUCTO · REFERENCIAL</span></div>', unsafe_allow_html=True)
    specs = {
        "NS200": ("moto_ns200.png", "Pulsar NS200", "Ensamblaje y control final", "La imagen ayuda a reconocer el producto vinculado a las operaciones del proyecto."),
        "Pulsar N125": ("moto_n125.png", "Pulsar N125", "Abastecimiento y verificación", "Unidades y componentes que requieren planificación oportuna de materiales."),
        "NS160": ("moto_n160.png", "Pulsar NS160", "Estándares visuales de calidad", "Una referencia visual para la identificación de piezas y puntos de inspección."),
    }
    choice = st.selectbox("Ver motocicleta", list(specs), key=f"v4_{key}_choice")
    filename, title, caption, body = specs[choice]
    photo = _photo(filename)
    st.markdown(f'<div class="v4-model-frame"><div class="v4-model-inner">'
                f'<div class="v4-model-art" style="background-image:url(\'{photo}\')" role="img" aria-label="{safe(title)}"></div>'
                f'<div class="v4-model-info"><span class="v4-eyebrow">CROSLAND / BAJAJ</span><h3>{safe(title)}</h3>'
                f'<span class="v4-model-tag">{safe(caption)}</span><p>{safe(body)}</p></div>'
                f'</div></div>', unsafe_allow_html=True)


def visual_triptych() -> None:
    st.markdown('<div class="v4-studio-head"><h2>Del abastecimiento a la entrega.</h2><span>RECORRIDO FOTOGRÁFICO</span></div>', unsafe_allow_html=True)
    items = [
        ("moto_n125.png", "01 / Entrada", "Recepción de componentes"),
        ("ensamblaje_referencia.png", "02 / Producción", "Ensamblaje y estaciones"),
        ("moto_ns200.png", "03 / Salida", "PDI y liberación"),
    ]
    pieces = []
    for name, title, detail in items:
        pieces.append(f'<div class="v4-mini-plate"><div class="frame" style="background-image:url(\'{_photo(name)}\')"></div>'
                      f'<strong>{safe(title)}</strong><span>{safe(detail)}</span></div>')
    st.markdown(f'<div class="v4-visual-grid">{"".join(pieces)}</div>', unsafe_allow_html=True)
    st.caption('La imagen del taller es una ilustración de referencia y no documenta directamente la planta CROSLAND.')
