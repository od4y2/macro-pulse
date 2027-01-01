import { Loading } from '../shared/Loading.tsx'
import {annualCounts,annualHeadline} from '../comparison/annualHeadline.ts'
import {auditTable,surveyAudit} from './annualGap.ts'
import {download} from '../comparison/comparisonFormat.ts'
import { Finding } from '../comparison/Finding.tsx'
import { useLayoutEffect, useRef } from 'react'
import { useMatrixExecutive } from '../comparison/MatrixExecutive.tsx'
import { features } from '../shared/features.ts'
import { isRate } from '../shared/evidence.ts'
import { fivePlan, annualGap, annualTable, rateEvidence, summarizeYears } from './annualGap.ts'
import { useQuery } from '../shared/api.ts'
import { ComparisonNotes } from '../charts/ChartDesk.tsx'
import { CrossPlan } from '../app/CrossPlan.tsx'
import type { Matrix } from '../comparison/comparisonTypes.ts'
import { annualStudyPath, guideHref } from './guideRoute.ts'
import { useLanguage } from '../shared/Language.tsx'
import { metrics, queryId, type Snapshot } from '../shared/model.ts'
import { researchNumber } from './researchFormat.ts'
import type { Draft } from './studyPlan.ts'
import './economyStudy.css'

type Plan=Extract<Draft,{topic:'economies'}>
type Result=NonNullable<ReturnType<typeof annualGap>>
const span=(first:string,last:string)=>first===last?first:first+'–'+last
function units(per100:boolean,zh:boolean){
  const unit=per100?(zh?'个/百人':'per 100 people'):'%'
  const diff=per100?unit:zh?'个百分点':'pp'
  const amount=(n:number)=>researchNumber(n)+(per100?' '+unit:unit)
  return {unit,diff,amount}
}

function Split({result,names,year,onSplit}:{result:Result,names:string[],year?:string,onSplit:(year:string)=>void}){
  const {zh}=useLanguage()
  const {rows,split}=result
  const {amount,diff}=units(result.per100,zh)
  const selected=rows.findIndex(r=>r.year===year)
  const at=selected>0?selected:split
  const left=summarizeYears(rows.slice(0,at))!,right=summarizeYears(rows.slice(at))!
  const flipped=left.gap*right.gap<0
  const movement=(v:number)=>v===0?(zh?'持平':'was unchanged'):
    (zh?(v>0?'上升 ':'下降 '):(v>0?'rose ':'fell '))+researchNumber(Math.abs(v))+' '+diff
  return <div className="gapSplit">
    <div className="gapControls">
      <h4>{zh?'换个分界年，结论还成立吗？':'Does the lead change across periods?'}</h4>
      <label>{zh?'后段从哪年开始':'Start of second period'}
        <select value={rows[at].year} onChange={e=>onSplit(e.target.value)}>
          {rows.slice(1).map(p=><option key={p.year} value={p.year}>{p.year}</option>)}
        </select>
      </label>
    </div>
    {year&&selected<=0&&<p role="status">{zh?'原分界年缺少可比数据，已按本批次重新分段。':'The original split is unavailable. A new split is shown for this batch.'}</p>}
    <div className="gapSegments" aria-live="polite">
      {[left,right].map(s=><div key={s.first}>
        <small>{span(s.first,s.last)} · {s.n}{zh?' 年':' yrs'}</small>
        <strong>{s.n>1&&(zh?'均值 · ':'Mean · ')}{lead(s.gap,names,zh,diff)}</strong>
        <span>{names[0]} {amount(s.a)} · {names[1]} {amount(s.b)}</span>
      </div>)}
    </div>
    <p>{flipped&&(zh?'两段平均值的高低顺序反转了。':'The leader changes between periods. ')}
      {zh?'与前段相比，':'Compared with the first period, the mean for '}
      {names[0]}{zh?'的均值':' '}{movement(right.a-left.a)}{zh?'，':', and the mean for '}{names[1]}{zh?'的均值':' '}{movement(right.b-left.b)}{zh?'。':'.'}</p>
    {!year&&<small>{split!==Math.floor(rows.length/2)?
      (zh?'默认以最近一次连续领先的起始年分段，仅作描述。':'The initial split marks the latest switch to a sustained lead. It is descriptive.'):
      (zh?'默认按共同观测年数分为两段。':'The default split divides the matched years by count.')}</small>}
  </div>
}

