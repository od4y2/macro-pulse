import { Executive } from '../shared/Executive.tsx'
import { useLanguage } from '../shared/Language.tsx'
import { metrics,type Metric,type Snapshot } from '../shared/model.ts'
import { isRate } from '../shared/evidence.ts'
import { rateEvidence } from '../research/annualGap.ts'
import { executiveSummary } from './executiveSummary.ts'
import { stamp } from './comparisonFormat.ts'
import { matrixBrief } from './matrixBrief.ts'
import type { Matrix,Mode } from './comparisonTypes.ts'

// For annual rate bars, apply the trend interpretation only through the selected year.
// Both displayed bars must agree with the underlying observations.
function annualBar(d:Matrix,snapshot:Snapshot,metric:Metric,names:string[],label:string,zh:boolean){
  if(!isRate(metric)||d.countries.length!==2||d.bars.length!==2)return null
  const period=d.bars[0].period,i=d.periods.indexOf(period)
  if(i<0||d.bars.some((b,j)=>b.period!==period||b.country!==d.countries[j]||b.value!==d.cells[j]?.[i]?.value))return null
  const through=period.slice(0,4),from=d.periods[0].slice(0,4)
  const cut={...d,periods:d.periods.slice(0,i+1),cells:d.cells.map(row=>row.slice(0,i+1))}
  const evidence=rateEvidence(cut,d.countries,metric,snapshot,{from,through})
  if('reason' in evidence)return null
  const {title,text}=executiveSummary(evidence,names,label,zh)
  return {span:through,title,text}
}

export function useMatrixExecutive(d:Matrix|undefined,snapshot:Snapshot,metric:Metric,view:Mode,lab=false){
  const {zh,tr}=useLanguage()
  if(!d)return null
  const names=d.countries.map(id=>tr(snapshot.economies.find(e=>e.iso===id)?.name??id))
  const label=tr(metrics[metric].label)
  const inconsistent=d.countries.some(id=>{
    const latest=snapshot.economies.find(e=>e.iso===id)?.cards.find(c=>c.indicator_id===metric)?.latest
    return latest&&(latest.unit!==d.raw_unit||latest.frequency!==d.frequency)
  })
  const strictBars=view==='Common period'&&isRate(metric)&&d.countries.length===2&&d.bars.length>0
  const bar=strictBars?annualBar(d,snapshot,metric,names,label,zh):null
  if(inconsistent||strictBars&&!bar)return <Executive scope={label} id={lab?undefined:'cmp-finding'} brief={{
    title:zh?'指标口径不一致，暂时无法比较':'Series definitions are inconsistent',
    text:zh?'请核对各地原表的读数、单位和频率。':'Check readings, units and frequency in the original series.',span:'',limited:true}}/>
  const narrativeNames=zh?names:names.map(n=>n==='United States'||n==='United Kingdom'?'the '+n:n)
  const brief=bar??matrixBrief(d,view,metric,narrativeNames,p=>tr(stamp(p,d.frequency)),zh)
  if(!brief)return null
  const who=names.length>4?(zh?names.length+' 个经济体':names.length+' economies'):names.join(zh?'、':' / ')
  const mode=view==='Common period'||view==='Indexed'?' · '+tr(view):''
  const synthetic=d.cells.some(row=>row.some(c=>c.evidence_label==='synthetic'))
  return <Executive scope={who+' · '+label+mode}
    id={lab?undefined:'cmp-finding'} brief={brief} synthetic={synthetic}/>
}
