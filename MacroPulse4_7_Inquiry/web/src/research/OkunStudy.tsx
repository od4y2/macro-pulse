import { Loading } from '../shared/Loading.tsx'
import { SaveFinding } from '../workspace/SaveFinding.tsx'
import { OkunResult } from './OkunResult.tsx'
import { useState } from 'react'
import { useLanguage } from '../shared/Language.tsx'
import { useQuery } from '../shared/api.ts'
import { metrics, queryId, type Metric, type Snapshot } from '../shared/model.ts'
import { Country, useRevealResult } from './StudyFields.tsx'
import { okunHref, okunQuery, readOkun, validWindow, type Okun, type OkunPlan } from './okun.ts'
import './okun.css'

function Inputs({data:d}:{data:Okun}){
  const {zh,tr}=useLanguage()
  const reason:Record<string,string>=zh?
    {boundary:'窗内无上年',previous:'缺上年总体失业率',unemployment:'缺当年总体失业率',growth:'缺实际增速'}:
    {boundary:'prior year outside window',previous:'prior unemployment missing',unemployment:'unemployment missing',growth:'growth missing'}
  const blocked=d.reason==='admission'||d.reason==='conflict'
  return <div className="okunInputs">
    {d.synthetic&&<strong>{zh?'合成演示数据，不代表真实经济体。':'Synthetic demonstration, not an actual economy.'}</strong>}
    <p role="status"><strong>{d.country} · {zh?'原始年份':'Input years'} {d.start??'—'}–{d.end??'—'} · {zh?'有效配对':'Matched'} n = {d.n}</strong>
      {!!d.n&&<> · {d.rows[0].year}–{d.rows.at(-1)!.year}</>}</p>
    {!blocked&&d.rows.length>0&&<small>{zh?'首个配对年':'First matched year'} · {d.rows[0].year} ·
      {' '}{zh?'总体失业率':'Unemployment'} {d.rows[0].year-1} → {d.rows[0].year} · {d.rows[0].previous}% → {d.rows[0].u}%</small>}
    {blocked?<p role="alert">{zh?'来源、版本或年度口径不可核实，已停止推断。':'Unverified sources, versions or frequency. No inference.'}</p>:
      d.n<20||d.gaps.length>0?<p>{d.n<10?(zh?'少于 10 对，不判断方向。':'Fewer than 10 pairs. No direction assessed. '):
        (zh?'仅描述，不作区间判断。':'Descriptive only. No interval assessment. ')}
        {zh?'区间至少需要 20 个连续配对年。':'An interval needs at least 20 consecutive matched years.'}</p>:null}
    {['constant','degenerate','residuals','covariance'].includes(d.reason??'')&&<p>{zh?'变量、残差或协方差的变异不足，无法可靠估计区间。':'Variation, residuals or covariance do not support an interval.'}</p>}
    {d.excluded.length>0&&<details>
      <summary>{zh?'未纳入':'Excluded'} · {d.excluded.length}{zh?' 年':' years'}{d.gaps.length>0&&' · '+(zh?'中间缺年 ':'Gaps ')+d.gaps.join(', ')}</summary>
      {d.excluded.map(r=><div key={r.year}>{r.year} · {r.reasons.map(k=>reason[k]).join(' / ')}</div>)}
    </details>}
    {d.sources.map(s=><small key={s.code}>{tr(metrics[s.indicator as Metric].label)} · {s.system} {s.code} · {s.versions.join(', ')}</small>)}
    <small>{d.method} · {d.batch.slice(0,12)} · {zh?'上游版本未锁定':'Upstream vintage unpinned'}</small>
  </div>
}

