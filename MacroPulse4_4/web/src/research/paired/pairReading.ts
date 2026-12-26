export type Matched={country_iso3:string,y_country_iso3?:string,x_period:string,y_period:string,x_value:number,y_value:number}

type Source={
  points:Matched[], frequency:string, fit:{pearson_r?:unknown,n?:unknown},
  request:{mode:string,lag_steps:number,country_order:string[],y_country_iso3?:string,x_transform?:string,y_transform?:string}
}

export function axisLabel(request:Source['request'],axis:'x'|'y',measure:string,name=(iso:string)=>iso){
  if(!request.y_country_iso3)return measure
  return name(axis==='x'?request.country_order[0]:request.y_country_iso3)+' '+measure
}

export function pairScope(request:Source['request'],name=(iso:string)=>iso){
  return [request.country_order[0],request.y_country_iso3].filter((iso):iso is string=>!!iso).map(name).join(' / ')
}

// Also guard cached or older responses with an algebraic two-point fit.
export function canFit(points:Matched[]){
  return points.length>=3&&points.every(p=>Number.isFinite(p.x_value)&&Number.isFinite(p.y_value))&&
    points.some(p=>p.x_value!==points[0].x_value)&&points.some(p=>p.y_value!==points[0].y_value)
}

export function displayedCorrelation(points:Matched[],r:unknown){
  return typeof r==='number'&&Math.abs(r)<=1+1e-10&&canFit(points)?r:null
}

// Keep the original pairs intact, including the X observation before a Y window.
function moments<T extends Matched>(points:T[]){
  if(!canFit(points))return null
  const first=points[0]
  const meanX=first.x_value+points.reduce((n,p)=>n+(p.x_value-first.x_value),0)/points.length
  const meanY=first.y_value+points.reduce((n,p)=>n+(p.y_value-first.y_value),0)/points.length
  let xx=0, yy=0, total=0, scale=0
  const rows=points.map(row=>{
    const x=row.x_value-meanX, y=row.y_value-meanY, value=x*y
    xx+=x*x
    yy+=y*y
    total+=value
    scale+=Math.abs(value)
    return {row,value}
  })
  if(!(xx>0&&yy>0)||![xx,yy,total,scale].every(Number.isFinite))return null
  const neutral=Math.abs(total)<=scale*Number.EPSILON*rows.length
  const r=neutral?0:Math.max(-1,Math.min(1,total/Math.sqrt(xx)/Math.sqrt(yy)))
  const slope=total/xx
  const xs=points.map(p=>p.x_value)
  const line:[number,number][]=[Math.min(...xs),Math.max(...xs)].map(x=>[x,meanY+slope*(x-meanX)])
  if(!Number.isFinite(slope)||!line.every(([x,y])=>Number.isFinite(x)&&Number.isFinite(y)))return null
  return {meanX,meanY,rows,r,slope,line:line as [[number,number],[number,number]]}
}

function strongest<T extends Matched>(rows:{row:T,value:number}[]){
  return rows.reduce<typeof rows[number]|undefined>((a,b)=>!a||Math.abs(b.value)>Math.abs(a.value)?b:a,undefined)
}

// A centered product is one observation's contribution to the OLS numerator.
// It is a description of this exact set of points, not a significance test.
export function contributions<T extends Matched>(points:T[]){
  if(new Set(points.map(pairKey)).size!==points.length)return null
  const stats=moments(points)
  if(!stats)return null
  const opposite=stats.rows.filter(p=>p.value*stats.r<0)
  return {...stats,positive:stats.r===0?null:stats.r>0,count:opposite.length,example:strongest(opposite)}
}

type Comparison=
  | {kind:'later',first:string,n:number,r:number}
  | {kind:'without',omitted:Matched,n:number,r:number}

// Distinct operations are always derived from the original matched rows.
export type PairView='all'|'marked'|'later'
export const pairKey=(p:Matched)=>JSON.stringify([p.country_iso3,p.y_country_iso3,p.x_period,p.y_period])

function omissions(rows:Matched[]){
  if(rows.length<5)return []
  return rows.map(omitted=>{
    const points=rows.filter(p=>p!==omitted)
    return {omitted,n:points.length,r:moments(points)?.r??null}
  })
}

