import {laborHref} from '../research/studyLinks.ts'
import type {Run} from '../research/factors/FactorResults.tsx'
import type {Labor} from './judgment.ts'
import {useLanguage} from '../shared/Language.tsx'
import {change, context, fmt, hasEvidence, insightSnapshot, insightSummary, movement, refitSummary, type InsightSnapshot} from './insights.ts'
import {showInsights} from '../shared/display.ts'
import './insights.css'

type ReadingProps={s:InsightSnapshot,zh:boolean}
const labels={
  u:['总体失业率','Unemployment','SL.UEM.TOTL.ZS'],
  p:['劳动参与率','Participation','SL.TLF.CACT.ZS'],
  e:['就业人口占比','Employment share','SL.EMP.TOTL.SP.ZS'],
} as const
const issues:Record<string,string[]>={
  missing:['缺少同国同年参与率或就业占比。','Missing same-country, same-year participation or employment share.'],
  incomplete:['所选年份尚无完整的年度补充数据。','The annual supplement does not cover the entire period.'],
  identity:['三项比率不满足同口径恒等式。','The three rates fail the consistency check.'],
  revision:['主库与补充版失业率不一致。','Unemployment differs across the two releases.'],
  unverified:['主样本未标记为真实数据，未联查补充表。','Unverified sample. No supplemental data joined.'],
  unavailable:['补充表暂时无法核验。','The supplement could not be verified.'],
}
const screens:Record<string,string[]>={
  short:['样本不足','Short sample'],coverage:['年份覆盖不足','Sparse coverage'],
  reversal:['前后段变号','Sign reversal'],sensitive:['依赖个别年份','Sensitive to individual years'],
  trend:['时间趋势过强','Strong time trend'],collinear:['变量近似共线或恒定','Constant or collinear'],
  uncertain:['未通过多重比较校正','Inconclusive after multiple testing'],
  stable:['两段方向稳定，仍仅为关联','Consistent association across windows'],
  perfect:['拟合过于接近完美','Near-perfect fit'],invalid:['无法可靠估计','Unreliable estimate'],
}
const terms={growth:['同期增长','Current growth'],lag_growth:['上年增长','Prior growth'],
  inflation:['探索项 · CPI 通胀','Exploratory · CPI inflation']}

function Screening({s,zh}:ReadingProps){
  const i=zh?0:1
  if(s.split===null||!s.candidates.length)return null
  return <>
    <strong>{zh?'统计候选与反证':'Statistical checks'}</strong>
    <p>{zh?'以失业率年度变化为结果。增长项控制同期通胀，通胀项控制同期增长。前段未过即停止，不能用全期拟合替代验证。':
      'Annual change in unemployment, conditioning on current inflation for growth and current growth for inflation. A failed first window stops the test.'}</p>
    {s.end>s.split+1&&<p>{s.start}–{s.split} / {s.split+2}–{s.end} · {zh?'间隔一年避免共用基期。每段至少 14 年，覆盖率至少 80%。':
      'One year separates samples to avoid a shared base. Each needs 14 years and 80% coverage.'}</p>}
    {s.candidates.map(c=><div className="insightCheck" key={c.term}>
      <b>{terms[c.term][i]}</b> · {(screens[c.status]??screens.invalid)[i]}
      <div>{c.windows.map(w=>'n = '+w.n+(w.estimate===undefined?'':' · β '+fmt(w.estimate)+' (SE '+fmt(w.se!)+')')).join(' / ')}</div>
      {c.windows.map((w,j)=>w.sensitivity&&<p className="insightRefit" key={j}>{refitSummary(w,j===1,zh)}</p>)}
      <details><summary>{zh?'查看有效年份与缺口':'Inspect usable and missing years'}</summary>
        {c.windows.map((w,j)=>{
          const first=j?s.split!+2:s.start,last=j?s.end:s.split!
          const years=Array.from({length:Math.max(0,last-first+1)},(_,k)=>first+k)
          const valid=years.filter(y=>s.years.includes(y)),missing=years.filter(y=>!s.years.includes(y))
          const stopped=c.status!=='stable'&&j===Math.max(0,c.windows.findIndex(t=>t.estimate===undefined))
          return <p key={j}>{j?(zh?'后段':'Later'):(zh?'前段':'Earlier')} · {w.n}/{years.length}
            {valid.length===w.n&&<> · {zh?'有效 ':'Included '}{valid.join(', ')||'—'} · {zh?'缺失 ':'Missing '}{missing.join(', ')||'—'}</>}
            {stopped&&['short','coverage'].includes(c.status)&&' · '+screens[c.status][i]}
          </p>
        })}
      </details>
    </div>)}
    <p>{zh?'年度 OLS，HAC(1) 标准误。3 项 × 2 段，双侧 Bonferroni 校正，整体阈值 5%。排除近趋势与共线。逐年试删，若次年也在本段则一并剔除。系数变号、变为零、无法估计或幅度变化超过一半时停止。全期模型保留所有共同年份。':
      'Annual OLS with HAC(1) errors. Two-sided Bonferroni at 5% across three terms and two windows. Reject near-trends and collinearity. Omit each year and its successor if present in that window. Stop at a failed fit, a zero or reversed coefficient, or a shift in magnitude over 50%. The full model retains all common years.'}</p>
    {s.unusual.length>0&&<>
      <strong>{zh?'失业率变化异常的年份':'Unusual changes in unemployment'}</strong>
      {s.unusual.map(y=>s.years.includes(y)&&<div key={y}>{y} · {zh?'失业率':'Unemployment '}{movement(change(s,'u',y),zh)}
        {' · '}{zh?'实际 GDP 增速':'Real GDP growth'} {fmt(s.facts['g.'+y])}%</div>)}
      <p>{zh?'异常标记只看失业率变化，不能据此判断哪些年份影响了系数。与此前十个公历年的中位数相比，偏差须超过 3 × 1.4826 × 中位绝对偏差。至少需要八个基准年，且中位绝对偏差大于零。':
        'These flags describe unemployment changes alone. They do not identify which years affect a coefficient. A flag requires a deviation from the prior decade’s median above 3 × 1.4826 median absolute deviations, with at least eight observations and a nonzero median absolute deviation.'}</p>
    </>}
  </>
}