type Route=NonNullable<ReturnType<typeof readOkun>>
type Props={snapshot:Snapshot,onGuideChange?:(href:string,country:string,dirty:boolean)=>void}
function Form({snapshot,route,onGuideChange}:Props&{route:Route}){
  const {zh}=useLanguage()
  const [plan,set]=useState(route.plan)
  const [run,execute]=useState(route.run)
  const valid=validWindow(plan)
  const {data,error,loading}=useQuery<Okun>(valid?okunQuery(plan,run):null,queryId(snapshot))
  const result=useRevealResult(run&&!!data,'start')
  function change(patch:Partial<OkunPlan>,estimate=false){
    const next={...plan,...patch}
    set(next)
    execute(estimate)
    const dirty=!validWindow(next)
    onGuideChange?.(dirty?location.search:okunHref(next,estimate,route.back),next.country,dirty)
  }
  return <div className="mpLab studyGuide okunStudy">
    <section>
      <div className="guideTitle"><h2>{zh?'实际 GDP 增速较高的年份，失业率的年度变化是否更低？':
        'Is the annual change in unemployment lower in years of faster real GDP growth?'}</h2>
        {route.back&&<a href={route.back}>{zh?'返回原比较':'Back to comparison'}</a>}</div>
      <p>{zh?'逐年比较同一经济体。实际 GDP 年增速（%）对应当年总体失业率减上年总体失业率（百分点）。主规格看同期，滞后一年仅作探索。':
        'One economy, one observation per year. Match real GDP growth (%) with total unemployment minus its prior-year rate (pp). Same-year growth is primary. A one-year lag is exploratory.'}</p>
      <p>{zh?'预期斜率为负。区间全正与预期相反，包含零则方向未定。劳动参与率和生产率也可能影响关系。':
        'Expected slope below zero. An entirely positive interval contradicts this expectation. An interval including zero leaves direction open. Participation and productivity may also matter.'}</p>
      <div className="okunFields">
        <Country snapshot={snapshot} allowEmpty={false} value={plan.country} select={country=>change({country})}/>
        {(['start','end'] as const).map(k=><label key={k}>{k==='start'?(zh?'原始起年':'First input year'):(zh?'原始止年':'Last input year')}
          <input name={k} inputMode="numeric" maxLength={4} placeholder={zh?'全部':'All'} value={plan[k]} onChange={ev=>change({[k]:ev.target.value})}/>
        </label>)}
        <button className="secondary" onClick={()=>change({start:'',end:''})}>{zh?'扩大至可用范围':'Use full available history'}</button>
      </div>
      <small>{zh?'只在所选年份内计算相邻年变化，起年用作基期。普通配对按 Y 日期筛选，可用窗前观测。':
        'Only changes within these years count. The first year supplies the base. Regular pairs filter Y dates and can use earlier observations.'}</small>
      {!valid?<p role="alert">{zh?'请输入顺序正确的两个年份（1801–2200）。':'Enter both years in order (1801–2200).'}</p>:
        loading?<Loading kind="study" label={zh?'核对配对年份…':'Checking annual pairs…'}/>:
        error?<p role="alert">{error}</p>:data&&<>
          <Inputs data={data}/>
          <small>{data.formula}</small>
          {!run&&<div><button type="button" className="labPrimary" disabled={!data.n}
            onClick={()=>change({},true)}>{zh?'按此假设运行':'Run this hypothesis'}</button></div>}
        </>}
    </section>
    {run&&data&&<div ref={result} style={{scrollMarginTop:80}}><OkunResult study={data}>
      {!!data.n&&<SaveFinding key={'save/'+data.batch+'/'+data.sampleId} e={{kind:'okun',data}}/>}
    </OkunResult></div>}
  </div>
}
export function OkunStudy({snapshot,onGuideChange}:Props){
  const {zh}=useLanguage()
  const route=readOkun(new URLSearchParams(location.search),snapshot.economies.map(e=>e.iso))
  return route?<Form onGuideChange={onGuideChange} snapshot={snapshot} route={route}/>:<p role="alert">{zh?'研究链接中的经济体、年窗或参数无效。':'Invalid economy, window or study parameters.'}</p>
}
