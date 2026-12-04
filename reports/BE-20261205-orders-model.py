"""Announcement-led, conditional order valuation. USD million, million shares.
Does not overwrite the October baseline or treat conditional capacity as backlog.
"""
from pathlib import Path
from datetime import datetime,timezone,date
from scipy.optimize import brentq
import json,csv,math,hashlib
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
SRC=ROOT/'source/order_review_20261205';OUT=ROOT/'extracted/order_review_20261205'
OUT.mkdir(parents=True,exist_ok=True)
old=json.loads((ROOT/'extracted/revaluation_20261024/results.json').read_text())
ASOF=date(2026,12,4)
R,TAX,ASP,OTHER_REVENUE=.16,.22,3000.,500.
DA,CAPEX,NWC=.015,.05,.12
SHARES=old['base_shares'];CASH=old['cash'];OTHER_CLAIMS=sum(old['other_claims'].values());NOTES=old['notes']

def price(ev):
 assets=ev+CASH-OTHER_CLAIMS
 if assets<=sum(f for f,n in NOTES):return max(0.,(assets-sum(f for f,n in NOTES))/SHARES)
 return brentq(lambda p:p*SHARES+sum(max(f,n*p) for f,n in NOTES)-assets,0,10000)
def ev_at_price(p):return p*SHARES+sum(max(f,n*p) for f,n in NOTES)+OTHER_CLAIMS-CASH
def years(y):return (date(y,12,31)-ASOF).days/365.

quote=json.loads((SRC/'BE_intraday.json').read_text())['chart']['result'][0]
px=quote['meta']['regularMarketPrice'];qt=quote['meta']['regularMarketTime']
beta={};series={}
for sy in ['BE','SPY','XLI','ICLN']:
 j=json.loads((SRC/f'{sy}_daily.json').read_text())['chart']['result'][0]
 v=j['indicators']['adjclose'][0]['adjclose'];wk={}
 for ts,x in zip(j['timestamp'],v):
  dt=datetime.fromtimestamp(ts,timezone.utc).date()
  if dt>=date(2026,11,30):continue # Snapshot is intraday: exclude unfinished week.
  if x is not None:
   y,w,_=dt.isocalendar();wk[(y,w)]=x
 a=sorted(wk.items());series[sy]={k:v/prev-1 for (k,v),(_,prev) in zip(a[1:],a)}
for sy in ['SPY','XLI','ICLN']:
 ks=sorted(set(series['BE'])&set(series[sy]));x=np.array([series[sy][k] for k in ks]);y=np.array([series['BE'][k] for k in ks])
 beta[sy]=dict(beta=float(np.cov(x,y,ddof=1)[0,1]/np.var(x,ddof=1)),r2=float(np.corrcoef(x,y)[0,1]**2),n=len(ks),first=ks[0],last=ks[-1])
RF,ERP,KD=.05,.0492,.065
KE=RF+beta['SPY']['beta']*ERP
EQ=old['common']*px
DEBT=sum(f for f,n in NOTES)+sum(old['other_claims'][k] for k in ['nonrecourse_debt','financing_obligations','finance_leases'])
WACC=(KE*EQ+KD*(1-TAX)*DEBT)/(EQ+DEBT)

def old_business(r=R,g=.03):
 rows=[]
 for row in old['dcf']['base']['rows']:
  y=2026 if row['year']=='2026Q4' else int(row['year']);t=years(y)
  rows.append(dict(year=row['year'],fcf=row['fcf'],t=t,pv=row['fcf']/(1+r)**t))
 last=old['dcf']['base']['rows'][-1];nopat=last['nopat']*(1+g)
 tv=nopat*(1-g/old['roic'])/(r-g);pvtv=tv/(1+r)**years(2036)
 ev=sum(x['pv'] for x in rows)+pvtv
 return dict(rows=rows,ev=ev,price=price(ev),pvtv=pvtv,tvshare=pvtv/ev)