// Equal values share the average of their occupied ranks. Re-rank after
// each sample change, including removal of an observation within a tie.
function ranks(values:number[]){
  const order=values.map((_,i)=>i).sort((i,j)=>values[i]-values[j])
  const result:number[]=[]
  for(let i=0;i<order.length;){
    let end=i+1
    while(end<order.length&&values[order[end]]===values[order[i]])end++
    const rank=(i+1+end)/2
    while(i<end)result[order[i++]]=rank
  }
  return result
}

function rankCorrelation(points:Matched[]){
  if(points.length<5)return null
  const x=ranks(points.map(p=>p.x_value)),y=ranks(points.map(p=>p.y_value))
  return moments(points.map((p,i)=>({...p,x_value:x[i],y_value:y[i]})))?.r??null
}

// Only untransformed annual pairs from the same calendar year can be
// interpreted as simultaneous moves. Discard both edges of an omitted year.
export function annualMoves(points:Matched[]){
  if(points.length<5||points.some(p=>p.country_iso3!==points[0].country_iso3||
    p.x_period!==p.y_period||!/^\d{4}-01-01$/.test(p.y_period)))return null
  const rows=[...points].sort((a,b)=>a.y_period.localeCompare(b.y_period))
  const moves=rows.flatMap((p,i)=>{
    const prev=rows[i-1]
    if(!prev||Number(p.y_period.slice(0,4))-Number(prev.y_period.slice(0,4))!==1)return []
    const dx=p.x_value-prev.x_value,dy=p.y_value-prev.y_value
    return [{from:prev.y_period.slice(0,4),to:p.y_period.slice(0,4),dx,dy,prev,next:p}]
  })
  if(!moves.length)return null
  const up=moves.filter(m=>m.dx>0&&m.dy>0).length
  const down=moves.filter(m=>m.dx<0&&m.dy<0).length
  const flat=moves.filter(m=>!m.dx||!m.dy).length
  const opposite=moves.filter(m=>m.dx*m.dy<0)
  const largest=opposite.sort((a,b)=>Math.abs(b.dx*b.dy)-Math.abs(a.dx*a.dy))[0]
  return {n:moves.length,up,down,flat,opposite:opposite.length,largest,moves}
}

// A spending share S = E / GDP implies GDP1 / GDP0 = S0 / S1 if E is
// unchanged. This is a threshold, never an observed growth rate.
export function fixedSpending(moves:NonNullable<ReturnType<typeof annualMoves>>,axis:'x_value'|'y_value'){
  const changes=moves.moves.filter(m=>m.prev[axis]>0&&m.next[axis]>0&&m.prev[axis]!==m.next[axis])
  if(!changes.length)return null
  const size=(m:typeof changes[number])=>Math.abs(m.next[axis]-m.prev[axis])
  const m=changes.reduce((a,b)=>size(b)>size(a)?b:a)
  const a=m.prev[axis],b=m.next[axis]
  return {from:m.from,to:m.to,a,b,gdp:100*(a/b-1)}
}

function sensitivity(rows:Matched[],cross:boolean,r:number,checks:ReturnType<typeof omissions>):Comparison|null{
  if(!cross){
    // One pre-specified cut, never a search for the most striking change.
    const start=rows[0].y_period
    const cutoff=String(Number(start.slice(0,4))+5)+start.slice(4)
    const later=rows.filter(p=>p.y_period>=cutoff)
    if(later.length<10)return null
    const stats=moments(later)
    return stats&&{kind:'later',first:later[0].y_period,n:later.length,r:stats.r}
  }
  if(rows.length<5)return null
  // Cross sections have one common period. Compare countries, never dates.
  let best:Comparison|null=null
  for(const item of checks){
    if(item.r===null)return null
    if(!best||Math.abs(item.r-r)>Math.abs(best.r-r))
      best={...item,kind:'without',r:item.r}
  }
  return best&&Math.abs(best.r-r)>=.001?best:null
}

// Keep the fitted coefficient available even when the sample is too small
// or the relationship too close to zero to describe a direction.
export function pairDirection(n:number,r:number){
  if(n<5)return 'small'
  if(Math.abs(r)<.1)return 'near'
  return r>0?'positive':'negative'
}

