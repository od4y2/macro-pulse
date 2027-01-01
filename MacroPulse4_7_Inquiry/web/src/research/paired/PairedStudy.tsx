import { Loading } from '../../shared/Loading.tsx'
import { ExecutiveLabel } from '../../shared/Executive.tsx'
import { features } from '../../shared/features.ts'
import { SaveView } from "../../app/Continue.tsx"
import { comparisonHref, studyHref } from '../studyLinks.ts'
import { Notebook } from "../../workspace/Notebook.tsx"
import { pairLead, PairInsights, usePairSample } from './PairInsights.tsx'
import { guideFinding, guidePeriods, pairLabel, pairPresentation } from './pairPresentation.ts'
import { commonPairs, displayedCorrelation, pairScope, type Matched } from './pairReading.ts'
import { useState } from 'react'
import { ArrowDown, ArrowRight, ChevronRight } from 'lucide-react'
import { useLanguage } from '../../shared/Language.tsx'
import { useQuery } from '../../shared/api.ts'
import { compactValue, queryId, type Snapshot } from '../../shared/model.ts'
import { validYear } from '../guideRoute.ts'
import type { Plan } from '../studyPlan.ts'
import { Scatter } from '../StudyCharts.tsx'
import type { Study } from '../researchTypes.ts'
import { useRevealResult, visitSection } from '../StudyFields.tsx'
import { PairedTrend } from './PairedTrend.tsx'
import { GrowthEvidence } from '../../home/TopicTable.tsx'
import { growthInputs } from './growthInputs.ts'
import { researchNumber } from '../researchFormat.ts'
import './pairedStudy.css'

export type ComparisonReading={span:string,n:number,r:number|null,changes:boolean|'x'|'y',points:Matched[]}
type Props={
  snapshot:Snapshot,country:string,plan:Plan,rates:boolean,previous?:ComparisonReading,
  apply:(changes:boolean|undefined,prior:ComparisonReading,dates?:{start:string,end:string})=>void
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
    {loading && <Loading kind="study" label={zh?'正在匹配两项指标的共同期间…':'Matching observations by period…'}/>}
    {error && <p role="alert">{tr(error)}</p>}
    {data && (data.notice?<p role="status">{tr(data.notice)}</p>:
      <Findings key={data.sampleId} data={data} snapshot={snapshot} {...props}/>)}
  </div>
}

