import { useMemo, useState, type ReactNode } from 'react'
import { useLanguage } from '../../shared/Language.tsx'
import { pairLabel, pairPresentation } from './pairPresentation.ts'
import type { Economy } from '../../shared/model.ts'
import { annualMoves, fixedSpending, pairDirection, pairKey, pairScope, readPairs, type PairView } from './pairReading.ts'
import type { Study } from '../researchTypes.ts'
import { researchNumber, slopeAmount } from '../researchFormat.ts'
import { PairAudit } from './PairEvidence.tsx'
import { showInsights } from '../../shared/display.ts'
import '../../workspace/insights.css'

function usePairReading(study:Study){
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
  // supplies points and the descriptive fit for the exploratory figures.
  const chart=stats&&ids?{...study,line:stats.line,points:study.points.filter(p=>ids.has(pairKey(p)))}:study
  const moves=useMemo(()=>{
    const req=study.request
    return reading&&!reading.cross&&!req.lag_steps&&study.frequency==='annual'&&req.x_transform==='level'&&
      req.y_transform==='level'&&study.axes.every(u=>u.startsWith('%'))
      ?annualMoves(stats?.rows.map(p=>p.row)??study.points):null
  },[study,reading,stats])
  return {reading,view,stats,chart,moves,select:(view:PairView)=>setSelection({source:study,view})}
}
type Projection=ReturnType<typeof usePairSample>

// Keep alternative checks descriptive. The pre-existing sensitivity flag
// in the audit has a different, explicitly documented trigger.
function strongestYear(reading:Reading){
  const {r,excluding,range}=reading
  if(!range||!excluding||Math.abs(r)-Math.abs(excluding.r)<.05||
     Math.abs(excluding.r-r)<=Math.max(Math.abs(range.min-r),Math.abs(range.max-r)))return
  return reading.examples[0].y_period.slice(0,4)
}

export function pairLead({reading,stats}:Projection,zh:boolean){
  if(!reading||stats)return
  const year=strongestYear(reading)
  if(!year)return
  const a=researchNumber(reading.r,3),b=researchNumber(reading.excluding!.r,3)
  return zh?'每次排除一年，去掉 '+year+' 年对结果影响最大。其余 '+(reading.n-1)+' 年的相关系数为 '+b+'，全期为 '+a+'。':
    'Omitting '+year+' has the largest effect of any single year. Pearson r changes from '+a+' to '+b+'.'
}