function Alternatives({s,zh,y}:{y:number}&ReadingProps){
  const u=change(s,'u',y),p=change(s,'p',y),e=change(s,'e',y)
  return <>
    <strong>{zh?'解释一 · 就业吸纳能力增强':'Hypothesis 1 · Stronger hiring'}</strong>
    <p>{e>0?(zh?'就业占比上升与此相符。但人口减少也能抬高占比。':'A rising employment share fits this reading. A shrinking population could also lift the ratio.'):
      (zh?'就业占比没有上升，削弱了这一解释。不过，人口增长也可能掩盖就业人数增加。':'The employment share did not rise, weakening this reading. Population growth could still mask job gains.')}
      {zh?'若同口径就业人数和新入职人数均未增加，应重新考虑这一解释。':' Reconsider if neither employment counts nor new hires increased.'}</p>
    <strong>{zh?'解释二 · 劳动力参与减少':'Hypothesis 2 · Reduced participation'}</strong>
    <p>{p<0?(zh?'参与率下降与此相符，也可能缘于人口年龄结构变化。':'Lower participation fits this reading, but changes in age composition could also explain it.'):
      (zh?'参与率没有下降，整体参与减少的解释缺少支持。':'Participation did not fall, weakening this interpretation.')}
      {u<0&&p<0&&(zh?'若失业者转为非劳动力的比例没有增加，退出求职的解释会减弱。':
        ' Stable or falling transitions from unemployment to inactivity would weaken a withdrawal explanation.')}
      {zh?'需对照分年龄参与率和人员流动。':' Check age-specific rates and worker flows.'}</p>
  </>
}

function Evidence({s,zh,y}:{y:number}&ReadingProps){
  const bothRising=s.finding==='factors'?s.years.filter(t=>change(s,'u',t)>0&&change(s,'e',t)>0):[]
  return <>
    <strong>{y-1} → {y} · {zh?'同国年度模型估计':'Annual estimates for this economy'} (%)</strong>
    {(Object.keys(labels) as (keyof typeof labels)[]).map(k=><div key={k} className="insightRate">
      <a href={'https://data.worldbank.org/indicator/'+labels[k][2]} target="_blank" rel="noreferrer">{labels[k][zh?0:1]}</a>
      <span>{s.facts[k+'.'+(y-1)]} → {s.facts[k+'.'+y]}</span>
    </div>)}
    <p>{zh?'失业率以劳动力为分母，另两项以 15 岁及以上人口为分母。就业占比（%）≈ 参与率（%）×（1 − 失业率 / 100）。取 WDI 发布值，推导值只核对舍入误差。':
      'Unemployment uses the labor force. The other rates use the population aged 15+. Employment share (%) ≈ participation (%) × (1 − unemployment / 100). The identity checks rounding only. Figures use WDI values.'}</p>
    <p>World Bank WDI · ILOEST · {zh?'更新':'Updated'} {s.source} · {zh?'收录':'Collected'} {s.collected}. {zh?
      '补充表逐年核对主库失业率。按当前版本回算，首次公开时间和修订日未核实。':'Unemployment matched to the main sample by year. Current-version reconstruction. First release and revision dates unverified.'}</p>
    {s.finding==='factors'&&<>
      <p>{zh?'失业率下降且就业占比未升的年份':'Lower unemployment without a higher employment share'} · {s.exceptions.join(', ')||(zh?'无':'None')}</p>
      {bothRising.length>0&&<p className="insightCoRise">
        {zh?'失业率和就业占比同时上升的年份':'Years when unemployment and the employment share both rose'} · {bothRising.join(', ')}. {zh?
          '失业率以劳动力为分母，就业占比以 15 岁及以上人口为分母。可核对这些年份的劳动参与率变化。':
          'The two rates use different denominators. Check labor force participation in those years.'}
      </p>}
      <p>{zh?'核对全部共同年份的补充值（上年 → 当年，%）':'Supplement for all common years (previous → current, %)'}</p>
      <div className="insightYears" tabIndex={0} role="region" aria-label={zh?'各年补充资料':'Supplement by year'}>
        {s.years.map(t=><div key={t}><b>{t}</b> · {zh?'参与率':'Participation'} {s.facts['p.'+(t-1)]} → {s.facts['p.'+t]} · {zh?'就业比':'Employment share'} {s.facts['e.'+(t-1)]} → {s.facts['e.'+t]}</div>)}
      </div>
    </>}
  </>
}

