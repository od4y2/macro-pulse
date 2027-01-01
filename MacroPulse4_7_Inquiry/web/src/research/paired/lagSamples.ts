import type { Pair, Row, Study } from '../researchTypes.ts'
import type { LagEstimate } from './estimateModel.ts'
import { contributions } from './pairReading.ts'

type Method=LagEstimate['method']
type Sample={
  sample_id:string, rows:Pair[], parameters:Row, snapshot:string|null,
  observation_pair_ids:string[],matched_y_periods:string[],inference:Row,
  exclusions:{reason:string,country_iso3:string,x_period:string,y_period:string}[]
}
type Archive={version:string,covariance:Method,common_dates:boolean,samples:Sample[]}

function archive(files:Study['downloads'],method:Method):Archive|null{
  try{
    const data=JSON.parse(files[method+'.json'])
    if(!Array.isArray(data?.samples)||data.covariance!==undefined&&data.covariance!==method)return null
    const ids=data.samples.map((s:Sample)=>s.sample_id)
    return ids.every((id:unknown)=>typeof id==='string'&&id)&&new Set(ids).size===ids.length?data:null
  }catch{return null}
}

// Standalone previews can also be read from a single sample archive.
function sample(doc:Archive|null,row:LagEstimate){
  const result=doc?.samples.find(s=>s.sample_id===row.sample_id)
  const points=result?.rows
  if(!result||!Array.isArray(points)||points.length!==row.n||points.some(p=>!p||typeof p.y_period!=='string'||
    !Number.isFinite(p.x_value)||!Number.isFinite(p.y_value))||new Set(points.map(p=>p.y_period)).size!==row.n)return null
  const rows=points.toSorted((a,b)=>a.y_period.localeCompare(b.y_period))
  return {...result,rows}
}

export function previewRows(study:Pick<Study,'downloads'>,row:LagEstimate){
  if('inference' in study){
    const checked=lagSamples(study as Study)
    const selected=checked?.samples.find(s=>s[row.method].sample_id===row.sample_id)
    return selected&&selected[row.method].slope===row.slope&&selected[row.method].lag===row.lag?selected.points:undefined
  }
  return sample(archive(study.downloads,row.method),row)?.rows
}

const equal=(a:unknown,b:unknown)=>JSON.stringify(a)===JSON.stringify(b)
const month=(s:string)=>/^\d{4}-(0[1-9]|1[0-2])-01$/.test(s)?Number(s.slice(0,4))*12+Number(s.slice(5,7))-1:NaN

function matches(s:Sample,row:LagEstimate,study:Study){
  const p=s.parameters,r=study.request
  const step=study.frequency==='annual'?12:study.frequency==='quarterly'?3:study.frequency==='monthly'?1:0
  const ids=s.observation_pair_ids, range=r.date_range
  if(!step||!Number.isInteger(row.lag)||row.lag<0||p.lag_steps!==row.lag||p.frequency!==study.frequency||
    p.mode!=='time_series'||r.mode!==p.mode||r.country_order.length!==1||!equal(p.countries,r.country_order)||
    p.y_country_iso3!==r.y_country_iso3||!equal(p.date_range,range)||p.aggregation!==r.aggregation||
    p.x_indicator!==r.x_indicator||p.y_indicator!==r.y_indicator||p.x_transform!==r.x_transform||p.y_transform!==r.y_transform||
    !Array.isArray(ids)||ids.length!==row.n||new Set(ids).size!==row.n||ids.some(id=>typeof id!=='string'||!id)||
    typeof row.status!=='string'||row.method==='hac'&&s.inference.bandwidth!==row.bandwidth||
    !equal(s.matched_y_periods,s.rows.map(pt=>pt.y_period))||
    (['n','status','slope','slope_se','df','ci_low','ci_high'] as const).some(key=>s.inference[key]!==row[key]))return false
  const validDate=(pt:{x_period:string,y_period:string})=>
    (!range||pt.y_period>=range[0]&&pt.y_period<=range[1])&&month(pt.y_period)%step===0&&
    month(pt.y_period)-month(pt.x_period)===row.lag*step
  if(s.exclusions.some(pt=>pt.reason==='outside_common_dates'&&
    (pt.country_iso3!==r.country_order[0]||!validDate(pt))))return false
  if(s.rows.some(pt=>pt.country_iso3!==r.country_order[0]||pt.y_country_iso3!==r.y_country_iso3||
    pt.frequency!==p.frequency||pt.mode!==p.mode||pt.lag_steps!==row.lag||pt.aggregation!==p.aggregation||
    pt.x_transform!==r.x_transform||pt.y_transform!==r.y_transform||pt.x_unit!==p.x_unit||pt.y_unit!==p.y_unit||
    !validDate(pt)))return false
  if(row.status!=='ok')return row.slope===null&&row.ci_low===null&&row.ci_high===null
  const fit=contributions(s.rows)
  return !!fit&&row.slope!==null&&row.ci_low!==null&&row.ci_high!==null&&
    row.ci_low<=row.slope&&row.slope<=row.ci_high&&
    Math.abs(fit.slope-row.slope)<=1e-9*Math.max(1,Math.abs(row.slope))
}

