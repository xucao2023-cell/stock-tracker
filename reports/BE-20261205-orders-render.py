from pathlib import Path
import json,hashlib

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'extracted/order_review_20261205';SRC=ROOT/'source/order_review_20261205'
d=json.loads((OUT/'results.json').read_text());o=json.loads((ROOT/'extracted/revaluation_20261024/results.json').read_text())
def f(x,n=2):return f'{x:,.{n}f}'
def money(x,n=2):return f'{x/100:.{n}f} 亿美元'
def ps(x):return f'{x:.2f} 美元/股'
def pct(x):return f'{x*100:.2f}%'
full=d['order_cases']['all_incremental'];service=d['order_cases']['all_with_service'];b=d['old_baseline'];diag=d['current_diagnostic']
cf=[]
for x in full['rows']:
 cf.append('| '+' | '.join([str(x['year']),money(x['equipment_revenue'],4),money(x['ebit'],4),money(x['tax'],4),money(x['da'],4),money(x['capex'],4),money(x['dnwc'],4),money(x['fcf'],4),f(x['t'],6),money(x['pv'],5)])+' |')
rel=[]
for i,x in enumerate(d['relative_increment']):
 label=['无净增量，原模型已经包含','一半成为原预测之外的净增量','全部成为原预测之外的净增量','全部净增量，另假设规模效益'][i]
 mar=x.get('margin',.18)
 rel.append(f"| {label} | {money(x['revenue'])} | {pct(mar)} | {money(x['ebit'],3)} | {ps(x['prices'][0])}–{ps(x['prices'][1])} |")
sens=[]
for r in [.14,.16,.18]:
 row=[x for x in d['sensitivity'] if x['r']==r]
 sens.append('| '+pct(r)+' | '+' | '.join(ps(x['order_increment_price']) for x in row)+' |')
