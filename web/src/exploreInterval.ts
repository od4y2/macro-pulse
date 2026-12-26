import {chartStatistics,compareObservations,validPoint} from './chartTools.ts'
import {monthOf,peers,series,type Card,type Economy,type Point,type Span} from './model.ts'

export type Dates = [string,string]

// A backup can be read offline. Check calendar dates here, and verify both
// observed endpoints against the current batch when the chart is opened.
export function validInterval(value:unknown,range:Span):value is string {
  if(typeof value!=='string'||!/^\d{4}-\d\d-\d\d,\d{4}-\d\d-\d\d$/.test(value))return false
  const dates=value.split(',')
  if(!dates.every(d=>Number.isFinite(Date.parse(d))&&new Date(d).toISOString().slice(0,10)===d))return false
  const months=monthOf({period:dates[1]})-monthOf({period:dates[0]})
  return months>0&&(range==='All'||months<=parseInt(range)*12)
}

export function exploreInterval(card:Card,range:Span,params:URLSearchParams){
  const points=series(card,range)
  const options=points.filter(validPoint)
  const raw=params.getAll('opt_interval')
  const [from,to]=raw.length===1&&validInterval(raw[0],range)?raw[0].split(','):[]
  const custom=!!from&&options.some(p=>p.period===from)&&options.some(p=>p.period===to)
  const slice=custom?points.filter(p=>p.period>=from&&p.period<=to):points
  const stats=chartStatistics(card,slice)
  const observed=slice.filter(validPoint)
  const first=observed[0],last=observed.at(-1)
  const difference=first&&last&&compareObservations(card,slice,first,last)
  if(stats.reason||!difference||difference.reason){
    return {reason:stats.reason??'basis',custom:false,invalid:raw.length>0,points} as const
  }
  return {reason:undefined,invalid:raw.length>0&&!custom,custom,points:slice,stats,options,
    start:difference.start,end:difference.end,delta:difference.delta,
    position:1+observed.filter(p=>p.value>difference.end.value).length,
    tied:observed.some(p=>p!==difference.end&&p.value===difference.end.value)} as const
}
export type Interval=ReturnType<typeof exploreInterval>

// Keep the latest reading separate from the end of a historical selection. Only
// require both endpoints for a ranking by change, never silently shift a date.
export function intervalPeers(economies:Economy[],card:Card,interval:Interval,byChange:boolean){
  const end=interval.end?.period??card.latest?.period
  return peers(economies,card,end).flatMap(row=>{
    const points=row.card.points
    const first=points.find(p=>p.period===interval.start?.period)
    const last=points.at(-1)
    const diff=first&&last&&compareObservations(row.card,points,first,last)
    const delta=diff&&!diff.reason?diff.delta:null
    if(byChange&&delta===null)return []
    const inSample=(p:Point)=>!interval.start||p.period>=interval.start.period
    return [{...row,delta,endValue:row.value,value:byChange?delta!:row.value,
      card:{...row.card,points:points.filter(inSample)}}]
  })
}
