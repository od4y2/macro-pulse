import {useMemo,useState,type ReactNode} from 'react'
import {useLanguage} from './Language.tsx'
import {dateLabel,metrics,type Economy,type Metric} from './model.ts'
import {pairDirection,pairKey,readPairs,type PairView} from './pairReading.ts'
import type {Study} from './Research.tsx'
import {researchNumber} from './researchFormat.ts'
import {PairAudit} from './PairEvidence.tsx'
import {showInsights} from './display.ts'
import './insights.css'

export function usePairReading(study:Study){
  return useMemo(()=>showInsights?readPairs(study):null,[study])
}

type Reading=NonNullable<ReturnType<typeof readPairs>>

export function usePairSample(study:Study){
  const reading=usePairReading(study)
  const [selection,setSelection]=useState<{source:Study,view:PairView}>()
  const requested=selection?.source===study?selection.view:'all'
  const stats=requested==='later'?reading?.later:requested==='marked'?reading?.excluding:null
  const view:PairView=stats?requested:'all'
  const ids=stats&&new Set(stats.rows.map(p=>pairKey(p.row)))
  // Preserve the formal study, fit, IDs, ZIP and inference. The projection only
  // supplies points and the refitted line for the exploratory figures.
  const chart=stats&&ids?{...study,line:stats.line,points:study.points.filter(p=>ids.has(pairKey(p)))}:study
  return {reading,view,stats,chart,select:(view:PairView)=>setSelection({source:study,view})}
}
type Projection=ReturnType<typeof usePairSample>

function comparisonText({comparison:c,r}:Reading,zh:boolean){
  if(!c)return ''
  const next=pairDirection(c.n,c.r)
  if(next==='small')return zh?'剩余配对太少，暂不判断方向。':'too few pairs remain to interpret the direction.'
  if(next==='near')return zh?'线性相关接近零。':'the linear correlation is close to zero.'
  if(Math.abs(r)<.1||c.r*r<0)return zh?(c.r>0?'呈正相关。':'呈负相关。'):
    (c.r>0?'the correlation is positive.':'the correlation is negative.')
  const change=Math.abs(c.r)-Math.abs(r)
  if(Math.abs(change)<.05)return zh?'相关方向相同，相关系数相差不到 0.05。':
    'the sign is unchanged and the two coefficients differ by less than 0.05.'
  return change>0?(zh?'相关方向不变，线性关系更强。':'the association has the same sign and is stronger.'):
    (zh?'相关方向不变，线性关系更弱。':'the association has the same sign and is weaker.')
}