function lead(gap:number,names:string[],zh:boolean,diff:string){
  if(!gap)return zh?'两国持平':'Both were equal'
  return names[gap>0?0:1]+(zh?'高出 ':' was higher by ')+researchNumber(Math.abs(gap))+' '+diff
}

// The same calendar question has the same answer in the lab and on the chart.
export function EconomyAnswer({d,plan,snapshot,onSplit,rolling,onRows,onApply,original}:{
  d:Matrix,plan:Plan,snapshot:Snapshot,onSplit?:(year:string)=>void,rolling?:boolean,
  onApply?:(p:Plan)=>void,original?:Matrix|null,
  onRows?:(event:React.ToggleEvent<HTMLDetailsElement>)=>void
}){
  const {zh,tr}=useLanguage()
  const compact=!onSplit
  const {country,peer,metric,period}=plan
  const dates=period?.through?{from:period.from,through:period.through}:undefined
  const evidence=features.A&&isRate(metric)?rateEvidence(d,[country,peer],metric,snapshot,dates??'All',plan,original):null
  const brief=useMatrixExecutive(features.A&&!evidence&&!compact?d:undefined,snapshot,metric,'Trend',true)
  if(evidence&&'reason' in evidence){
    const reasons={
      empty:zh?'两国没有共同观测年，请核对各地覆盖或改选经济体。':'No shared years. Check coverage or change the selection.',
      period:zh?'原表年份与所选年窗不符，无法核对均值。':'The annual dates do not match the selected window. The means cannot be verified.',
      definition:zh?'经济体、来源、频率或单位与所选口径不符，无法比较。':'Check the selected economies, source, frequency and units before comparing.',
      conflict:zh?'同一年有不一致的读数或版本，无法确定应采用哪条记录。':'Conflicting readings or vintages for the same year prevent a unique match.',
      invalid:zh?'原表存在无效读数，无法计算均值。':'An invalid reading prevents calculation of the means.',
    }
    return <><p role="status">{reasons[evidence.reason]}</p>
      {(plan.omit||plan.ten)&&<details><summary>{zh?'未核实的原表，暂停保存和导出':'Unverified raw table. Saving and export paused.'}</summary>
        {d.periods.map((p,i)=><p key={i}>{p} · {d.cells.map((r,j)=>d.countries[j]+' '+(r[i]?.value??'—')).join(' / ')}</p>)}
      </details>}</>
  }
  const result=evidence??annualGap(d,country,peer,dates)
  if(!result)return compact?null:<p role="alert">{zh?'返回的口径或年份与方案不符，请重新核对。':'The response does not match the requested series and dates.'}</p>
  const {total,run,tail}=result
  const more=dates||compact?<a className="secondary" href={guideHref({topic:'economies',country,peer,metric})}>
    {dates||rolling?(zh?'查看全部年份':'Explore all years'):(zh?'修改比较条件':'Edit comparison')} →</a>:<details>
    <summary>{zh?'改选经济体或指标':'Change economies or measure'}</summary>
    <CrossPlan initial={plan} snapshot={snapshot} lab/>
  </details>
  if(!total)return <div className="economyAnswer">
    <p role="status">{zh?'两国没有共同观测年，无法比较。':'No shared observations for this pair.'}</p>{more}
  </div>
  // Rolling charts use a cutoff per series. Only the span of the matched
  // observations is reproducible as a single closed calendar interval.
  const href=guideHref(rolling?{...plan,period:{from:total.first,through:total.last}}:plan)
  if(compact&&!plan.intent&&total.n===1)return <a className="secondary" href={href}>{zh?'核对该年原值':'Check this year’s values'} →</a>
  const {unit,diff,amount}=units(result.per100,zh)
  const missing=dates?result.missing:result.missing.filter(y=>y>total.first&&y<total.last)
  const names=[country,peer].map(id=>tr(snapshot.economies.find(e=>e.iso===id)?.name??id))
  const label=metric==='health_expenditure_pct_gdp'?(zh?'卫生支出占 GDP 比重':'Health spending as a share of GDP'):tr(metrics[metric].label)
  const window=dates?span(dates.from,dates.through):span(total.first,total.last)
  const n=total.n
  const years=total.n===1?total.first:span(total.first,total.last)
  const reversal=!plan.omit&&tail&&tail.gap*total.gap<0
  const audit=evidence??surveyAudit(d,[country,peer],dates??'All',plan)
  if(!audit&&plan.intent)return <p role="alert">{zh?'共同年份或口径已变化，请重新确认。':'Matched years or definitions changed. Review the selection.'}</p>
  const focus=plan.intent&&!evidence?annualHeadline({...result,total,intent:plan.intent},names,label,zh):null
  const headline=focus?<><h3 data-goal={focus.primary}>{focus.title}</h3><p>{focus.text} {focus.perspective}</p></>:evidence?<Finding e={evidence} snapshot={snapshot} lab
    five={onApply?restore=>{
      const p=fivePlan(evidence,restore)
      if(p)onApply({topic:'economies',country,peer,metric,intent:'mean',...p})
    }:undefined}
    onOmit={onApply?omit=>onApply({...plan,omit,sample:omit?plan.sample??result.rows.map(r=>r.year):undefined,split:undefined}):undefined}/>:brief??<>
    <div className="insightStamp">{window} · {label} · {n}{zh?' 个共同观测年':n===1?' matched year':' matched years'}</div>
    <h3>{n===1?total.first+(zh?' 年，':' · '):zh?'按年均值，':'On average, '}{lead(total.gap,names,zh,diff)}</h3>
  </>
  const averages=<>
    {n>1&&(evidence||brief)&&<strong>{evidence?.sameRoundedMean?(zh?'按当前精度，两国均值均约为 ':'Both means round to ')+amount(total.a):
      (zh?'按年均值，':'On average, ')+lead(total.gap,names,zh,diff)}</strong>}
    <p><b>{names[0]} {amount(total.a)}</b> · <b>{names[1]} {amount(total.b)}</b>
      {n>1&&<>　{annualCounts(total,names,zh)}{zh?'。':'. '}</>}
    </p>
    {n>1&&(run||reversal)&&<p className="gapCaveat">
      {run&&(zh?span(run.first,run.last)+' 年，'+names[run.gap>0?0:1]+'连续 '+(+run.last- +run.first+1)+' 年更高。':
        names[run.gap>0?0:1]+' was higher every year in '+span(run.first,run.last)+'. ')}
      {reversal&&(zh?'仅去掉起始年 '+total.first+'，其余 '+tail.n+' 年的平均值就变为'+lead(tail.gap,names,zh,diff)+'。':
        'Dropping just '+total.first+' reverses the average gap over the other '+tail.n+' years. '+lead(tail.gap,names,zh,diff)+'.')}
    </p>}
  </>
  if(compact)return <div className="economyAnswer" data-compact>
    {headline}{averages}
    <a href={href}>{zh?'核对逐年数据':'Check annual values'} →</a>
  </div>
  return <div className="economyAnswer">
      <div className="annualStudy" data-paired={!!evidence&&n>=3||undefined}>
        {headline}
        <div className="annualCheck">
          {evidence&&n>=3&&<h4>{plan.omit?(zh?'对照均值':'Trial means'):zh?'全期均值':'Period averages'} <span>{years}</span></h4>}
          {averages}
          {missing.length>0&&<details>
            <summary>{zh?'缺少共同观测，未计入均值':'Years without both values, excluded from means'} · {missing.length}</summary>
            <p>{missing.join(zh?'、':', ')}</p>
          </details>}
          {n>=3&&<Split result={result} names={names} year={plan.split} onSplit={onSplit}/>}
        </div>
      </div>
      <small>{n>1&&(zh?'每个共同年等权。均值之差保留正负方向，逐年高低可能相互抵消。':'Each matched year has equal weight. Annual differences retain their signs and can cancel out. ')}
        {metric==='unemployment_rate'&&(zh?'失业率以各国劳动力为分母，无法据此比较失业人数。':'Unemployment is a share of each labor force. Rates alone cannot tell us which country has more people unemployed. ')}
        {metric==='youth_unemployment_rate'&&(zh?'分母为各国 15–24 岁劳动力。':'Each denominator is the labor force aged 15–24. ')}
        {metric==='cpi_inflation'&&n>1&&(zh?'这里比较年通胀率，无法据此比较物价水平。':'Annual inflation rates do not measure relative price levels. ')}
        {metric==='neet_rate'&&(zh?'各国青年年龄范围和在学状态的调查时点可能不同。':'Age bands and reference periods for education can differ. ')}
        {Array.from(new Set(d.cells.flat().map(p=>p.source).filter(Boolean))).join(' / ')} · {snapshot.batch_id.slice(0,12)}</small>
      {audit&&<button className="secondary" onClick={()=>download('annual-'+metric,snapshot,auditTable(d,result,audit))}>{plan.omit||plan.ten?(zh?'对照 · ':'Trial · '):''}{zh?'逐年复算 CSV':'Annual audit CSV'}</button>}
      <details onToggle={onRows}>
        <summary>{zh?'核对逐年原值与差距':'Check annual values and gaps'} · {window}</summary>
        {n>1&&<p>{zh?'两国均值之差':'Signed difference of means'} · {country} − {peer} ≈ {researchNumber(total.a,5)} {unit} − {researchNumber(total.b,5)} {unit} ≈ {researchNumber(total.gap,5)} {diff} · {zh?'以原值计算，缺失年不计入。':'Computed before rounding, excluding unmatched years.'}</p>}
        <div className="labTable" tabIndex={0}>
          <table>
            <thead><tr><th>{zh?'年份':'Year'}</th><th>{names[0]} ({unit})</th><th>{names[1]} ({unit})</th>
              <th>{country} − {peer} ({result.per100?unit:zh?'百分点':'pp'})</th></tr></thead>
            <tbody>{annualTable(d,result).map(({year,gap,cells})=><tr key={year}>
              <th scope="row">{year}{year===plan.omit&&(zh?' × 对照剔除':' × excluded')}</th>
              {cells.map((cell,j)=><td key={j}>{cell?.value??'—'}</td>)}
              <td>{gap==null?'—':(gap>0?'+':'')+(+gap.toFixed(3)===gap?researchNumber(gap,3):String(gap))}</td>
            </tr>)}</tbody>
          </table>
        </div>
      </details>
      {n<3&&more}
      {n>=2&&<ComparisonNotes d={d} snapshot={snapshot} metric={metric} view="Trend" original={!!plan.omit}/>}
  </div>
}

