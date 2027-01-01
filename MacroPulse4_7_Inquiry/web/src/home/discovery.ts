import { deltaValue } from '../comparison/comparisonModel.ts'
import type { Economy, Metric } from '../shared/model.ts'
import { read, topicSeries } from './topicModel.ts'
import { topics } from './storyRoute.ts'

// Slots are calendar years, never compressed around missing observations.
export function historyFacts(levels:(number|null)[]){
  const known=levels.filter((v):v is number=>v!=null)
  const max=Math.max(...known),min=Math.min(...known)
  const locate=(v:number)=>levels.flatMap((x,i)=>x===v&&max>min?[i]:[])
  const turns=levels.flatMap((value,end)=>{
    const before=levels[end-1]
    if(value==null||before==null||value===before)return []
    let start=end-1
    while(start>0&&levels[start-1]!=null&&
      (levels[start]!-levels[start-1]!)*(value-before)<0)start--
    return end-start>=3?[{start,end,move:deltaValue(value,before),span:deltaValue(before,levels[start]!)}]:[]
  })
  return {high:locate(max),low:locate(min),turns,known:known.length}
}

export function screen(e:Economy,through?:number){
  const series=(m:Metric)=>read(e.cards.find(c=>c.indicator_id===m)).period
  const u=series('unemployment_rate'),v=series('youth_unemployment_rate')
  const pair=(t:number)=>{
    const cells=[u.get(t-1),u.get(t),v.get(t-1),v.get(t)]
    return cells.every(p=>p&&p.vintage===cells[0]?.vintage)
  }
  const last=Math.max(...[...u.keys()].filter(pair))
  return topics.map((key,i)=>{
    const jobs=key==='jobs',rates=key==='rates'
    const rows=jobs?[]:topicSeries(e,key,through)
    const end=through??(jobs?Number.isFinite(last)?last:undefined:rows.at(-1)?.year)
    const years=Number.isFinite(end)?Array.from({length:10},(_,n)=>end!-9+n):[]
    const valid=years.map((t,k)=>jobs?pair(t):rows[k]?.a!=null&&rows[k]?.b!=null)
    const n=valid.filter(Boolean).length
    // Use levels even for December rates. The pairs used for the study have a separate denominator.
    const levels=years.map((t,k)=>jobs?u.get(t)?.value??null:
      rates?rows[k]?.inputs[1]?.value??null:rows[k]?.a??null)
    const facts=historyFacts(levels)
    const rule=facts.turns.at(-1)?.end===9?3:
      facts.known===10&&(facts.high.includes(9)||facts.low.includes(9))?2:jobs||key==='growth'||rates?1:0
    // A default rate pair is dated by its observed growth outcome.
    // An explicit window always compares the requested study endpoints.
    const date=(end??0)+Number(rates&&!through)
    return {key,i,n,end,years,levels,facts,rule,date,ready:!!valid.at(-1)}
  }).sort((a,b)=>Number(b.ready)-Number(a.ready)||b.date-a.date||Number(b.n===10)-Number(a.n===10)||
    b.rule-a.rule||b.n-a.n||a.i-b.i)
}
