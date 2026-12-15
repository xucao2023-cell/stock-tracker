from pathlib import Path
import json,csv
from openpyxl import Workbook,load_workbook
from openpyxl.styles import Font,PatternFill

ROOT=Path(__file__).resolve().parents[1]
d=json.loads((ROOT/'extracted/revaluation_20261215/results.json').read_text())
old=json.loads((ROOT/'extracted/revaluation_20261204/results.json').read_text())
b=d['dcf'];rel=d['relative'];q=d['q2'];h=d['h1'];a=d['capex_ocf_audit']
f=lambda x,n=2:f'{x:,.{n}f}';p=lambda x:f'{x:.2%}'
money=lambda x:f(x*10)+'亿美元';px=lambda x:f(x)+'美元/股'
cfrows='\n'.join(f"|FY{x['fy']}|{money(x['revenue'])}|{money(x['reported_fcf'])}|{money(x['sbc'])}|{money(x['interest_aftertax'])}|{money(x['lease_investment'])}|{money(x['remaining_fcff'])}|{f(x['t'],3)}|{money(x['pv'])}|"for x in b['rows'])
wf='\n'.join(f"|{x['step']}|{px(x['price'])}|"for x in d['waterfall'])
rw='\n'.join(f"|{x['step']}|{px(x['price'])}|"for x in d['relative_waterfall'])
sens='\n'.join('|'+p(r)+'|'+'|'.join(px(x)for x in row)+'|'for r,row in zip(d['r_grid'],d['sensitivity']))
scen='\n'.join(f"|{label}|{f(x['eps'],6)}美元/股×{x['multiple']}倍|{px(x['present'])}|"for label,k in [('倍数压力','bear'),('基准','base'),('乐观倍数','bull')]for x in [rel['values'][k]])
hist='\n'.join(f"|FY{x['fy']}|{px(x['price'])}|{px(x['owner_eps'])}|{f(x['pe_owner'])}倍|"for x in d['history'])
vendor='；'.join(f"各期额外{money(float(k))}→{px(v)}"for k,v in d['vendor_sensitivity'].items())
impliedg=p(d['implied_g'])if d['implied_g']is not None else '给定搜索区间没有解'
report=f'''# 甲骨文ORCL：FY2027第二季度业绩后估值

> 估值日2026-12-15。先完整读取检查单v2.8。财报报告期截至2026-11-30；公司于美东12月14日发布8-K及财务附表、业绩演示。本次SEC提交快照尚未出现新10-Q，因此这是**业绩快报后条件估值**，不能称已核完新季度全部附注。
> 证券：NYSE普通股ORCL，美元/股，非ADS，无换汇。计算内部金额十亿美元、股数十亿股；正文金额标亿美元。行情采用Nasdaq **{px(d['price'])}**，成交时间 **{d['quote_time']}**，市场状态 **{d['quote_session']}**（盘外全球交易时段）；Yahoo常规收盘98.60美元/股、盘后19:59约99.95美元/股作为较早对照，未用其覆盖Nasdaq较新的报价。

## 结论与上次对照

|项目|12月4日|12月15日|变化|
|---|---|---|---|
|同一保守股数口径盈利带|171.43—186.33美元/股|{px(rel['band'][0])}—{px(rel['band'][1])}|中枢变动{p(d['changes']['relative'])}|
|盈利参考中枢|178.88美元/股|{px(rel['values']['base']['present'])}|仍是条件盈利参照|
|指引兑现现金流参照|113.59美元/股|{px(b['price'])}|{p(d['changes']['dcf'])}|
|经营压力DCF|44.60美元/股|{px(d['dcf_bear']['price'])}|{p(d['changes']['bear'])}|
|现金回报改善DCF|140.41美元/股|{px(d['dcf_bull']['price'])}|仍依赖更强现金流与回报率|

新一季强劲交付没有带来长期目标上调，FY2028盈利共识也未提高；公司最新现金流时间安排与旧全年负现金流预测非常接近，所以估值变化小。不是没有资本风险，也不是因为Q2现金流已转好。两套参照仍相差{p(d['dcf_vs_relative_gap'])}，不平均合成一个中枢；延续历史可比的盈利条件主锚，以现金流检验其支持程度。

## 一、新财报究竟改变了什么

|来源类别|本次核实|
|---|---|
|财报实际：增长|Q2收入220.89亿美元、同比38%；OCI收入100.37亿美元、同比146%；SaaS收入42.91亿美元、同比10%；GAAP EBIT74.30亿美元，普通股净利48.77亿美元|
|财报实际：盈利口径|GAAP稀释EPS1.58美元/股、non-GAAP 2.04美元/股；去年Q2含Ampere出售一次性投资收益，本期未出现该27亿美元旧收益。不能把媒体简写的获益错放到今年，也不能直接将剔除去年收益后的增长33%当报告EPS同比|
|财报实际：现金|Q2 OCF64.07亿美元、cash capex308.25亿美元、FCF负244.18亿美元；H1 OCF295.10亿美元、capex593.24亿美元、FCF负298.14亿美元|
|财报实际：账面资金|11月底现金338.84亿美元、短投8.54亿美元，合计347.38亿美元；流动借款99.24亿美元、非流动借款1,249.27亿美元，合计1,348.51亿美元|
|先行指标|RPO从6,640亿美元降至6,380亿美元，环比{p(d['rpo']['qoq'])}；公司披露与Google、Meta等新签OCI合同420亿美元；Abilene GW级园区交付完成|
|正式近期指引|Q3收入美元同比增长36%—40%、云75%—81%，non-GAAP EPS2.03—2.11美元/股；FY2027收入超过900亿美元、non-GAAP EPS超过8.10美元/股，未上调|
|正式现金安排|FY2027 gross capex900—950亿美元，净现金资本支出约700亿美元；FY2027下半年报表FCF约负50亿美元；FY2028下半年转正、FY2029超过300亿美元FCF、FY2030收入至少2,250亿美元目标重申|
|财务一致预期|FY2027收入906.10亿美元、调整后EPS8.16美元/股、FCF负344.90亿美元；FY2028收入1,317.50亿美元、调整后EPS11.00美元/股；S&P Global经StockAnalysis，12月14日更新、15日抓取。FY2027年度表37家，FY2028人数未公开；不能保证所有机构都已消化盘后财报|
|自建假设|SBC率5%、税率20%、FY2028全年负51.814亿美元FCF、FY2029收入1,850亿美元、FY2030之后收入及FCF路径；终值与倍数保持旧方法|

经营利润/GAAP净利与报表FCF分开。non-GAAP调节剔除了SBC、无形摊销、重组等；本次扣SBC，但其余加回没有全部恢复成持续经济成本，因此盈利代理不叫GAAP EPS或股东可自由分配现金。

## 二、现金流巨亏为何没有再次压低全年估值

Q1报表FCF负53.96亿美元；Q2负244.18亿美元；H1合计负298.14亿美元。加上下半年公司预计负50亿美元：

**FY2027全年隐含报表FCF=负298.14亿美元−50亿美元=负348.14亿美元。**

旧模型全年为负346.80亿美元，新路径仅多流出{money(abs(a['fy27_vs_old_fcf_difference']))}。新表显示支出前置；把整季244.18亿美元当成旧模型之外新增损失，会重复扣减。FY2027最新聚合共识负344.90亿美元略好于公司时间安排隐含值，本次采用后者负348.14亿美元。

但下半年改善仍需兑现：以capex指引中点{money(a['capex_midpoint'])}，H2尚需capex={money(a['capex_midpoint'])}−593.24亿美元={money(a['remaining_capex_at_midpoint'])}。要同时实现H2 FCF负50亿美元，H2 OCF需约{money(a['implied_remaining_ocf'])}。这高于把本季OCF简单重复两次所得{money(a['two_q2_ocf'])}，公司需要经营收款、客户预付及其他营运资金时点共同支持，而不是已实现改善。

现金流质量：Q2新增客户预付流入仅5.04亿美元，H1为118.67亿美元；不得默认再现Q1的大额预付。保持旧审计代理（GAAP EBIT率32%、D&A/收入16%、SBC5%、税20%、增量NWC为收入增量1%），全年经营OCF代理为{money(a['old_ratio_operating_ocf_proxy'])}；capex中点与FCF目标要求全年OCF {money(a['implied_annual_ocf'])}，两者残差约{money(a['residual_other_wc_or_operating_assumption_difference'])}。残差可能来自预付款、其他营运资金、利润/折旧假设偏差，**不是公司明确给出的预付款预测**，也未再次从FCF扣除；这一审计说明当前FCF不是稳态现金收益。

## 三、供应商融资：新证据与边界

公司披露过渡期约2,200亿美元示例设备投入，通过供应商融资250亿美元、客户自带硬件450亿美元、客户预付款400亿美元递延/降低约1,100亿美元前期现金需求，另有约900亿美元其他经营现金及200亿美元已完成资本市场融资。该图为示例资金安排，不是项目NPV测算，也不能将其全部加进股东价值。

演示第18页给出一个**157亿美元承诺延迟提款贷款**示例，可分阶段提款至2029-03-29，固定5.5%、五年摊还，以所融资设备设第一顺位担保。这是有抵押且需还本的资金，不是免费资本；未提款承诺不等于已发生157亿美元债务，不能整笔提前扣除；也不能拿5.5%替换全部无抵押债务成本。

净现金资本支出与gross capex区分：Q2 gross 308.25亿美元，减短期设备融资净流入48.39亿美元、客户预付5.04亿美元，再计供应商融资净还本0.11亿美元，得到净现金支出254.93亿美元。**资本开支融资改变付款来源，并不令设备经济投资消失。** 客户预付已在OCF，公司gross capex已在报表FCF，不能重复扣同一笔；贷款筹款/本金是融资现金流。新增融资租赁非现金设备另作经济投资扣除。

新披露提高资金安排可追溯程度，但合同级设备所有权、最低使用量、客户担保、解约赔偿以及贷款期末余额尚不完整。250亿美元供应商融资、400亿美元预付和450亿美元客户硬件是不同性质，不将它们全称作无偿降低资本开支；“当前约定超过1,100亿美元”的另一表述可能覆盖更长期间，也不再相加一次。

## 四、行业、先行指标和股数

行业判断：数据库/软件订阅较稳定，OCI有重资本建设及客户信用周期。合并估值只计一次，缺乏分部独立经济资本与成本分摊，无法可靠SOTP。FY2028用作低置信的规模爬坡盈利代理；十年DCF覆盖建设与更新阶段，没有把当期高增长永久化，也没有足够历史周期可称已验证正常化盈利。

最新RPO总额已更新至6,380亿美元，但新8-K未给新的确认期限分桶，也未提供从期初到期末完整调节。**不把旧13%/37%/34%比例乘新余额当成新披露期限。** 新签OCI合同420亿美元也不自动等于同口径RPO全部新增；合同定义、期间确认、汇率、客户硬件安排等尚缺调节，所以不能将RPO下降直接定性为260亿美元合同取消，亦不能仅说已全部转为收入而忽略缺口。

股数：业绩表Q2稀释加权股数30.92亿股，为期间平均；公司明确Q3 EPS指引按31.50亿股、FY2027按31亿股，包含Q1 ATM和Q2发行。它们不是11月底期末股数。本次DCF基数暂沿用9月7日封面30.23736亿股+实际11月4日新增0.862069亿股={f(d['shares']*10,6)}亿股，属于可比代理，不声称已披露12月期末股数；另给31.5/32亿股敏感性。SBC作为经济成本扣除，不再把所有未来RSU机械叠加一次；优先股作为独立索取权，未同时计全部转股股数。

## 五、折现率

美元rf仍用检查单12月4日5.000%。本次^TNX最新4.859%，变动−14.1bp，缓存未过一个月且未达25bp，不刷新。ERP仍为12月1日市场隐含4.62%+原方法0.30个百分点判断余量=4.92%；同市场同月份保持一致，无规模/流动性附加。

本次重算三年完整周收益，剔除12月14日未完成周；共同样本{d['betas']['SPY']['n']}个，{d['betas']['SPY']['first']}至{d['betas']['SPY']['last']}。SPY beta={f(d['betas']['SPY']['beta'],6)}、R²={f(d['betas']['SPY']['r2'],3)}；IGV行业beta={f(d['betas']['IGV']['beta'],6)}、R²={f(d['betas']['IGV']['r2'],3)}。行业beta只诊断，市场beta进入CAPM；当前经营杠杆/资本结构可能与历史样本不同，敏感性覆盖此局限。

Ke=5.000%+{f(d['betas']['SPY']['beta'],6)}×4.92%=**{p(d['ke'])}**。

E=本次{px(d['price'])}×{f(d['shares']*10,6)}亿股；D=最新借款1,348.51亿美元+暂沿用融资租赁91.85亿美元；P=49.54亿美元。E/D/P权重={p(d['capital_weights']['equity'])}/{p(d['capital_weights']['debt'])}/{p(d['capital_weights']['preferred'])}。

WACC=E/V×Ke+D/V×7.7675%×80%+P/V×6.5%=**{p(d['wacc'])}**，上次11.46%。7.7675%仍为11月新无抵押债券接近平价票息代理，未取得全曲线最新现券收益率；5.5%有抵押供应商贷款独立披露，不代表旧债全数重定价。

## 六、盈利估值：可比口径与发布EPS口径并列

延续前版保守比较法：调整后利润代理=11.00美元/股×30.23736亿股={money(rel['adjusted_profit'])}；税后SBC=1,317.50亿美元×5%×80%={money(rel['sbc_after_tax'])}；盈利代理EPS=({money(rel['adjusted_profit'])}−{money(rel['sbc_after_tax'])})÷{f(d['shares']*10,6)}亿股=**{f(rel['owner_eps'],6)}美元/股**。

这一路径有重复摊薄共识的可能，**只用于与旧值保持口径可比**，不称已验证真实盈利。新指引确认当期公司EPS包含已完成融资；FY2028聚合预测各家的股数分母仍未公开。

历史同口径年末点：

|财年|年末价格|扣SBC后EPS|PE|
|---|---|---|---|
{hist}

核心23—25倍、基准24倍沿用；低于FY2023/24约26倍，压力17.3倍近FY2022低点，乐观34.7倍近FY2025观察。仅五个年末点，不是十年逐日分位，也未完成充分最新同行横截面；软件向重资本OCI迁移使历史倍数适用性更弱，倍数保持并不等于风险消失。

距2028-05-31为{f(rel['h'],6)}年：**{f(rel['owner_eps'],6)}美元/股×24÷(1+{p(d['ke'])})^{f(rel['h'],6)}={px(rel['values']['base']['present'])}**。23—25倍带为{px(rel['band'][0])}—{px(rel['band'][1])}。

|情景|盈利×倍数|每股现值|
|---|---|---|
{scen}

不额外摊薄发布EPS的另一口径：使用公司Q3股数指引31.5亿股，仅作为FY2028每股SBC分母假设，EPS=11.00−52.70亿美元÷31.5亿股={f(d['relative_published_eps']['owner_eps'],6)}美元/股；24倍折现={px(d['relative_published_eps']['values']['base']['present'])}、23—25倍带{px(d['relative_published_eps']['band'][0])}—{px(d['relative_published_eps']['band'][1])}。31.5亿股不是公司FY2028正式股数指引；这一项不悄悄替换旧主锚。若盈利代理低于共识10%/20%，同24倍现值分别{px(d['relative_profit_sensitivity']['0.1'])}/{px(d['relative_profit_sensitivity']['0.2'])}，为假设敏感性，非已确认下修。

## 七、逐年经济现金流与折现

报表FCF为OCF−cash capex，已在利息后、普通股分红前，含预付款及营运资金变化。转为：

**经济FCFF=报表FCF−SBC+税后利息−新增融资租赁设备−额外未计入设备投资。** 从现金流中扣SBC，避免将股权薪酬当免费；从GAAP EBIT起算则不应再扣一次。经营租金留在利润/FCF中，不另扣全额经营租赁负债。

FY2027报表FCF采用H1实绩+H2公司指引，利息采用公司全年69—71亿美元中点70亿美元；FY2028及之后报表FCF/利息沿用旧自建路径。FY2029采用300亿美元目标下限，FY2030收入采用2,250亿美元目标下限；此后收入增长10%/7%/6%/5%/4%/3%，FCF逐年如表，均为自建。税率20%在公司non-GAAP税率指引20%—22%范围低端。

新增融资租赁/收入沿用6%/5%/4%/3%/2%/1.5%/随后1%。Q2新融资租赁资产未在快报披露，暂以Q2收入×6%=**{money(d['q2_lease_proxy'])}**代理；H1=Q1实绩15.39亿美元+Q2代理={money(d['h1_lease_proxy'])}，属于低置信。本次没有把设备贷款筹款当减少投资；gross capex已计入的设备不重复追加。额外未计入投资基准为0，保留敏感性与上估风险。

H1已发生经济FCFF=负298.14亿美元−22.67亿美元+29.59亿美元×80%−{money(d['h1_lease_proxy'])}=**{money(d['h1_economic_fcff'])}**。

FY2027全年经济FCFF=负348.14亿美元−45.305亿美元+56亿美元−54.366亿美元=负391.811亿美元；只计11月底之后：负391.811亿美元−({money(d['h1_economic_fcff'])})=**{money(b['rows'][0]['remaining_fcff'])}**。

每年末折现，PV=待折现FCFF÷(1+{p(d['wacc'])})^t：

|年度|收入|全年报表FCF|SBC|税后利息|融资租赁投资|待折现FCFF|距11月底年数|现值|
|---|---|---|---|---|---|---|---|---|
{cfrows}

首行报表FCF为全年数，待折现FCFF只包含H2，不能跨口径直接相减。FY2029例：300亿美元−92.50亿美元+65.814亿美元−74亿美元=199.314亿美元；因此未将300亿美元目标直接当作经济FCFF。

## 八、终值、股权桥接及每股结果

十年显性期覆盖建设高峰及回报爬坡。终值g3%、增量ROIC15%、GAAP EBIT率33%、税20%沿用：33%包含SBC且低于公司40%non-GAAP目标；15%为自建经济回报，非公司1GW示例将折旧加回的28% ROI，亦未验证设备更新后的长期回报。

终值NOPAT=3,157.3644102亿美元×1.03×33%×80%={money(b['terminal_nopat'])}；再投资=NOPAT×3%÷15%={money(b['terminal_reinvestment'])}；下一年FCFF={money(b['terminal_fcff'])}。

终值={money(b['terminal_fcff'])}÷({p(d['wacc'])}−3%)={money(b['terminal_value'])}；终值现值=该数÷(1+{p(d['wacc'])})^9.500342={money(b['pv_terminal'])}。

经营EV=显性期现值{money(b['pv_explicit'])}+终值现值{money(b['pv_terminal'])}=**{money(b['ev'])}**。终值占比**{p(b['tv_share'])}**；经营压力情景{p(d['dcf_bear']['tv_share'])}>70%，只作尾部参照，不当精确底价。

11月底股权净扣减=最新借款1,348.51亿美元+暂沿用融资租赁91.85亿美元−最新现金/短投347.38亿美元+暂沿用优先股49.54亿美元+NCI 4.24亿美元−非经营投资24亿美元=**{money(d['bridge'])}**。

**11月底普通股价值={money(b['ev'])}−{money(d['bridge'])}={money(b['ev']-d['bridge'])}。** 到估值日15天滚动：

**每股=({money(b['ev'])}−{money(d['bridge'])})×(1+{p(d['ke'])})^{f(b['roll_t'],8)}÷{f(d['shares']*10,6)}亿股={px(b['price'])}。**

最新现金及借款已含11月融资，不再叠加旧模型的股款或新债；11月底以后没有已除息股息需扣，1月拟派0.50美元/股尚未除息。12月滚动仍属模型估计，未取得12月真实财务变动。受限现金25.72亿美元不在347.38亿美元可用现金/短投里，不另加进权益。

融资租赁余额、优先股账面值、NCI、非经营投资仍沿用Q1，快报未给详细分拆；短期设备融资是否完全包含于借款/其他负债，也需10-Q核对。若额外债务类索取权50亿美元/100亿美元，DCF降至{px(d['extra_claim_sensitivity']['5'])}/{px(d['extra_claim_sensitivity']['10'])}。不是将已知缺失金额装作零；基准是暂沿用并明示未验证。若股数改31.5/32亿股，DCF为{px(d['ending_shares_sensitivity']['3.15'])}/{px(d['ending_shares_sensitivity']['3.2'])}。

两法差距{p(d['dcf_vs_relative_gap'])}>30%，无严格重叠。盈利法资本化未来利润，DCF扣建设、SBC、融资租赁和终值再投资；同营收、税率与SBC率仍不能证明全部non-GAAP调节和资本强度一致。延续可比盈利条件主锚，不把它当已验证合理价值，现金流结果作为回报约束，未作任意平均。

## 九、情景、反向与敏感性

经营压力路径沿用：FY2029后收入较基准低20%，报表FCF负400/负200/100/200/300/350/400/430/450/470亿美元，终值GAAP率29%、ROIC12%，更新新财务锚和折现率后{px(d['dcf_bear']['price'])}。改善路径保持基准收入，FCF负300/0/400/550/650/720/770/820/860/890亿美元，终值率35%、ROIC18%，为{px(d['dcf_bull']['price'])}。FY2027剩余流量均扣已发生H1，不重计；压力值仍假设持续经营，破产普通股可能为零。

|WACC＼g|2%|2.5%|3%|3.5%|4%|
|---|---|---|---|---|---|
{sens}

以本次{px(d['price'])}反解：固定g3%，隐含WACC={p(d['implied_wacc'])}，对比CAPM组合{p(d['wacc'])}；固定WACC，隐含g={impliedg}。这些是固定显性期预测的数学残差，不代表市场只押注终值增长，也可能定价较低收入/现金流或更高投资。

H2报表FCF若为负150/负100/负50/0亿美元，对应DCF{'/'.join(px(d['h2_fcf_sensitivity'][str(x)])for x in [-15,-10,-5,0])}；单个半年缺口变化有限，长期现金回报是否成立更重要。

SBC率4%/5%/6%/7%对应盈利基准{'/'.join(px(d['sbc_sensitivity'][str(x)]['relative'])for x in [.04,.05,.06,.07])}，DCF对应{'/'.join(px(d['sbc_sensitivity'][str(x)]['dcf'])for x in [.04,.05,.06,.07])}；终值ROIC10%/12%/15%/20%对应{'/'.join(px(d['roic_sensitivity'][str(x)])for x in [.10,.12,.15,.20])}。

FY2027余下半年及FY2028/29/30各期若额外遗漏设备经济投入，且不与gross capex重复：{vendor}。仅为遗漏敏感性，不能说公司已披露这些额外成本。

账面流动资产减流动负债为负20.50亿美元，不等于破产，流动负债含递延收入等；仅将347.38亿美元现金减H2预计FCF50亿美元及两季普通股息后约{money(d['liquidity']['h2_proxy_after_fcf_and_two_dividends'])}，尚未扣到期债务本金、优先股息、租赁/供应商还本及其他投资，不作偿债充分证明。现价距经营压力DCF约{f(d['price']/d['dcf_bear']['price'])}倍，仍处2—3倍中间带，不能仅凭盈利折价称硬底价值仓。未取得经校准概率，未给统计胜率，目标价未参与公式。

## 十、新旧差额由什么构成

|盈利参照顺序分解|结果|
|---|---|
{rw}

|DCF顺序分解|结果|
|---|---|
{wf}

DCF显性期PV比旧值增加，主要因为估值锚从8月底推进到11月底、已经发生的Q2负现金流不再放在未来，不能将这项机械变化说成新增利润。现金/借款同步重置后，融资后支出的消耗反映在净扣减里；不只去掉过去流出而保留旧现金。路径不同分项归因可不同，两个端点经代码精确复算。

## 附录：检查完成情况及低置信项

|检查项|状态、缺失证据及影响|
|---|---|
|0属性/证券/币种|完成；混合业务、资本周期、普通股USD无ADS；仓位性质中间带|
|0A/A快照与核对|8-K/9页财务表/23页演示已读；收入、利润、H1=Q1+Q2、现金流和资产负债勾稽完成。1百万美元级分部/普通股利润差按表下注释为四舍五入；新10-Q未发布，附注核查不完整|
|1正常化|部分；没有完整OCI周期、全部non-GAAP恢复和分部经济资本；FY2028盈利只作低置信规模代理|
|2终值|计算与治理完成；基准61.25%，压力73.93%已降级，矩阵与反解齐；g/ROIC/率仍是假设|
|3历史/市场|部分；五年年末同口径点沿用，无十年逐日分位、充分同行横截面；两法无重叠，盈利条件主锚并非现金验证价值|
|4先行指标|总RPO/新签/交付更新；新期限分桶、RPO完整调节、合同取消/收款/利润条款缺失，不用旧百分比分配新余额|
|4在途事项/承诺|SEC最新列表及8-K核查；融资完成后口径，无额外新并购入模。采购341.50亿美元、未开始租赁2,880亿美元仅为Q1旧附注背景，**不是11月底最新余额**；新10-Q后需刷新|
|4供应链融资|融资安排及示例利率/担保/提款期限、gross与net cash outlay调节已核；最新设备贷款及融资租赁余额、新增非现金资产未齐，保留债务/投资敏感性|
|5目标价/胜率|目标价未入模；缺经校准概率，不伪造统计胜率|
|6来源分级|SEC/官方PDF为主；财务聚合标日期及机构数。媒体/Reddit错误归属的Ampere当期收益未采用|
|7混合业务|合并计算避免重复；SOTP资本与利润分拆不足，未做伪精确分部估值|
|8折现率|rf缓存及阈值核验、ERP同月一致、市场/行业周Beta、CAPM与隐含WACC、r敏感性完成；现券曲线和动态杠杆Beta未充分核验|
|9熊基牛及漂移|每档盈利×倍数明确，经营DCF另列完整路径；旧端点精确重放，融资不重复加、已发生季度不重复扣|
|正文/复现|公式、逐年现金流、终值、权益桥、敏感性、漂移、代码和公式工作簿齐|

**没有完整通过全部估值检查单。** 影响最大的缺口是：公司长期FCF目标兑现、供应商融资与租赁设备及还本分拆、客户预付与合同风险、RPO期限/利润、真实期末股数、其他non-GAAP加回、中周期倍数和终值ROIC。股数口径与现金锚的暂估均显式披露。

监控：新10-Q公布即核融资租赁、新增非现金设备、短期资本开支融资和合同承诺；按季检查RPO期限/取消与转收入、客户预付及其经营现金流质量、gross capex与融资流入；H2 FY2027 FCF是否接近负50亿美元、FY2028 H2是否转正及FY2029是否超过300亿美元；实际股数/SBC；新增外部资本是否突破公司所述范围（存量再融资单列）。

### 来源、归档及复算

- [12月14日8-K](https://www.sec.gov/Archives/edgar/data/1341439/000119312526495937/orcl-20261214.htm)与[业绩公告SEC附件](https://www.sec.gov/Archives/edgar/data/1341439/000119312526495937/orcl-ex99_1.htm)：本次web重开成功；requests直接下载403文件不能当正文存档。
- [官方财务附表PDF](https://s23.q4cdn.com/440135859/files/content_files/Q227_Form8K_Exhibit99-1_Earnings_Release_Tables.pdf)：第1—4页利润及non-GAAP调节，第5页BS，第6页现金流，第7页FCF/net cash outlay，第8页分部及四舍五入说明，第9页调整政策；本地earnings_tables.pdf/txt。
- [官方业绩演示](https://s23.q4cdn.com/440135859/files/content_files/Q2-FY27-Oracle-Earnings-Slides.pdf)：第4—6/10—11/14—19/22页；17/18页图表已截图/本地渲染核验；本地earnings_slides.pdf/txt及slide_17/18.png。
- [财务共识](https://stockanalysis.com/stocks/orcl/forecast/)：12月14日更新，本次15日抓取，forecast.html/txt；目标价不入模。
- [Nasdaq行情](https://www.nasdaq.com/market-activity/stocks/orcl)：官方info接口带成交时间和Global Trading Session，quote_nasdaq.json；Yahoo quote.json用于USD/普通股、常规和盘后对照。
- [rf](https://finance.yahoo.com/quote/%5ETNX/)、[ERP](https://pages.stern.nyu.edu/~adamodar/New_Home_Page/home.htm)：tnx.json、damodaran.html/txt；周收益prices_ORCL/SPY/IGV.json。检查单rf仍复用12月4日，不更新缓存。
- [Q1 10-Q](https://www.sec.gov/Archives/edgar/data/1341439/000119312526389274/orcl-20260831.htm)：未由快报更新的融资租赁、优先股/NCI/投资及旧承诺分拆；本地source/ORCL_10Q_Q1FY2027.htm及旧报告来源。
- 运行：python scripts/revaluation_20261215.py；python scripts/render_revaluation_20261215.py。完整精度输出extracted/revaluation_20261215/results.json，cashflows.csv、公式模型和验证记录同目录。旧报告与冻结valuations不改写，本次无网站发布指令。
'''
(ROOT/'甲骨文_FY2027二季报后重估_20261215.md').write_text(report)
OUT=ROOT/'extracted/revaluation_20261215'
with (OUT/'cashflows.csv').open('w',newline='')as fp:
    w=csv.DictWriter(fp,fieldnames=list(b['rows'][0]));w.writeheader();w.writerows(b['rows'])

