import { contributions, pairDirection, type Matched } from '../research/paired/pairReading.ts'

export type WindowPlan={start:number,split:number,end:number}
export const defaultPlan=(n:number)=>({start:0,split:Math.floor(n/2),end:n-1})
export function validWindow({start,split,end}:WindowPlan,n:number){
  return [start,split,end].every(Number.isInteger)&&start>=0&&start<split&&split<=end&&end<n
}

function segment(rows:Matched[]){
  const stats=contributions(rows)
  const direction=stats?pairDirection(rows.length,stats.r):'missing'
  return {rows,r:stats?.r??null,direction,
    opposite:direction==='positive'||direction==='negative'?stats?.example:null} as const
}

// Absolute row offsets keep gaps intact. A revision applies only to the last
// observation of the confirmed window, never to the underlying chart.
export function analyze(rows:Matched[],plan:WindowPlan,revision=false){
  const {start,split,end}=plan
  if(!validWindow(plan,rows.length)&&!(rows.length===1&&start===0&&split===0&&end===0))
    throw new RangeError('Invalid window')
  const points=rows.slice(start,end+1).map(({country_iso3,y_country_iso3,x_period,y_period,x_value,y_value})=>
    ({country_iso3,...(y_country_iso3?{y_country_iso3}:{}),x_period,y_period,x_value,y_value}))
  const last=points.at(-1)!
  const original=last.y_value
  if(revision)last.y_value+=0.1
  const left=segment(points.slice(0,split-start)),right=segment(points.slice(split-start))
  const comparable=[left,right].every(s=>s.direction==='positive'||s.direction==='negative')
  const verdict=!comparable?'unclear':left.direction===right.direction?'aligned':'reversed'
  return {plan,revision,original,full:segment(points),left,right,verdict} as const
}
export type Note=ReturnType<typeof analyze>

// The adapter may select only a verified interpretation. Numbers, evidence and
// report status remain local. No text or markup from a reply is rendered.
type Prompt={left:number,right:number}
type Adapter=(prompt:Prompt)=>Promise<unknown>
export async function interpret(note:Note,adapter:Adapter=async p=>({verdict:p.left*p.right<0?'reversed':'aligned',refs:[3,4]}),ms=1500){
  if(note.verdict==='unclear')return 'insufficient'
  const expected={verdict:note.verdict,refs:[3,4]}
  let timer:ReturnType<typeof setTimeout>|undefined
  try{
    const result=await Promise.race([
      adapter({left:note.left.r!,right:note.right.r!}),
      new Promise<never>((_,reject)=>{timer=setTimeout(()=>reject(new Error('timeout')),ms)})
    ])
    return JSON.stringify(result)===JSON.stringify(expected)?'verified':'invalid'
  }catch{return 'unavailable'}
  finally{clearTimeout(timer)}
}

export type Task={
  status:'ready'|'paused'|'cancelled',quota:number,
  source:'both'|'base'|'synthetic',trigger:'any'|'revision',
  cadence:'once'|'perVersion',reports:{id:string,note:Note}[]
}
export const initialTask:Task={
  status:'ready',quota:2,source:'both',trigger:'any',cadence:'perVersion',reports:[]
}
export function eligible(task:Task,id:string,revision:boolean){
  return task.status==='ready'&&task.reports.length<task.quota&&
    (task.cadence==='perVersion'||!task.reports.length)&&
    (task.source==='both'||task.source===(revision?'synthetic':'base'))&&
    (revision||task.trigger==='any')&&!task.reports.some(r=>r.id===id)
}
export function review(task:Task,id:string,base:Note,rows:Matched[],revision:boolean):Task{
  if(!eligible(task,id,revision))return task
  const note=revision?analyze(rows,base.plan,true):base
  return {...task,reports:[...task.reports,{id,note}]}
}