export function EconomyStudy({snapshot,plan,reveal,onApply}:{snapshot:Snapshot,plan:Plan,reveal:boolean,onApply:(plan:Plan)=>void}){
  const {zh,tr}=useLanguage()
  const path=annualStudyPath(plan)
  const key=queryId(snapshot)+path
  const {data,error,loading:reading}=useQuery<Matrix>(path,queryId(snapshot))
  const base=useQuery<Matrix>(plan.ten?annualStudyPath({...plan,period:plan.ten.period}):null,queryId(snapshot))
  const loading=reading||base.loading
  const panel=useRef<HTMLDivElement>(null)
  useLayoutEffect(()=>{
    if(!loading&&history.state?.annualRows===key){
      const rows=panel.current?.querySelector<HTMLDetailsElement>('.economyAnswer > details')
      if(rows){
        rows.open=true
        rows.querySelector('summary')?.focus()
        return
      }
    }
    if(reveal&&!loading){
      panel.current?.focus({preventScroll:true})
      panel.current?.scrollIntoView({block:'start'})
    }
  },[loading,reveal,key])
  // Native toggle events do not bubble. Listen only on the annual table.
  function keepRows(event:React.ToggleEvent<HTMLDetailsElement>){
    const rows=event.currentTarget
    if(rows.isConnected)history.replaceState({...history.state,annualRows:rows.open?key:null},'')
  }
  return <div className="guideResult economyResult" tabIndex={-1} ref={panel} aria-busy={loading}>
    {loading?<Loading kind="chart" label={zh?'正在核对两国的共同年份…':'Matching shared observations…'}/>:
      error||data?.blocked?<p role="alert">{tr(error||data!.blocked!)}</p>:
        data&&<EconomyAnswer d={data} original={base.data} plan={plan} snapshot={snapshot} onApply={onApply} onRows={keepRows} onSplit={split=>onApply({...plan,split})}/>}
  </div>
}