wb=Workbook();inp=wb.active;inp.title='Inputs';inp.append(['Input (USD bn / shares bn / years)','Value','Source / convention'])
idx={}
inputs=[('Price',d['price'],d['quote_time']+' '+d['quote_session']),('rf',d['rf'],'Dec4 valid cache'),
 ('ERP',d['erp'],'Dec1 4.62% + prior 0.30pp judgement'),('Beta',d['betas']['SPY']['beta'],'3yr completed weekly SPY'),
 ('Ke',d['ke'],'Python verified CAPM'),('Kd',d['kd'],'new unsecured coupon proxy, not supplier rate'),('Tax',d['tax'],'normalised'),
 ('WACC',d['wacc'],'market weights'),('g',.03,'assumption'),('ROIC',.15,'assumption'),('Terminal margin',.33,'GAAP assumption'),
 ('Shares',d['shares'],'old cover plus actual Nov4 issue; ending count unverified'),('Bridge',d['bridge'],'new cash/debt plus provisional Q1 carryovers'),
 ('Debt',d['debt'],'Nov30 earnings table p5'),('Cash',d['cash'],'Nov30 cash plus marketable securities'),
 ('Lease',d['finance_lease'],'Q1 balance carry, pending new 10-Q'),('Preferred',d['preferred'],'Q1 carry'),
 ('NCI',d['nci'],'Q1 carry'),('Nonop',d['nonop'],'Q1 book proxy'),('Roll years',b['roll_t'],'Nov30 to Dec15'),
 ('H1 FCFF',d['h1_economic_fcff'],'actuals plus Q2 lease proxy'),('SBC rate',.05,'assumption'),
 ('Old shares',old['shares'],'legacy profit bridge convention'),('FY28 EPS',11.,'Dec14 public adjusted consensus'),
 ('FY28 revenue',131.75,'Dec14 consensus'),('FY28 horizon',rel['h'],'May31 2028'),('Base PE',24,'historical conditional multiple'),
 ('H1 FCF',h['fcf'],'actual'),('H2 FCF guide',-5.,'company expectation'),('FY27 interest',7.,'company 6.9 to 7.1 midpoint'),
 ('H1 interest',h['interest'],'actual'),('H1 SBC',h['sbc'],'actual'),('H1 lease proxy',d['h1_lease_proxy'],'Q1 actual plus Q2 revenue times 6%'),
 ('KP',d['kp'],'preferred 6.5%')]
