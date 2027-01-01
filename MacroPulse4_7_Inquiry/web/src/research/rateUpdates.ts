import { deltaValue } from '../comparison/comparisonModel.ts'
import { annualRates, type Rate } from '../shared/evidence.ts'
import type { Snapshot } from '../shared/model.ts'
import { rateEvidence, type RateEvidence } from './annualGap.ts'
import { completeYears } from './annualQuestion.ts'

type Kind='unchanged'|'incompatible'|'lost'|'waiting'|'gap'|'revised'|'new'|'both'
type Update={
  kind:Kind,revised:string[],added:string[],old:number,baseline:number|null,next:number|null,revision:number|null,
  fromBaseline:number|null,fromOriginal:number|null,triggered:boolean
}

// The two rolling windows are anchored independently. Only their
// intersection can contain comparable years when the releases differ.
export function comparableFrom(f:RateEvidence){
  if(f.omit||f.window!=='10Y'&&f.window!=='5Y')return f.first
  const latest=Math.max(+f.latest.year,...f.excluded.filter(r=>r.missing.length===1).map(r=>+r.year))
  return String(Math.max(+f.first,latest-parseInt(f.window,10)))
}

// Public comparison and personal review share this calculation, never storage.
// For a rolling public view, the outgoing left edge is not a withdrawal.
export function compareRates(before:RateEvidence,after:RateEvidence,tracking:boolean,rolling=false):Update{
  const old=before.latest.distance
  const empty:Update={kind:'unchanged',revised:[],added:[],old,baseline:null,next:null,revision:null,
    fromBaseline:null,fromOriginal:null,triggered:false}
  if(before.order.join()!==after.order.join()||before.metric!==after.metric||before.unit!==after.unit||
    before.frequency!==after.frequency||before.transform!==after.transform||before.rule!==after.rule||
    before.source!==after.source||before.adjustment!==after.adjustment||before.synthetic!==after.synthetic)
    return {...empty,kind:'incompatible'}
  const years=new Map(after.rows.map(row=>[row.year,row]))
  const prior=new Map(before.rows.map(row=>[row.year,row]))
  const latest=before.latest.year,year=String(+latest+1)
  const baseline=years.get(latest)?.distance
  const cutoff=rolling?comparableFrom(after):comparableFrom(before)
  const original=before.rows.filter(r=>r.year>=cutoff)
  if(baseline==null||original.some(row=>!years.has(row.year)))return {...empty,kind:'lost'}
  const revised=after.rows.filter(r=>{
    const match=prior.get(r.year)
    return match?match.a!==r.a||match.b!==r.b:r.year>=comparableFrom(before)&&r.year<=(tracking?latest:before.lastYear!)
  }).map(r=>r.year)
  const added=tracking?after.rows.filter(r=>r.year>latest).map(r=>r.year):[]
  const next=tracking?years.get(year)?.distance??null:null
  const fromBaseline=next==null?null:deltaValue(next,baseline)
  const kind=next!=null?(revised.length?'both':'new'):revised.length?'revised':
    added.length?'gap':tracking&&after.excluded.some(r=>r.year>=year&&r.missing.length===1)?'waiting':'unchanged'
  return {kind,revised,added,old,baseline,next,revision:deltaValue(baseline,old),fromBaseline,
    fromOriginal:next==null?null:deltaValue(next,old),triggered:fromBaseline!=null&&fromBaseline>0}
}

// Pin both releases to the same ten complete calendar years. A change
// in the retrieval year alone must not create an addition or withdrawal.
export function publicRate(snapshot:Snapshot,metric:Rate,order:string[],anchor=snapshot.retrieved):RateEvidence|null{
  const dates=completeYears(+anchor.slice(0,4),10)
  if(!dates)return null
  const [code,unit]=annualRates[metric]
  const cards=order.map(id=>snapshot.economies.find(e=>e.iso===id)?.cards.find(c=>c.indicator_id===metric))
  if(cards.length!==2||cards.some(c=>!c?.latest||c.latest.frequency!=='annual'||c.latest.unit!==unit||
     c.latest.source.system!=='world_bank'||c.latest.source.code!==code))return null
  const series=cards.map(c=>c!.points.filter(p=>p.period.slice(0,4)>=dates.from&&p.period.slice(0,4)<=dates.through))
  const points=series.map(row=>new Map(row.map(p=>[p.period,p])))
  const periods=Array.from({length:10},(_,i)=>(+dates.from+i)+'-01-01')
  if(series.some((row,i)=>row.length!==points[i].size||row.some(p=>!periods.includes(p.period))))return null
  const cells=points.map(row=>periods.map(period=>{
    const p=row.get(period)
    return {value:p?.value??null,vintage:p?.vintage??null,evidence_label:p?.evidence_label??null,
      source:p?.provider==='world_bank'?'World Bank '+p.code:null}
  }))
  const adjustments=[...new Set(cards.flatMap(c=>c?.adjustments??[]))]
  const fact=rateEvidence({countries:order,periods,cells,adjustments,raw_unit:unit,frequency:'annual',cross_currency:false},
    order,metric,snapshot,dates,{intent:'distance',timeMode:'calendar'})
  return 'reason' in fact||fact.synthetic?null:fact
}
