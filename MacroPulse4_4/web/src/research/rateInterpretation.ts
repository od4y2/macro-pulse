import type { RateEvidence } from './annualGap.ts'
import { researchNumber } from './researchFormat.ts'

type Row=RateEvidence['latest']

// Keep interpretation separate from the saved observation. Only use the matched
// years and original ordering in this exact window. Never fit a trend to a gap.
function history(e:RateEvidence){
  const {latest,rows,total,split,sensitivity,run}=e
  if(total.n<3)return {kind:'short'} as const
  const majority=total.higher>total.n/2?0:total.lower>total.n/2?1:null
  if(sensitivity?.crosses)return {kind:'sensitive',majority} as const
  if(sensitivity?.zeros.length&&total.gap!==0)return {kind:'tiePossible'} as const
  if(!run||run.first!==total.first){
    if(run&&Number(run.last)-Number(run.first)>=2)return {kind:'run',from:run.first} as const
    return {kind:'mixed',majority,both:!!total.higher&&!!total.lower} as const
  }
  // Use the same initial split as the lab, never search for a convenient
  // start year. Compare the latest gap to EVERY year of the first part.
  if(split>=3&&rows.length-split>=3){
    const early=rows.slice(0,split)
    const min=Math.min(...early.map(r=>r.distance)),max=Math.max(...early.map(r=>r.distance))
    const smaller=latest.distance<min
    if(smaller||latest.distance>max){
      // Walk back only while this exact relation holds. A tie ends the run.
      let i=rows.length-1
      while(i>split&&(smaller?rows[i-1].distance<min:rows[i-1].distance>max))i--
      return {kind:'early',smaller,through:early.at(-1)!.year,from:rows[i].year,
        edge:smaller?min:max,recent:smaller?Math.max(...rows.slice(i).map(r=>r.distance)):Math.min(...rows.slice(i).map(r=>r.distance))} as const
    }
  }
  return {kind:'run',from:run.first} as const
}

function fallingYears(rows:Row[],key:'a'|'b'){
  let steps=0
  for(let i=rows.length-1;i>0;i--){
    if(+rows[i].year!==+rows[i-1].year+1||rows[i][key]>=rows[i-1][key])break
    steps++
  }
  return steps
}

export function interpretRate(e:RateEvidence){
  const {latest,move,metric}=e
  const first=latest.gap>0||(!latest.gap&&(move?.before.gap??0)>=0)
  const high=first?0:1,low=first?1:0
  const context=history(e)
  const base={high,low,context}
  if(!move)return {...base,kind:'level'} as const
  const highChange=first?move.a:move.b,lowChange=first?move.b:move.a
  const highRate=first?latest.a:latest.b,lowRate=first?latest.b:latest.a
  const bigger=Math.abs(highChange)>Math.abs(lowChange)?high:low
  const pair={...base,highChange,lowChange,highRate,lowRate,bigger}
  if(move.cross)return {...pair,kind:'cross'} as const
  if(!latest.gap)return {...pair,kind:'equal'} as const
  if(!move.delta)return {...pair,kind:'parallel'} as const
  // "Held near" requires agreement to two decimals, an actual slowdown in
  // the other growing economy, and a gap change visible at that precision.
  if(metric==='gdp_real_growth'&&move.before.gap!==0&&lowRate>0&&lowChange<0&&
    move.delta>=0.01&&Math.abs(highChange)<Math.abs(lowChange)&&
    researchNumber(highRate)===researchNumber(first?move.before.a:move.before.b)){
    return {...pair,kind:'slowdown',falling:fallingYears(e.rows,first?'b':'a')} as const
  }
  if(e.headline==='together')return {...pair,kind:'converging'} as const
  if(!move.before.gap)return {...pair,kind:'separate'} as const
  return {...pair,kind:'change'} as const
}
