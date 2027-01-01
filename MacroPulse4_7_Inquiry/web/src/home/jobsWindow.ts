import type { Snapshot } from '../shared/model.ts'
import { annualRates } from '../shared/evidence.ts'
import { localFrozen } from '../shared/runtime.ts'
import { deltaValue } from '../comparison/comparisonModel.ts'
import { matchesShares, type Ratios } from '../explore/laborShares.ts'
import { insightSnapshot } from '../workspace/insights.ts'
import type { JobsData } from './JobsReading.tsx'

type Step=[number,number,number]|[number,string]
type Cell=[number,string,string,string,string|null]
export type JobLevel=[number,Cell|string,Cell|string]
type Checks=Pick<Ratios,'definition'|'codes'|'source'|'collected'>&{rows:[number,number,number,number,number][]}
export type JobsWindow=JobsData & {adjacent?:JobsData[],timeline?:Step[],levels?:JobLevel[],shareChecks?:Checks}
type Input=JobsData['inputs'][number]&{version?:string,batch_id?:string,admitted?:boolean}
const measures=['unemployment_rate','youth_unemployment_rate'] as const
const rate=(v:number)=>Number.isFinite(v)&&v>=0&&v<=100
const text=(v:unknown)=>typeof v==='string'&&v.length>0
const vintage=(v:string,read:string)=>text(v)&&/^\d{4}-\d\d-\d\d$/.test(v)&&Date.parse(v)<=Date.parse(read)
const same=(a:Cell,b:Cell)=>a[1]===b[1]&&a[2]===b[2]

// The compact series is indexed by two fixed WDI codes, in the same order as
// the four selected inputs. Validate its shape before using it for any claim.
export function jobLevels(data:JobsWindow,end:number,count=10):JobLevel[]{
  const rows=data.levels
  if(!Array.isArray(rows)||rows.length>20||!rows.every((r,i)=>Array.isArray(r)&&r.length===3&&
    r[0]===Math.max(1800,data.year-10)+i&&[r[1],r[2]].every(c=>text(c)||
      Array.isArray(c)&&c.length===5&&rate(c[0])&&vintage(c[1],data.retrieved)&&text(c[2])&&
      Date.parse(c[3])<=Date.parse(data.retrieved)&&(c[4]===null||text(c[4])))))return []
  const span=rows.filter(([y])=>y>=end-count&&y<=end)
  return span.length===count+1?span:[]
}

// Any disagreement with the source cells invalidates the historical claim,
// independently of the selected pair, which has its own admission checks.
export function decade(data:JobsWindow,end:number,count=10):Step[]{
  const rows=data.timeline
  const levels=jobLevels(data,end,count)
  if(!levels.length||!Array.isArray(rows)||rows.length!==data.levels!.length-1||
    !rows.every((r,i)=>Array.isArray(r)&&r[0]===data.levels![i+1][0]&&(
      r.length===2&&text(r[1])||r.length===3&&r.slice(1).every(n=>Number.isFinite(n)&&Math.abs(Number(n))<=100)
    )))return []
  const span=rows.filter(([y])=>y>end-count&&y<=end)
  const cursor=span.find(r=>r[0]===data.year)
  if(!cursor||(data.issues.length?cursor.length!==2:
    cursor[1]!==data.changes.headline||cursor[2]!==data.changes.youth))return []
  const verified=span.every(([year,h,y],i)=>{
    if(typeof h==='string')return true
    const [,a,c]=levels[i],[,b,d]=levels[i+1]
    if(typeof a==='string'||typeof b==='string'||typeof c==='string'||typeof d==='string')return false
    const cells=[a,b,c,d]
    if(!cells.every(x=>same(a,x))||deltaValue(b[0],a[0])!==h||deltaValue(d[0],c[0])!==y)return false
    return year!==data.year||cells.every(([v,date,version,read,label],j)=>{
      const input:Input=data.inputs[j]
      return v===input.value&&date===input.vintage&&version===(input.version??date)&&
        read===input.retrieval_time&&label===input.evidence_label
    })
  })
  return verified?span:[]
}

// The second question has its own denominator. A youth gap must not be
// counted as evidence for or against an employment-share exception.
export function shareExceptions(data:JobsWindow,end:number,count=10):number[]{
  const c=data.shareChecks,levels=jobLevels(data,end,count)
  if(!c||!Array.isArray(c.rows)||!levels.length)return []
  const {country,batch_id,revision,retrieved}=data
  return levels.flatMap(([year,b],i)=>{
    const a=levels[i-1]?.[1]
    const found=c.rows.filter(r=>Array.isArray(r)&&r.length===5&&r[0]===year)
    if(!a||typeof a==='string'||typeof b==='string'||!same(a,b)||a[4]!=='real'||b[4]!=='real'||found.length!==1)return []
    const [,p,e,x,y]=found[0]
    const rows=[{year:year-1,u:a[0],p,e},{year,u:b[0],p:x,e:y,vintage:b[1],version:b[2],decline:true,exception:true}]
    return matchesShares({...c,method:'ilo-share-v1',country,batch_id,revision,retrieved,share:'check',rows},
      {topic:'shares',country,share:'check',period:{from:String(year-1),through:String(year)}},batch_id)?[year]:[]
  })
}

