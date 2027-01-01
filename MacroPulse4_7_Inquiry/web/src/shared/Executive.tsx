import { useLanguage } from './Language.tsx'
import { dateLabel,metrics,type Card,type Point } from './model.ts'
import { seriesBrief,type Brief } from './seriesBrief.ts'
import './executive.css'

export function ExecutiveLabel(){
  const {zh}=useLanguage()
  return <strong className="executiveLabel">{zh?'执行摘要':'Executive summary'}</strong>
}

export function Executive({brief,scope,id,synthetic}:{brief:Brief,scope:string,id?:string,synthetic?:boolean}){
  const {zh}=useLanguage()
  const split=brief.title.indexOf('，')
  return <div className="finding41 executive" data-limited={brief.limited||undefined}>
    <div className="insightStamp">
      <ExecutiveLabel/>
      <span>{synthetic&&(zh?'合成演示 · ':'Synthetic demo · ')}{scope}</span>
      {brief.span&&<span>{brief.span}</span>}
    </div>
    <div className="summaryText" aria-live="polite" aria-atomic="true">
      <h3 tabIndex={id?-1:undefined} id={id}>{split<0?brief.title:
        <>{brief.title.slice(0,split+1)}<strong>{brief.title.slice(split+1)}</strong></>}</h3>
      <p>{brief.text}</p>
      {brief.note&&<p className="scopeNote">{brief.note}</p>}
    </div>
  </div>
}

export function SeriesExecutive({card,points,iso,name}:{card:Card,points:Point[],iso:string,name:string}){
  const {zh,tr}=useLanguage()
  const {latest,indicator_id:metric}=card
  if(!latest||!points.length)return null
  const observed=points.flatMap(p=>p.value==null?[]:[{period:p.period,value:p.value}])
  const mismatch=(card.adjustments?.length??0)>1||points.some(p=>p.value!=null&&
    (p.provider!==latest.source.system||p.code!==latest.source.code))
  const brief=!mismatch&&seriesBrief(metric,iso,observed,p=>tr(dateLabel(p,latest.frequency)),zh)
  return brief?<Executive brief={brief} scope={tr(name)+' · '+tr(metrics[metric].label)}
    synthetic={points.some(c=>c.evidence_label==='synthetic')}/>:
    <p className="notice" role="status">{zh?'这个区间缺少口径一致的记录，请核对来源或改选时间。':
      'This window lacks consistent observations. Check the sources or change the dates.'}</p>
}
