import { ExecutiveLabel } from '../../shared/Executive.tsx'
import { features } from '../../shared/features.ts'
import { Crosshair, usePlotWindow } from '../../charts/PlotWindow.tsx'
import { useLanguage } from '../../shared/Language.tsx'
import './policyResults.css'

type Period={period:number,treated:number|null,control:number|null}
type Contrast={treated:number,control:number,estimate:number,se:number}
type Scenario='clean'|'contaminated'|'missing'|'staggered'|'few'|'shock'|'anticipation'|'spillover'|'incomplete'
export type PolicyRun={
  schema:'mp-policy-demo-1',synthetic:true,scenario:Scenario,status:'estimated'|'descriptive',
  reasons:string[],treated:number,controls:number,series:Period[],
  primary:Contrast|null,alternative:Contrast|null,placebo:Contrast|null,panel:unknown,
  pretrend?:Array<Contrast&{period:number}>,
}

type Words=[string,string]
const gaps:Record<Scenario,[Words,Words]>={
  clean:[['没有通过估计所需的完整性检查。','The inputs did not pass the estimation checks.'],
    ['核对六期入样地区、实施年份和就业人口比。','Verify region membership, implementation dates, and employment-to-population rates across all six years.']],
  contaminated:[['拟作对照的地区也直接受到政策影响，无法作为未受影响的对照。','Some comparison regions also received the policy.'],
    ['核对各地区覆盖名单和实施日期，另找未受影响、可比的对照地区。','Verify the policy roster and dates, then identify comparable regions without direct exposure.']],
  missing:[['缺少可用的对照地区，无法区分政策后变化与同期其他变化。','No comparison regions are available to distinguish the treated trajectory from changes occurring at the same time.'],
    ['补充未受影响且口径相同的地区，并核对生效前走势。','Identify unaffected regions with comparable data and inspect their pre-policy trajectories.']],
  staggered:[['处理地区的实施年份不同，共用 t = 0 会混合已处理和未处理的年份。','Adoption differs across treated regions, so a common t = 0 mixes exposed and unexposed years.'],
    ['核对每个地区的生效日期，再按实施批次构造可比对照。','Verify each region’s adoption date and construct comparisons by adoption cohort.']],
  few:[['至少一组可用的独立地区太少，组间差的精度缺少支持。','At least one group has too few independent regions to support an uncertainty estimate.'],
    ['补充同口径、相互独立的地区，并核对地区间是否共享冲击。','Add comparable independent regions and check for shared regional shocks.']],
  shock:[['同期冲击对两组的影响可能不同，政策变化和冲击难以区分。','A contemporaneous shock may affect the groups differently.'],
    ['核对冲击日期与地区暴露，寻找暴露相近的对照，或另查不受冲击的期间。','Verify shock timing and regional exposure, then find similarly exposed controls or another unaffected period.']],
  anticipation:[['政策生效前已有预期反应，t = −1 可能已受影响。','Anticipatory behavior may already affect the t = −1 reference year.'],
    ['核对公告、执行和行为变化的先后，补收公告前的观测。','Check announcement, implementation, and behavior dates, and recover observations from before the announcement.']],
  spillover:[['对照地区可能受到跨区溢出，其变化不能代表未受影响的情况。','Spillovers may affect regions used as comparisons.'],
    ['核对通勤、供应链或相邻地区暴露，寻找可信的低暴露对照。','Check commuting, supply-chain, or neighboring exposure and identify credible low-exposure comparisons.']],
  incomplete:[['至少一个地区缺少所需年度的就业人口比，无法用完整的前后观测估计。','At least one region lacks a required annual employment rate. Its before-and-after observations are incomplete.'],
    ['核查同口径原表及修订，补收缺失观测并列出仍有缺口的地区与年份。','Check the original series and revisions, recover matching observations, and list the region-years that are still missing.']],
}
const years=[-3,-2,-1,0,1,2]
const groupKeys=['treated','control'] as const
const valid=(value:unknown):value is number=>typeof value==='number'&&Number.isFinite(value)
const rate=(value:unknown):value is number=>valid(value)&&value>=0&&value<=100
const fmt=(value:number,places=2)=>new Intl.NumberFormat('en',{maximumFractionDigits:places}).format(value)
const signed=(value:number)=>value===0?'0':(value<0?'−':'+')+fmt(Math.abs(value))
const yearLabel=(year:number)=>year<0?'−'+Math.abs(year):String(year)
const estimateValid=(value:Contrast|null):value is Contrast=>!!value &&
  [value.treated,value.control,value.estimate,value.se].every(valid) && value.se>=0

