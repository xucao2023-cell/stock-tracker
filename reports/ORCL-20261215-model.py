"""ORCL FY27 Q2 earnings update, 2026-12-15. USD bn, shares bn, USD/share.

New 8-K financial tables, not yet a new 10-Q. Keep old results immutable.
Cash / borrowings reset to Nov30; the November issuance is NOT added again.
Finance lease balance / NCI / non-operating investments remain provisional Q1 carryovers.
"""
from pathlib import Path
import json,datetime as dt,statistics,copy
import numpy as np
from scipy.optimize import brentq

ROOT=Path(__file__).resolve().parents[1]
SRC=ROOT/'source/revaluation_20261215'
OUT=ROOT/'extracted/revaluation_20261215';OUT.mkdir(exist_ok=True)
OLD=json.loads((ROOT/'extracted/revaluation_20261204/results.json').read_text())
DATE=dt.date(2026,12,15);BS=dt.date(2026,11,30)
nas=json.loads((SRC/'quote_nasdaq.json').read_text())['data']
PRICE=float(nas['primaryData']['lastSalePrice'].replace('$','').replace(',',''))
QUOTE_TIME=nas['primaryData']['lastTradeTimestamp'];QUOTE_SESSION=nas['marketStatus']
RF=.05 # Dec4 cache valid; latest 4.859%, delta -14.1bp, no 25bp trigger
LIVE_RF=json.loads((SRC/'tnx.json').read_text())['chart']['result'][0]['meta']['regularMarketPrice']/100
ERP=.0492;TAX=.20;KD=OLD['kd'];KP=.065;SBC=.05
SHARES=OLD['post_shares'] # Sep7 cover + actual Nov4 issue; ending share count not in earnings tables
SBC_SHARES_GUIDE=3.15 # Q3 diluted weighted-average company guide, alternative denominator only
DEBT=9.924+124.927;CASH=33.884+.854
LEASE,PREF,NCI,NONOP=OLD['finance_lease'],OLD['preferred'],OLD['nci'],OLD['nonop']
BRIDGE=DEBT+LEASE-CASH+PREF+NCI-NONOP
H1=dict(revenue=41.434,ocf=29.510,capex=59.324,sbc=2.267,interest=2.959,
        net=9.718,common=9.555,prepayments=11.867)
Q1=dict(revenue=19.345,ocf=23.103,capex=28.499,sbc=1.127,interest=1.428,lease=1.539)
Q2=dict(revenue=22.089,cloud=14.328,oci=10.037,apps=4.291,software=5.637,hardware=.723,services=1.401,
        ebit=7.430,interest=1.531,nonop=.338,tax=1.279,net=4.958,common=4.877,pref_div=.081,
        sbc=1.140,ocf=6.407,capex=30.825,prepayments=.504)
H1['fcf']=H1['ocf']-H1['capex'];Q2['fcf']=Q2['ocf']-Q2['capex']
REV27,REV28,EPS27,EPS28,CONS_FCF=90.61,131.75,8.16,11.,-34.49
H2_GUIDE=-5.;FCF27=H1['fcf']+H2_GUIDE
R=[REV27,REV28]+[x['revenue']for x in OLD['dcf']['rows'][2:]]
FCF=[FCF27]+[x['reported_fcf']for x in OLD['dcf']['rows'][1:]]
INTEREST=[7.]+OLD['interest_path'][1:] # new FY27 official midpoint, later years unchanged self forecasts
LEASE_RATE=[.06,.05,.04,.03,.02,.015,.01,.01,.01,.01]
Q2_LEASE_PROXY=Q2['revenue']*LEASE_RATE[0] # NOT a disclosed new-finance-lease amount
H1_LEASE_PROXY=Q1['lease']+Q2_LEASE_PROXY
H1_FCFF=H1['fcf']-H1['sbc']+H1['interest']*(1-TAX)-H1_LEASE_PROXY
Q1_FCFF=-5.396-Q1['sbc']+Q1['interest']*(1-TAX)-Q1['lease']