// Group leading observations only when they form an uninterrupted run in
// the same quadrant. Never turn gaps, lags or different economies into a span.
type Stats=NonNullable<ReturnType<typeof contributions>>
function examples(stats:Stats,groupYears:boolean){
  const aligned=stats.rows.filter(p=>p.value*stats.r>0)
  if(groupYears&&aligned.length>=3){
    const top=aligned.sort((a,b)=>Math.abs(b.value)-Math.abs(a.value)).slice(0,3)
      .map(p=>p.row).sort((a,b)=>a.y_period.localeCompare(b.y_period))
    const firstYear=Number(top[0].y_period.slice(0,4))
    if(top.every((p,i)=>Number(p.y_period.slice(0,4))===firstYear+i&&
      (p.x_value>stats.meanX)===(top[0].x_value>stats.meanX)))return top
  }
  const point=strongest(aligned)
  return point?[point.row]:[]
}

function evidence(stats:Stats,comparison:Comparison|null,groupYears:boolean){
  const {rows,meanX,meanY,r}=stats
  const n=rows.length
  const direction=pairDirection(n,r)
  const directional=direction==='positive'||direction==='negative'
  return {n,r,rho:rankCorrelation(rows.map(p=>p.row)),
    first:rows[0].row.y_period,last:rows[n-1].row.y_period,meanX,meanY,direction,
    examples:comparison?.kind==='without'?[comparison.omitted]:
      directional?examples(stats,groupYears&&comparison?.kind==='later'):[],
    opposite:directional?{count:stats.count,example:stats.example}:null}
}

// An exploratory view may illustrate one of its own pairs. It must never
// redefine which observations were marked on the original chart.
function projection(points:Matched[]){
  const stats=contributions(points)
  return stats&&{rows:stats.rows,line:stats.line,slope:stats.slope,...evidence(stats,null,false)}
}

export function readPairs({points,request,fit,frequency}:Source){
  const {mode,lag_steps:lag,country_order:countries}=request
  const cross=mode==='cross_section'
  const step=frequency==='annual'?12:frequency==='quarterly'?3:frequency==='monthly'?1:0
  const r=fit.pearson_r
  if(!step||typeof r!=='number'||!Number.isFinite(r)||Math.abs(r)>1+1e-10||fit.n!==points.length||
     !Number.isInteger(lag)||lag<0||(cross?lag!==0:mode!=='time_series'||countries.length!==1))return null
  const month=(s:string)=>/^\d{4}-(0[1-9]|1[0-2])-01$/.test(s)?Number(s.slice(0,4))*12+Number(s.slice(5,7)):NaN
  if(points.some(p=>!countries.includes(p.country_iso3)||p.y_country_iso3!==request.y_country_iso3||month(p.y_period)-month(p.x_period)!==lag*step||
    (cross&&p.y_period!==points[0].y_period)))return null
  const key=(p:Matched)=>cross?p.country_iso3:p.y_period
  if(new Set(points.map(key)).size!==points.length)return null
  const rows=[...points].sort((a,b)=>key(a).localeCompare(key(b)))
  const stats=contributions(rows)
  if(!stats||Math.abs(stats.r-r)>1e-7)return null
  const checks=cross?omissions(rows):[]
  const comparison=sensitivity(rows,cross,r,checks)
  const full=evidence(stats,comparison,frequency==='annual'&&!lag)
  const ids=new Set(full.examples.map(pairKey))
  const excluding=!cross&&ids.size?projection(rows.filter(p=>!ids.has(pairKey(p)))):null
  const later=comparison?.kind==='later'?projection(rows.filter(p=>p.y_period>=comparison.first)):null
  const yearly=!cross&&!lag&&frequency==='annual'&&rows.length>=6&&full.examples.length===1&&
    excluding&&request.x_transform==='level'&&request.y_transform==='level'
    ?omissions(rows).filter(item=>!ids.has(pairKey(item.omitted))):[]
  const others=yearly.flatMap(item=>item.r===null?[]:[item.r])
  const range=others.length&&others.length===yearly.length?{min:Math.min(...others),max:Math.max(...others)}:null
  return {...full,cross,r,comparison,checks,excluding,later,range}
}

export function commonPairs(a:Matched[],b:Matched[]){
  const before=new Set(a.map(pairKey)), after=new Set(b.map(pairKey))
  const align=(rows:Matched[])=>rows.filter(p=>before.has(pairKey(p))&&after.has(pairKey(p)))
  const left=align(a),right=align(b)
  return {
    n:left.length,prior:contributions(left)?.r??null,current:contributions(right)?.r??null,
    dates:left.map(p=>p.y_period).sort(),
    lost:a.filter(p=>!after.has(pairKey(p))),added:b.filter(p=>!before.has(pairKey(p))),
  }
}