function Timeline({rows,staggered}:{rows:Period[],staggered:boolean}){
  const {zh}=useLanguage()
  const zoom=usePlotWindow(rows.length,2)
  const selected=rows[zoom.cursor]
  const shown=rows.slice(zoom.lo,zoom.hi+1)
  const value=(n:number|null)=>rate(n)?fmt(n)+'%':'—'
  const reading='t = '+yearLabel(selected.period)+(zh?' · 处理地区 ':' · Treated ')+value(selected.treated)+
    (zh?' · 对照地区 ':' · Comparison ')+value(selected.control)
  const values=rows.flatMap(row=>[row.treated,row.control]).filter(rate)
  const min=values.length?Math.min(...values):0
  const max=values.length?Math.max(...values):100
  const delta=Math.max(max-min,.4)
  const interval=10**Math.floor(Math.log10(delta/3))
  const step=([1,2,2.5,5,10].find(i=>interval*i>=delta/3)??10)*interval
  const low=Math.max(0,Math.floor((min-delta*.12)/step)*step)
  const high=Math.min(100,Math.ceil((max+delta*.12)/step)*step)
  const x=(period:number)=>70+(period-years[zoom.lo])*490/(zoom.hi-zoom.lo)
  const y=(value:number)=>194-(value-low)/(high-low)*153
  const ticks=[0,1,2,3].map(i=>low+(high-low)*i/3)
  const path=(key:typeof groupKeys[number])=>{
    let joining=false
    return shown.map(row=>{
      const value=row[key]
      if(!rate(value)){joining=false;return ''}
      const current=`${joining?'L':'M'} ${x(row.period)} ${y(value)}`
      joining=true
      return current
    }).join(' ')
  }
  return <figure className="policyTimeline">
    <figcaption>
      <strong>{zh?'就业人口比的年度轨迹':'Employment-to-population rates over time'}</strong>
      <span>{zh?'地区等权平均 · %':'Equal weight per region · %'}</span>
    </figcaption>
    <ul className="policyLegend">
      <li><i data-group="treated"/>{zh?'处理地区':'Treated regions'}</li>
      <li><i data-group="control"/>{zh?'对照地区':'Comparison regions'}</li>
      <li><i data-group="reference"/>{zh?'参考年 t = −1':'Reference year t = −1'}</li>
    </ul>
    {values.length?<svg viewBox="0 0 604 232" {...zoom.slider(zh?'两组就业人口比，参考年为负一年，逐年原值见下表。':'Two employment rate series with year minus one marked. Values appear in the table.',reading,i=>x(years[i]))}>
      {x(0)<=560&&<rect className="policyPost" x={Math.max(70,x(0))} y="28" width={579-Math.max(70,x(0))} height="166"/>}
      {x(-1)>=70&&x(-1)<=560&&<rect className="policyReference" x={x(-1)-10} y="28" width="20" height="166"/>}
      {ticks.map((tick,i)=><g key={i}>
        <line className="policyGrid" x1="70" x2="579" y1={y(tick)} y2={y(tick)}/>
        <text x="55" y={y(tick)+5} textAnchor="end">{fmt(tick,1)}</text>
      </g>)}
      {x(0)>=70&&x(0)<=560&&<><line className="policyIntervention" x1={x(0)} x2={x(0)} y1="27" y2="195"/>
      <text className="policyInterventionText" x={Math.min(414,x(0)+10)} y="20">{staggered?(zh?'演示基准':'Time marker'):(zh?'政策生效':'Policy begins')}</text></>}
      <Crosshair x={x(selected.period)} y={rate(selected.treated)?y(selected.treated):null} left={70} right={579} top={28} bottom={194}/>
      {groupKeys.map(key=><g key={key} className="policyGroup" data-group={key}>
        <path d={path(key)}/>
        {shown.map(row=>rate(row[key])?<circle key={row.period} cx={x(row.period)} cy={y(row[key])} r="4.5"/>:null)}
      </g>)}
      {years.slice(zoom.lo,zoom.hi+1).map(year=><text key={year} x={x(year)} y="220" textAnchor="middle">{yearLabel(year)}</text>)}
    </svg>:<p>{zh?'六个年度均缺少可显示的组均值。':'No group mean is available for the six years.'}</p>}
    {!!values.length&&<>
      <div aria-live="polite">{reading}</div>
      {zoom.controls(i=>'t = '+yearLabel(years[i]),(a,b)=>rows.slice(a,b+1).some(r=>rate(r.treated)||rate(r.control)))}
    </>}
    <p>{staggered?(zh?'t = 0 仅为图上的时间标记，各地区实施年份不同。':'The t = 0 line is a time marker. Adoption years differ by region.'):
      (zh?'t = 0 为同步生效年，−1 为生效前一年。':'Policy starts in all treated regions at t = 0. Year −1 is the previous year.')}{' '}
      {zh?'折线在缺值处断开。':'Lines break where values are missing.'}</p>
  </figure>
}