// Each outcome has one value/vintage across lags. X dates may differ; only
// compare the X values that refer to the same transformed calendar period.
function consistent(points:Pair[]){
  for(const axis of ['x','y'] as const){
    const seen=new Map<string,Pair>()
    for(const pt of points){
      const date=pt[axis+'_period'] as string, earlier=seen.get(date)
      if(earlier&&(earlier[axis+'_value']!==pt[axis+'_value']||earlier[axis+'_vintage']!==pt[axis+'_vintage']))return false
      seen.set(date,pt)
    }
  }
  return true
}

// Resolve both methods together. Highlight dates and fit previews from these
// very same rows, even when the primary ZIP still contains the full sample.
export function lagSamples(study:Study){
  try{
    const {downloads,inference:i,request}=study
    const hac=archive(downloads,'hac'),classic=archive(downloads,'classical')
    if(!i||!hac||!classic)return null
    const lags=[...new Set(i.table.map(row=>row.lag))]
    if(!lags.includes(request.lag_steps)||lags.length>2||i.table.length!==2*lags.length||
      typeof i.common!=='boolean'||i.common&&lags.length!==2||
      hac.covariance!=='hac'||classic.covariance!=='classical'||
      [hac,classic].some(d=>d.version!=='inference-v1'||d.common_dates!==i.common||d.samples.length!==lags.length))return null
    const revision=i.snapshot===undefined?hac.samples[0].snapshot:i.snapshot
    if(revision!==null&&typeof revision!=='string')return null
    const samples=[]
    for(const lag of [request.lag_steps,...lags.filter(k=>k!==request.lag_steps)]){
      const rows=i.table.filter(r=>r.lag===lag)
      const h=rows.find(r=>r.method==='hac'),c=rows.find(r=>r.method==='classical')
      if(!h||!c||h.sample_id!==c.sample_id)return null
      const a=sample(hac,h),b=sample(classic,c)
      if(!a||!b||a.snapshot!==revision||b.snapshot!==revision||!matches(a,h,study)||!matches(b,c,study)||
        !equal(a.rows,b.rows)||!equal(a.observation_pair_ids,b.observation_pair_ids)||!equal(a.exclusions,b.exclusions)||
        h.slope!==null&&c.slope!==null&&h.slope!==c.slope)return null
      const dropped=a.exclusions.filter(p=>p.reason==='outside_common_dates').map(p=>p.y_period).sort()
      samples.push({hac:h,classical:c,points:a.rows,dates:a.matched_y_periods,dropped})
    }
    const [base,other]=samples
    const original=study.points.map(pt=>pt.y_period).sort()
    if(!equal([...base.dates,...base.dropped].sort(),original)||!base.dropped.length&&base.hac.sample_id!==study.sampleId||
      !consistent([...study.points,...samples.flatMap(s=>s.points)]))return null
    const right=new Set(other?.dates),shared=base.dates.filter(date=>right.has(date))
    const intersection=new Set(shared)
    if(i.common&&samples.some(s=>s.dates.length!==shared.length)||!i.common&&samples.some(s=>s.dropped.length))return null
    const dropped=samples.flatMap(s=>s.dropped)
    if(new Set(dropped).size!==dropped.length||dropped.some(date=>intersection.has(date)))return null
    const unique=samples.map(s=>i.common?s.dropped:s.dates.filter(date=>!intersection.has(date)))
    return {samples,shared,unique}
  }catch{return null}
}