for k,v,n in inputs:inp.append([k,v,n]);idx[k]=inp.max_row
def ref(k):return f'Inputs!B{idx[k]}'
cf=wb.create_sheet('Cashflows');cf.append(['FY','Revenue','Reported FCF','SBC rate','SBC','Interest pretax','Interest aftertax','Lease rate','Lease investment','Full FCFF','Incurred H1','Remaining FCFF','t','PV formula','PV Python'])
for i,x in enumerate(b['rows'],2):
    cf.append([x['fy'],x['revenue'],f'={ref("H1 FCF")}+{ref("H2 FCF guide")}'if i==2 else x['reported_fcf'],
      f'={ref("SBC rate")}',f'=B{i}*D{i}',d['interest_path'][i-2],f'=F{i}*(1-{ref("Tax")})',
      [.06,.05,.04,.03,.02,.015,.01,.01,.01,.01][i-2],f'=B{i}*H{i}',f'=C{i}-E{i}+G{i}-I{i}',
      f'={ref("H1 FCFF")}'if i==2 else 0,f'=J{i}-K{i}',x['t'],f'=L{i}/(1+{ref("WACC")})^M{i}',x['pv']])
dc=wb.create_sheet('DCF');dc.append(['Metric','Formula','Python independently computed'])
for row in [
 ['Terminal NOPAT',f'=Cashflows!B11*(1+{ref("g")})*{ref("Terminal margin")}*(1-{ref("Tax")})',b['terminal_nopat']],
 ['Reinvestment',f'=B2*{ref("g")}/{ref("ROIC")}',b['terminal_reinvestment']],
 ['Terminal FCFF','=B2-B3',b['terminal_fcff']],['Terminal value',f'=B4/({ref("WACC")}-{ref("g")})',b['terminal_value']],
 ['Terminal PV',f'=B5/(1+{ref("WACC")})^Cashflows!M11',b['pv_terminal']],
 ['Explicit PV','=SUM(Cashflows!N2:N11)',b['pv_explicit']],['EV','=B6+B7',b['ev']],['Terminal share','=B6/B8',b['tv_share']],
 ['Equity at Nov30',f'=B8-{ref("Bridge")}',b['ev']-d['bridge']],
 ['Equity at valuation date',f'=B10*(1+{ref("Ke")})^{ref("Roll years")}',b['equity']],
 ['USD per common share',f'=B11/{ref("Shares")}',b['price']],
 ['Ke check',f'={ref("rf")}+{ref("Beta")}*{ref("ERP")}',d['ke']],
 ['Bridge check',f'={ref("Debt")}+{ref("Lease")}-{ref("Cash")}+{ref("Preferred")}+{ref("NCI")}-{ref("Nonop")}',d['bridge']],
 ['H1 FCFF check',f'={ref("H1 FCF")}-{ref("H1 SBC")}+{ref("H1 interest")}*(1-{ref("Tax")})-{ref("H1 lease proxy")}',d['h1_economic_fcff']],
 ['WACC check',f'=({ref("Price")}*{ref("Shares")}*B13+({ref("Debt")}+{ref("Lease")})*{ref("Kd")}*(1-{ref("Tax")})+{ref("Preferred")}*{ref("KP")})/({ref("Price")}*{ref("Shares")}+{ref("Debt")}+{ref("Lease")}+{ref("Preferred")})',d['wacc']]]:dc.append(row)