def returns(ticker):
    j=json.loads((SRC/f'prices_{ticker}.json').read_text())['chart']['result'][0]
    vals=j['indicators']['adjclose'][0]['adjclose']
    x={dt.datetime.fromtimestamp(t,dt.timezone.utc).date():v for t,v in zip(j['timestamp'],vals)
       if v and dt.datetime.fromtimestamp(t,dt.timezone.utc).date()<dt.date(2026,12,14)}
    ks=sorted(x);return {b:x[b]/x[a]-1 for a,b in zip(ks,ks[1:])}
a=returns('ORCL');BETAS={}
for ticker in ['SPY','IGV']:
    b=returns(ticker);ks=sorted(a.keys()&b.keys());x=[a[k]for k in ks];y=[b[k]for k in ks]
    BETAS[ticker]=dict(beta=statistics.covariance(x,y)/statistics.variance(y),r2=statistics.correlation(x,y)**2,
                      n=len(ks),first=str(ks[0]),last=str(ks[-1]))
KE=RF+BETAS['SPY']['beta']*ERP
def capital_cost(debt=DEBT,price=PRICE,shares=SHARES,ke=KE,kd=KD):
    e=price*shares;d=debt+LEASE;v=e+d+PREF
    return (e*ke+d*kd*(1-TAX)+PREF*KP)/v,dict(equity=e/v,debt=d/v,preferred=PREF/v)
WACC,WEIGHTS=capital_cost()

def relative(eps=EPS28,rev=REV28,ke=KE,date=DATE,sbc=SBC,shares=SHARES,published=False):
    h=(dt.date(2028,5,31)-date).days/365.25
    numerator_shares=shares if published else OLD['shares']
    profit=eps*numerator_shares;cost=rev*sbc*(1-TAX);owner=(profit-cost)/shares
    values={k:dict(eps=owner,multiple=m,future=owner*m,present=owner*m/(1+ke)**h,
                   upside=owner*m/(1+ke)**h/PRICE-1)
            for k,m in [('bear',17.3),('base',24),('bull',34.7)]}
    return dict(adjusted_profit=profit,sbc_after_tax=cost,owner_profit=profit-cost,owner_eps=owner,
                h=h,values=values,band=[owner*m/(1+ke)**h for m in [23,25]])
REL=relative()
REL_PUBLISHED=relative(published=True,shares=SBC_SHARES_GUIDE)

def dcf(revs=R,fcf=FCF,interest=INTEREST,bs=BS,date=DATE,r=WACC,ke=KE,bridge=BRIDGE,
        shares=SHARES,incurred_fcff=H1_FCFF,g=.03,roic=.15,margin=.33,sbc=SBC,
        overlay=0.,fund_date=None,dividend_total=0.,extra_bridge=0.,vendor=0.):
    rows=[]
    # Actual incurred SBC is held fixed if whole-year forecast SBC is sensitized.
    for i,(rev,raw)in enumerate(zip(revs,fcf)):
        fy=2027+i;t=(dt.date(fy,5,31)-bs).days/365.25
        cost=rev*sbc;ia=interest[i]*(1-TAX);lease=rev*LEASE_RATE[i]
        extra=vendor if i<4 else 0.
        full=raw-cost+ia-lease-extra
        rem=full-incurred_fcff if i==0 else full
        # Vendor stress amounts start AFTER the new valuation balance date.
        if i==0 and vendor: rem=full-incurred_fcff
        rows.append(dict(fy=fy,revenue=rev,reported_fcf=raw,sbc=cost,interest_aftertax=ia,
                         lease_investment=lease,extra_vendor=extra,full_fcff=full,
                         incurred_fcff=incurred_fcff if i==0 else 0.,remaining_fcff=rem,
                         t=t,pv=rem/(1+r)**t))
    nopat=revs[-1]*(1+g)*margin*(1-TAX);reinvest=nopat*g/roic;cf=nopat-reinvest
    tv=cf/(r-g);pvt=tv/(1+r)**rows[-1]['t'];pve=sum(x['pv']for x in rows);ev=pve+pvt
    roll_t=(date-bs).days/365.25;roll=(1+ke)**roll_t
    fin_t=(date-fund_date).days/365.25 if fund_date else 0.
    eq_pre=(ev-bridge-extra_bridge)*roll-dividend_total
    equity=eq_pre+overlay*(1+ke)**fin_t
    return dict(price=equity/shares,rows=rows,ev=ev,pv_explicit=pve,pv_terminal=pvt,tv_share=pvt/ev,
                terminal_nopat=nopat,terminal_reinvestment=reinvest,terminal_fcff=cf,terminal_value=tv,
                r=r,g=g,roic=roic,margin=margin,bridge=bridge+extra_bridge,shares=shares,
                bs=str(bs),date=str(date),roll=roll,roll_t=roll_t,equity_pre=eq_pre,equity=equity,
                overlay=overlay,fin_t=fin_t)
