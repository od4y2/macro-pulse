import { topicSeries } from '../../home/topicModel.ts'
import type { Snapshot } from '../../shared/model.ts'
import type { Study } from '../researchTypes.ts'

// The two raw growth-series cards are in every overview. Only attach them
// to the exact annual, same-country study that generated these pairs.
export function growthInputs({request:r,points,frequency,sampleId,downloads}:Study,snapshot:Snapshot){
  const g='gdp_real_growth',u='unemployment_rate'
  const swapped=r.x_indicator===u
  const level=r.x_transform==='level'&&r.y_transform==='level'
  if(r.mode!=='time_series'||r.y_country_iso3||r.lag_steps||r.aggregation||frequency!=='annual'||
    r.x_indicator!==(swapped?u:g)||r.y_indicator!==(swapped?g:u)||
    !level&&(r.x_transform!==(swapped?'pp_change':'level')||r.y_transform!==(swapped?'level':'pp_change')))return
  try{
    const m=JSON.parse(downloads['manifest.json'])
    if(!/^[a-f0-9]{64}$/.test(sampleId)||m.sample_id!==sampleId||
      (['x_indicator','y_indicator','x_transform','y_transform'] as const).some(k=>m.parameters[k]!==r[k]))return false
  }catch{return false}
  const iso=r.country_order[0]
  const economy=snapshot.economies.find(e=>e.iso===iso)
  const first=r.date_range?.[0]??points[0]?.y_period
  const last=r.date_range?.[1]??points.at(-1)?.y_period
  if(!economy||!first||!last)return
  const from=Number(first.slice(0,4))+Number(first.slice(4)>'-01-01')
  if(!Number.isInteger(from)||from<1801)return false
  const rows=topicSeries(economy,'growth',Number(last.slice(0,4)),from,level)
  const matched=rows.filter(row=>row.a!=null&&row.b!=null)
  if(matched.length!==points.length||matched.some(({year,a,b,inputs},i)=>{
    const p=points[i]
    return p.x_transform!==r.x_transform||p.y_transform!==r.y_transform||
      p.country_iso3!==iso||p.x_period!==year+'-01-01'||p.y_period!==p.x_period||
      !Number.isFinite(p.x_value)||!Number.isFinite(p.y_value)||
      (swapped?p.y_value:p.x_value)!==a||Math.abs((swapped?p.x_value:p.y_value)-b!)>1e-10||
      (swapped?p.y_vintage:p.x_vintage)!==inputs[0]?.vintage||
      (swapped?p.x_vintage:p.y_vintage)!==inputs.at(-1)?.vintage
  }))return false
  if(rows.length)return {topic:'growth' as const,rows,iso,swapped,sample:sampleId,snapshot,alternate:level}
}