export function PairInsights({study,reading,economies,scatter=true,figure,sections,recheck,projection,locked}:{
  study:Study,reading:Reading|null,economies:Economy[],scatter?:boolean
  figure?:ReactNode,sections?:ReactNode,recheck?:(start:string)=>void
  projection?:Projection,locked?:boolean
}){
  const {zh,tr}=useLanguage()
  if(!reading)return null
  const {request:req,frequency}=study
  const {cross,r,n,first,last,comparison:c}=reading
  const selected=projection?.stats
  const active=projection?.view??'all'
  const sample=selected??reading
  const audit=study.evidence?.[active]
  const {examples,meanX,meanY,opposite}=sample
  const [example]=examples
  const grouped=examples.length>1
  const country=(iso:string)=>tr(economies.find(e=>e.iso===iso)?.name??iso)
  const date=(p:string)=>tr(dateLabel(p,frequency))
  const dated=(p:string)=>date(p)+(zh&&frequency==='annual'?' 年':'')
  const span=(start:string)=>start===last?date(start):date(start)+'–'+date(last)
  const unit=frequency==='annual'?'年':frequency==='quarterly'?'季':'月'
  const enUnit=frequency==='annual'?'year':frequency==='quarterly'?'quarter':'month'
  function measure(id:Metric,transform:string){
    const label=id==='health_expenditure_pct_gdp'?(zh?'卫生支出占 GDP 比重':'Health spending as a share of GDP'):
      !zh&&id==='internet_users_pct'?'Internet use':tr(metrics[id].label)
    if(transform==='yoy')return zh?label+'同比变化率':'YoY change in '+label
    if(transform==='pp_change')return zh?label+'的'+unit+'度变化':'Change in '+label
    return label
  }
  const x=measure(req.x_indicator,req.x_transform),y=measure(req.y_indicator,req.y_transform)
  const lag=req.lag_steps
  const earlier=lag?(zh?(lag===1?'前一'+unit:'前 '+lag+' '+unit)+'的':' ('+lag+' '+enUnit+(lag===1?'':'s')+' earlier)'):''
  const subject=zh?earlier+x+(/^[a-z]/i.test(y)?'与 ':'与')+y:x+earlier+' and '+y
  const period=(start:string)=>span(start)+(zh&&frequency==='annual'?' 年':'')
  // On the full chart, call out a near-zero later reading only with its dates.
  // A selected chart always describes its own points, even after an omission.
  const contrast=!selected&&Math.abs(r)>=.3&&reading.later?.direction==='near'?reading.later:null
  const finding=contrast??sample
  const weak=Math.abs(finding.r)<.3
  const direction=finding.direction==='small'?(zh?'的配对太少，暂不判断方向':' have too few pairs to assess the direction'):
    finding.direction==='near'?(zh?'几乎没有线性关系':' show little linear correlation'):
    zh?'呈'+(weak?'弱':'')+(finding.r>0?'正':'负')+'相关':
      ' show a '+(weak?'weak ':'')+(finding.r>0?'positive':'negative')+' correlation'
  const scope=active==='marked'?(zh?'去掉标记点后，':' without the marked pairs'):
    contrast||active==='later'?(zh?(contrast?'只看 ':'')+period(finding.first)+'，':' in '+period(finding.first)):''
  const context=cross?(zh?'跨经济体':'Across economies'):country(req.country_order[0])
  const value=(v:number,i:number)=>{
    const axis=study.axes[i]
    const suffix=axis==='change in pp'?(zh?' 个百分点':' pp'):
      axis==='per 100 people'?(zh?' 个/百人':' per 100 people'):
      axis==='YoY %'||axis.startsWith('%')?'%':' '+tr(axis)
    return researchNumber(v)+suffix
  }
  function row(label:string,count:number,coefficient:number){
    return <div className="pairEstimate">
      <span>{label}</span><span>{count}{zh?' 组':' pairs'}</span><strong><span>r = </span>{researchNumber(coefficient,3)}</strong>
      {figure&&<div className="coefficientScale" aria-hidden="true"><i style={{left:50+50*Math.min(0,coefficient)+'%',width:50*Math.abs(coefficient)+'%'}}/></div>}
    </div>
  }
  const explanation=comparisonText(reading,zh)
  const markedLabel=reading.examples.map(p=>date(p.y_period)).join(zh?'、':', ')
  const activeSpan=sample.first===sample.last?date(sample.first):date(sample.first)+'–'+date(sample.last)
  const shifted=c?.kind==='later'?n-c.n:0
  const near=c?.kind==='without'?reading.checks.filter(item=>item.r!==null&&item.omitted!==c.omitted&&
    Math.abs(Math.abs(item.r-r)-Math.abs(c.r-r))<.005):[]
  const viewOptions:{key:PairView,name:string,n:number,r:number}[]=[
    {key:'all',name:zh?'完整样本':'Full sample',n,r},
    ...(reading.excluding?[{key:'marked' as const,name:zh?'仅去掉标记点':'Omit marked pairs',n:reading.excluding.rows.length,r:reading.excluding.r}]:[]),
    ...(c?.kind==='later'?[{key:'later' as const,name:zh?'从 '+dated(c.first)+'起':'From '+date(c.first),n:c.n,r:c.r}]:[]),
  ]
  const alternate=c?.kind==='later'?span(c.first):c?(zh?'去掉':'Without ')+country(c.omitted.country_iso3):''
  const observed=(name:string,mean:number,i:number)=>{
    const numbers=examples.map(p=>i===0?p.x_value:p.y_value)
    const lo=Math.min(...numbers),hi=Math.max(...numbers)
    const a=value(lo,i),b=value(hi,i),m=value(mean,i)
    const relation=a===m||b===m?(zh?'均值为 '+m:'mean '+m):lo>mean?
      (zh?'高于均值 '+m:'above the mean of '+m):(zh?'低于均值 '+m:'below the mean of '+m)
    const observation=a===b?(zh?'为 ':/[a-z]s$/.test(name)?' were ':' was ')+a:(zh?'为 '+a+' 至 '+b:' ranged from '+a+' to '+b)
    return name+observation+(zh?'，'+relation+'。':', '+relation+'.')
  }
  return <section className={'mpInsights pairedInsights'+(figure?' leadFinding':'')} aria-label="MacroPulse Insights">
    {!figure&&<div className="insightStamp">MacroPulse Insights · {context} · {tr(frequency)}</div>}
    <h4 className={scope?'scopedFinding':undefined}>
      {zh&&scope}{subject}{figure&&zh&&finding.direction!=='small'?<em>{direction}</em>:direction}{!zh&&scope}
    </h4>
    {selected?<p className="pairTakeaway" role="status">
      {active==='marked'?(zh?'仅去掉'+(lag?'纵轴日期为':'')+' '+markedLabel+(frequency==='annual'?' 年':'')+'的数据':'Omitting only pairs with '+markedLabel+' on the Y axis'):
        (zh?'去掉最早的 '+shifted+' 组数据':'Omitting the first '+shifted+(shifted===1?' pair':' pairs'))}
      {zh?'，相关系数从 ':' changes r from '}{researchNumber(r,3)}{zh?' 变为 ':' to '}{researchNumber(selected.r,3)}{zh?'。':'. '}
    </p>:contrast?<p className="pairTakeaway">
      {zh?period(first)+'，'+earlier+x+'较高时，'+y+'往往'+(r>0?'也较高':'较低')+'。去掉前 5 年，相关系数从 '+
          researchNumber(r,3)+' 变为 '+researchNumber(contrast.r,3)+'。':
        'The correlation was '+researchNumber(r,3)+' in '+period(first)+' and '+researchNumber(contrast.r,3)+' in '+period(contrast.first)+'.'}
    </p>:<>
    {!c&&figure&&<p className="pairTakeaway">{span(first)} · {zh?'仅描述当前样本的线性关系，相关性不能证明因果关系。':'Historical association does not establish causation.'}</p>}
    {c&&<p className="pairTakeaway">
      {c.kind==='later'?(zh?'把起点从 '+dated(first)+'移到 '+dated(c.first)+'，':'With '+date(c.first)+' as the start date, '):
        (zh?'逐一排除经济体后，去掉'+country(c.omitted.country_iso3)+'时，':
          'When excluding '+country(c.omitted.country_iso3)+', ')}
      {zh?'相关系数从 '+researchNumber(r,3)+' 变为 '+researchNumber(c.r,3)+'。':'the correlation changes from '+researchNumber(r,3)+' to '+researchNumber(c.r,3)+'. '}{!zh?explanation.replace(/^./,s=>s.toUpperCase()):explanation}
      {near.length>0&&<> {zh?'变化幅度接近的还有 ':'Similar shifts occur without '}
        {near.map(t=>country(t.omitted.country_iso3)+' (r = '+researchNumber(t.r,3)+')').join(zh?'、':', ')}{zh?'。':'.'}</>}
    </p>}
    </>}
    {sample.direction==='small'&&<p>{zh?'只有 '+sample.n+' 组配对，单个观测就可能明显改变结果。':'With only '+sample.n+' pairs, a single observation can change the result substantially.'}</p>}
    <div className={figure?'studyFigure':undefined}>
      {figure}
      <div className="pairEstimates">
        {figure&&<small>{zh?'皮尔逊相关系数':'Pearson correlation'}</small>}
        {row(span(first),n,r)}
        {selected?row(active==='marked'?(zh?'去掉标记点':'Omit marked'):alternate,selected.rows.length,selected.r):c&&row(alternate,c.n,c.r)}
        {figure&&c?.kind==='later'&&<button type="button" disabled={!recheck} onClick={()=>recheck?.(c.first)}>
          {zh?'用 '+dated(c.first)+'作为起点':'Start at '+date(c.first)}　↗</button>}
        {figure&&!c&&<small>{cross?(reading.checks.length?
          (zh?'逐国排除结果接近或部分无法计算，见下表。':'Changes are small or some estimates are unavailable. See the table below.'):
          (zh?'逐国排除至少需要 5 组有效配对。':'At least five pairs are needed for leave-one-out checks.')):
          (zh?'起点后移五年后，需至少 10 组有效配对且两项指标均有变化。':'A five-year shift requires 10 remaining pairs and variation in both measures.')}</small>}
      </div>
    </div>
    {projection&&!cross&&viewOptions.length>1&&<div className="pairChecks">
      <div role="group" aria-label={zh?'切换图中样本':'Choose chart sample'}>
        {viewOptions.map(o=><button key={o.key} type="button" data-check={o.key} aria-pressed={o.key===active} disabled={locked}
          onClick={()=>projection.select(o.key)}>
          <span>{o.name}</span><strong>{o.n}{zh?' 组':' pairs'} · r = {researchNumber(o.r,3)}</strong>
        </button>)}
      </div>
      <p>{markedLabel&&(zh?'原图标记 '+markedLabel+'。':'Marked Y dates are '+markedLabel+'. ')}
        {c?.kind==='later'&&(zh?'起点后移五年会排除 '+shifted+' 组。':'Moving the start five years excludes '+shifted+' pairs. ')}
        {c?.kind==='later'&&reading.excluding&&shifted!==reading.examples.length&&
          (zh?'仅去掉标记点时，r = '+researchNumber(reading.excluding.r,3)+'。':
            'Dropping only marked pairs gives r = '+researchNumber(reading.excluding.r,3)+'. ')}
        {zh?'各项对照均从完整样本独立复算，仅供探索。':'Each exploratory check starts from the full sample. '}
        {markedLabel&&(zh?'标记不代表数据有误。':'Marked pairs are examples, not errors.')}</p>
    </div>}
    {cross&&reading.checks.length>0&&<div className="omitRows">
      <details><summary>{zh?'逐国排除对照':'Leave one economy out'} · {reading.checks.length}</summary>
        <table>
          <thead><tr><th>{zh?'排除对象':'Excluded'}</th><th>n</th><th>r</th><th>Δr</th></tr></thead>
          <tbody><tr><th>{zh?'完整样本':'Full sample'}</th><td>{n}</td><td>{researchNumber(r,3)}</td><td>—</td></tr>
          {reading.checks.map(({omitted,n,r:next})=><tr key={omitted.country_iso3}
            className={c?.kind==='without'&&(omitted===c.omitted||near.some(t=>t.omitted===omitted))?'maxShift':''}>
            <th>{country(omitted.country_iso3)}</th><td>{n}</td>
            {next==null?<td colSpan={2}>{zh?'剩余样本变动不足':'Too little variation'}</td>:<>
              <td>{researchNumber(next,3)}</td><td>{next>r?'+':''}{researchNumber(next-r,3)}</td></>}
          </tr>)}</tbody>
        </table>
        <p>{zh?'每次只去掉一个经济体。Δr 为新系数减去完整样本系数，变化幅度相差不足 0.005 视为接近。':
          'Δr is the change from the full sample after dropping one economy. Absolute shifts within 0.005 are shown together.'}</p>
      </details>
    </div>}
    {sections}
    {example&&<div className="pairExample" id={figure?'study-reading':undefined} tabIndex={figure?-1:undefined}>
      <strong>{scatter&&!selected&&<span className="pairMarker" aria-hidden="true"/>}
        {selected&&(zh?'当前样本示例 · ':'Current sample example · ')}
        {cross?country(example.country_iso3)+' · ':''}{lag?dated(example.x_period)+' → ':grouped?date(example.y_period)+'–':''}
        {dated(examples[examples.length-1].y_period)}
      </strong>
      <p>{lag?dated(example.x_period)+' ':''}{observed(x,meanX,0)}{' '}
        {lag?dated(example.y_period)+' ':''}{observed(y,meanY,1)}</p>
    </div>}
    <details key={study.sampleId} id={figure&&!example?'study-reading':undefined} tabIndex={figure&&!example?-1:undefined}>
      <summary>{zh?'核对依据与反例':'Check evidence and exceptions'}
        {!!audit?.aggregation.length&&(zh?' · 各年纳入期数':' · Annual coverage')}
        {audit?.pace&&(zh?' · 增长分组':' · Growth groups')}</summary>
      <div className="insightBody">
        <div className="pairEvidence" data-sample={active}>
          <strong>{zh?'当前样本':'Current sample'} · {activeSpan} · n = {sample.n} · r = {researchNumber(sample.r,3)}</strong>
          <p>{zh?'X 均值 ':'Mean X '}{value(meanX,0)} · {zh?'Y 均值 ':'Mean Y '}{value(meanY,1)}</p>
          {opposite?<p>{zh?'在 '+sample.n+' 组配对中，有 '+opposite.count+' 组'+
            (sample.r<0?'的两项数值都高于或都低于各自的均值。':'出现了一项高于均值、另一项低于均值的情况。'):
            'In '+opposite.count+' of '+sample.n+' pairs, the two measures were '+(sample.r<0?'both above or both below their respective means.':'on opposite sides of their respective means.')}</p>:
            <p>{sample.direction==='small'?(zh?'不足 5 组配对，暂不判断方向或统计反例。':'Fewer than five pairs. We omit directional claims and exception counts.'):
              (zh?'线性相关接近零，没有明确的方向可供核对反例。':'The correlation is close to zero, so there is no clear pattern to check for exceptions.')}</p>}
          {opposite?.example&&<p>{zh?'与当前样本整体方向不同的一个例子':'One exception in the current sample'} · {country(opposite.example.row.country_iso3)}<br/>
            {dated(opposite.example.row.x_period)} {x} {value(opposite.example.row.x_value,0)}<br/>
            {dated(opposite.example.row.y_period)} {y} {value(opposite.example.row.y_value,1)}</p>}
        </div>
        {audit&&audit.n===sample.n&&audit.r!==null&&Math.abs(audit.r-sample.r)<1e-7&&
          <PairAudit evidence={audit} sources={study.sources} embedded/>}
        <p>{zh?'r 是皮尔逊相关系数。这里将 |r| 小于 0.1 称为接近零，0.1 至不足 0.3 称为弱相关。这些描述不能判断统计显著性或因果关系。':
          'r is the Pearson correlation. We describe |r| below 0.1 as near zero and 0.1 to under 0.3 as weak. These labels do not establish significance or causation.'}</p>
        {c?.kind==='without'&&<p>{zh?'每次去掉一个经济体，重新计算均值和相关系数。这里展示 r 变化绝对值最大的一次。':
          'Each economy is omitted in turn. The example shows the largest absolute change in r after recomputing both means.'}</p>}
        {example&&!cross&&<p>{zh?'将两项数值分别减去各自均值，计算偏差的乘积。在与总体相关方向一致的配对中，示例取乘积绝对值最大'+
          (grouped?'的三组。三个点对应连续三年，且在以两项均值为交点的同一象限内。':'的一组。'):
          'Examples have the largest absolute products of deviations from the two means in the direction of the correlation.'+
          (grouped?' The three leading pairs fall in consecutive years in the same quadrant. Ranges cover those three years.':'')}</p>}
        {grouped&&examples.map(p=><div key={p.y_period} className="insightRate">
          <span>{dated(p.y_period)}</span><span>X {value(p.x_value,0)}</span><span>Y {value(p.y_value,1)}</span>
        </div>)}
        {selected&&<div className="pairBaseline">
          <strong>{zh?'完整样本基准':'Full sample baseline'} · {span(first)} · n = {n} · r = {researchNumber(r,3)}</strong>
          <p>{zh?'X 均值 ':'Mean X '}{value(reading.meanX,0)} · {zh?'Y 均值 ':'Mean Y '}{value(reading.meanY,1)}</p>
        </div>}
        {!cross&&<p>{zh?'后移起点时，从完整样本首个配对的 Y 日期往后移 5 个日历年，保留原截止期、变换及滞后。剩余至少 10 组且两项都有变化时，才列出复算结果。':
          'The later sample starts five calendar years after the first matched Y date in the full sample. It keeps the same end, transformations and lag. It needs at least 10 pairs and variation on both axes.'}</p>}
        <details>
          <summary>{zh?'原始数值与样本编号':'Exact values and sample ID'}</summary>
          <strong>{zh?'当前样本':'Current sample'} · n = {sample.n}</strong>
          {opposite?.example&&<p>
            X ({opposite.example.row.x_period}) = {opposite.example.row.x_value}<br/>
            Y ({opposite.example.row.y_period}) = {opposite.example.row.y_value}<br/>
            (X − x̄) × (Y − ȳ) = {opposite.example.value}</p>}
          <p>X · {x} · {tr(study.axes[0])} · x̄ = {meanX}<br/>Y · {y} · {tr(study.axes[1])} · ȳ = {meanY}</p>
          <small>{zh?'完整样本编号':'Full sample ID'} · {study.sampleId}</small>
        </details>
      </div>
    </details>
  </section>
}
