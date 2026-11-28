"""Financial risk and decision engines grounded in T3 monthly Excel flows.

This module deliberately separates exact T3 moderate flows from newly modeled
financial scenarios. No random draw changes the T3 moderate reference values.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class RiskScenario:
    label: str
    effectiveness: float
    investment_multiplier: float
    contingency: float
    color: str
    note: str


SCENARIOS={
    "Pesimista":RiskScenario("Pesimista",.70,1.10,.05,"#F0344C","70% de beneficios; inversión +10%; contingencia del 5% sobre beneficios positivos."),
    "Moderado":RiskScenario("Moderado",1.,1.,0.,"#1161C6","Replica exactamente los flujos y la inversión del Excel económico T3."),
    "Optimista":RiskScenario("Optimista",1.18,.95,0.,"#10A984","118% de beneficios; inversión -5%; sin gasto incremental adicional."),
}


GOALS=[
    dict(problem="P1",metric="Tasa de inactividad",direction="down",title="Inactividad",unit="%"),
    dict(problem="P1",metric="Fallas anuales",direction="down",title="Fallas por año",unit="fallas"),
    dict(problem="P1",metric="MTTR",direction="down",title="Tiempo medio de reparación",unit="h/falla"),
    dict(problem="P2",metric="Sobrestock",direction="down",title="Sobrestock",unit="%"),
    dict(problem="P2",metric="Quiebres",direction="down",title="Quiebres de stock",unit="eventos"),
    dict(problem="P2",metric="Recepciones oportunas",direction="up",title="Recepciones oportunas",unit="%"),
    dict(problem="P3",metric="Tasa de no conformidad",direction="down",title="No conformidad",unit="%"),
    dict(problem="P3",metric="First Pass Yield",direction="up",title="First Pass Yield",unit="%"),
    dict(problem="P3",metric="Incidencias operativas",direction="down",title="Incidencias PDI",unit="eventos"),
]


def goal_improved(actual,projected,direction):
    """Separate improvement vs. baseline from target compliance."""
    if actual is None or projected is None:return False
    eps=1e-8*max(1,abs(float(actual)))
    return bool(projected<actual-eps if direction=="down" else projected>actual+eps)


def goal_status(value,reference,direction,warning_margin=.15,actual=None):
    """Green = target met; yellow = progress; red = no progress.

    If ``actual`` is provided, the baseline controls the yellow state. With no
    baseline, the old relative-gap rule remains for backward compatibility.
    """
    if value is None or reference is None or not np.isfinite(float(value)):
        return "Sin datos"
    if actual is not None:
        if goal_reached(value,reference,direction):return "Verde"
        return "Amarillo" if goal_improved(actual,value,direction) else "Rojo"
    if direction == "down":
        if value <= reference:return "Verde"
        if reference>0 and value <= reference*(1+warning_margin):return "Amarillo"
        return "Rojo"
    if value >= reference:return "Verde"
    if reference>0 and value >= reference*(1-warning_margin):return "Amarillo"
    return "Rojo"


def goal_reached(value,reference,direction):
    return bool(value<=reference if direction=="down" else value>=reference)


def npv(flows,monthly_rate):
    vals=np.asarray(flows,dtype=float)
    return float(np.sum(vals/np.power(1+monthly_rate,np.arange(len(vals)))))


def monthly_irr(flows):
    flows=np.asarray(flows,dtype=float)
    if not np.any(flows<0) or not np.any(flows>0):return None
    lo=-.9999
    hi=1.0
    def f(x):return npv(flows,x)
    a,b=f(lo),f(hi)
    while a*b>0 and hi<1e4:
        hi*=2
        b=f(hi)
    if a*b>0:return None
    for _ in range(150):
        mid=(lo+hi)/2
        val=f(mid)
        if abs(val)<1e-9:break
        if a*val>0:lo=mid;a=val
        else:hi=mid
    return mid


def payback(flows,monthly_rate=0.):
    vals=np.asarray(flows,dtype=float)
    prior=0.
    for t,v in enumerate(vals):
        increment=v/((1+monthly_rate)**t)
        if t>0 and prior<0 and prior+increment>=0 and increment>0:
            return float((t-1)+(-prior/increment))
        prior += increment
    return None


def change_savings(value,factor):
    """For negative savings, less effectiveness makes the loss more negative."""
    value=np.asarray(value,dtype=float)
    return np.where(value>=0,value*factor,value*np.maximum(0,2-factor))


def simulate_scenario(base_flow,scenario,extra_effectiveness=None,seed=None):
    """Rebuild each month from monthly T3 savings, OPEX and investment."""
    rows=base_flow.sort_values("period").reset_index(drop=True)
    if list(rows.period)!=list(range(15)):
        raise ValueError("Flujo de caja incompleto: se requieren los 15 periodos (0 a 14) del T3.")
    cfg=SCENARIOS[scenario] if isinstance(scenario,str) else scenario
    effect=cfg.effectiveness if extra_effectiveness is None else float(extra_effectiveness)
    savings=rows.savings.to_numpy(dtype=float)
    opex=rows.opex.to_numpy(dtype=float)
    investment=rows.investment.to_numpy(dtype=float)
    modeled=change_savings(savings,effect)
    # Apply contingency to expected savings only in operating months; never
    # to a historic negative savings month or to initial capital.
    extra=np.maximum(0,modeled)*cfg.contingency
    capital=investment*cfg.investment_multiplier
    flow=modeled-opex-extra+capital
    if cfg.label=="Moderado" and extra_effectiveness is None:
        # Use source FCE values byte-for-byte for perfect T3 reconciliation.
        flow=rows.cashflow.to_numpy(dtype=float)
    return pd.DataFrame({
      "Mes":rows.period.astype(int),"AS IS T3":rows.asis_cost.to_numpy(float),
      "TO BE T3":rows.tobe_cost.to_numpy(float),
      "Ahorro estimado":modeled,"OPEX y contingencia":opex+extra,
      "Inversión":capital,"Flujo neto":flow,
    })


def financial_metrics(flow,yearly_cok):
    vals=flow["Flujo neto"].to_numpy(float)
    rate=(1+float(yearly_cok))**(1/12)-1
    disc=vals/np.power(1+rate,np.arange(len(vals)))
    investment=-min(0.,vals[0])
    pv_pos=sum(max(0,v) for v in disc[1:])
    pv_neg=investment+sum(-min(0,v) for v in disc[1:])
    return {
      "VAN":float(disc.sum()),"TIR mensual":monthly_irr(vals),
      "B/C calculado":(pv_pos/pv_neg if pv_neg else None),
      "PRC descontado":payback(vals,rate),"PRC simple":payback(vals,0),
      "Inversión":investment,"Ahorro bruto":float(flow["Ahorro estimado"].sum()),
      "Flujo final":float(vals.sum()),"COK mensual":rate,
    }


def monte_carlo_van(base_flow,cfg,yearly_cok,iterations=5000,dispersion=.15,seed=2026):
    """Risk sensitivity, not a rerun of the technical AMFE/MRP/5S model."""
    rows=base_flow.sort_values("period")
    if len(rows)!=15:raise ValueError("Horizonte incompleto")
    rng=np.random.default_rng(seed)
    savings=rows.savings.to_numpy(float)[None,:]
    opex=rows.opex.to_numpy(float)[None,:]
    investment=rows.investment.to_numpy(float)[None,:]
    mode=cfg.effectiveness
    lo=max(0.,mode*(1-dispersion))
    high=mode*(1+dispersion)
    random_factor=rng.triangular(lo,mode,high,size=(iterations,15))
    random_saving=change_savings(np.broadcast_to(savings,random_factor.shape),random_factor)
    extra=np.maximum(0.,random_saving)*cfg.contingency
    flows=random_saving-opex-extra+investment*cfg.investment_multiplier
    # Initial investment t0 must never vary with a random benefit factor.
    rate=(1+float(yearly_cok))**(1/12)-1
    discounts=np.power(1+rate,np.arange(15))[None,:]
    van=np.sum(flows/discounts,axis=1)
    return {"P05":float(np.quantile(van,.05)),"Mediana":float(np.median(van)),"P95":float(np.quantile(van,.95)),"Probabilidad VAN positivo":float(np.mean(van>0)),"samples":van}