function Interpretation({study,reading,projection,x,y}:{study:Study,reading:Reading,projection?:Projection,x:string,y:string}){
  const {zh}=useLanguage()
  const t=pairLabel(zh)
  const {request:req}=study
  const {rho,r}=projection?.stats??reading
  const moves=projection?.moves
  if(rho===null)return null
  const health=[req.x_indicator,req.y_indicator].includes('health_expenditure_pct_gdp')
  const threshold=health&&moves&&fixedSpending(moves,req.x_indicator==='health_expenditure_pct_gdp'?'x_value':'y_value')
  const rankShift=Math.abs(rho)-Math.abs(r)
  const sign=r*rho<0&&Math.min(Math.abs(r),Math.abs(rho))>=.1
  const rankText=sign?t('两种算法给出的方向相反，少数大幅偏离均值的观测值得单独核对。','The signs differ. Inspect observations far from the means.'):
    Math.abs(rho)<.1?t('排序后几乎看不出同向或反向的规律。','The ranks show little association.'):
    rankShift<=-.05?t('忽略数值之间的距离后，关联减弱。原系数可能受少数大幅波动影响。','The relationship weakens when distances between values are ignored. Large moves may carry extra weight.'):
    rankShift>=.05?t('按高低排序的关系更强，两项数值之间的距离未必成比例。','Ranks are more closely associated. The distances between values need not be proportional.'):
      t('换成排名后，两种系数的绝对值相差不到 0.05。','The two coefficients differ by less than 0.05 in magnitude.')
  const example=moves?.largest
  const times=(n:number)=>n===1?'once':n===2?'twice':n+' times'
  const move=(n:number)=>(n>0?t('上升 ',' rose '):t('下降 ',' fell '))+researchNumber(Math.abs(n))+t(' 个百分点',' pp')
  const remaining=!projection?.stats&&reading.range?reading.excluding?.rho:null
  const disappears=remaining!=null&&Math.abs(remaining)<.1&&Math.abs(rho)>=.1
  return <div className="pairInterpretation">
    <div>
      <strong>{t('只看高低次序，关系还在吗？','Does the pattern survive ranking?')}</strong>
      <p>{t('把每项指标分别排名，斯皮尔曼等级相关系数','Ranking each measure separately gives Spearman’s')} ρ = <b>{researchNumber(rho,3)}</b>{t('。','. ')}
        {remaining!=null&&(zh?'去掉 '+reading.examples[0].y_period.slice(0,4)+' 年再排名，ρ = '+researchNumber(remaining,3)+'。':
          'Re-ranking without '+reading.examples[0].y_period.slice(0,4)+' gives ρ = '+researchNumber(remaining,3)+'. ')}
        {disappears?t('在其余年份，一项指标排在高位时，另一项的排名几乎没有规律。','In the remaining years, high ranks on one measure tell us little about ranks on the other.'):rankText}</p>
    </div>
    {moves&&<div className="pairMoves">
      <strong>{t('两项指标有几次同涨同跌？','How often did both move together?')}</strong>
      <p>{zh?'在 '+moves.n+' 次相邻年份的变化中，同升 '+moves.up+' 次，同降 '+moves.down+' 次，反向 '+moves.opposite+' 次':
          'Across '+moves.n+' consecutive-year changes, both rose '+times(moves.up)+', both fell '+times(moves.down)+' and they moved in opposite directions '+times(moves.opposite)}
        {!!moves.flat&&(zh?'，另有 '+moves.flat+' 次至少一项持平':'. At least one was flat '+times(moves.flat))}{t('。','. ')}
        {example&&<>{example.from}–{example.to}{t(' 年，',' · ')}{x}{move(example.dx)}{t('，',', ')}{y}{move(example.dy)}{t('。','.')}</>}</p>
      <details>
        <summary>{t('核对相邻年变化（百分点）','Verify adjacent-year changes in pp')}</summary>
        <small>{t('只比较两项都有值的相邻日历年。反向示例取两项变化乘积绝对值最大的一组。','Only adjacent matched years count. The example maximizes the absolute product of opposing changes.')}</small>
        {moves.moves.map(p=><div className="insightRate" key={p.to}><span>{p.from}–{p.to}</span>
          <span>X {researchNumber(p.dx,3)}</span><span>Y {researchNumber(p.dy,3)}</span></div>)}
      </details>
    </div>}
    {health&&<div className="pairShare">
      <strong>{t('只靠 GDP 变化，能解释占比变动吗？','Could GDP alone explain the change in share?')}</strong>
      {threshold?<><p>{threshold.from}–{threshold.to}
        {t(' 年，卫生支出占比从 ',' · Health spending went from ')}{researchNumber(threshold.a)}%
        {t(' 变为 ',' to ')}{researchNumber(threshold.b)}%
        {t('，是相邻年份中变动最大的一次。若名义卫生支出不变，名义 GDP 需',' of GDP, the largest change across adjacent years. With nominal spending held fixed, nominal GDP would need to ')}
        <b>{threshold.gdp<0?t('下降 ','fall '):t('增长 ','rise ')}{researchNumber(Math.abs(threshold.gdp))}%</b>
        {t(' 才能解释这一变化。若同期名义 GDP 增速高于 ',' to explain the shift. Nominal spending rose if nominal GDP growth exceeded ')}
        {researchNumber(threshold.gdp)}%{t('，卫生支出金额就有所增加。','.')}</p>
        <small>{t('假设测算，按未舍入的占比计算（上年占比 ÷ 当年占比 − 1）× 100%。需要同口径现价 GDP 验证，不能代入实际 GDP 增速。','Hypothetical threshold using unrounded shares = (prior share ÷ current share − 1) × 100%. Check GDP at current prices. Real GDP growth cannot verify this.')}</small></>:
      <p>{t('即使卫生支出不变，GDP 收缩也会抬高占比。要区分支出增加与分母缩小，需分别核对同年、同币种的现价卫生支出和现价 GDP。这组配对无法单独确定原因。','A fall in GDP can raise the share even if spending stays flat. Check health expenditure and GDP in current prices for the same years and currency. This pair alone cannot separate the two effects.')}</p>
      }
    </div>}
  </div>
}