BASE=dcf()
BEAR=dcf(revs=[REV27,REV28]+[x*.8 for x in R[2:]],fcf=[-40,-20,10,20,30,35,40,43,45,47],margin=.29,roic=.12)
BULL=dcf(fcf=[-30,0,40,55,65,72,77,82,86,89],margin=.35,roic=.18)
RG=[WACC-.02,WACC-.01,WACC,WACC+.01,WACC+.02];GG=[.02,.025,.03,.035,.04]
SENS=[[dcf(r=r,g=g)['price']for g in GG]for r in RG]
IMPLIED_R=brentq(lambda r:dcf(r=r)['price']-PRICE,.055,.25)
# With this forecast, price may lie outside the g-only range; keep existence explicit.
try:IMPLIED_G=brentq(lambda g:dcf(g=g)['price']-PRICE,-.20,WACC-.002)
except ValueError:IMPLIED_G=None

old_params=dict(revs=[x['revenue']for x in OLD['dcf']['rows']],
                fcf=[x['reported_fcf']for x in OLD['dcf']['rows']],interest=OLD['interest_path'],
                bs=dt.date(2026,8,31),date=dt.date(2026,12,4),r=OLD['wacc'],ke=OLD['ke'],
                bridge=OLD['bridge'],shares=OLD['post_shares'],incurred_fcff=Q1_FCFF,
                overlay=OLD['financing_increment'],fund_date=dt.date(2026,11,4),
                dividend_total=.5*OLD['shares'])
replay=dcf(**old_params);assert abs(replay['price']-OLD['dcf']['price'])<1e-8
wf=[dict(step='12月4日旧模型精确重放',price=replay['price'])]
v=copy.deepcopy(old_params);v['date']=DATE
wf.append(dict(step='只推进日期，保持旧财务输入',price=dcf(**v)['price']))
interim_wacc,_=capital_cost(debt=OLD['post_debt'])
v.update(ke=KE,r=interim_wacc)
wf.append(dict(step='更新周Beta和最新报价资本权重；rf、ERP、Kd方法不变',price=dcf(**v)['price']))
v.update(revs=R,fcf=FCF,interest=INTEREST)
wf.append(dict(step='更新全年FCF、营收共识及FY27官方利息指引',price=dcf(**v)['price']))
v.update(bs=BS,bridge=BRIDGE,incurred_fcff=H1_FCFF,overlay=0.,fund_date=None,dividend_total=0.)
wf.append(dict(step='以11月底现金/借款及已发生H1现金流重置；融资不再叠加',price=dcf(**v)['price']))
v['r']=WACC
wf.append(dict(step='用最新披露借款更新资本权重',price=dcf(**v)['price']))
assert abs(wf[-1]['price']-BASE['price'])<1e-8
rw=[dict(step='12月4日旧盈利参照',price=OLD['relative']['values']['base']['present'])]
rp=dict(eps=11.06,rev=131.82,ke=OLD['ke'],date=DATE)
rw.append(dict(step='只推进日期',price=relative(**rp)['values']['base']['present']))
rp['ke']=KE;rw.append(dict(step='更新Ke',price=relative(**rp)['values']['base']['present']))
rp.update(eps=EPS28,rev=REV28);rw.append(dict(step='更新财务一致预期；同一保守股数口径',price=relative(**rp)['values']['base']['present']))
assert abs(rw[-1]['price']-REL['values']['base']['present'])<1e-8

