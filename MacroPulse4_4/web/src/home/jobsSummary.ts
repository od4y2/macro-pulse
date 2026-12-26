import { changeDirection } from '../shared/model.ts'
import type { Labor } from '../workspace/judgment.ts'
import { pointDelta } from './storyRoute.ts'

const moves={
  up:['上升','rose'],
  down:['下降','fell'],
  unchanged:['持平','held steady'],
}
const widths={up:['扩大','widened'],down:['缩小','narrowed']}
const directions={
  opposite:['这两年，两组走势相反。','These years show opposite moves.'],
  flat:['看这两年，至少一组保持不变。','At least one rate held steady.'],
  same:['看这两年，两组同向变化。','Both rates moved in the same direction.'],
}

export function directionSummary(direction:Labor['direction'],zh:boolean){
  return (directions[direction]??directions.same)[zh?0:1]
}

export function headlinePrompt(value:number|undefined,zh:boolean){
  const direction=changeDirection(value)
  if(!direction)return zh?'总体失业率如何变化，':'How did unemployment change?'
  const [cn,en]=moves[direction]
  return zh?'总体失业率'+cn+'，':'Unemployment '+en+'.'
}

export function rateChange(value:number,zh:boolean,findings:boolean){
  const direction=changeDirection(value)
  if(!direction)return {direction,text:'—'}
  const verb=moves[direction][zh?0:1]
  if(direction==='unchanged')return {direction,text:!zh&&!findings?'was unchanged':verb}
  return {direction,text:verb+' '+pointDelta(value)+(zh?' 个百分点':' pp')}
}

// A negative endpoint makes this a signed difference, not a gap width.
export function gapParts({changes:{gap},gaps}:Pick<Labor,'changes'|'gaps'>,zh:boolean){
  const nonnegative=gaps.every(value=>value>=0)
  const subject=zh?'青年减总体的失业率差值':
    nonnegative?'Youth–overall unemployment gap':'Youth-minus-overall unemployment difference'
  if(gap===0)return {subject, move:zh?'持平':' held steady',amount:'',unit:''}
  const amount=Math.abs(gap)>=.01?Math.abs(gap).toFixed(2):pointDelta(gap)
  const [cn,en]=(nonnegative?widths:moves)[gap>0?'up':'down']
  return {subject, move:zh?cn+'约 ':' '+en+' by about ', amount,unit:zh?' 个百分点':' pp'}
}

export function gapSummary(data:Pick<Labor,'changes'|'gaps'>,zh:boolean){
  const {subject,move,amount,unit}=gapParts(data,zh)
  return subject+move+amount+unit+(zh?'。':'.')
}