function comparisonText({comparison:c,r}:Reading,zh:boolean){
  if(!c)return ''
  const t=pairLabel(zh)
  const next=pairDirection(c.n,c.r)
  if(next==='small')return t('剩余配对太少，暂不判断方向。','too few pairs remain to interpret the direction.')
  if(next==='near')return t('线性相关接近零。','the linear correlation is close to zero.')
  if(Math.abs(r)<.1||c.r*r<0)return zh?(c.r>0?'呈正相关。':'呈负相关。'):
    (c.r>0?'the correlation is positive.':'the correlation is negative.')
  const change=Math.abs(c.r)-Math.abs(r)
  if(Math.abs(change)<.05)return t('相关方向相同，相关系数相差不到 0.05。','the sign is unchanged and the two coefficients differ by less than 0.05.')
  return change>0?t('相关方向不变，线性关系更强。','the association has the same sign and is stronger.'):
    t('相关方向不变，线性关系更弱。','the association has the same sign and is weaker.')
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
  const t=pairLabel(zh)
  const {x,y,country,date,dated,range,earlier,yearSuffix}=pairPresentation(study,economies,zh,tr,'insight')
  const fullLabel=t('完整样本','Full sample'),sampleLabel=t('当前样本','Current sample')
  const separator=t('、',', '),changedTo=t(' 变为 ',' to ')
  const span=(start:string)=>range(start,last)
  const lag=req.lag_steps
  const subject=zh?earlier+x+(/^[a-z]/i.test(y)?'与 ':'与')+y:x+earlier+' and '+y
  const period=(start:string)=>span(start)+yearSuffix
  // On the full chart, call out a near-zero later reading only with its dates.
  // A selected chart always describes its own points, even after an omission.
  const contrast=!selected&&Math.abs(r)>=.3&&reading.later?.direction==='near'?reading.later:null
  const finding=contrast??sample
  const weak=Math.abs(finding.r)<.3
  const direction=finding.direction==='small'?t('的配对太少，暂不判断方向',' have too few pairs to assess the direction'):
    finding.direction==='near'?t('几乎没有线性关系',' show little linear correlation'):
    zh?'呈'+(weak?'弱':'')+(finding.r>0?'正':'负')+'相关':
      ' show a '+(weak?'weak ':'')+(finding.r>0?'positive':'negative')+' correlation'
  const scope=active==='marked'?t('去掉标记点后，',' without the marked pairs'):
    contrast||active==='later'?(zh?(contrast?'只看 ':'')+period(finding.first)+'，':' in '+period(finding.first)):''
  const context=cross?t('跨经济体','Across economies'):pairScope(req,country)
  const value=(v:number,i:number)=>{
    const axis=study.axes[i]
    const suffix=axis==='change in pp'?t(' 个百分点',' pp'):
      axis==='per 100 people'?t(' 个/百人',' per 100 people'):
      axis==='YoY %'||axis.startsWith('%')?'%':' '+tr(axis)
    return researchNumber(v)+suffix
  }
  function row(label:string,count:number,coefficient:number){
    return <div className="pairEstimate">
      <span>{label}</span><span>{count}{t(' 组',' pairs')}</span><strong><span>r = </span>{researchNumber(coefficient,3)}</strong>
      {figure&&<div className="coefficientScale" aria-hidden="true"><i style={{left:50+50*Math.min(0,coefficient)+'%',width:50*Math.abs(coefficient)+'%'}}/></div>}
    </div>
  }
  const means=({meanX,meanY}:Pick<Reading,'meanX'|'meanY'>)=>
    <p>{t('X 均值 ','Mean X ')}{value(meanX,0)} · {t('Y 均值 ','Mean Y ')}{value(meanY,1)}</p>
  const explanation=comparisonText(reading,zh)
  const standout=!selected&&strongestYear(reading)
  const otherYears=reading.range
  const moves=projection?.moves
  const onlyRise=moves&&moves.up===1&&moves.n>=4&&moves.moves.find(m=>m.dx>0&&m.dy>0)
  const markedLabel=reading.examples.map(p=>date(p.y_period)).join(separator)
  const coefficient=selected?selected.slope:study.fit.slope
  const slope=typeof coefficient==='number'&&Number.isFinite(coefficient)?coefficient:null
  const per=slopeAmount('1',study.axes[0],zh,tr)
  const effect=slope!==null?slopeAmount(researchNumber(Math.abs(slope),3),study.axes[1],zh,tr):null
  const activeSpan=range(sample.first,sample.last)
  const shifted=c?.kind==='later'?n-c.n:0
  const near=c?.kind==='without'?reading.checks.filter(item=>item.r!==null&&item.omitted!==c.omitted&&
    Math.abs(Math.abs(item.r-r)-Math.abs(c.r-r))<.005):[]
  const viewOptions:{key:PairView,name:string,n:number,r:number}[]=[
    {key:'all',name:fullLabel,n,r},
    ...(reading.excluding?[{key:'marked' as const,name:t('仅去掉标记点','Omit marked pairs'),n:reading.excluding.rows.length,r:reading.excluding.r}]:[]),
    ...(c?.kind==='later'?[{key:'later' as const,name:zh?'从 '+dated(c.first)+'起':'From '+date(c.first),n:c.n,r:c.r}]:[]),
  ]
  const alternate=c?.kind==='later'?span(c.first):c?t('去掉','Without ')+country(c.omitted.country_iso3):''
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
      {!contrast&&standout&&onlyRise&&onlyRise.to===standout?
        (zh?moves.n+' 次年度变化中，'+subject+'只在 '+standout+' 年同时上升':
          'Both measures rose together only in '+standout+' across '+moves.n+' annual changes'):
        !contrast&&standout?(zh?'去掉 '+standout+' 年，'+subject+'的相关性减弱':
        'The correlation between '+subject+' weakens without '+standout):
        <>{zh&&scope}{subject}{figure&&zh&&finding.direction!=='small'?<em>{direction}</em>:direction}{!zh&&scope}</>}
    </h4>
    {standout&&otherYears&&reading.excluding&&<p className="yearInfluence">
      {zh?'保留 '+standout+' 年、单独去掉其他任意一年，r 都在 ':'Omit any single year except '+standout+' and r stays between '}
      {researchNumber(otherYears.min,3)}{t(' 至 ',' and ')}{researchNumber(otherYears.max,3)}
      {zh?' 之间。只去掉 '+standout+' 年，r 从 ':'. Without '+standout+' alone, r changes from '}
      <b>{researchNumber(r,3)}</b>{changedTo}<b>{researchNumber(reading.excluding.r,3)}</b>{t('。','.')}
    </p>}
    {selected?<p className="pairTakeaway" role="status">
      {active==='marked'?(zh?'仅去掉'+(lag?'纵轴日期为':'')+' '+markedLabel+yearSuffix+'的数据':'Omitting only pairs with '+markedLabel+' on the Y axis'):
        (zh?'去掉最早的 '+shifted+' 组数据':'Omitting the first '+shifted+(shifted===1?' pair':' pairs'))}
      {t('，相关系数从 ',' changes r from ')}{researchNumber(r,3)}{changedTo}{researchNumber(selected.r,3)}{t('。','. ')}
    </p>:contrast?<p className="pairTakeaway">
      {zh?period(first)+'，'+earlier+x+'较高时，'+y+'往往'+(r>0?'也较高':'较低')+'。去掉前 5 年，相关系数从 '+
          researchNumber(r,3)+' 变为 '+researchNumber(contrast.r,3)+'。':
        'The correlation was '+researchNumber(r,3)+' in '+period(first)+' and '+researchNumber(contrast.r,3)+' in '+period(contrast.first)+'.'}
    </p>:<>
    {!c&&figure&&<p className="pairTakeaway">{span(first)} · {t('仅描述当前样本的线性关系，相关性不能证明因果关系。','Historical association does not establish causation.')}</p>}
    {c&&<p className="pairTakeaway">
      {c.kind==='later'?(zh?'把起点从 '+dated(first)+'移到 '+dated(c.first)+'，':'With '+date(c.first)+' as the start date, '):
        (zh?'逐一排除经济体后，去掉'+country(c.omitted.country_iso3)+'时，':
          'When excluding '+country(c.omitted.country_iso3)+', ')}
      {zh?'相关系数从 '+researchNumber(r,3)+' 变为 '+researchNumber(c.r,3)+'。':'the correlation changes from '+researchNumber(r,3)+' to '+researchNumber(c.r,3)+'. '}{!zh?explanation.replace(/^./,s=>s.toUpperCase()):explanation}
      {near.length>0&&<> {t('变化幅度接近的还有 ','Similar shifts occur without ')}
        {near.map(t=>country(t.omitted.country_iso3)+' (r = '+researchNumber(t.r,3)+')').join(separator)}{t('。','.')}</>}
    </p>}
    </>}
    {sample.direction==='small'&&<p>{zh?'只有 '+sample.n+' 组配对，单个观测就可能明显改变结果。':'With only '+sample.n+' pairs, a single observation can change the result substantially.'}</p>}
    {slope!==null&&<p className="pairSlope" aria-live="polite">
      <strong>{selected?t('图中对照','Plotted check'):fullLabel}{!cross&&<> · {activeSpan}</>} · n = {sample.n} · r = {researchNumber(sample.r,3)} · β = {researchNumber(slope,3)}</strong>
      <br/>{contrast&&(zh?'仅看完整样本，':'Over the full period, ')}{sample.direction==='near'||sample.direction==='small'||slope===0?
        (zh?'仅列拟合值。X 每相差 '+per+'，Y 的拟合差值为 ':'Fit only. Fitted difference in Y per '+per+' of X · ')+slopeAmount(researchNumber(slope,3),study.axes[1],zh,tr)+t('。','. '):
        zh?earlier+x+'每高 '+per+'，'+y+'平均'+(slope>0?'高':'低')+'约 '+effect+'。':
          (contrast?'when ':'When ')+x+earlier+' is higher by '+per+', '+y+' averages '+effect+(slope>0?' higher. ':' lower. ')}
      {selected&&t('仅为探索性点估计。',' Exploratory point estimate only.')}
      {active==='marked'&&(req.x_transform!=='level'||req.y_transform!=='level')&&
        t('仅删变换后的配对行，后续差分或同比仍可使用被标记期的原值。',' Only transformed pairs are dropped. Later changes can still use the original readings from those dates.')}
    </p>}
    <div className={figure?'studyFigure':undefined}>
      {figure}
      <div className="pairEstimates">
        {figure&&<small>{t('皮尔逊相关系数','Pearson correlation')}</small>}
        {row(span(first),n,r)}
        {selected?row(active==='marked'?t('去掉标记点','Omit marked'):alternate,selected.rows.length,selected.r):c&&row(alternate,c.n,c.r)}
        {figure&&c?.kind==='later'&&<button type="button" disabled={!recheck} onClick={()=>recheck?.(c.first)}>
          {zh?'用 '+dated(c.first)+'作为起点':'Start at '+date(c.first)}　↗</button>}
        {figure&&!c&&<small>{cross?(reading.checks.length?
          t('逐国排除结果接近或部分无法计算，见下表。','Changes are small or some estimates are unavailable. See the table below.'):
          t('逐国排除至少需要 5 组有效配对。','At least five pairs are needed for leave-one-out checks.')):
          t('起点后移五年后，需至少 10 组有效配对且两项指标均有变化。','A five-year shift requires 10 remaining pairs and variation in both measures.')}</small>}
      </div>
    </div>
    {projection&&!cross&&viewOptions.length>1&&<div className="pairChecks">
      <div role="group" aria-label={t('切换图中样本','Choose chart sample')}>
        {viewOptions.map(o=><button key={o.key} type="button" data-check={o.key} aria-pressed={o.key===active} disabled={locked}
          onClick={()=>projection.select(o.key)}>
          <span>{o.name}</span><strong>{o.n}{t(' 组',' pairs')} · r = {researchNumber(o.r,3)}</strong>
        </button>)}
      </div>
      <p>{markedLabel&&(zh?'原图标记 '+markedLabel+'。':'Marked Y dates are '+markedLabel+'. ')}
        {c?.kind==='later'&&(zh?'起点后移五年会排除 '+shifted+' 组。':'Moving the start five years excludes '+shifted+' pairs. ')}
        {c?.kind==='later'&&reading.excluding&&shifted!==reading.examples.length&&
          (zh?'仅去掉标记点时，r = '+researchNumber(reading.excluding.r,3)+'。':
            'Dropping only marked pairs gives r = '+researchNumber(reading.excluding.r,3)+'. ')}
        {t('各项对照均从完整样本独立复算，仅供探索。','Each exploratory check starts from the full sample. ')}
        {markedLabel&&t('标记不代表数据有误。','Marked pairs are examples, not errors.')}</p>
    </div>}
    {cross&&reading.checks.length>0&&<div className="omitRows">
      <details><summary>{t('逐国排除对照','Leave one economy out')} · {reading.checks.length}</summary>
        <table>
          <thead><tr><th>{t('排除对象','Excluded')}</th><th>n</th><th>r</th><th>Δr</th></tr></thead>
          <tbody><tr><th>{fullLabel}</th><td>{n}</td><td>{researchNumber(r,3)}</td><td>—</td></tr>
          {reading.checks.map(({omitted,n,r:next})=><tr key={omitted.country_iso3}
            className={c?.kind==='without'&&(omitted===c.omitted||near.some(t=>t.omitted===omitted))?'maxShift':''}>
            <th>{country(omitted.country_iso3)}</th><td>{n}</td>
            {next==null?<td colSpan={2}>{t('剩余样本变动不足','Too little variation')}</td>:<>
              <td>{researchNumber(next,3)}</td><td>{next>r?'+':''}{researchNumber(next-r,3)}</td></>}
          </tr>)}</tbody>
        </table>
        <p>{t('每次只去掉一个经济体。Δr 为新系数减去完整样本系数，变化幅度相差不足 0.005 视为接近。','Δr is the change from the full sample after dropping one economy. Absolute shifts within 0.005 are shown together.')}</p>
      </details>
    </div>}
    {sections}
    <Interpretation {...{study,reading,projection,x,y}}/>
    {example&&<div className="pairExample" id={figure?'study-reading':undefined} tabIndex={figure?-1:undefined}>
      <strong>{scatter&&!selected&&<span className="pairMarker" aria-hidden="true"/>}
        {selected&&t('当前样本示例 · ','Current sample example · ')}
        {cross?country(example.country_iso3)+' · ':''}{lag?dated(example.x_period)+' → ':grouped?date(example.y_period)+'–':''}
        {dated(examples[examples.length-1].y_period)}
      </strong>
      <p>{lag?dated(example.x_period)+' ':''}{observed(x,meanX,0)}{' '}
        {lag?dated(example.y_period)+' ':''}{observed(y,meanY,1)}</p>
    </div>}
    <details key={study.sampleId} id={figure&&!example?'study-reading':undefined} tabIndex={figure&&!example?-1:undefined}>
      <summary>{t('核对依据与反例','Check evidence and exceptions')}
        {!!audit?.aggregation.length&&t(' · 各年纳入期数',' · Annual coverage')}
        {audit?.pace&&t(' · 增长分组',' · Growth groups')}</summary>
      <div className="insightBody">
        <div className="pairEvidence" data-sample={active}>
          <strong>{sampleLabel} · {activeSpan} · n = {sample.n} · r = {researchNumber(sample.r,3)}</strong>
          {sample.rho!==null&&<p>{t('等级相关按当前配对分别从小到大排名，并列取平均名次，再对两列名次算皮尔逊相关。每次切换样本都会重新排名。','Spearman’s ρ is Pearson’s r on ascending ranks. Ties receive the average rank. Ranks are recalculated for the displayed sample.')}</p>}
          {!!reading.range&&<p>{t('逐年排除时，每次都从完整样本去掉一年并重新计算均值和 r。此处比较单年影响的大小，下方的敏感性检查另有触发条件。','Each omission starts from the full sample and re-estimates the means and r. The sensitivity check below uses its own threshold.')}</p>}
          {means(sample)}
          {opposite?<p>{zh?'在 '+sample.n+' 组配对中，有 '+opposite.count+' 组'+
            (sample.r<0?'的两项数值都高于或都低于各自的均值。':'出现了一项高于均值、另一项低于均值的情况。'):
            'In '+opposite.count+' of '+sample.n+' pairs, the two measures were '+(sample.r<0?'both above or both below their respective means.':'on opposite sides of their respective means.')}</p>:
            <p>{sample.direction==='small'?t('不足 5 组配对，暂不判断方向或统计反例。','Fewer than five pairs. We omit directional claims and exception counts.'):
              t('线性相关接近零，没有明确的方向可供核对反例。','The correlation is close to zero, so there is no clear pattern to check for exceptions.')}</p>}
          {opposite?.example&&<p>{t('与当前样本整体方向不同的一个例子','One exception in the current sample')} · {cross?country(opposite.example.row.country_iso3):context}<br/>
            {dated(opposite.example.row.x_period)} {x} {value(opposite.example.row.x_value,0)}<br/>
            {dated(opposite.example.row.y_period)} {y} {value(opposite.example.row.y_value,1)}</p>}
        </div>
        {audit&&audit.n===sample.n&&audit.r!==null&&Math.abs(audit.r-sample.r)<1e-7&&
          <PairAudit evidence={audit} sources={study.sources} embedded/>}
        <p>{t('r 是皮尔逊相关系数。这里将 |r| 小于 0.1 称为接近零，0.1 至不足 0.3 称为弱相关。这些描述不能判断统计显著性或因果关系。','r is the Pearson correlation. We describe |r| below 0.1 as near zero and 0.1 to under 0.3 as weak. These labels do not establish significance or causation.')}</p>
        {c?.kind==='without'&&<p>{t('每次去掉一个经济体，重新计算均值和相关系数。这里展示 r 变化绝对值最大的一次。','Each economy is omitted in turn. The example shows the largest absolute change in r after recomputing both means.')}</p>}
        {example&&!cross&&<p>{zh?'将两项数值分别减去各自均值，计算偏差的乘积。在与总体相关方向一致的配对中，示例取乘积绝对值最大'+
          (grouped?'的三组。三个点对应连续三年，且在以两项均值为交点的同一象限内。':'的一组。'):
          'Examples have the largest absolute products of deviations from the two means in the direction of the correlation.'+
          (grouped?' The three leading pairs fall in consecutive years in the same quadrant. Ranges cover those three years.':'')}</p>}
        {grouped&&examples.map(p=><div key={p.y_period} className="insightRate">
          <span>{dated(p.y_period)}</span><span>X {value(p.x_value,0)}</span><span>Y {value(p.y_value,1)}</span>
        </div>)}
        {selected&&<div className="pairBaseline">
          <strong>{t('完整样本基准','Full sample baseline')} · {span(first)} · n = {n} · r = {researchNumber(r,3)}</strong>
          {means(reading)}
        </div>}
        {!cross&&<p>{t('后移起点时，从完整样本首个配对的 Y 日期往后移 5 个日历年，保留原截止期、变换及滞后。剩余至少 10 组且两项都有变化时，才列出复算结果。','The later sample starts five calendar years after the first matched Y date in the full sample. It keeps the same end, transformations and lag. It needs at least 10 pairs and variation on both axes.')}</p>}
        <details>
          <summary>{t('原始数值与样本编号','Exact values and sample ID')}</summary>
          <strong>{sampleLabel} · n = {sample.n}</strong>
          {opposite?.example&&<p>
            X ({opposite.example.row.x_period}) = {opposite.example.row.x_value}<br/>
            Y ({opposite.example.row.y_period}) = {opposite.example.row.y_value}<br/>
            (X − x̄) × (Y − ȳ) = {opposite.example.value}</p>}
          <p>X · {x} · {tr(study.axes[0])} · x̄ = {meanX}<br/>Y · {y} · {tr(study.axes[1])} · ȳ = {meanY}</p>
          <small>{t('完整样本编号','Full sample ID')} · {study.sampleId}</small>
        </details>
      </div>
    </details>
  </section>
}