function Reading({s,zh}:ReadingProps){
  const y=s.focus
  if(y===null)return <p>{insightSummary(s,zh)}</p>
  const factor=s.finding==='factors'
  const issue=s.issue&&(issues[s.issue]??issues.unavailable)[zh?0:1]
  const growth=s.facts['g.'+y]
  const intro=context(s,y,zh)
  const tiny=!issue&&['p','e','u'].some(k=>Math.abs(change(s,k,y))>0&&Math.abs(change(s,k,y))<.01)
  return <section className="mpInsights" aria-label="MacroPulse Insights">
    <div className="insightStamp">MacroPulse Insights · {s.country} · {s.years[0]}–{s.years.at(-1)}{factor&&' · n = '+s.years.length}</div>
    <h4>{insightSummary(s,zh)}</h4>
    {issue?<p>{issue}</p>:<>
      <p className="participationCounts">{y-1} → {y} · {zh?'每 100 名 15 岁及以上人口中，参与劳动的有 ':'Per 100 people aged 15+, labor force participation was '}
        {fmt(s.facts['p.'+(y-1)])} → {fmt(s.facts['p.'+y])}{zh?' 人，其中就业的有 ':'. Employment per 100 was '}
        {fmt(s.facts['e.'+(y-1)])} → {fmt(s.facts['e.'+y])}{zh?' 人。失业率的分母是劳动力。':'. Unemployment uses the labor force as its denominator.'}</p>
      {tiny&&<p>{zh?'至少一项变化不足 0.01 个百分点，数值很小，单凭这一变化无法判断就业明显改善或恶化。':'At least one move is under 0.01 pp. Such a small change alone cannot establish a meaningful improvement or deterioration.'}</p>}
      <p>{factor&&<>{y} · {zh?'实际 GDP 增速':'Real GDP growth'} {fmt(growth)}%, {zh?'失业率':'unemployment '}{movement(change(s,'u',y),zh)}{zh?'，就业占比':' and the employment share '}{movement(change(s,'e',y),zh)}{zh?'。':'. '}</>}{intro}</p>
      <p>{factor&&!s.candidates.some(c=>c.status==='stable')&&(zh?'目前没有通过稳健性检查的统计关联。':'No association cleared the stability checks. ')}
        {zh?'要区分新就业和停止求职，还需核对就业人数与劳动力进出。':'Check employment counts and labor force flows to distinguish hiring from job-search exits.'}</p>
    </>}
    {(!issue||factor)&&<details>
      <summary>{zh?'核对依据、反例与限制':'Check evidence, exceptions and limits'}</summary>
      <div className="insightBody">
        {!issue&&<><Evidence s={s} zh={zh} y={y}/><Alternatives s={s} zh={zh} y={y}/></>}
        {factor&&<Screening s={s} zh={zh}/>}
        <small>{s.rules} · {zh?'仅描述关联，无法识别政策效果。':'Descriptive only. No policy effect identified.'}</small>
      </div>
    </details>}
    {factor?<a className="insightNext" href={laborHref(s.country,String(y),true)}>
      {zh?'核对 '+y+' 年总体和青年失业率':'Compare headline and youth rates in '+y} ↗</a>:
      y>=1993&&<a className="insightNext" href={'?'+new URLSearchParams({page:'research',guide:'1',country:s.country,factors:'1',start:String(Math.max(1992,y-32)),end:String(y)})}>
        {zh?'保持截止年，加入增长与通胀':'Keep the cutoff and add growth and inflation'} ↗</a>}
  </section>
}

export function LaborInsights({data}:{data:Labor}){
  const {zh}=useLanguage()
  if(!showInsights)return null
  const s=insightSnapshot(data)
  if(data.issues.length)return null
  if(!s||s.finding!=='labor'||!hasEvidence(s)||data.inputs.length!==4||
    data.inputs.some(r=>s.facts[(r.indicator_id==='unemployment_rate'?'u.':'y.')+r.period.slice(0,4)]!==r.value))
    return <p>{zh?'缺少与原表匹配的同国证据。':'No additional evidence matches the original table.'}</p>
  return <Reading key={s.batch+s.country+s.end} s={s} zh={zh}/>
}

export function FactorInsights({run}:{run:Run}){
  const {zh}=useLanguage()
  if(!showInsights)return null
  const s=insightSnapshot(run)
  if(!s||s.finding!=='factors'||!hasEvidence(s)||s.years.length!==run.rows.length||
    run.rows.some((r,i)=>r.year!==s.years[i]||r.growth!==s.facts['g.'+r.year]||r.unemployment!==s.facts['u.'+r.year]))return null
  return <Reading key={s.batch+run.id} s={s} zh={zh}/>
}
