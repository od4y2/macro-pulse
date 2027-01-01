import { bilingual as pairLabel } from '../../shared/bilingual.ts'
import { dateLabel, metrics, type Economy, type Metric } from '../../shared/model.ts'
import type { Study } from '../researchTypes.ts'
import { axisLabel, pairDirection } from './pairReading.ts'

export { pairLabel }

// The plotted sample controls the dates in view. Editing a study starts
// from the full sample, even while an exploratory subset is selected.
export function guidePeriods(points:Study['points'],original:Study['points'],range:(first:string,last:string)=>string){
  const rows=[...points].sort((a,b)=>a.y_period.localeCompare(b.y_period))
  const first=rows[0]?.y_period,last=rows.at(-1)?.y_period
  const span=first&&last?range(first,last):''
  const dates=points===original?null:original.map(p=>p.y_period).sort()
  return {rows,span,originalSpan:dates?.length?range(dates[0],dates.at(-1)!):span,
    lastYear:last?Number(last.slice(0,4)):0}
}

export function pairPresentation({request,frequency}:Study,economies:Economy[],
  zh:boolean,tr:(text:string)=>string,mode:'guide'|'insight'){
  const guide=mode==='guide'
  const country=(iso:string)=>tr(economies.find(e=>e.iso===iso)?.name??iso)
  const date=(p:string)=>tr(dateLabel(p,frequency))
  const yearSuffix=zh&&frequency==='annual'?' 年':''
  const dated=(p:string)=>date(p)+yearSuffix
  function range(first:string,last:string){
    const start=date(first),end=date(last)
    // The guide collapses matching display labels. Evidence keeps distinct
    // raw endpoints visible, even if they round to the same calendar unit.
    return (guide?start===end:first===last)?start:start+'–'+end
  }
  const [unit,enUnit]=frequency==='annual'?['年','year']:frequency==='quarterly'?['季','quarter']:['月','month']
  const lag=request.lag_steps
  const earlier=lag?(zh?(lag===1?'前一'+unit:'前 '+lag+' '+unit)+'的':' ('+lag+' '+enUnit+(lag===1?'':'s')+' earlier)'):''
  function measure(id:Metric,transform:string){
    if(guide&&(frequency!=='annual'||request.x_transform===request.y_transform))return tr(metrics[id].label)
    const label=id==='health_expenditure_pct_gdp'?(zh?'卫生支出占 GDP 比重':'Health spending as a share of GDP'):
      !zh&&id==='internet_users_pct'?'Internet use':tr(metrics[id].label)
    if(transform==='yoy')return zh?label+'同比变化率':'YoY change in '+label
    if(transform==='pp_change')return zh?label+'的'+unit+'度变化':'Change in '+label
    return label
  }
  const x=axisLabel(request,'x',measure(request.x_indicator,request.x_transform),country)
  const y=axisLabel(request,'y',measure(request.y_indicator,request.y_transform),country)
  return {x,y,country,date,dated,range,yearSuffix,earlier}
}

// Derive the heading and its explanation from the same sample classification.
export function guideFinding(n:number,r:number|null,changes:boolean,a:string,b:string,zh:boolean){
  const t=pairLabel(zh)
  if(r===null)return {direction:'',explanation:n<3?
    t('少于 3 组同期观测，无法可靠计算相关系数。可扩大年份范围。','Fewer than three pairs. Widen the period to assess correlation.'):
    t('至少一项没有足够变动，无法计算相关系数。','Insufficient variation to calculate a correlation.')}
  const pattern=pairDirection(n,r)
  if(pattern==='small')return {direction:'',
    explanation:t('少于 5 组配对，只列出系数，不判断方向。','With fewer than five pairs, we show the coefficient without interpreting its direction.')}
  if(pattern==='near')return {
    direction:t('线性相关接近零','Near-zero linear correlation'),
    explanation:t('在所选期间，两项指标的线性关系很弱。','The selected sample shows little linear association.'),
  }
  const positive=pattern==='positive'
  const direction=positive?t('呈正相关','Positive correlation'):t('呈负相关','Negative correlation')
  const explanation=changes?(zh?a+'的年度变化高于其平均值时，'+b+'的年度变化往往'+(positive?'也高于':'低于')+'其平均值。':
    'Larger changes in '+a+' tended to coincide with '+(positive?'larger':'smaller')+' changes in '+b+'.'):
    (zh?a+'较高的时期，'+b+'往往'+(positive?'也较高。':'较低。'):
      'Higher '+a+' tended to coincide with '+(positive?'higher':'lower')+' '+b+'.')
  return {direction,explanation}
}