rr=wb.create_sheet('Earnings');rr.append(['Metric','Formula','Python result'])
for row in [
 ['Adjusted profit proxy',f'={ref("FY28 EPS")}*{ref("Old shares")}',rel['adjusted_profit']],
 ['SBC aftertax',f'={ref("FY28 revenue")}*{ref("SBC rate")}*(1-{ref("Tax")})',rel['sbc_after_tax']],
 ['Owner EPS legacy proxy',f'=(B2-B3)/{ref("Shares")}',rel['owner_eps']],
 ['Base USD/share',f'=B4*{ref("Base PE")}/(1+{ref("Ke")})^{ref("FY28 horizon")}',rel['values']['base']['present']],
 ['Band lower',f'=B4*23/(1+{ref("Ke")})^{ref("FY28 horizon")}',rel['band'][0]],
 ['Band upper',f'=B4*25/(1+{ref("Ke")})^{ref("FY28 horizon")}',rel['band'][1]]]:rr.append(row)
ss=wb.create_sheet('Sensitivity');ss.append(['WACC / g']+d['g_grid'])
for rate,row in zip(d['r_grid'],d['sensitivity']):ss.append([rate]+row)
dd=wb.create_sheet('Drift');dd.append(['Sequential DCF reconciliation','USD/share'])
for x in d['waterfall']:dd.append([x['step'],x['price']])
dd.append(['Earnings reconciliation','USD/share'])
for x in d['relative_waterfall']:dd.append([x['step'],x['price']])
aa=wb.create_sheet('Actuals');aa.append(['Period','Metric','USD bn'])
for period,vals in [('Q1',d['q1']),('Q2',d['q2']),('H1',d['h1'])]:
 for k,v in vals.items():aa.append([period,k,v])
