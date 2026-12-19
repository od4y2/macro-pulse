import {useState} from 'react'
import {ArrowDown,ArrowRight,ChevronRight} from 'lucide-react'
import {useLanguage} from './Language.tsx'
import {useQuery} from './api.ts'
import {compactValue, dateLabel, metrics, queryId, type Snapshot} from './model.ts'
import {studyHref,validYear,type Plan} from './studyPlan.ts'
import {Scatter,type Study} from './Research.tsx'
import {useRevealResult,visitSection} from './StudyFields.tsx'
import {PairedTrend} from './PairedTrend.tsx'
import './pairedStudy.css'

export type ComparisonReading={span:string,n:number,r:number|null,changes:boolean}
type Props={
  snapshot:Snapshot,country:string,plan:Plan,rates:boolean,previous?:ComparisonReading,
  apply:(changes:boolean,prior:ComparisonReading,dates?:{start:string,end:string})=>void
}

export function PairSteps({navigation}:{navigation?:{step:2|3,go:(step:2|3)=>void,href?:string}}){
  const {zh}=useLanguage()
  const labels=zh?['确认指标','同期对比','调整对比','深入研究']:['Measures','Compare','Explore','Research']
  const active=navigation?.step??1
  return <ol className="pairSteps" aria-label={zh?'研究步骤':'Research steps'}>
    {labels.map((label,i)=>{
      const content=<><b>{i+1}</b>{label}</>
      return <li key={i} aria-current={i+1===active?'step':undefined}>
        {i>0 && <ChevronRight size={15} aria-hidden="true"/>}
        {!navigation || (i===3 && !navigation.href)?<span>{content}</span>:
          i===3?<a href={navigation.href}>{content}<ArrowRight size={14}/></a>:
          <button type="button" onClick={()=>i===0?visitSection('pair-setup'):navigation.go(i===1?2:3)}>
            {content}{i===2 && <ArrowDown size={14}/>}
          </button>}
      </li>
    })}
  </ol>
}

export function PairedStudy({snapshot,...props}:Props){
  const {tr,zh}=useLanguage()
  const {plan,country}=props
  const params=new URLSearchParams({...plan,country})
  const {data,error,loading}=useQuery<Study>('/api/research?'+params,queryId(snapshot))
  const ref=useRevealResult(!!data || !!error,'start')
  return <div className="guideResult pairedStudy" ref={ref}>
    {loading && <p role="status">{zh?'正在匹配两项指标的共同期间…':'Matching observations by period…'}</p>}
    {error && <p role="alert">{tr(error)}</p>}
    {data && (data.notice?<p role="status">{tr(data.notice)}</p>:
      <Findings key={data.sampleId} data={data} {...props}/>)}
  </div>
}