validation=dict(q2_revenue_sum=sum([Q2[k]for k in ['cloud','software','hardware','services']]),
                q2_net=Q2['ebit']-Q2['interest']+Q2['nonop']-Q2['tax'],
                q2_common=Q2['net']-Q2['pref_div'],q2_eps=Q2['common']/3.092,
                h1_revenue_sum=Q1['revenue']+Q2['revenue'],
                h1_ocf_sum=Q1['ocf']+Q2['ocf'],h1_capex_sum=Q1['capex']+Q2['capex'],
                h1_sbc_sum=Q1['sbc']+Q2['sbc'],h1_interest_sum=Q1['interest']+Q2['interest'],
                balance_assets=56.852+282.734,balance_liab_equity=58.902+198.971+81.713,
                h1_financing_sum=sum([29.786,.059,-3.171,0,4.009,9.951,-4.645,-.320]),
                cash_total_change=29.510-59.876+35.669-.136,
                h1_revenue_component_rounding=sum([25.936,11.187,1.496,2.815])-41.434,
                h1_common_rounding=(4.679+Q2['common'])-H1['common'],
                q2_net_cash_outlay=30.825-4.839-.504+.011,
                h1_net_cash_outlay=59.324-4.009-11.867+.011,
                old_replay_error=replay['price']-OLD['dcf']['price'])
assert abs(validation['q2_revenue_sum']-Q2['revenue'])<1e-8
assert abs(validation['q2_net']-Q2['net'])<1e-8
assert abs(validation['q2_common']-Q2['common'])<1e-8
assert abs(validation['balance_assets']-339.586)<1e-8
assert abs(validation['balance_liab_equity']-339.586)<1e-8
assert abs(validation['h1_financing_sum']-35.669)<1e-8
assert abs(validation['cash_total_change']-5.167)<1e-8
assert np.all(np.diff(np.array(SENS),axis=0)<0)and np.all(np.diff(np.array(SENS),axis=1)>0)
for key in ['h1_revenue_sum','h1_ocf_sum','h1_capex_sum','h1_sbc_sum','h1_interest_sum']:
    target=H1[dict(h1_revenue_sum='revenue',h1_ocf_sum='ocf',h1_capex_sum='capex',h1_sbc_sum='sbc',h1_interest_sum='interest')[key]]
    assert abs(validation[key]-target)<1e-8

