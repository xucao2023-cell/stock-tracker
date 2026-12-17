"""Reproduce the explicitly requested partial operating-reference publication.
Pure standard library. Financial amounts USD bn, model shares bn; common-share prices.
"""
from pathlib import Path
import argparse,copy,csv,json,math

def calc(s,nwc_ratio,net_cash,shares,r=.11):
    prev=133.188;rows=[];tax=.155;g=s['g'];roic=s['roic']
    for i,rev in enumerate(s['revenue']):
        nopat=(rev*s['gm'][i]-s['opex'][i])*(1-tax);dnwc=(rev-prev)*nwc_ratio
        fcff=nopat+s['da'][i]-s['capex'][i]-dnwc
        rows.append(dict(year=2027+i,revenue=rev,gm=s['gm'][i],opex=s['opex'][i],nopat=nopat,
           da=s['da'][i],capex=s['capex'][i],dnwc=dnwc,fcff=fcff,discountFactor=1/(1+r)**(i+1),pv=fcff/(1+r)**(i+1)))
        prev=rev
    k=(1+g)*(1-g/roic)/(r-g);tv=rows[-1]['nopat']*k;pvtv=tv/(1+r)**10;pv=sum(x['pv'] for x in rows)
    return dict(rows=rows,wacc=r,g=g,roic=roic,terminalNOPAT=rows[-1]['nopat'],terminalMultiple=k,
       terminalValue=tv,pvExplicit=pv,pvTerminal=pvtv,terminalShare=pvtv/(pv+pvtv),netCash=net_cash,
       modelSharesBillion=shares,equity=pv+pvtv+net_cash,usdPerShare=(pv+pvtv+net_cash)/shares)

def build(reference,impact,fx):
    nwc=reference['nwcRatio'];net=reference['capitalBridge']['netCash'];shares=reference['sharesBillion']
    s=impact['changedOperatingAssumptions'];run=lambda ss,r=.11:calc(ss,nwc,net,shares,r)
    cases={'base':run(s),'H_low':run(s,.12),'H_high':run(s,.10),
           'Z_low':run(reference['scenarios']['Bear']),'Z_high':run(reference['scenarios']['Bull'])}
    usd={'base':cases['base']['usdPerShare'],'low1':cases['H_low']['usdPerShare'],'high1':cases['H_high']['usdPerShare'],
       'low2':cases['Z_low']['usdPerShare'],'high2':cases['Z_high']['usdPerShare']}
    assert abs(usd['base']-809.964743576089)<1e-9
    assert abs(usd['low2']-reference['usdPerShare']['low2'])<1e-9 and abs(usd['high2']-reference['usdPerShare']['high2'])<1e-9
    eur={k:round(v/fx['rate'],2) for k,v in usd.items()}
    assert eur['low2']<eur['low1']<eur['base']<eur['high1']<eur['high2']
    return {'publicationDate':'2026-12-18','scope':'User-requested publication of partial operating-reference update, not a fully rolled current-date fair-value valuation.',
      'units':'USD billions / billion model diluted shares; USD and EUR per NASDAQ ordinary common share; no ADS',
      'referenceVintage':'2026-11-19','baseOperatingUpdateDate':'2026-12-18','ZOperatingVintage':'2026-11-19',
      'cashShareDiscountTimingVintage':'Original model unchanged; not rolled to December18',
      'cases':cases,'usdPerShare':usd,'eurPerShare':eur,'valuationFx':fx,
      'HDefinition':'Updated base operating path at12% and10% USD WACC; center11%. Not a statistical interval.',
      'ZDefinition':'Retain old November19 Bear/Bull USD operating scenarios,11%WACC and scenario g/ROIC; convert with new FX only. Not rebuilt from the new earnings.',
      'baseOperatingAssumptions':s,'taxRate':.155,'nwcRatio':nwc,'capitalBridge':reference['capitalBridge'],'modelSharesBillion':shares,
      'updatedFY2027Projections':{'revenueUSDBillion':s['revenue'][0],'grossMargin':s['gm'][0],'opexUSDBillion':s['opex'][0],'netCapexUSDBillion':s['capex'][0],
         'classification':'Own flat-Q2 Q3/Q4 assumptions and incremental expense/capex controls; not company full-year guidance'},
      'deltaUSD':usd['base']-reference['usdPerShare']['base'],
      'euroBridge':{'previousPublishedEUR':reference['eurPerShare']['base'],'previousUnroundedEUR':reference['usdPerShare']['base']/reference['valuationFx']['rate'],
         'FXOnlyDeltaEUR':reference['usdPerShare']['base']/fx['rate']-reference['usdPerShare']['base']/reference['valuationFx']['rate'],
         'operatingDeltaAtNewFxEUR':(usd['base']-reference['usdPerShare']['base'])/fx['rate'],'newUnroundedEUR':usd['base']/fx['rate']},
      'confidence':'Low to medium; incomplete tax/deposit/cash-flow timing and actual buyback-share roll, bottom-up beta and historical market anchors',
      'fullChecklistPassed':False,'fullValuationDateRollComplete':False,'actualBuybacksReflectedInModel':False}

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--reference',type=Path,required=True);p.add_argument('--impact',type=Path,required=True);p.add_argument('--fx',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--csv',type=Path)
    a=p.parse_args();m=build(json.loads(a.reference.read_text()),json.loads(a.impact.read_text()),json.loads(a.fx.read_text()));a.output.write_text(json.dumps(m,ensure_ascii=False,indent=2)+'\n')
    if a.csv:
        with a.csv.open('w',newline='') as f:
            w=csv.DictWriter(f,fieldnames=['case']+list(m['cases']['base']['rows'][0]));w.writeheader()
            for k,case in m['cases'].items():
                for row in case['rows']:w.writerow({'case':k,**row})
    print(json.dumps({'USD':m['usdPerShare'],'EUR':m['eurPerShare']},ensure_ascii=False))