function Estimates({primary,alternative,placebo}:{primary:Contrast,alternative:Contrast,placebo:Contrast}){
  const {zh}=useLanguage()
  const cards:Array<{title:Words,window:Words,result:Contrast}>=[
    {title:['基准比较','Primary comparison'],
      window:['生效后三年（0、1、2）均值减 −1 年','Mean of years 0, 1 and 2 minus year −1'],result:primary},
    {title:['更换参考期','Alternative reference'],
      window:['生效后三年均值减生效前三年均值','Mean of all three post-policy years minus all three pre-policy years'],result:alternative},
    {title:['提前安慰剂','Pre-policy placebo'],
      window:['只比较生效前 −2 年减 −3 年','Uses only year −2 minus year −3'],result:placebo},
  ]
  return <section className="policyEstimates" aria-label={zh?'组间变化差':'Between-group differences'}>
    <h3>{zh?'两组变化量的差':'Between-group differences'}</h3>
    <p>{zh?'先算每个地区的前后差，再用处理组地区均值减去对照组地区均值。标准误按地区相互独立计算。':
      'Calculate each region’s change, then subtract the comparison-group mean change from the treated-group mean change. Standard errors assume independent regions.'}</p>
    <div className="policyCards">{cards.map(({title,window,result})=><article key={title[1]}>
      <h4>{title[zh?0:1]}</h4>
      <p>{window[zh?0:1]}</p>
      <strong>{signed(result.estimate)} <small>{zh?'百分点':'pp'}</small></strong>
      <dl>
        <div><dt>{zh?'处理组变化':'Treated change'}</dt><dd>{signed(result.treated)}</dd></div>
        <div><dt>{zh?'对照组变化':'Comparison change'}</dt><dd>{signed(result.control)}</dd></div>
        <div><dt>{zh?'地区独立标准误':'Independent-region SE'}</dt><dd>{fmt(result.se)}</dd></div>
      </dl>
    </article>)}</div>
    <p>{zh?'安慰剂和参考期更换只能提示敏感性。生效前走势相近也不能确认平行趋势。':
      'The placebo and alternative reference probe sensitivity. Similar pre-policy trajectories cannot establish parallel trends.'}</p>
  </section>
}

function policyHeadline(primary:Contrast|null,zh:boolean){
  if(!features.A)return zh?'政策前后，两组如何变化？':'How did the two groups change?'
  if(!primary)return zh?'这组样例只能描述变化，无法估计政策效果':'This example supports only a descriptive comparison'
  const relation=primary.estimate>0?['高于','higher than']:primary.estimate<0?['低于','lower than']:['等于','equal to']
  return zh?'合成样例中，处理组的就业人口比变化'+relation[0]+'对照组':
    'The change in the employment share was '+relation[1]+' the comparison group’s in this simulation'
}