def orders(qty,weights,r=R,asp=ASP,margin=.18,overlap_retention=1.,services=False):
 """Four-year example schedules are house inputs; no issuer delivery schedule.
 overlap_retention = genuine net increment vs old forecast; not probability.
 Optional service stream is another explicit scenario, not disclosed contract.
 """
 rev={2027+i:qty*asp*w*overlap_retention for i,w in enumerate(weights)}
 delivered={2027+i:qty*w*overlap_retention for i,w in enumerate(weights)}
 end=max(rev)+1 if not services else max(rev)+16
 rows=[];prev_equipment=0.;prev_service=0.
 for y in range(2027,end+1):
  sales=rev.get(y,0.);sr=0.
  if services:
   # USD 100/kW/year = USD 100m/GW/year; 15 years, starts after delivery.
   sr=sum(q*100. for dy,q in delivered.items() if dy<y<=dy+15)
  ebit=sales*margin;tax=ebit*TAX;da=sales*DA;capex=sales*CAPEX
  dnwc=(sales-prev_equipment)*NWC
  service_ebit=sr*.10;service_nwc=(sr-prev_service)*.05
  fcf=ebit-tax+da-capex-dnwc+service_ebit*(1-TAX)-service_nwc
  t=years(y);pv=fcf/(1+r)**t
  rows.append(dict(year=y,equipment_revenue=sales,service_revenue=sr,ebit=ebit,tax=tax,da=da,capex=capex,
   dnwc=dnwc,service_ebit=service_ebit,service_dnwc=service_nwc,fcf=fcf,t=t,pv=pv))
  prev_equipment=sales;prev_service=sr
 total=sum(rev.values());pv=sum(x['pv'] for x in rows);base=old_business(r)
 return dict(quantity_gw=qty,asp=asp,margin=margin,retained_fraction=overlap_retention,
   equipment_revenue=total,rows=rows,npv=pv,increment_price=price(base['ev']+pv)-base['price'],
   total_price=price(base['ev']+pv),total_tv_share=base['pvtv']/(base['ev']+pv),services=services)

NTT_WEIGHTS=[.2,.4,.4]
ALL_WEIGHTS=[.25,.25,.25,.25]
order_cases=dict(ntt=orders(.9,NTT_WEIGHTS),all_incremental=orders(6.2,ALL_WEIGHTS),
 all_with_service=orders(6.2,ALL_WEIGHTS,services=True),
 all_half_increment=orders(6.2,ALL_WEIGHTS,overlap_retention=.5),
 all_staged=orders(6.2,[.1,.3,.35,.25]))
platform={}
for n,label,margin in [(2,'2GW',.18),(3,'3GW',.22),(4,'4GW',.25)]:
 rev=n*ASP+OTHER_REVENUE;ebit=rev*margin
 evs=[ebit*m for m in [25,28.5,32]]
 # A separate 2028 exit valuation, with the original 2027/28 intermediate FCFF.
 interim=sum(x['fcf']/(1+R)**years(2026 if x['year']=='2026Q4' else int(x['year'])) for x in old['dcf']['base']['rows'] if x['year']=='2026Q4' or int(x['year']) in [2027,2028])
 delayed=[price(ev/(1+R)**years(2028)+interim) for ev in evs]
 platform[label]=dict(gw=n,revenue=rev,margin=margin,ebit=ebit,multiples=[25,28.5,32],evs=evs,
  prices=[price(ev) for ev in evs],year2028_exit_discounted_prices=delayed,interim_pv=interim,t2028=years(2028),
  exit_terminal_shares=[(ev/(1+R)**years(2028))/(ev/(1+R)**years(2028)+interim) for ev in evs])

relative_increment=[]
for fraction in [0.,.5,1.]:
 rev=6800.+6.2*ASP/4*fraction;ebit=rev*.18
 relative_increment.append(dict(net_increment_fraction=fraction,revenue=rev,ebit=ebit,
   prices=[price(ebit*x) for x in [25,32]]))
full22_rev=6800.+6.2*ASP/4
relative_increment.append(dict(net_increment_fraction=1.,margin=.22,revenue=full22_rev,ebit=full22_rev*.22,
 prices=[price(full22_rev*.22*x) for x in [25,32]]))
exit_sensitivity={}
for r in [.14,.16,.18]:
 interim=sum(x['fcf']/(1+r)**years(2026 if x['year']=='2026Q4' else int(x['year'])) for x in old['dcf']['base']['rows'] if x['year']=='2026Q4' or int(x['year']) in [2027,2028])
 exit_sensitivity[str(r)]=[price(platform['3GW']['ebit']*x/(1+r)**years(2028)+interim) for x in [25,28.5,32]]

current_ev=ev_at_price(px)
required={}
for mar in [.18,.22,.25]:
 rev=current_ev/(28.5*mar)
 required[str(mar)]=dict(revenue=rev,gw=(rev-OTHER_REVENUE)/ASP)
implied_r=brentq(lambda r:old_business(r)['price']-px,.04,.40)