out=dict(date=str(DATE),balance_date=str(BS),units='USD bn; shares bn; USD/share',
         price=PRICE,quote_time=QUOTE_TIME,quote_session=QUOTE_SESSION,regular_close_yahoo=98.60,
         rf=RF,live_rf=LIVE_RF,erp=ERP,betas=BETAS,ke=KE,kd=KD,kp=KP,tax=TAX,wacc=WACC,capital_weights=WEIGHTS,
         shares=SHARES,shares_guide=SBC_SHARES_GUIDE,shares_note='proforma cover plus actual Nov4 issue; no new ending count in 8-K tables',
         debt=DEBT,cash=CASH,finance_lease=LEASE,preferred=PREF,nci=NCI,nonop=NONOP,bridge=BRIDGE,
         stale_bridge_items=['finance lease balance','preferred book value','NCI','non-operating investment book proxy'],
         q1=Q1,q2=Q2,h1=H1,h1_lease_proxy=H1_LEASE_PROXY,q2_lease_proxy=Q2_LEASE_PROXY,h1_economic_fcff=H1_FCFF,
         fy27_revenue_consensus=REV27,fy28_revenue_consensus=REV28,fy28_eps_consensus=EPS28,fy27_consensus_fcf=CONS_FCF,
         fy27_guide_implied_fcf=FCF27,h2_guide=H2_GUIDE,interest_path=INTEREST,
         relative=REL,relative_published_eps=REL_PUBLISHED,dcf=BASE,dcf_bear=BEAR,dcf_bull=BULL,
         r_grid=RG,g_grid=GG,sensitivity=SENS,implied_wacc=IMPLIED_R,implied_g=IMPLIED_G,
         waterfall=wf,relative_waterfall=rw,history=OLD['history'],validation=validation,
         sbc_sensitivity={str(s):dict(dcf=dcf(sbc=s)['price'],relative=relative(sbc=s)['values']['base']['present'])for s in [.04,.05,.06,.07]},
         vendor_sensitivity={str(x):dcf(vendor=x)['price']for x in [0,5,10,15]},
         extra_claim_sensitivity={str(x):dcf(extra_bridge=x)['price']for x in [0,5,10]},
         ending_shares_sensitivity={str(s):dcf(shares=s)['price']for s in [SHARES,3.15,3.20]},
         h2_fcf_sensitivity={str(x):dcf(fcf=[H1['fcf']+x]+FCF[1:])['price']for x in [-15,-10,-5,0]},
         lease_proxy_sensitivity={str(scale):dcf(incurred_fcff=H1['fcf']-H1['sbc']+H1['interest']*.8-(Q1['lease']+Q2_LEASE_PROXY*scale))['price']for scale in [.5,1,1.5]},
         roic_sensitivity={str(x):dcf(roic=x)['price']for x in [.10,.12,.15,.20]},
         relative_profit_sensitivity={str(x):REL['values']['base']['present']*(1-x)for x in [0,.10,.20]},
         changes=dict(relative=REL['values']['base']['present']/OLD['relative']['values']['base']['present']-1,
                      dcf=BASE['price']/OLD['dcf']['price']-1,
                      bear=BEAR['price']/OLD['dcf_bear']['price']-1),
         dcf_vs_relative_gap=1-BASE['price']/REL['values']['base']['present'],
         upside_dcf=BASE['price']/PRICE-1,upside_relative=REL['values']['base']['present']/PRICE-1,
         rpo=dict(total=638,old_total=664,qoq=638/664-1,new_oci_contracts=42,
                  next12_bucket_not_disclosed_in_new_release=True,do_not_reuse_old_percentages=True),
         supplier_facility=dict(committed=15.7,rate=.055,secured=True,draw_deadline='2029-03-29',amortization_years=5,
                                undrawn_balance_not_added_to_debt=True),
         liquidity=dict(working_capital=56.852-58.902,cash_change_vs_aug=CASH-OLD['cash'],
                        current_borrowings=9.924,restricted_cash=36.456-33.884,
                        h2_proxy_after_fcf_and_two_dividends=CASH+H2_GUIDE-SHARES))
capex_mid=92.5
old_ratio_ocf=REV27*.32*.8+REV27*.16+REV27*.05-7*.8-.01*(REV27-67.357)
out['capex_ocf_audit']=dict(capex_midpoint=capex_mid,remaining_capex_at_midpoint=capex_mid-H1['capex'],
                           implied_annual_ocf=capex_mid+FCF27,
                           implied_remaining_ocf=capex_mid-H1['capex']+H2_GUIDE,
                           old_ratio_operating_ocf_proxy=old_ratio_ocf,
                           residual_other_wc_or_operating_assumption_difference=capex_mid+FCF27-old_ratio_ocf,
                           two_q2_ocf=Q2['ocf']*2,fy27_vs_old_fcf_difference=FCF27-OLD['dcf']['rows'][0]['reported_fcf'])
(OUT/'results.json').write_text(json.dumps(out,ensure_ascii=False,indent=2))
print(json.dumps({k:out[k]for k in ['price','quote_time','ke','wacc','bridge','fy27_guide_implied_fcf','h1_economic_fcff','implied_wacc','implied_g','changes','dcf_vs_relative_gap']},indent=2))
for k in ['relative','relative_published_eps']:print(k,out[k])
for k in ['dcf','dcf_bear','dcf_bull']:print(k,{a:out[k][a]for a in ['price','ev','pv_explicit','pv_terminal','tv_share']})
print('waterfall',wf)