export function PolicyResults({run}:{run:PolicyRun}){
  const {zh}=useLanguage()
  const rows=years.map(period=>{
    const match=run.series.find(row=>row.period===period)
    return {period,treated:match?.treated??null,control:match?.control??null}
  })
  const {primary,alternative,placebo}=run
  const estimate=run.scenario==='clean'&&!run.reasons.length&&run.status==='estimated'&&run.treated===12&&run.controls===12&&
    rows.every(row=>rate(row.treated)&&rate(row.control))&&estimateValid(primary)&&estimateValid(alternative)&&estimateValid(placebo)
  const [why,next]=gaps[run.scenario]
  const unit=zh?'百分点':'pp'
  const reference=rows[2]
  const relative=(current:number|null,base:number|null)=>rate(current)&&rate(base)?signed(current-base):'—'
  return <section className="policyResults">
    <div className="policyResultsHead">
      <div><p>{features.A&&<><ExecutiveLabel/>　</>}{zh?'合成数据演示':'Synthetic data demonstration'}</p>
        <h2>{policyHeadline(estimate?primary:null,zh)}</h2></div>
      <p>{zh?`处理地区 ${run.treated} · 对照地区 ${run.controls}`:
        `${run.treated} treated regions · ${run.controls} comparison regions`}</p>
    </div>
    <p className="policyScope">{zh?'所有地区、政策与观测均为合成样例，仅用于核对比较方法。不能据此得出真实政策结论。':
      'All regions, policies and observations are synthetic examples for checking the comparison method. They provide no evidence about real policy effects.'}</p>
    <Timeline key={run.scenario} rows={rows} staggered={run.scenario==='staggered'}/>
    {!estimate&&<section className="policyMissing" role="status">
      <h3>{zh?'只展示描述性比较':'Descriptive comparison only'}</h3>
      <p>{why[zh?0:1]}</p>
      <p><strong>{zh?'补证途径':'What to verify next'}</strong> · {next[zh?0:1]}</p>
    </section>}
    <section className="policyData">
      <h3>{zh?'相对参考年的生效前走势':'Pre-policy changes from the reference year'}</h3>
      <p>{zh?`各组的年度均值减去本组 −1 年均值（${unit}）。破折号表示缺少对照所需的值。`:
        `Each group’s annual mean minus its own year −1 mean (${unit}). A dash indicates a missing input.`}</p>
      <table>
        <thead><tr><th scope="col">{zh?'年份':'Year'}</th><th scope="col">{zh?'处理地区':'Treated regions'}</th><th scope="col">{zh?'对照地区':'Comparison regions'}</th>
          {estimate&&<th scope="col">{zh?'变化量的差':'Difference in changes'}</th>}</tr></thead>
        <tbody>{rows.slice(0,3).map(row=>{
          const contrast=run.pretrend?.find(point=>point.period===row.period)
          const difference=contrast&&estimateValid(contrast)?contrast.estimate:
            rate(row.treated)&&rate(reference.treated)&&rate(row.control)&&rate(reference.control)
              ?(row.treated-reference.treated)-(row.control-reference.control):null
          return <tr key={row.period}><th scope="row">t = {yearLabel(row.period)}</th>
            <td>{relative(row.treated,reference.treated)}</td><td>{relative(row.control,reference.control)}</td>
            {estimate&&<td>{valid(difference)?signed(difference):'—'}</td>}</tr>
        })}</tbody>
      </table>
      <details>
        <summary>{zh?'六期组均值（%）':'Group means for all six years (%)'}</summary>
        <table>
          <thead><tr><th scope="col">{zh?'年份':'Year'}</th><th scope="col">{zh?'处理地区':'Treated regions'}</th><th scope="col">{zh?'对照地区':'Comparison regions'}</th></tr></thead>
          <tbody>{rows.map(row=><tr key={row.period}><th scope="row">t = {yearLabel(row.period)}</th>
            <td>{rate(row.treated)?fmt(row.treated):'—'}</td><td>{rate(row.control)?fmt(row.control):'—'}</td></tr>)}</tbody>
        </table>
      </details>
    </section>
    {estimate&&<Estimates primary={primary} alternative={alternative} placebo={placebo}/>}
  </section>
}