function Findings({data,country,plan,rates,previous,apply,snapshot}:Props & {data:Study}){
  const {zh,tr}=useLanguage()
  const t=pairLabel(zh)
  const projection=usePairSample(data)
  const insight=projection.reading
  const {request,points,frequency,fit}=projection.chart
  const comparable=previous?.points?commonPairs(previous.points,data.points):undefined
  const [locked,lock]=useState(false)
  const distinct=plan.tx!==plan.ty
  const changes:ComparisonReading['changes']=distinct?(plan.tx==='pp_change'?'x':'y'):plan.tx==='pp_change'
  // A percentage and a percentage-point change cannot share a single scale.
  const chart=rates && frequency==='annual' && !distinct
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
  const growth=growthInputs(data,snapshot)
  if(growth===false || request.mode!=='time_series' || request.lag_steps!==0 || request.x_indicator!==plan.x || request.y_indicator!==plan.y ||
     request.x_transform!==plan.tx || request.y_transform!==plan.ty || request.country_order.join(',')!==country ||
     !!request.aggregation!==(plan.annual==='1') || (plan.start&&request.date_range?.[0]!==plan.start) ||
     (plan.end&&request.date_range?.[1]!==plan.end) ||
     request.y_country_iso3!==plan.yCountry || data.points.some(p=>p.country_iso3!==country ||
       p.y_country_iso3!==plan.yCountry || p.x_period!==p.y_period ||
       (plan.start&&p.y_period<plan.start)||(plan.end&&p.y_period>plan.end))){
    return <p role="alert">{t('返回的样本与所选方案不一致，请重新分析。','The sample does not match these settings. Run again.')}</p>
  }
  const {x:a,y:b,date,range}=pairPresentation(data,snapshot.economies,zh,tr,'guide')
  const {rows,span,originalSpan,lastYear}=guidePeriods(points,data.points,range)
  const n=rows.length
  const scope=pairScope(request)
  const aggregate=data.evidence?.all.aggregation[0]
  const unit=changes?t(' 个百分点',' pp'):'%'
  const units=chart?[unit,unit]:data.axes.map(u=>tr(u))
  const r=displayedCorrelation(points,projection.stats?.r??fit.pearson_r)
  const {direction,explanation}=guideFinding(n,r,changes===true,a,b,zh)
  const tableLabel=t('同期数据表','Matched values')
  const nextLabel=t('下一步','Next')
  const views=[...(chart?[['trend',t('同期走势','Trends')]]:[]),['scatter',t('关系散点图','Scatter plot')],['table',tableLabel]]
  const reading:ComparisonReading={span:originalSpan,
    n:data.points.length,r:displayedCorrelation(data.points,fit.pearson_r),changes,points:data.points}
  const method=(delta:ComparisonReading['changes'])=>typeof delta==='string'?
    (delta==='x'?'X Δ (pp) × Y (%)':'X (%) × Y Δ (pp)'):delta?t('逐年变化','Yearly changes'):frequency==='annual'?
    t('当年数值','Annual values'):t('当期数值','Period values')
  function period(first:string,last:string){
    apply(undefined,reading,{start:first && first+'-01-01',end:last && last+'-12-31'})
  }
  return <>
    <PairSteps navigation={{step,go,href}}/>
    <div className="pairLayout">
      <section className="pairReading" aria-labelledby="pair-result">
        {features.A&&n>0&&<ExecutiveLabel/>}
        <h3 id="pair-result" tabIndex={-1}>{a} × {b} · {method(changes)}</h3>
        {growth&&<GrowthEvidence {...growth}/>}
        {!n?<p className="guideIssues" role="status">{t('这段时间没有可配对的数据。请扩大年份范围或更换指标。','No shared observations. Widen the period or change a measure.')}</p>:<>
          <div className="pairFinding" role="status">
            <div><strong>{direction || t('样本不足','Insufficient data')}</strong>
              <span>{scope} · {span} · {n}{t(' 组同期数据',' matched pairs')}</span>
            </div>
            <div><strong>{researchNumber(r,3)}</strong><span>{t('皮尔逊相关系数 r','Pearson correlation r')}</span></div>
            {previous && previous.n>0 && <div className="pairPrevious">
              {t('上次对比','Previous')} · {previous.span} · {method(previous.changes)} · {previous.n}{t(' 组',' pairs')} · r = {researchNumber(displayedCorrelation(previous.points,previous.r),3)}
            </div>}
          </div>
          <p>{pairLead(projection,zh)??explanation} {r!==null && t('相关性无法证明因果，换个时段结果可能不同。','This association is not causal evidence and may differ across periods.')}</p>
          {aggregate&&<p className="pairCoverage">{aggregate.axis==='x'?a:b}
            {t('按每年有效观测取平均，缺失值不补齐。同期数据表列出各年期数。',' uses annual averages of available observations. See matched values for the count in each year.')}</p>}
          {insight&&<button type="button" className="findInsight" onClick={()=>visitSection('pair-insights')}>
            {t('看解读与反例','Read the analysis and exceptions')}<ArrowDown size={15}/></button>}
          {!projection.stats&&frequency==='annual'&&end&&lastYear<Number(end)&&
            <p className="pairCoverage">{zh?'提问截至 '+end+' 年，两项指标最后一次能配对的是 '+lastYear+' 年。后续缺测年份未计入。':
              'Requested through '+end+'. The last matched year is '+lastYear+'. Later years have no pair and are excluded.'}</p>}
          {projection.stats&&<p>{t('当前图表和读数仅供探索。调整时段、变换或分析滞后关系时沿用完整方案。','Exploratory view. Date changes, transformations and lag analysis use the full plan.')}</p>}
          {previous&&comparable&&!projection.stats&&<div className="matchedCheck">
            {comparable.lost.length>0&&<p>{t('本次减少的期间','Dates lost')} · {comparable.lost.map(p=>date(p.y_period)).join(', ')}
              {changes!==previous.changes&&changes?t('。计算变化需要本年及上一年的有效值，不能跨年补算。','. A change requires both this and the preceding year. Gaps are not bridged.'):t('。调整后不在本次有效配对中。','. Outside the new matched set.')}</p>}
            {comparable.added.length>0&&<p>{t('新增期间','Dates added')} · {comparable.added.map(p=>date(p.y_period)).join(', ')}</p>}
            <button type="button" className="secondary" disabled={dirty} aria-pressed={locked} onClick={()=>lock(!locked)}>
              {locked?t('收起共同样本','Hide shared sample'):t('仅用共同期间复算','Recalculate over shared dates')} · {comparable.n}
            </button>
            {locked&&<p role="status">{t('相同日期的两组系数','Both estimates on identical dates')} · {method(previous.changes)} r = {comparable.prior?.toFixed(3)??'—'}
              {' → '}{method(changes)} r = {comparable.current?.toFixed(3)??'—'}
              {(comparable.prior===null||comparable.current===null)&&t('。样本不足或缺少变动。','. Too few pairs or insufficient variation.')}</p>}
            {locked&&comparable.n>0&&<details><summary>{t('核对两组的共同日期','Inspect shared dates')} · {comparable.n}</summary>
              <p>{comparable.dates.map(date).join(' · ')}</p>
            </details>}
          </div>}
          <div className="pairShortcut">
            {previous && href?<a href={href}>{t('分析滞后关系','Analyze lags')}<ArrowRight size={15}/></a>:
              <button type="button" onClick={()=>go(3)}>
                {dirty?t('继续调整时段','Finish editing dates'):chart && !changes?t('调整口径或时段','Change measure or dates'):
                  t('换时段对比','Compare another period')}<ArrowDown size={15}/></button>}
          </div>
          <div className="pairViews" role="group" aria-label={t('查看分析','Analysis views')}>
            {views.map(([key,label])=><button type="button" key={key} aria-pressed={view===key} className="secondary" onClick={()=>show(key)}>{label}</button>)}
          </div>
          {view==='trend' && <PairedTrend key={projection.view} rows={rows} labels={[a,b]} unit={unit}/>}
          {view==='scatter' && <Scatter study={projection.chart} examples={projection.stats?[]:insight?.examples}/>}
          {view==='table' && <div className="labTable" tabIndex={0}>
            <table aria-label={tableLabel}>
              <thead><tr><th>{t('期间','Period')}</th><th>{a} ({units[0].trim()})</th><th>{b} ({units[1].trim()})</th>
                {aggregate&&<th>{aggregate.size===12?t('有效月份','Months'):t('有效季度','Quarters')}</th>}</tr></thead>
              <tbody>{rows.slice().reverse().map(p=><tr key={p.y_period}><th scope="row">{date(p.y_period)}</th>
                <td>{compactValue(p.x_value)}</td><td>{compactValue(p.y_value)}</td>
                {aggregate&&<td>{String(p[aggregate.axis+'_aggregation_n']??'—')}/{aggregate.size}</td>}</tr>)}</tbody>
            </table>
          </div>}
        </>}
      </section>
      <div className="pairNext">
        {n>0 && <Notebook key={JSON.stringify([plan,projection.view,snapshot.batch_id,country])} context={JSON.stringify([scope,plan.x,plan.y,plan.tx,plan.ty,frequency,request.aggregation])}
          rows={rows} batch={snapshot.batch_id} sources={data.sources} title={scope+" · X "+a+" ("+units[0].trim()+") / Y "+b+" ("+units[1].trim()+")"} edit={()=>go(3)}/>}
        <div className="pairTools">
          {n>0&&!dirty&&projection.view==='all'&&<SaveView batch={snapshot.batch_id} link={()=>comparisonHref(country,plan)}/>}
          <section className="pairExplore" aria-labelledby="pair-adjust" onFocus={()=>setStep(3)}>
            <div className="pairKicker">{t('第 3 步 · 调整对比','Step 3 · Explore')}
              {!previous && <span>{nextLabel}</span>}</div>
            <h3 id="pair-adjust" tabIndex={-1}>{chart && !changes?t('两项指标会一起涨跌吗？','Do the two measures rise and fall together?'):
              t('换个时段，关系还一样吗？','Does the relationship hold in another period?')}</h3>
            {rates && frequency==='annual' && <>
              <p>{distinct?t('仅 Δ 轴减上年值。下列操作会同时更改两项的口径。','Only Δ uses the prior year. The options below set both measures.'):
                changes?t('两项各自减去上年值，单位为百分点。缺少上年值的年份会跳过。','Each rate minus its prior-year value, in percentage points. Years without a base are skipped.'):
                t('逐年变化为当年值减上年值。','Yearly change equals this year’s rate minus last year’s.')}</p>
              <div role="group" aria-label={t('对比方式','Comparison method')}>
                {[false,true].map(delta=><button type="button" className="secondary" key={String(delta)} disabled={dirty}
                  aria-pressed={changes===delta} onClick={()=>{if(changes!==delta)apply(delta,reading)}}>
                  {delta?t('比较逐年变化','Yearly changes'):t('比较当年数值','Annual values')}</button>)}
              </div>
            </>}
            <form onSubmit={e=>{e.preventDefault();if(dirty && !invalid)period(from,to)}}>
              <div className="pairDates">
                <label>{t('对比起始年','Start year')}<input type="number" min="1801" max="2200" value={from}
                  placeholder={t('最早','First')} onChange={e=>setFrom(e.target.value)}/></label>
                <label>{t('对比截止年','End year')}<input type="number" min="1801" max="2200" value={to}
                  placeholder={t('最新','Last')} onChange={e=>setTo(e.target.value)}/></label>
              </div>
              {dirty?<div className="pairDateActions">
                <button className="labPrimary" disabled={!!invalid}>{t('更新时段','Apply dates')}</button>
                <button type="button" onClick={()=>{setFrom(start);setTo(end)}}>{t('取消','Cancel')}</button>
              </div>:<div className="pairDateActions">
                {n>0 && +rows[0].y_period.slice(0,4)<lastYear-9 &&
                  <button type="button" onClick={()=>period(String(lastYear-9),String(lastYear))}>
                    {t('只看 ','Try ')}{lastYear-9}–{lastYear}<ArrowRight size={14}/></button>}
                {(start || end) && <button type="button" onClick={()=>period('','')}>{t('全部年份','All years')}</button>}
              </div>}
              {invalid && <p role="alert">{t('请核对年份和先后顺序。','Check the years and their order.')}</p>}
            </form>
          </section>
          <section className="pairContinue">
            <div className="pairKicker">{t('第 4 步 · 深入研究','Step 4 · Research')}
              {previous && !dirty && <span>{nextLabel}</span>}</div>
            <h3>{t('两项指标的变化有先后吗？','Does one measure lead the other?')}</h3>
            <p>{dirty?t('请先更新时段或取消修改，再继续研究。','Apply or cancel your date edits before continuing.'):
              (zh?'沿用当前设置，比较滞后'+(data.spans.length?'和分段结果':'')+'。':'Compare lags'+(data.spans.length?' and periods':'')+' with these settings.')}</p>
            {href && <a className="labPrimary" href={href}>{t('分析滞后关系','Analyze lags')}<ArrowRight size={16}/></a>}
          </section>
        </div>
      </div>
        {n>0&&<div className="pairSupplement" id="pair-insights" tabIndex={-1}>
          <PairInsights study={data} reading={insight} economies={snapshot.economies} scatter={view==='scatter'} projection={projection} locked={dirty}/>
        </div>}
    </div>
  </>
}
