import type { Snapshot } from '../shared/model.ts'

export const objectives=['mean','trend','last','count','distance'] as const
export type Objective=typeof objectives[number]
type Ten={timeMode:'matched'|'fixed'|'calendar',period:{from:string,through:string},years:string[],batch:string}
export type AnnualQuestion={
  intent?:Objective
  timeMode?:'fixed'|'calendar'|'matched'|'legacy'
  members?:string[]
  omit?:string
  sample?:string[]
  requested?:number
  ten?:Ten
}
export const goalNames=(zh:boolean)=>zh?
  ['共同年均值','变化趋势','末年水平','较高年份数','绝对差距变化']:
  ['Mean of shared years','Trend','Final year','Years higher','Change in absolute gap']

export function completeYears(anchor:number,n:number){
  if(!Number.isInteger(anchor)||anchor>2200||anchor-n<1801||!Number.isInteger(n)||n<1)return
  return {from:String(anchor-n),through:String(anchor-1)}
}
// The alternative sample keeps the length of the requested calendar window.
// An absolute date range without a requested count still offers ten years.
export function sharedCount(q:AnnualQuestion,p?:{from?:string,through?:string}){
  if(q.requested)return q.requested
  if(q.members?.length)return q.members.length
  const n=p?.from&&p.through?+p.through- +p.from+1:0
  return q.timeMode==='calendar'&&n>=1&&n<=99?n:10
}
export function sharedLabel(zh:boolean,n:number,size:number){
  return (zh?'最近 '+n+' 个共同年':'Latest '+n+(n===1?' shared year':' shared years'))+(size<n?' (n='+size+')':'')
}
export function latestShared(s:Snapshot,order:string[],metric:string,n=10){
  if(order.length!==2)return []
  const sets=order.map(id=>{
    const c=s.economies.find(e=>e.iso===id)?.cards.find(card=>card.indicator_id===metric)
    const ref=c?.latest
    if(!c||ref?.frequency!=='annual')return new Set<string>()
    return new Set(c.points.filter(p=>Number.isFinite(p.value)&&p.provider===ref.source.system&&p.code===ref.source.code)
      .map(p=>p.period.slice(0,4)).filter(y=>y<=s.retrieved.slice(0,4)))
  })
  return [...sets[0]].filter(y=>sets[1].has(y)).sort().slice(-n)
}

