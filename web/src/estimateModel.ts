// Infer direction and plot positions from the original estimates, never from rounded labels.
export type Estimate = {
  n:number, slope:number|null, ci_low:number|null, ci_high:number|null, status:string
}
export type LagEstimate = Estimate & {lag:number,method:'classical'|'hac',sample_id:string}
export type PeriodEstimate = Estimate & {window:string,first:number|null,last:number|null}

export function interval(row:Estimate){
  const {n,slope,ci_low:lo,ci_high:hi}=row
  if(n<3 || slope===null || lo===null || hi===null || ![slope,lo,hi].every(Number.isFinite))return null
  return {slope,lo,hi,includesZero:lo<=0 && hi>=0}
}

export function thirds(points:{y_period:string}[]){
  const years=[...new Set(points.map(p=>Number(p.y_period.slice(0,4))))].sort((a,b)=>a-b)
  if(years.length<9)return ''
  // Cut between observed Y years, so gaps do not unbalance the three samples.
  const a=years[Math.round(years.length/3)], b=years[Math.round(2*years.length/3)]
  return [[years[0],a-1],[a,b-1],[b,years.at(-1)]].map(pair=>pair.join('-')).join(',')
}

type Pair={x_value:number,y_value:number,y_period:string}
type Source={points:Pair[],downloads:Record<string,string>}

// The lag panel can restrict both samples to shared Y dates. Use its exact
// matched sample from the response, never a shifted copy of the main series.
export function fittedPreview(study:Source,row:LagEstimate|PeriodEstimate){
  const fit=interval(row)
  if(!fit)return null
  let points:Pair[]
  if('lag' in row){
    const archive=study.downloads[row.method+'.json']
    if(!archive || !row.sample_id)return null
    const {samples}:{samples:{sample_id:string,rows:Pair[]}[]}=JSON.parse(archive)
    points=samples.find(s=>s.sample_id===row.sample_id)?.rows??[]
  }else{
    const {first,last}=row
    if(first===null || last===null)return null
    points=study.points.filter(p=>{
      const year=Number(p.y_period.slice(0,4))
      return first<=year && year<=last
    })
  }
  if(points.length!==row.n)return null
  const xs=points.map(p=>p.x_value), ys=points.map(p=>p.y_value)
  const left=Math.min(...xs), right=Math.max(...xs)
  const mean=(v:number[])=>v.reduce((a,b)=>a+b,0)/v.length
  // An OLS line with an intercept goes through the two sample means.
  const mx=mean(xs),my=mean(ys)
  const y1=my+fit.slope*(left-mx),y2=my+fit.slope*(right-mx)
  const low=Math.min(y1,y2,...ys),high=Math.max(y1,y2,...ys)
  if(!(right>left && high>low))return null
  return {points,left,right,y1,y2,low,high}
}