sensitivity=[]
for r in [.14,.16,.18,WACC]:
 for asp in [2500.,3000.,3500.]:
  x=orders(6.2,ALL_WEIGHTS,r=r,asp=asp)
  sensitivity.append(dict(r=r,asp=asp,order_npv=x['npv'],order_increment_price=x['increment_price'],total_price=x['total_price']))
recognition=[]
for term in [1,2,4]:
 incremental=6.2*ASP/term;rev=6800.+incremental;ebit=rev*.18
 recognition.append(dict(years=term,annual_increment=incremental,total_revenue=rev,
  extra_gw_per_year=6.2/term,prices=[price(ebit*x) for x in [25,32]]))

old_baseline=old_business()
old_price=old['dcf']['base']['price']
validation=dict(
 capacity_total=abs((2.8+.702+.328+.9+1+4.3)-10.03)<1e-10,
 increment_total=abs(.9+1+4.3-6.2)<1e-10,
 q3_revenue_table_matches_original=all(str(x) in (ROOT/'extracted/order_review_20261205/q326_10q.txt').read_text() for x in ['1,235,837','225,449','2,486,702','295,656,689']),
 schedules_sum_one=abs(sum(NTT_WEIGHTS)-1)<1e-10 and abs(sum(ALL_WEIGHTS)-1)<1e-10,
 old_price_replicates=abs(price(old['dcf']['base']['ev'])-old_price)<1e-9,
 no_order_terminal=all(abs(c['rows'][-1]['equipment_revenue'])<1e-8 for c in order_cases.values()),
 working_capital_recovered=all(abs(sum(x['dnwc'] for x in c['rows']))<1e-8 and abs(sum(x['service_dnwc'] for x in c['rows']))<1e-8 for c in order_cases.values()),
 revenue_total=abs(sum(x['equipment_revenue'] for x in order_cases['all_incremental']['rows'])-18600.)<1e-8)
assert all(validation.values()),validation
result=dict(asof='2026-12-05 Asia/Shanghai',financial_snapshot='2026-09-30 / disclosed 2026-10-22',
 quote=dict(price=px,timestamp=qt,utc=datetime.fromtimestamp(qt,timezone.utc).isoformat(),source='Yahoo chart meta, intraday, not Dec 4 close'),
 units='USD million, million shares, USD/share',
 assumptions=dict(r=R,asp=ASP,tax=TAX,da=DA,capex=CAPEX,nwc=NWC,other_revenue=OTHER_REVENUE,
  ntt_weights=NTT_WEIGHTS,all_weights=ALL_WEIGHTS),
 old_result_file='extracted/revaluation_20261024/results.json',
 old_baseline=old_baseline,old_price=old_price,old_relative=old['relative'],
 current_diagnostic=dict(rf=RF,erp=ERP,kd=KD,ke=KE,wacc=WACC,betas=beta,baseline_at_new_wacc=old_business(WACC),
   implied_r=implied_r,current_ev=current_ev),
 order_cases=order_cases,platform=platform,relative_increment=relative_increment,exit_sensitivity=exit_sensitivity,
 required=required,sensitivity=sensitivity,recognition=recognition,
 validation=validation,
 price_to_old_bear=px/old['relative']['bear']['prices'][0],
 other_revenue_annualized_q3=sum(old['actual']['q3_'+k+'_revenue'] for k in ['installation','service','electricity'])*4,
 gw_at_full_increment=(full22_rev-OTHER_REVENUE)/ASP,
 old_forecast_sum_2027_2030=sum(x['revenue'] for x in old['dcf']['base']['rows'] if isinstance(x['year'],int) and x['year']<=2030),
 old_forecast_total=sum(x['revenue'] for x in old['dcf']['base']['rows'] if isinstance(x['year'],int)))
(OUT/'results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
for n,c in order_cases.items():
 with (OUT/f'{n}_cashflows.csv').open('w') as f:
  w=csv.DictWriter(f,fieldnames=list(c['rows'][0]));w.writeheader();w.writerows(c['rows'])
with (OUT/'weekly_returns.csv').open('w') as f:
 w=csv.writer(f);w.writerow(['ISO year','ISO week','BE','SPY','XLI','ICLN'])
 for k in sorted(set.intersection(*(set(x) for x in series.values()))):w.writerow([*k,*[series[s][k] for s in ['BE','SPY','XLI','ICLN']]])
print(json.dumps({k:result[k] for k in ['quote','validation','current_diagnostic','platform','required','recognition']},ensure_ascii=False,indent=2))
for k,c in order_cases.items():print(k,'NPV',c['npv'],'increment',c['increment_price'],'total',c['total_price'],'terminalshare',c['total_tv_share'])