exit_sens=['| '+pct(float(r))+' | '+' | '.join(ps(x) for x in vals)+' |' for r,vals in d['exit_sensitivity'].items()]
lower_shares=(o['base_shares']+o['notes'][1][1])/100
upper_shares=(o['base_shares']+sum(x[1] for x in o['notes']))/100
revenue_add=6.2*3000/4
rev_full=6800+revenue_add
ebit_full=rev_full*.18
mid_old=o['relative']['base']['midpoint'];mid_full=sum(d['relative_increment'][2]['prices'])/2
report=f'''# Bloom Energy：近期公告如何改变估值——订单兑现专题推演

研究日：2026-12-05（北京时间）；新闻检索截止当日。最新正式财报仍为截至 2026-09-30 的 Q3 10-Q，2026-10-22 披露。已完整读取检查单 v2.7。行情使用本次可核验的 Yahoo 2026-12-04 16:30:02 UTC（美东 11:30:02）盘中快照 **{ps(d['quote']['price'])}**，不是 12 月 4 日收盘价，未取得其后的可靠报价。

**会影响，而且可能很大。** 若这些项目确实形成旧预测之外的持续收入，保持原倍数不变，条件相对估值可以由原先 97–125 美元/股升至约 **164–210 美元/股**；若扣 SBC 后营业利润率还能由 18% 升至 22%，条件值约 **201–255 美元/股**。但公告目前没有证明这些容量全部已经签成不可取消订单、会在同一年交付、以及交付后每年都有新订单接续。上述值是自建情景推演，未提升为新的、已验证的基准。

本专题采用成长制造业的方法：**交付 GW → 净设备收入 → 正常化营业利润 → 企业价值与每股价值**；同时单独计算有限订单的现金流现值。订单对利润分子的影响、对未来收入的重复性、对折现率的影响分别处理。公司具有 AI 资本开支和项目交付敏感性，不适用稳定公用事业的股息估值。

## 一、先把公告逐笔核实与去重

| 对手方 / 公告日期 | 原文可核实内容 | 与 10 月 24 日基线的关系、如何使用 |
|---|---|---|
| NTT DATA，2026-11-05 | 协议部署 900 MW，初始发货从 2027 年开始；公司称最大国际项目 | 新公告。部署金额、逐年交付及取消条款未公开。可增加收入能见度，不等于 2027 年一次确认全部 |
| CRC / Carbon TerraVault，2026-11-02 | 共同评估至少 1 GW；脚注明确 MOU 无约束力，需最终协议、投资决策和许可 | 新潜在项目。本次取 1 GW 做条件压力推演，不作为已签确定订单 |
| SpaceX，2026-11-13 申请、11 月底被公开报道 | 原始许可申请的 Executive Summary 列约 4.3 GW Bloom Energy Servers | 新需求信号，许可申请不是采购合同。申请中的预计投运日期不能当作 Bloom 的承诺交付日期；金额与采购排程未核实 |
| Oracle，2026-04-13 | 主协议最高 2.8 GW，其中初始 1.2 GW 已签约、部署延续至 2027 年 | 已在旧基线日期之前。不得将 1.2 GW、Jupiter 项目与 2.8 GW 上限相加，也不能在旧高增长预测上无条件再加全部 |
| AEP / Google，2026-10-14 | Cheyenne 702 MW，20 年 PPA，AEP 项目总投资约 40 亿美元，计划 2028 年底全投运 | 早于旧基线，属于既有项目进展。项目总投资不是 Bloom 营收，20 年售电收入也不属于 Bloom 设备收入 |
| Nebius，2026-05-20 | 首期计划 328 MW，原公告预计当年投运 | 早于旧基线。328 MW 为客户公告中的发电装机口径，不用第三方约 300 MW 的数据中心负载替换，也不作为本次新增 |
| Brookfield，2026-06-30 | 融资合作框架由 50 亿美元扩大至 250 亿美元 | 融资渠道可帮助订单兑现，不能再加成 250 亿美元设备订单、收入或股东资产；可能与上述项目使用同一融资链 |

来源：[NTT 原公告](https://www.nttdata.com/en-us/news/2026/ntt-data-announces-agreement-with-bloom-energy)、[CRC 原公告及非约束脚注](https://www.crc.com/news-releases/news-release-details/california-resources-corporation-announces-strategic)、[SpaceX 原申请文件，第 6 页起](https://assets.bwbx.io/documents/users/iqjWHBFdfxIU/rH57J6twEXVQ/v0)、[Oracle 公告](https://www.bloomenergy.com/news/bloom-energy-and-oracle-expand-strategic-partnership-to-deploy-up-to-2-8-gw-to-accelerate-ai-infrastructure-build-out/)、[AEP 公告](https://pr.aep.com/news/releases/read/12314/AEP-Advances-Innovative-Energy-Solution-for-Google-with-702MW-of-Bloom-Fuel-Cells)、[Nebius 公告 PDF](https://assets.nebius.com/assets/3761257e-0776-4000-a98b-8573cc2def37/20260520%C2%A0Nebius%20and%20Bloom%20Energy%20partner%20to%20power%20AI%20infrastructure%20build-out.pdf?cache-buster=2026-05-21T08%3A47%3A28.895Z)、[Brookfield 扩大合作公告](https://www.bloomenergy.com/news/brookfield-and-bloom-energy-expand-ai-infrastructure-partnership/)。

旧报告仍写 Brookfield 50 亿美元框架，未纳入 6 月 30 日扩大至 250 亿美元的公告，属于上次资料遗漏，本次明确纠正。由于旧模型没有把融资框架计入营业收入或现金资产，纠正该事实本身没有可直接加到每股价值上的 200 亿美元。

上表混合了协议上限、项目计划、已部署部分和潜在项目，容量机械加总为约 10.03 GW，**不能称为“剩余确定订单”**。为便于衡量本轮新信息，本次只取 NTT 0.9 GW + CRC 1 GW + SpaceX 4.3 GW = **6.2 GW 条件容量**。CRC 的“至少”仅取明示的 1 GW，未无限扩展；没有额外加 Brookfield 或 AEP 1 GW 框架来重复扩大规模。

## 二、事实、指引和模型假设分开

**财报事实沿用并用新抓取原文核对：** Q3 收入 12.35837 亿美元、GAAP EBIT 2.25449 亿美元、营业利润率约 18.24%；GAAP EBIT 口径含 SBC。前三季经营现金流 2.72895 亿美元、资本支出 2.31310 亿美元；Q3 单季 FCF 为负 1.80634 亿美元。现金余额 24.86702 亿美元；2026-10-19 披露普通股 2.95656689 亿股。最新 SEC 列表仍指向 10 月 22 日 10-Q，本次未取得更新的正式资产负债表。[Q3 SEC 原文](https://www.sec.gov/Archives/edgar/data/1664703/000162828026066931/be-20260930.htm)

**公司正式指引：** 2026 年收入 44–46 亿美元，non-GAAP EBIT 9.6–10.3 亿美元、non-GAAP EPS 3.10–3.40 美元/股。新公告没有给 2027 年营收、GAAP 利润率或订单完整交付表，不能由本模型替公司发布指引。

**分析师财务预测：** 本专题未将其作为入模来源；保存预测页面仅供快照核查。分析师目标价完全不入公式。

**自建假设：** 净确认设备收入价格取 **3,000 美元/kW，即 30 亿美元/GW**，敏感性取 2,500–3,500 美元/kW；不是 NTT、CRC 或 SpaceX 已公布的合同价。AEP 的正式财报披露曾有约 26.5 亿美元燃料电池采购承诺，支持“GW 级项目设备收入在几十亿美元量级”的观察，但不能由总项目 CAPEX 或未完全公开的采购数量反推所有客户精确单价。[AEP 原始披露](https://www.sec.gov/Archives/edgar/data/4904/000000490426000011/a4q20258kpressreleaseex991.htm)

四年均匀兑现是归一化的敏感性假设，不是公司交付排程。18% EBIT 利润率沿用旧模型，接近最近季度扣 SBC 后已实现水平；22% 是规模效益假设，25% 为更强经营情景，不能因为签单多就自动采用。短期没有稳定正盈利完整周期，未用过去亏损年度的简单均值推算“中周期利润”。

折旧摊销占收入 1.5%、资本支出 5%、增量营运资金 12%、正常化税率 22%，均沿用旧模型对应的扩张阶段假设；没有把低现金税永续化，没有再加回 SBC。供应采购承诺已在成本与再投资路径中正常履约处理，不从股权价值重复扣全部金额。

## 三、从 GW 到营收：能上修多少，先扣掉旧预测已包含的增长

`条件容量 = 0.9 GW + 1 GW + 4.3 GW = 6.2 GW`。

`一次性设备收入 = 6.2 GW × 30 亿美元/GW = 186 亿美元`。

其中 NTT 为 27 亿美元、CRC 为 30 亿美元、SpaceX 为 129 亿美元，均为按假设单价测算的金额，不是已披露合同总额。四年均匀兑现对应每年 **46.5 亿美元**设备收入、每年新增交付 **1.55 GW**。

旧基准本来已预计 2027、2028、2029、2030 年收入分别为 68 亿美元、100 亿美元、140 亿美元、180 亿美元，四年合计 **488 亿美元**；2027–2036 年合计 **2,298 亿美元**。因此新项目可能是在验证原本预期的增长，而不全是旧预测之外的净增量。

NTT 各项目和 CRC 潜在站点未完整公开，本次未取得逐站清单，无法彻底排除项目交叉。以下先假设三组容量互不重叠，另用 λ 反映旧预测已包含、或去重后不再新增的部分。

令 `λ = 原预测之外的净增量比例`，取 0%、50%、100% 是去重敏感性，不是订单成交概率：

`可持续年度收入 = 旧 2027 年收入 68 亿美元 + λ × 186 亿美元 / 4 年`。

`营业利润 = 年收入 × 含 SBC 的 EBIT 利润率`。

保持原来的当前 EV / 2027 EBIT **25–32 倍**不变：

| 情景 | 条件年度收入 | GAAP EBIT 率 | EBIT | 每股条件值 |
|---|---|---|---|---|
{chr(10).join(rel)}

**表中较高价格对应一项额外要求：这一年度收入规模具有后续补单支持，足以作为正常盈利平台。** 仅仅把四年设备卖完，不能自动把这四年平均利润乘以 25–32 倍，隐含以后几十年仍有同等利润。

全净增量、利润率维持 18% 时：

`收入 = 68 亿美元 + 186 亿美元 / 4 = 114.5 亿美元`；

`EBIT = 114.5 亿美元 ×18% = 20.61 亿美元`；

`EV = 20.61 亿美元 ×25–32 = 515.25–659.52 亿美元`。

### 股权和稀释换算

普通股加既有奖励代理为 3.11266689 亿股。可转债本金分别为 25 亿美元、0.22771 亿美元，普通转换股数分别约 0.128225 亿股、0.010925411945 亿股。其他债权和少数权益合计 2.22797 亿美元；现金为 24.86702 亿美元。均沿用最近披露的资本结构，不假装知道 12 月即时现金与未来融资稀释。

每个情景统一求解：

`P×3.11266689 亿股 + max(25 亿美元, 0.128225 亿股×P) + max(0.22771 亿美元, 0.010925411945 亿股×P) = EV + 24.86702 亿美元 − 2.22797 亿美元`。

在低端，2030 转债保留本金、2029 小额转债按转股：

`P低 = (515.25 +24.86702 −25 −2.22797) 亿美元 ÷ {lower_shares:.12f} 亿股 = {ps(d['relative_increment'][2]['prices'][0])}`。

在高端，两笔转债均按转股：

`P高 = (659.52 +24.86702 −2.22797) 亿美元 ÷ {upper_shares:.12f} 亿股 = {ps(d['relative_increment'][2]['prices'][1])}`。

这使相对区间中点从 {ps(mid_old)} 升至 {ps(mid_full)}，增加 {ps(mid_full-mid_old)}，即 {pct(mid_full/mid_old-1)}，**全部来自所列收入假设，倍数和 18% 利润率没有提高**。若再把利润率升至 22%，得到 200.62–254.85 美元/股；该部分差额来自额外的利润率改善假设，不能全部归功于订单。

## 四、若只兑现这批有限订单，增量现金值是多少

对有限订单，不假设 2031 年后继续有同样的设备收入；四年各确认 46.5 亿美元，2031 年回收营运资金。公式为：

`增量 FCFF = 收入×18%×(1−22%) + 收入×1.5% − 收入×5% − 增量营运资金`。

2027 年首笔：

`46.5 亿美元×18%×78% +0.6975 亿美元 −2.325 亿美元 −5.58 亿美元 = −0.6789 亿美元`。

第一年虽然盈利，但建立应收、存货等营运资金会用现金。2028–2030 年收入保持平稳，营运资金水平不再增加：

`46.5 亿美元×18%×78% +0.6975 亿美元 −2.325 亿美元 = 4.9011 亿美元/年`。

| 年份 | 设备收入 | EBIT | 税 | 折旧摊销 | 资本支出 | 新增营运资金 | FCFF | 折现年数 | 16% 下现值 |
|---|---|---|---|---|---|---|---|---|---|
{chr(10).join(cf)}

`订单增量现值 = Σ FCFF_t / 1.16^t = {money(full['npv'],5)}`。

新增订单层没有永续终值。项目结束时假设营运资金可回收、专用资本投入无额外残值；若客户不付款或存货不能回收，价值更低；若扩产设备有持续用途，残值可更高，需有证据单列。

本模型低于转债转换价时的等效分母为 {lower_shares:.12f} 亿股：

`新增每股现金价值 = {money(full['npv'],5)} ÷ {lower_shares:.12f} 亿股 = {ps(full['increment_price'])}`。

**NTT 单项**另作假设：27 亿美元设备收入在 2027–2029 年按 20%/40%/40% 确认。相同利润率和再投资假设下，现值 {money(d['order_cases']['ntt']['npv'],5)}，每股约增加 {ps(d['order_cases']['ntt']['increment_price'])}。该值只计有限增量，没有给后续新客户、复购和服务平台扩张永久定价。

**服务收入对照：** 假定每 GW 每年服务收入 1 亿美元（100 美元/kW/年）、15 年、服务 EBIT 率 10%、22% 税率、服务营运资金 5%，自各批设备交付后一年起收费；服务净资本支出取零，相关维护成本需由 10% EBIT 率吸收。公式为 `Σ交付批次GW×1亿美元/GW/年×10%×78%÷1.16^t`，再减服务营运资金增量并在终止后回收。全部为额外假设、未取得客户服务合同价。代码得到设备加服务合计现值 {money(service['npv'],5)}，总增量约 {ps(service['increment_price'])}；完整逐年流见 `all_with_service_cashflows.csv`。没有把名义服务 backlog 按产品毛利率计价。

### 为什么现金流只增加几美元，相对法却能增加几十美元

有限设备批次带来的价值，主要是这批设备产生的净现金。相对法的 25–32 倍则隐含能够维持盈利、持续补单、乃至进一步增长。**应当提高多少估值，核心证据是交付后能否持续形成更大的盈利平台。** 这也是不能把单次设备收入乘一个高 P/S 再直接加到原模型上的原因。

## 五、时间、产能与现价的反向条件

上面的 114.5 亿美元年收入，按 5 亿美元其他收入、30 亿美元/GW 的净设备收入价格，意味着年度交付 **3.65 GW**。旧年报明示的是 2026 年末工厂产能计划由 1 GW 升至 2 GW；本次没有取得承诺 2027 年实际交付 3.65 GW 的完整排产和客户验收表。大订单能验证需求，不能自行生成生产能力。

NTT 明确写了 2027 年开始发货，未说 2027 年全部交完。SpaceX 表格中的预计 2027 年 1 月投运是申请人填报，并非 Bloom 对 4.3 GW 全量的交付保证。CRC 还有审批条件；11 月 24 日加州能源委员会的公开听证令显示，其对 Bloom 50 MW 及以上设施的管辖认定仍有申诉程序，本次未核实到推翻认定的最终裁决，不能假设加州项目没有许可时间成本。[CEC 原文](https://efiling.energy.ca.gov/GetDocument.aspx?tn=273797)

### 年交付能力对应的盈利平台

这里暂取其他收入 5 亿美元/年，是自建量级：Q3 非产品收入年化约 6.49 亿美元，但安装业务正在向咨询模式转变，因此不机械按当前安装收入外推。

| 假设已达到的年度状态 | 年收入 | 扣 SBC 后 EBIT 率 | EBIT | 25–32 倍条件值 |
|---|---|---|---|---|
| 年交付 2 GW | 65 亿美元 | 18% | 11.70 亿美元 | {ps(d['platform']['2GW']['prices'][0])}–{ps(d['platform']['2GW']['prices'][2])} |
| 年交付 3 GW | 95 亿美元 | 22% | 20.90 亿美元 | {ps(d['platform']['3GW']['prices'][0])}–{ps(d['platform']['3GW']['prices'][2])} |
| 年交付 4 GW | 125 亿美元 | 25% | 31.25 亿美元 | {ps(d['platform']['4GW']['prices'][0])}–{ps(d['platform']['4GW']['prices'][2])} |

它们是三个独立经营条件，不替换旧报告的熊/基准/牛标签，也未赋概率。若这些经营能力能作为 2027 年前瞻正常盈利，才可直接和旧当前 EV/2027 EBIT 方法对照；若 2028 年以后才实现，需要把目标时点价值折现，并加入等待期间现金流。

例如 3 GW、22% 利润率、中间倍数 28.5 倍：

`2028 年末 EV = 95 亿美元×22%×28.5 = {money(d['platform']['3GW']['evs'][1])}`；

`当前 EV = 该 EV ÷1.16^{f(d['platform']['3GW']['t2028'],6)} + 等待期 FCFF 现值 {money(d['platform']['3GW']['interim_pv'],5)}`；

等待期 FCFF 采用旧模型的 2026Q4、2027、2028 数值，分别为 0.449794 亿美元、4.4072 亿美元、8.26 亿美元，逐期按实际日期折现；没有把未来 EV 直接当当前 EV。

再按同一股权桥接，得到 **{ps(d['platform']['3GW']['year2028_exit_discounted_prices'][1])}**；未折现的同经营平台中点为 {ps(d['platform']['3GW']['prices'][1])}。这一退出倍数模型的终值占比约 **{pct(d['platform']['3GW']['exit_terminal_shares'][1])}**，超过 70%，故仅作成长条件参照，不作统一估值中枢；同时提供反向估值和含 r 的敏感性。

| 等待到 2028 年，折现率 / 退出倍数 | 25 倍 | 28.5 倍 | 32 倍 |
|---|---|---|---|
{chr(10).join(exit_sens)}

### 218.40 美元/股隐含的年度规模

按同一现金、债务、稀释口径，218.40 美元/股对应模型 EV **{money(diag['current_ev'],5)}**。取 28.5 倍、22% GAAP EBIT 率：

`所需年收入 = {money(diag['current_ev'],5)} ÷28.5÷22% = {money(d['required']['0.22']['revenue'],5)}`；

`所需年设备交付 = (该收入 −5 亿美元其他收入) ÷30 亿美元/GW = {f(d['required']['0.22']['gw'],3)} GW/年`。

若利润率只有 18%，需要约 {f(d['required']['0.18']['gw'],3)} GW/年；若有 25%，需要约 {f(d['required']['0.25']['gw'],3)} GW/年。这些反向条件可以和真实产能、验收、利润率逐季核验；多年合计容量不能直接等同于一年交付能力。

## 六、折现率、敏感性和旧新差额

为单独观察订单影响，主推演沿用旧 16% WACC，不因新消息自动降 r 或提高倍数。正常化税率、终值 g=3%、终值增量 ROIC=20%、原经营现金流路径均沿用；美元普通股，没有 ADS 比例或汇率转换。

同时更新风险诊断：美元 rf 使用检查单 2026-12-04 的 5.000% 缓存；Damodaran 12 月 1 日 ERP 4.62%，加与同月甲骨文研究一致的 0.30 个百分点判断余量，ERP=4.92%。重新计算三年完整周收益，剔除快照中尚未完成的 11 月 30 日当周：SPY beta={f(diag['betas']['SPY']['beta'],6)}、R²={f(diag['betas']['SPY']['r2'],3)}；XLI beta={f(diag['betas']['XLI']['beta'],6)}；ICLN beta={f(diag['betas']['ICLN']['beta'],6)}，共 155 个共同样本。行业 beta 只作诊断，不与市场 ERP 混用。

`Ke = 5.000% + {f(diag['betas']['SPY']['beta'],6)}×4.92% = {pct(diag['ke'])}`。

债务成本沿用 6.5% 正常融资成本假设，税率 22%，按当次普通股市值与债权权重：

`WACC = Ke×E/(E+D) +6.5%×78%×D/(E+D) = {pct(diag['wacc'])}`。

ERP 余量与 Kd 均不是市场测得值，未加规模或流动性溢价。最新诊断并不支持因订单新闻直接把 r 降低。原经营路径按 218.40 美元/股反推的 WACC 为约 {pct(diag['implied_r'])}，明显低于 CAPM 诊断，分歧完整保留。[ERP 原文](https://pages.stern.nyu.edu/~adamodar/New_Home_Page/home.htm)

下面只显示 6.2 GW 有限设备收入的**新增每股现金价值**，不混入公司其他资产价值：

| WACC / 净设备收入单价 | 2,500 美元/kW | 3,000 美元/kW | 3,500 美元/kW |
|---|---|---|---|
{chr(10).join(sens)}

按最新诊断 {pct(diag['wacc'])}、3,000 美元/kW，订单增量约 {ps([x for x in d['sensitivity'] if x['r']==diag['wacc'] and x['asp']==3000][0]['order_increment_price'])}。若仅一半构成净增量，则主 16% 模型约增加 {ps(d['order_cases']['all_half_increment']['increment_price'])}；若将发货改成 10%/30%/35%/25% 的较后置排程，增量约 {ps(d['order_cases']['all_staged']['increment_price'])}。

旧新桥接不把多种因素合并成“订单上调”：

| 项目 | 每股值 | 差额来源 |
|---|---|---|
| 10 月 24 日原 DCF | {ps(d['old_price'])} | 原计算输出 |
| 原经营路径和 16% r，更新折现时点近似至 12 月 4 日 | {ps(b['price'])} | 时间前移并统一日历日/365折现，约 {ps(b['price']-d['old_price'])}；仍用 Q3 现金，季度内现金桥接不精确 |
| 再加 6.2 GW 有限设备现金流，假设全部净新增 | {ps(full['total_price'])} | 仅订单层增加 {ps(full['increment_price'])} |
| 再假设上述 15 年服务经济性 | {ps(service['total_price'])} | 设备加服务合计增加 {ps(service['increment_price'])}，不是已披露合同价值 |
| 原经营路径改用最新 CAPM/WACC 诊断 | {ps(diag['baseline_at_new_wacc']['price'])} | 纯折现率敏感性，未据此改写 10 月基准标签 |

新增有限设备层终值为零，叠加后公司总终值占比约 {pct(full['total_tv_share'])}；旧经营路径重定位时点后约 {pct(b['tvshare'])}。原公司终值仍为 `2037 NOPAT×(1−g/ROIC)/(r−g)`，没有因一次性新单额外抬高永续收入。

相对法与有限现金流法回答的经济条件不同，差异不能用平均数消除。本专题以公告对应的**净收入与正常盈利能力**为条件主锚，以有限订单现金流为校验；没有给新的、两法已收敛的统一合理价值中枢。

## 七、如何决定何时真正上调基准

1. 公司或客户公开全量采购协议、金额、取消和分期交付条件，尤其 SpaceX 与 CRC；每次正式公告核查。
2. 年度实际交付或确认收入能够对应 3–4 GW 规模，产能、供应商和客户验收同步；每季度核查，不能用工厂名义产能替代实际交付。
3. GAAP 营业利润率能保持 18%，并有可验证迹象升向 22%；SBC、客户折价和安装损失同时观察，每季度核查。
4. 应收、合同资产和存货与收入匹配，现金流覆盖扩产，采购承诺与收款日程相符；每季度核查。最新 10-Q Note 12 的约 58 亿美元长期采购承诺、其中 2027 年约 26 亿美元支付仍需跟踪。
5. 已交付订单退出后，新订单能补上而非收入骤降，客户分散性改善；每季度核查。每次发现新增融资和转债转换时同步更新每股分母。

按可核验盘中价格与旧熊档相对下端，价格仍为其约 {f(d['price_to_old_bear'])} 倍，属趋势仓性质。盈利平台情景改善可以改变这一性质，但不能在尚未兑现前把情景上限当作安全边际。目标价与方法表不构成统计胜率，未建立可校准情景概率，故不报告上涨概率。

## 附录：本专题检查完成情况与缺证

| 检查项 | 状态与影响 |
|---|---|
| 检查单与属性判定 | 已读取 v2.7；成长制造、项目和资本开支敏感；专题不改变旧基准标签 |
| 数据快照 / 事实来源 | SEC、公告、客户文件、原始许可文件均核查；SpaceX 原申请以 Bloomberg 托管副本取得，非合同；CRC、AEP 部分原网页通过浏览工具核实，本地直抓失败已记录 |
| 订单存在 / 期限 / 利润含量 | 部分完成：NTT 的 MW 与初始日期核实；CRC 非约束；SpaceX 未见采购合同；缺逐年排程、ASP、不可取消条款、订单毛利，不能称全量转化已确认 |
| 正常化与三档 | 沿用旧 2027 收入/18% EBIT 正常化分子、25–32 倍范围；无完整稳定正盈利周期；新利润率改善明确为假设；旧熊/基准/牛结果未覆盖 |
| 重大事项 | 最新 SEC 10-Q Note 16、MD&A 与新公告检索；未找到需分列并购前后的新收购；仍保留融资、股本与期权时间价值缺口 |
| 现金流与资本结构 | 已代码计算有限 FCFF、NWC 回收、可转债本金/转换状态；股权奖励代理和季度内现金桥接沿用，非最新即时资产负债表；转债时间价值未精细重估 |
| 终值与反向估值 | 订单不设永续终值；披露公司原终值占比和退出法 >70% 依赖、反向 r、所需交付量与含 r 敏感性；退出法仅作成长参照 |
| 折现率 | 更新市场/行业 beta、rf、ERP、CAPM 与隐含 r；主订单推演固定旧 r 隔离贡献；Kd 与 ERP 余量未验证为市场值 |
| 市场与历史倍数 | 部分完成：沿用旧倍数及历史限制；新抓取可比 TTM EV/EBIT 为 VRT 28.46、CMI 15.68、GEV 57.72 倍，口径和业务不可完全比；没有纯同业中周期、同口径历史分位，不能宣称倍数已统计验证 |
| 目标价与胜率 | 目标价不入公式；未校准概率，不套权重伪造胜率 |
| 漂移解释 | 已逐项桥接：时间、有限订单、持续盈利、利润率和折现率分别展示；Brookfield 旧事实遗漏已纠正，不直接加值 |

本次未完整通过所有估值核查。**低置信的核心在单价、发货节奏、原预测重叠、产能兑现、持续补单和利润率，而不是容量数字的加法。**

复算材料：[程序](scripts/order_review_20261205.py)、[结果 JSON](extracted/order_review_20261205/results.json)、[新增设备逐年 FCFF](extracted/order_review_20261205/all_incremental_cashflows.csv)、[含服务现金流](extracted/order_review_20261205/all_with_service_cashflows.csv)、[原 10 月报告](BloomEnergy_重新估值_20261024.md)。
'''
(ROOT/'BloomEnergy_订单公告估值推演_20261205.md').write_text(report)
notes='''# 浏览工具核实的官方原文摘要（2026-12-05）

以下是事实摘要，不是未成功下载 PDF 的替代原文件。

- CRC 2026-11-02：至少 1 GW 评估；MOU 明确非约束，需最终协议、投资决策、许可。原网址：https://www.crc.com/news-releases/news-release-details/california-resources-corporation-announces-strategic 。浏览工具可读，本地 HTTP 403。
- AEP 2026-10-14：702 MW Cheyenne，约 40 亿美元项目投资，Google 20 年 PPA，计划 2028 年底完全投运。原网址：https://pr.aep.com/news/releases/read/12314/AEP-Advances-Innovative-Energy-Solution-for-Google-with-702MW-of-Bloom-Fuel-Cells 。浏览工具可读，本地 TLS 证书验证失败。
- CEC 2026-11-24 hearing order，TN273797：针对 50 MW 及以上 Bloom SOFC 项目的管辖认定上诉程序；未把听证令称最终结案裁决。原网址：https://efiling.energy.ca.gov/GetDocument.aspx?tn=273797 。浏览工具可读 9 页，本地下载超时。
'''
(SRC/'web_verified_notes.md').write_text(notes)
manifest=json.loads((SRC/'manifest.json').read_text())
known={x['file'] for x in manifest['sources']}
extra_urls={'aep_2025_results.html':'https://www.sec.gov/Archives/edgar/data/4904/000000490426000011/a4q20258kpressreleaseex991.htm'}
for path in SRC.iterdir():
 if path.name not in known and path.name!='manifest.json':
  manifest['sources'].append(dict(file=path.name,url=extra_urls.get(path.name),ok=True,bytes=path.stat().st_size,sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
manifest['web_only_sources']=[dict(url=u,local_download=False,verified_via='web tool original text') for u in ['https://www.crc.com/news-releases/news-release-details/california-resources-corporation-announces-strategic','https://pr.aep.com/news/releases/read/12314/AEP-Advances-Innovative-Energy-Solution-for-Google-with-702MW-of-Bloom-Fuel-Cells','https://efiling.energy.ca.gov/GetDocument.aspx?tn=273797']]
(SRC/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2))
index=ROOT/'INDEX.md';text=index.read_text()
line='- [2026-12-05 订单公告估值推演](BloomEnergy_订单公告估值推演_20261205.md)\n'
if line not in text:text=text.replace('\n\n','\n\n'+line,1)
index.write_text(text)
print('Report characters:',len(report))