aa.append(['FY27','capex midpoint',a['capex_midpoint']]);aa.append(['H2','required OCF at midpoint',a['implied_remaining_ocf']])
read=wb.create_sheet('Readme');read.append(['Conventions and material limitations'])
for line in ['All values USD bn, shares bn, prices USD/share. Forecasts conditional; see full Chinese report.',
 'Latest earnings 8-K / p5 balance sheet used; new 10-Q not yet in SEC snapshot.',
 'Cash and borrowings include November issuance. No new issue proceeds are added a second time.',
 'First modeled fiscal cash flow is FY27 H2 only. Actual H1 is removed from whole-year forecasts.',
 'Q2 noncash finance lease assets estimated at 6% revenue. Balance leases/NCI/investments carried from Q1.',
 'Published EPS share assumptions remain unknown; legacy earnings proxy may double-dilute. Alternative in report.',
 'Company Q3 diluted-share forecast 3.15bn is not a reported current ending-share count.',
 'SBC economic cost and terminal reinvestment retained. Supplier debt financing does not eliminate equipment investment.',
 'Formula cells recalculate in Excel. Python result columns independently computed and compared.',
 'No analyst target prices in formulas. Historical style library and websites not changed.']:read.append([line])
for sh in wb:
 sh.freeze_panes='B2';sh.auto_filter.ref=sh.dimensions
 for c in sh[1]:c.font=Font(color='FFFFFF',bold=True);c.fill=PatternFill('solid',fgColor='183B4E')
 for col in sh.columns:sh.column_dimensions[col[0].column_letter].width=min(65,max(18,max(len(str(c.value or ''))for c in col)+2))
 for row in sh.iter_rows(min_row=2):
  for c in row:
   if isinstance(c.value,(float,int))or(isinstance(c.value,str)and c.value.startswith('=')):c.number_format='0.000000'
path=ROOT/'甲骨文_FY2027二季报后估值模型_20261215.xlsx';wb.save(path)
check=load_workbook(path,data_only=False);assert abs(check['DCF']['C12'].value-b['price'])<1e-8
print('Report, cash-flow CSV and formula workbook saved.')