export const annualFields=['mp_v','mp_goal','mp_time','mp_years','mp_sample','mp_omit','mp_n','mp_origin']
export function writeAnnual(p:URLSearchParams,q:AnnualQuestion){
  for(const k of annualFields)p.delete(k)
  if(!q.intent&&!q.timeMode)return
  const t=q.ten
  p.set('mp_v',t||q.requested?'3':q.omit?'2':'1')
  if(q.requested)p.set('mp_n',String(q.requested))
  if(t)p.set('mp_origin',[t.timeMode,t.period.from,t.period.through,t.years,t.batch].join('~'))
  if(q.omit){
    p.set('mp_sample',q.sample?.join(',')??'')
    p.set('mp_omit',q.omit)
  }
  if(q.intent)p.set('mp_goal',q.intent)
  if(q.timeMode)p.set('mp_time',q.timeMode)
  if(q.timeMode==='matched'&&q.members)p.set('mp_years',q.members.join(','))
}
export function readAnnual(p:URLSearchParams):AnnualQuestion|null{
  if([...p.keys()].some(k=>k.startsWith('mp_')&&k!=='mp_ref'&&!annualFields.includes(k)))return null
  if(p.has('opt_calendar')&&p.get('page')==='comparison')return null
  if(!annualFields.some(k=>p.has(k)))return {}
  if(p.has('cmp_from')&&(p.has('from')||p.has('through'))||p.has('opt_calendar'))return null
  const intent=p.get('mp_goal') as Objective|null
  const timeMode=p.get('mp_time') as AnnualQuestion['timeMode']|null
  const from=p.get('cmp_from')??p.get('from'),to=p.get('cmp_through')??p.get('through')
  if(p.get('page')==='comparison'&&(p.has('from')||p.has('through')||p.has('opt_interval')))return null
  const v=p.get('mp_v')
  const preview=v==='2'||v==='3'&&p.has('mp_omit')
  if(!v||!['1','2','3'].includes(v)||(v==='3')!==p.has('mp_n')||v!=='3'&&p.has('mp_origin')||
    preview!==p.has('mp_sample')||preview!==p.has('mp_omit')||
    annualFields.some(k=>p.getAll(k).length>1)||
    (!intent&&!timeMode)||intent!==null&&!objectives.includes(intent)||
    timeMode!=null&&!['fixed','calendar','matched','legacy'].includes(timeMode)||
    timeMode&&timeMode!=='legacy'&&(!from||!to||p.has('range'))||
    timeMode==='legacy'&&from||p.has('mp_years')!==(timeMode==='matched'))return null
  const members=p.get('mp_years')?.split(',')
  if(members&&(!members.length||members.length>99||members[0]!==from||members.at(-1)!==to||
    members.some((y,i)=>!/^\d{4}$/.test(y)||i>0&&y<=members[i-1])))return null
  const sample=p.get('mp_sample')?.split(','),omit=p.get('mp_omit')
  const requested=Number(p.get('mp_n'))
  let ten:Ten|undefined
  if(v==='3'){
    if(!/^[1-9]\d?$/.test(p.get('mp_n')!)||members&&members.length>requested)return null
    if(p.has('mp_origin')){
      const [mode,a,b,group,batch,extra]=p.get('mp_origin')!.split('~')
      const years=group?.split(',')
      if(extra!==undefined||!batch||!/^[0-9a-f]{12}$/.test(batch)||preview||intent!=='mean'||requested!==5||
        mode!=='calendar'&&mode!=='fixed'&&mode!=='matched'||!years||years.length>10||
        !/^\d{4}$/.test(a)||!/^\d{4}$/.test(b)||+a<1801||+b>2200||
        years.some((y,i)=>!/^\d{4}$/.test(y)||y<a||y>b||i>0&&years[i-1]>=y)||
        (mode==='matched'?years.length!==10||years[0]!==a||years.at(-1)!==b:+b- +a!==9)||
        timeMode!=='matched'&&(timeMode!=='calendar'||Number(to)-Number(from)!==4))return null
      ten={timeMode:mode,period:{from:a,through:b},years,batch}
    }else if(!members||members.length>=requested)return null
  }
  if(preview&&(intent!=='mean'||!omit||!sample?.includes(omit)||sample.length<3||sample.length>400||
    members&&members.join()!==sample.join()||sample.some((y,i)=>!/^\d{4}$/.test(y)||+y<1801||+y>2200||
    !!from&&y<from||!!to&&y>to||i>0&&y<=sample[i-1])))return null
  return {...(intent?{intent}:members?{intent:'mean' as const}:{}),...(timeMode?{timeMode}:{}),...(members?{members}:{}),
    ...(omit?{omit,sample}:{}),...(requested?{requested}:{}),...(ten?{ten}:{})}
}

export function asShared(q:AnnualQuestion,members:string[],n:number){
  return {intent:q.intent,timeMode:'matched' as const,members,period:{from:members[0],through:members.at(-1)!},
    requested:q.ten||members.length<n?n:undefined,ten:q.ten,omit:undefined,sample:undefined}
}

export function newGoal(q:AnnualQuestion,intent:Objective){
  return {intent,omit:undefined,sample:undefined,ten:undefined,
    requested:q.members&&q.members.length<(q.requested??0)?q.requested:undefined}
}

// An entry-local token ties the exact confirmed input to a navigation, never to a public URL.
const originals=new Map<string,string>()
let pending:{href:string,text:string}|undefined
export function passQuestion(href:string,text?:string){
  if(!text)return
  const ticket=pending={href,text}
  // Native listeners can run a microtask checkpoint before bubbling to the router.
  setTimeout(()=>{if(pending===ticket)pending=undefined},0)
}
export function takeQuestion(href:string){
  if(!pending||pending.href!==href)return
  const text=pending.text
  pending=undefined
  return text
}
export function keepQuestion(text:string){
  if(!text)return
  const token='mp45.ask.'+crypto.getRandomValues(new Uint32Array(3)).join('-')
  originals.set(token,text)
  try{sessionStorage.setItem(token,text)}catch{/* memory only */}
  history.replaceState({...history.state,annualToken:token},'')
}
export function originalQuestion(){
  const token=history.state?.annualToken
  if(typeof token!=='string'||!/^mp45\.ask\.\d+-\d+-\d+$/.test(token))return ''
  try{return originals.get(token)??sessionStorage.getItem(token)??''}catch{return originals.get(token)??''}
}
