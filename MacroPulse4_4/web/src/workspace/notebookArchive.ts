import { packetId } from './judgmentEvidence.ts'
import type { Matched } from '../research/paired/pairReading.ts'
import { analyze, review, initialTask, type Task, type WindowPlan, type Note } from './notebookModel.ts'

export type Sample={rows:Matched[],batch:string,title:string,sources?:string[][]}
export type Entry={note:Note,task:Task,memo:string}
export const planKey=({start,split,end}:WindowPlan)=>[start,split,end].join('/')
export const version=(batch:string,note:Note,revision:boolean)=>
  batch+' · '+packetId([note.plan,note.full.rows,revision?0.1:0])+(revision?'-SIM':'')
export const validSample=(rows:Matched[])=>rows.length>0&&rows.every((p,i)=>
  typeof p.country_iso3==='string'&&p.country_iso3===rows[0].country_iso3&&!!p.country_iso3&&
  p.y_country_iso3===rows[0].y_country_iso3&&(p.y_country_iso3===undefined||
    (typeof p.y_country_iso3==='string'&&/^[A-Z]{3}$/.test(p.y_country_iso3)&&p.y_country_iso3!==p.country_iso3))&&
  typeof p.x_period==='string'&&!!p.x_period&&p.y_period===p.x_period&&(!i||rows[i-1].y_period<p.y_period)&&
  Number.isFinite(p.x_value)&&Number.isFinite(p.y_value))

export function activate(entries:Entry[],rows:Matched[],plan:WindowPlan){
  const found=entries.find(e=>planKey(e.note.plan)===planKey(plan))
  return [found??{note:analyze(rows,plan),task:initialTask,memo:''},...entries.filter(e=>e!==found)]
}

// Store observations once. Rebuild every computed statement from the exact
// saved inputs, never from cached coefficients or generated text.
export function freeze({batch,rows,title,sources}:Sample,entries:Entry[],mode:string){
  const payload={schema:1,batch,title,sources,mode,
    rows:rows.map(({x_period,y_period,country_iso3,y_country_iso3,x_value,y_value})=>({
      x_period,y_period,country_iso3,...(y_country_iso3?{y_country_iso3}:{}),x_value,y_value})),
    entries:entries.map(({note,memo,task})=>({plan:note.plan,memo,
      task:{...task,reports:task.reports.map(r=>r.note.revision)}}))}
  return {...payload,time:Date.now(),fingerprint:packetId(payload)}
}
export type Saved=ReturnType<typeof freeze>
export function reopen(saved:Saved){
  const {time,fingerprint,...payload}=saved
  if(!Number.isFinite(time)||packetId(payload)!==fingerprint)throw Error()
  const {schema,rows,batch,sources,entries,title,mode}=payload
  if(schema!==1||!validSample(rows)||typeof batch!=='string'||!batch||typeof title!=='string'||
    (sources!==undefined&&!sources.every(s=>s.every(v=>typeof v==='string')))||
    !['Analyst','Researcher','Agent'].includes(mode)||!entries.length||
    new Set(entries.map(e=>planKey(e.plan))).size!==entries.length)throw Error()
  return entries.map(({plan,memo,task:t})=>{
    if(typeof memo!=='string'||!['ready','paused','cancelled'].includes(t.status)||
      !['both','base','synthetic'].includes(t.source)||!['any','revision'].includes(t.trigger)||
      !['once','perVersion'].includes(t.cadence)||![1,2].includes(t.quota)||!Array.isArray(t.reports))throw Error()
    const note=analyze(rows,plan)
    let task:Task={...t,status:'ready',reports:[]}
    for(const revision of t.reports){
      const next=review(task,version(batch,note,revision),note,rows,revision)
      if(typeof revision!=='boolean'||task===next)throw Error()
      task=next
    }
    return {note,memo,task:{...task,status:t.status}}
  })
}