function Findings({data,country,plan,rates,previous,apply}:Omit<Props,'snapshot'> & {data:Study}){
  const {zh,tr}=useLanguage()
  const {request,points,frequency,fit}=data
  const changes=plan.tx==='pp_change'
  const chart=rates && frequency==='annual'
  const [view,show]=useState(chart?'trend':'scatter')
  const [step,setStep]=useState<2|3>(previous?3:2)
  const start=plan.start?.slice(0,4)??'',end=plan.end?.slice(0,4)??''
  const [from,setFrom]=useState(start),[to,setTo]=useState(end)
  const dirty=from!==start || to!==end
  const invalid=(from && !validYear(from)) || (to && !validYear(to)) || (from && to && from>to)
  const href=dirty?undefined:studyHref(country,plan)+'&fromPair=1'
  function go(next:2|3){
    setStep(next)
    visitSection(next===2?'pair-result':'pair-adjust')
  }
  // Charts, table, interpretation and the continuation link must all refer
  // to the same study. Never join two independent "latest" values.
  if(request.mode!=='time_series' || request.lag_steps!==0 || request.x_indicator!==plan.x || request.y_indicator!==plan.y ||
     request.x_transform!==plan.tx || request.y_transform!==plan.ty || request.country_order.join(',')!==country ||
     points.some(p=>p.country_iso3!==country || p.x_period!==p.y_period)){
    return <p role="alert">{zh?'返回的样本与所选方案不一致，请重新分析。':'The sample does not match these settings. Run again.'}</p>
  }
  const rows=[...points].sort((a,b)=>a.y_period.localeCompare(b.y_period))
  const n=rows.length
  const [a,b]=[request.x_indicator,request.y_indicator].map(id=>tr(metrics[id].label))
  const unit=changes?(zh?' 个百分点':' pp'):'%'
  const units=chart?[unit,unit]:data.axes.map(u=>tr(u))
  const date=(p:string)=>tr(dateLabel(p,frequency))
  const span=n?[...new Set([date(rows[0].y_period),date(rows[n-1].y_period)])].join('–'):''
  const r=n>=3 && typeof fit.pearson_r==='number' && Number.isFinite(fit.pearson_r)?fit.pearson_r:null
  const direction=r===null?'':Math.abs(r)<.1?(zh?'线性相关接近零':'Near-zero linear correlation'):
    r>0?(zh?'呈正相关':'Positive correlation'):(zh?'呈负相关':'Negative correlation')
  const explanation=r===null?(n<3?
    (zh?'少于 3 组同期观测，无法可靠计算相关系数。可扩大年份范围。':'Fewer than three pairs. Widen the period to assess correlation.'):
    (zh?'至少一项没有足够变动，无法计算相关系数。':'Insufficient variation to calculate a correlation.')):
    Math.abs(r)<.1?(zh?'在所选期间，两项指标的线性关系很弱。':'The selected sample shows little linear association.'):
    changes?(zh?a+'的年度变化高于其平均值时，'+b+'的年度变化往往'+(r>0?'也高于':'低于')+'其平均值。':
      'Larger changes in '+a+' tended to coincide with '+(r>0?'larger':'smaller')+' changes in '+b+'.'):
    (zh?a+'较高的时期，'+b+'往往'+(r>0?'也较高。':'较低。'):
      'Higher '+a+' tended to coincide with '+(r>0?'higher':'lower')+' '+b+'.')
  const views=[...(chart?[['trend',zh?'同期走势':'Trends']]:[]),['scatter',zh?'关系散点图':'Scatter plot'],['table',zh?'同期数据表':'Matched values']]
  const reading={span,n,r,changes}
  const method=(delta:boolean)=>delta?(zh?'逐年变化':'Yearly changes'):frequency==='annual'?
    (zh?'当年数值':'Annual values'):(zh?'当期数值':'Period values')
  const lastYear=n?+rows[n-1].y_period.slice(0,4):0
  function period(first:string,last:string){
    apply(changes,reading,{start:first && first+'-01-01',end:last && last+'-12-31'})
  }
  return <>
    <PairSteps navigation={{step,go,href}}/>
    <div className="pairLayout">
      <section className="pairReading" aria-labelledby="pair-result">
        <h3 id="pair-result" tabIndex={-1}>{a} × {b} · {method(changes)}</h3>
        {!n?<p className="guideIssues" role="status">{zh?'这段时间没有可配对的数据。请扩大年份范围或更换指标。':'No shared observations. Widen the period or change a measure.'}</p>:<>
          <div className="pairFinding" role="status">
            <div><strong>{direction || (zh?'样本不足':'Insufficient data')}</strong>
              <span>{country} · {span} · {n}{zh?' 组同期数据':' matched pairs'}</span>
            </div>
            <div><strong>{r===null?'—':r.toFixed(3)}</strong><span>{zh?'皮尔逊相关系数 r':'Pearson correlation r'}</span></div>
            {previous && previous.n>0 && <div className="pairPrevious">
              {zh?'上次对比':'Previous'} · {previous.span} · {method(previous.changes)} · {previous.n}{zh?' 组':' pairs'} · r = {previous.r===null?'—':previous.r.toFixed(3)}
            </div>}
          </div>
          <p>{explanation} {r!==null && (zh?'相关性无法证明因果，换个时段结果可能不同。':'This association is not causal evidence and may differ across periods.')}</p>
          <div className="pairShortcut">
            {previous && href?<a href={href}>{zh?'下一步 · 深入研究这组指标':'Next · Explore in the lab'}<ArrowRight size={15}/></a>:
              <button type="button" onClick={()=>go(3)}>
                {dirty?(zh?'继续调整时段':'Finish editing dates'):chart && !changes?(zh?'下一步 · 比较逐年变化或换个时段':'Next · Compare changes or dates'):
                  (zh?'下一步 · 换个时段对比':'Next · Compare another period')}<ArrowDown size={15}/></button>}
          </div>
          <div className="pairViews" role="group" aria-label={zh?'查看分析':'Analysis views'}>
            {views.map(([key,label])=><button type="button" key={key} aria-pressed={view===key} className="secondary" onClick={()=>show(key)}>{label}</button>)}
          </div>
          {view==='trend' && <PairedTrend rows={rows} labels={[a,b]} unit={unit}/>}
          {view==='scatter' && <Scatter study={data}/>}
          {view==='table' && <div className="labTable" tabIndex={0}>
            <table aria-label={zh?'同期数据表':'Matched values'}>
              <thead><tr><th>{zh?'期间':'Period'}</th><th>{a} ({units[0].trim()})</th><th>{b} ({units[1].trim()})</th></tr></thead>
              <tbody>{rows.slice().reverse().map(p=><tr key={p.y_period}><th scope="row">{date(p.y_period)}</th>
                <td>{compactValue(p.x_value)}</td><td>{compactValue(p.y_value)}</td></tr>)}</tbody>
            </table>
          </div>}
        </>}
      </section>
      <div className="pairNext">
        <section className="pairExplore" aria-labelledby="pair-adjust" onFocus={()=>setStep(3)}>
          <div className="pairKicker">{zh?'第 3 步 · 调整对比':'Step 3 · Explore'}
            {!previous && <span>{zh?'下一步':'Next'}</span>}</div>
          <h3 id="pair-adjust" tabIndex={-1}>{chart && !changes?(zh?'两项指标会一起涨跌吗？':'Do the two measures rise and fall together?'):
            (zh?'换个时段，关系还一样吗？':'Does the relationship hold in another period?')}</h3>
          {chart && <>
            <p>{changes?(zh?'两项各自减去上年值，单位为百分点。缺少上年值的年份会跳过。':'Each rate minus its prior-year value, in percentage points. Years without a base are skipped.'):
              (zh?'切换到逐年变化，看各项比上年变了多少。':'Try yearly changes to compare how much each rate moved from the previous year.')}</p>
            <div role="group" aria-label={zh?'对比方式':'Comparison method'}>
              {[false,true].map(delta=><button type="button" className="secondary" key={String(delta)} disabled={dirty}
                aria-pressed={changes===delta} onClick={()=>{if(changes!==delta)apply(delta,reading)}}>
                {delta?(zh?'比较逐年变化':'Yearly changes'):(zh?'比较当年数值':'Annual values')}</button>)}
            </div>
          </>}
          <form onSubmit={e=>{e.preventDefault();if(dirty && !invalid)period(from,to)}}>
            <div className="pairDates">
              <label>{zh?'对比起始年':'Start year'}<input type="number" min="1801" max="2200" value={from}
                placeholder={zh?'最早':'First'} onChange={e=>setFrom(e.target.value)}/></label>
              <label>{zh?'对比截止年':'End year'}<input type="number" min="1801" max="2200" value={to}
                placeholder={zh?'最新':'Last'} onChange={e=>setTo(e.target.value)}/></label>
            </div>
            {dirty?<div className="pairDateActions">
              <button className="labPrimary" disabled={!!invalid}>{zh?'更新时段':'Apply dates'}</button>
              <button type="button" onClick={()=>{setFrom(start);setTo(end)}}>{zh?'取消':'Cancel'}</button>
            </div>:<div className="pairDateActions">
              {n>0 && +rows[0].y_period.slice(0,4)<lastYear-9 &&
                <button type="button" onClick={()=>period(String(lastYear-9),String(lastYear))}>
                  {zh?'只看 ':'Try '}{lastYear-9}–{lastYear}<ArrowRight size={14}/></button>}
              {(start || end) && <button type="button" onClick={()=>period('','')}>{zh?'全部年份':'All years'}</button>}
            </div>}
            {invalid && <p role="alert">{zh?'请核对年份和先后顺序。':'Check the years and their order.'}</p>}
          </form>
        </section>
        <section className="pairContinue">
          <div className="pairKicker">{zh?'第 4 步 · 深入研究':'Step 4 · Research'}
            {previous && !dirty && <span>{zh?'下一步':'Next'}</span>}</div>
          <h3>{zh?'两项指标的变化有先后吗？':'Does one measure lead the other?'}</h3>
          <p>{dirty?(zh?'请先更新时段或取消修改，再继续研究。':'Apply or cancel your date edits before continuing.'):
            (zh?'沿用当前设置，分析滞后关系'+(data.spans.length?'、比较不同时段':'')+'，还可以保存研究方案。':'Keep these settings to compare lags'+(data.spans.length?' and periods':'')+', or save the study.')}</p>
          {href && <a className="labPrimary" href={href}>{zh?'带着这组指标继续研究':'Continue with this pair'}<ArrowRight size={16}/></a>}
        </section>
      </div>
    </div>
  </>
}