export function currentShares(data:JobsData){
  const s=insightSnapshot(data)
  const {country,batch_id,revision,retrieved,year,inputs}=data
  if(!s||s.issue||!s.source||!s.collected||s.start!==year-1||s.end!==year||
    !inputs?.every((v,i)=>v.evidence_label==='real'&&v.value===s.facts[(i<2?'u.':'y.')+(year-1+i%2)]))return null
  const first:Input=inputs[0]
  const codes=(s as typeof s&{codes:Ratios['codes']}).codes
  const rows=[year-1,year].map((y,i)=>({year:y,u:s.facts['u.'+y],p:s.facts['p.'+y],e:s.facts['e.'+y],
    ...i?{decline:s.declines.includes(y),exception:s.exceptions.includes(y),
      vintage:first.vintage,version:first.version??first.vintage}:{}}))
  return matchesShares({method:'ilo-share-v1',country,batch_id,revision,retrieved,share:'check',rows,codes,
    definition:s.definition,source:s.source,collected:s.collected},
    {topic:'shares',country,share:'check',period:{from:String(year-1),through:String(year)}},batch_id)?s:null
}

function validPair(row:JobsData){
  if(!Array.isArray(row.gaps)||row.gaps.length!==2||row.inputs.length!==4)return false
  const [a,b,c,d]=row.inputs.map(r=>r.value)
  const h=deltaValue(b,a),y=deltaValue(d,c)
  return h===row.changes?.headline&&y===row.changes?.youth&&deltaValue(y,h)===row.changes?.gap&&
    deltaValue(c,a)===row.gaps[0]&&deltaValue(d,b)===row.gaps[1]&&
    row.direction===(!h||!y?'flat':Math.sign(h)===Math.sign(y)?'same':'opposite')
}

// Keep the four-cell path available on older/non-local sources that have no
// compact window. Failed confirmations and bad neighbouring hints fail closed.
export function matchesJobs(row:JobsData,snapshot:Snapshot,country:string,year:number|null){
  if(row?.method!=='labor-v1'||row.country!==country||!Number.isInteger(row.year)||row.year<1801||row.year>2200||
    row.batch_id!==snapshot.batch_id||row.revision!==snapshot.revision||row.retrieved!==snapshot.retrieved||
    !Array.isArray(row.issues))return false
  if(year===null?row.issues.length?row.latest_year!==null:row.latest_year!==row.year:row.year!==year)return false
  const gap=row.issues.length>0
  const inputs:Input[]=gap?row.available_inputs??[]:row.inputs
  const seen=new Set<number>()
  if(!Array.isArray(inputs)||!inputs.every((v,i)=>{
    const k=v?.indicator_id==='unemployment_rate'?0:1
    const j=2*k+Number(v?.period===row.year+'-01-01')
    if(seen.has(j)||(!gap&&j!==i))return false
    seen.add(j)
    const metric=measures[k],code=annualRates[metric][0]
    const points=snapshot.economies?.find(e=>e.iso===country)?.cards?.find(c=>c.indicator_id===metric)?.points
    const p=points?.find(r=>r.period===v?.period)
    return v?.country_iso3===country&&v.indicator_id===metric&&v.period===row.year-1+j%2+'-01-01'&&
      v.source?.code===code&&v.source.system==='world_bank'&&v.unit==='percent'&&v.frequency==='annual'&&
      v.admitted!==false&&(v.batch_id===undefined||v.batch_id===row.batch_id)&&rate(v.value)&&
      vintage(v.vintage,row.retrieved)&&text(v.version??v.vintage)&&
      (!v.retrieval_time||Date.parse(v.retrieval_time)<=Date.parse(row.retrieved))&&
      (gap||v.vintage===inputs[0].vintage&&v.version===inputs[0].version)&&
      (!points?.length||p?.value===v.value&&p.vintage===v.vintage&&p.code===code&&p.provider==='world_bank')
  }))return false
  if(!gap)return validPair(row)
  return row.inputs==null&&row.changes==null&&row.gaps==null&&row.issues.every(i=>
    measures.some(k=>i?.indicator_id===k)&&text(i.reason)&&[row.year-1,row.year].some(y=>i.period===y+'-01-01'))
}

export function adjacentPair(last:JobsWindow|null,snapshot:Snapshot,country:string,year:number){
  if(!localFrozen(snapshot)||!last||last.country!==country||last.batch_id!==snapshot.batch_id||
    last.revision!==snapshot.revision||last.retrieved!==snapshot.retrieved||
    Math.abs(last.year-year)!==1||!Array.isArray(last.adjacent))return null
  const rows=last.adjacent.filter(d=>d?.year===year)
  const row=rows[0]
  return rows.length===1&&matchesJobs(row,snapshot,country,year)&&!row.issues.length?row:null
}
