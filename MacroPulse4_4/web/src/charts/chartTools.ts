import { monthOf, suffix, type Card, type Point } from '../shared/model.ts'

type ValidPoint = Point & {value:number}

export function validPoint(point:Point|undefined):point is ValidPoint {
  return point?.value != null && Number.isFinite(point.value)
}

export function periodStep(frequency:string) {
  return ({annual:12,quarterly:3,monthly:1} as Record<string,number>)[frequency]
}

function sameBasis(point:Point, latest:NonNullable<Card['latest']>) {
  return point.provider === latest.source.system && point.code === latest.source.code
}

function gapCount(points:Point[], first:number, last:number, step:number) {
  const available = new Set(points.filter(validPoint).map(monthOf))
  let gaps = 0
  for (let month=first;month<=last;month+=step) {
    if (!available.has(month)) gaps++
  }
  return gaps
}

export function inspectObservation(card:Card, point:Point) {
  if (!validPoint(point)) return {reason:'current'} as const
  const latest = card.latest
  const step = latest && periodStep(latest.frequency)
  if (!latest || !step || !sameBasis(point,latest)) return {reason:'basis'} as const
  const previous = monthOf(point)-step
  const preceding = card.points.filter(p=>monthOf(p)===previous)
  if (preceding.length>1) return {reason:'basis'} as const
  const prior = preceding[0]
  if (!prior) return {reason:'absent'} as const
  if (!validPoint(prior)) return {reason:'missing'} as const
  if (!sameBasis(prior,latest)) return {reason:'basis'} as const
  const record = [point.change, point.period===latest.period ? card.change : null]
    .find(change=>change?.prior_period===prior.period)
  return {prior, record, delta:point.value-prior.value} as const
}

// A study link identifies years only. Re-check both observations against the
// currently served series before drawing rings or describing a direction.
export function jobWindow(card:Card,year:number){
  const latest=card.latest
  if(card.indicator_id!=='unemployment_rate'||latest?.frequency!=='annual'||
    latest.unit!=='percent'||latest.source.system!=='world_bank'||latest.source.code!=='SL.UEM.TOTL.ZS')return null
  const end=card.points.filter(p=>p.period===year+'-01-01')
  if(end.length!==1||!validPoint(end[0]))return null
  const pair=inspectObservation(card,end[0])
  if('reason' in pair||!end[0].vintage||pair.prior.vintage!==end[0].vintage)return null
  return {points:[pair.prior,end[0]],delta:Number(pair.delta.toPrecision(12))}
}

export function chartStatistics(card:Card, points:Point[]) {
  const latest = card.latest
  const step = latest && periodStep(latest.frequency)
  if (!latest || !step || !latest.unit) return {reason:'basis'} as const
  const sample = points.filter(validPoint).sort((a,b)=>monthOf(a)-monthOf(b))
  const first = points.length ? Math.min(...points.map(monthOf)) : 0
  const last = points.length ? Math.max(...points.map(monthOf)) : -1
  if (sample.some((p,i)=>!sameBasis(p,latest) || (monthOf(p)-first)%step !== 0 ||
      i>0 && monthOf(p)===monthOf(sample[i-1]))) return {reason:'basis'} as const
  const gaps = gapCount(points,first,last,step)
  if (sample.length<2) return {reason:'sample', count:sample.length, gaps} as const
  const extreme = (select:typeof Math.min) => {
    const value = select(...sample.map(p=>p.value))
    const ties = sample.filter(p=>p.value===value)
    return {point:ties[0], count:ties.length}
  }
  return {count:sample.length, gaps, mean:sample.reduce((sum,p)=>sum+p.value,0)/sample.length,
    min:extreme(Math.min), max:extreme(Math.max)} as const
}

export function compareObservations(card:Card, points:Point[], one:Point, two:Point) {
  if (!validPoint(one) || !validPoint(two)) return {reason:'missing'} as const
  const latest = card.latest
  const step = latest && periodStep(latest.frequency)
  const [start,end] = monthOf(one)<=monthOf(two) ? [one,two] : [two,one]
  const first = monthOf(start), last = monthOf(end)
  if (first===last) return {reason:'same'} as const
  if (!latest || !step || !latest.unit || (last-first)%step!==0 ||
      !sameBasis(start,latest) || !sameBasis(end,latest)) return {reason:'basis'} as const
  return {start,end,delta:end.value-start.value,gaps:gapCount(points,first,last,step),
    percentagePoints:Boolean(suffix(latest.unit))} as const
}
