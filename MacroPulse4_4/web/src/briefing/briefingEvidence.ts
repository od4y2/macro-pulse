import type { Card, Metric } from '../shared/model.ts'

export type Audit = {
  country:string, cutoff:string, sample_id:string, report_id:string, source:string, status:string
  claims:{claim_id:string,indicator:Metric,period:string,claim:string,observation_ids:string[],
    formula:string,difference?:string,delta_display?:string}[]
  observations:{observation_id:string, country_iso3:string, indicator_id:Metric, value:number, unit:string,
    period:string, frequency:string, vintage:string, evidence_label:string, quality_grade:string, source_system:string, source_code:string}[]
}

// Only these series have an interpretation in the annual text. A level, an
// index or a monthly rate must never stand in for an annual percentage.
const units={
  gdp_real_growth:'percent_per_year', cpi_inflation:'percent_per_year',
  unemployment_rate:'percent', youth_unemployment_rate:'percent', neet_rate:'percent',
  account_ownership_pct:'percent_of_adults', digital_payments_made_pct:'percent_of_adults',
}
type Key=keyof typeof units
export type Reading={
  key:Key, year:number, value:number, source:string, code:string, prior?:number,
  history:Map<number,number>, claim?:string
}
export type Readings=Partial<Record<Key,Reading>>
function annual(id:Metric,o:{frequency:string,period:string,unit:string,value:number,evidence_label:string|null}):id is Key{
  return Object.hasOwn(units,id) && units[id as Key]===o.unit && o.evidence_label==='real' &&
    o.frequency==='annual' && /^\d{4}-01-01$/.test(o.period) && Number.isFinite(o.value)
}
const year=(period:string)=>Number(period.slice(0,4))

// The overview omits history for some cards. In that case use the current
// level only until the user requests the underlying observations.
export function snapshotReadings(cards:Card[]):Readings{
  const result:Readings={}
  for(const {indicator_id:key,latest:o,points,change} of cards){
    if(!o || !annual(key,o) || !o.source?.code || !o.source.system)continue
    const y=year(o.period)
    const history=new Map<number,number>()
    for(const p of points){
      if(p.evidence_label==='real' && p.provider===o.source.system && p.code===o.source.code &&
        /^\d{4}-01-01$/.test(p.period) && year(p.period)<y && p.value!==null && Number.isFinite(p.value))
        history.set(year(p.period),p.value)
    }
    history.set(y,o.value)
    const prior=change?.prior_period===(y-1)+'-01-01'?history.get(y-1):undefined
    result[key]={key,year:y,value:o.value,source:o.source.system,code:o.source.code,history,prior}
  }
  return result
}

export function auditReadings(audit:Audit):Readings{
  const result:Readings={}
  const rows=new Map(audit.observations.map(o=>[o.observation_id,o]))
  for(const c of audit.claims){
    const key=c.indicator
    const o=rows.get(c.observation_ids.at(-1)!)
    if(!o || !annual(key,o) || o.country_iso3!==audit.country || o.indicator_id!==key ||
      !o.source_code || !o.source_system || c.period!==o.period)continue
    const y=year(o.period)
    const matches=(p:typeof o)=>p.country_iso3===audit.country && p.indicator_id===key &&
      p.source_system===o.source_system && p.source_code===o.source_code && annual(key,p)
    const existing=result[key]
    if(existing && (existing.year>y || (existing.year===y && existing.prior!==undefined)))continue
    let prior:number|undefined
    if(c.difference!==undefined){
      const p=rows.get(c.observation_ids[0])
      if(c.observation_ids.length!==2 || !p || !matches(p) || year(p.period)!==y-1 ||
        Math.abs(o.value-p.value-Number(c.difference))>1e-8 || !Number.isFinite(Number(c.difference)))continue
      prior=p.value
    }else if(c.observation_ids.length!==1)continue
    const history=new Map<number,number>()
    for(const p of audit.observations){
      if(matches(p) && year(p.period)<=y)history.set(year(p.period),p.value)
    }
    result[key]={key,year:y,value:o.value,source:o.source_system,code:o.source_code,history,prior,claim:c.claim_id}
  }
  return result
}

// Stop at the first gap, even when both series have older values.
export function pairedHistory(a:Reading,b:Reading){
  const pairs:{year:number,a:number,b:number}[]=[]
  if(a.year!==b.year)return pairs
  for(let y=a.year;y>a.year-6;y--){
    const x=a.history.get(y),z=b.history.get(y)
    if(x===undefined || z===undefined)break
    pairs.unshift({year:y,a:x,b:z})
  }
  return pairs
}

// The monthly rate is dated separately from the annual narrative. Require a
// newer observation and do not revive discontinued series as a current signal.
type PolicyInput={period:string,frequency:string,value:number,unit:string,evidence_label:string|null}
export type PolicyNote={key:'policy_rate_international',period:string,value:number,claim?:string}
function recentPolicy(o:PolicyInput,source:string,code:string,asOf:string,anchor:number,claim?:string):PolicyNote|null{
  if(o.evidence_label!=='real'||o.frequency!=='monthly'||o.unit!=='percent_per_annum'||
    !Number.isFinite(o.value)||source!=='bis'||code!=='WS_CBPOL'||
    !/^\d{4}-(0[1-9]|1[0-2])-01$/.test(o.period)||year(o.period)<=anchor)return null
  const month=(date:string)=>year(date)*12+Number(date.slice(5,7))
  const age=month(asOf)-month(o.period)
  return age>=0 && age<=3?{key:'policy_rate_international',period:o.period,value:o.value,claim}:null
}

export function monthlyUpdate(anchor:number,report:Audit|{cards:Card[],retrieved:string}){
  const key='policy_rate_international'
  if('cards' in report){
    const r=report.cards.find(c=>c.indicator_id===key)?.latest
    return r?.source?recentPolicy(r,r.source.system,r.source.code,report.retrieved,anchor):null
  }
  const claim=report.claims.find(c=>c.indicator===key && c.observation_ids.length===1)
  if(!claim)return null
  const r=report.observations.find(o=>o.observation_id===claim.observation_ids[0])
  return r && r.country_iso3===report.country && r.indicator_id===key && r.period===claim.period?
    recentPolicy(r,r.source_system,r.source_code,report.cutoff,anchor,claim.claim_id):null
}
