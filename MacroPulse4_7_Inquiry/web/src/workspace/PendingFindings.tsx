import { createPortal } from 'react-dom'
import { useLayoutEffect, useState } from 'react'
import { crossChanges, crossResult, crossTitle } from './crossEvidence.ts'
import { changedInputs, studyAnswer, studyTitle } from './studyReading.ts'
import { destination, navigate } from '../app/workspaceRoutes.ts'
import { summarizeYears } from '../research/annualGap.ts'
import { researchNumber as number } from '../research/researchFormat.ts'
import { useLanguage } from '../shared/Language.tsx'
import { metrics, type Snapshot } from '../shared/model.ts'
import { reopen, type Evidence, type SavedFinding } from './findingEvidence.ts'
import { useFindings } from './findingJournal.ts'
import { journalRoute } from './JournalLink.tsx'
import { localReview } from './findingReview.ts'
import { packetId } from './judgmentEvidence.ts'

type Row={entry:SavedFinding,state:ReturnType<typeof localReview>}
type Review=NonNullable<Row['state']>['review']
export function useLocalRows(snapshot?:Snapshot){
  return localRows(useFindings(snapshot),snapshot)
}
export function localRows(entries:SavedFinding[]|null,snapshot?:Snapshot){
  const rows:Row[]=[]
  for(const entry of entries??[]){
    const v=entry.versions.at(-1)!
    if(v.action==='withdraw')continue
    let state:Row['state']
    try{state=localReview(entry,snapshot)}catch{/* Partial legacy evidence cannot confirm a change. */}
    if(!state?.deferred&&(state||v.action!=='defer'))rows.push({entry,state})
  }
  // The desk's compact slot prioritises a pending decision. Home can
  // show both the most recent study and every distinct pending decision.
  const due=rows.filter(r=>r.state?.pending)
  const unknown=rows.filter(r=>!r.state)
  const newest=(list:Row[])=>list.reduce<Row|undefined>((a,b)=>!a||
    Date.parse(b.entry.versions.at(-1)!.time)>Date.parse(a.entry.versions.at(-1)!.time)?b:a,undefined)
  const recent=newest(rows)
  return {due,unknown,last:newest(due)??recent,recent,snapshot,invalid:!entries||!!(entries as {partial?:boolean}).partial}
}
type Group=ReturnType<typeof useLocalRows>

const pair=(a:number,b:number)=>number(a)+'% / '+number(b)+'%'
function change(a:number|null,b:number|null){
  return (number(a)===number(b)&&a!==b?a+' → '+b:number(a)+' → '+number(b))
}
function conclusion(e:Evidence,zh:boolean){
  if(e.kind==='cross')return crossResult(e.data,zh)
  if(e.kind==='study')return studyAnswer(e.data,zh)
  if(e.kind==='okun')return e.data.diagnostics?'β '+number(e.data.diagnostics.slope,3):
    e.data.n+(zh?' 对观测，未估计':' pairs, no estimate')
  const {rows,intent}=e.data
  const t=summarizeYears(rows)!
  const first=rows[0],last=rows.at(-1)!
  if(intent==='mean')return (zh?'均值 ':'Means ')+pair(t.a,t.b)
  if(intent==='count')return (zh?'领先年数 ':'Years ahead ')+t.higher+' / '+t.lower
  if(intent==='trend')return (zh?'首末年 ':'Endpoints ')+pair(first.a,first.b)+' → '+pair(last.a,last.b)
  if(intent==='last')return last.year+' '+pair(last.a,last.b)
  return last.year+(zh?' 差距 ':' gap ')+number(last.distance)+(zh?' 个百分点':' pp')
}

// A revision compares the very same observation. New years compare against
// the revised baseline, never the unrevised value or a backfilled denominator.
function changes(e:Evidence,r:Review,zh:boolean,name:(iso:string)=>string){
  const now=r.beforeRoll??r.current
  const y=r.revised?.find(year=>!r.filled?.includes(year))
  const notes:string[]=[]
  const pp=zh?' 个百分点':' pp'
  const revised=zh?' 修订 ':' revised '
  if(e.kind==='cross'&&now?.kind==='cross')return crossChanges(e.data,now.data,zh)[0]
  if(e.kind==='study'&&now?.kind==='study')return changedInputs(e.data,now.data,zh)[0]??''
  if(e.kind==='gap'&&now?.kind==='gap'){
    const d=e.data
    const a=d.rows.find(x=>x.year===y),b=now.data.rows.find(x=>x.year===y)
    if(a&&b){
      const k=a.a!==b.a?'a':'b'
      notes.push(y+' '+name(d.order[k==='a'?0:1])+revised+change(a[k],b[k])+'%')
    }
    const f=r.fills?.[0]
    if(f){
      const missing=d.excluded?.find(x=>x.year===f.year)?.missing
      const fill=missing?.length===1?name(missing[0])+' — → '+number(f[missing[0]===d.order[0]?'a':'b'])+'%':
        '— → '+pair(f.a,f.b)
      notes.push(f.year+(zh?' 补录 ':' backfill ')+fill+(zh?'（固定样本外）':' (outside fixed sample)'))
    }
    if(r.rolled&&r.added?.length&&r.fixed)
      notes.push((zh?'滚动至 ':'Rolled to ')+r.rolled.last+(zh?' 均值差 ':' mean gap ')+change(r.fixed.gap,r.rolled.gap)+pp)
    else if(!r.fixed&&r.delta?.next!=null)
      notes.push(r.delta.added[0]+(zh?' 新增，差距 ':' added, gap ')+change(r.delta.baseline,r.delta.next)+pp)
  }else if(e.kind==='okun'&&now?.kind==='okun'){
    const a=e.data.rows.find(x=>x.year===Number(y)),b=now.data.rows.find(x=>x.year===Number(y))
    if(a&&b){
      const k=a.g!==b.g?'g':a.u!==b.u?'u':a.previous!==b.previous?'previous':'lag'
      const year=b.year-Number(k==='previous'||k==='lag')
      const metric=k==='g'||k==='lag'?(zh?' GDP 增速':' GDP growth'):(zh?' 失业率':' unemployment')
      notes.push(year+metric+revised+change(a[k],b[k])+'%')
    }else if(b)notes.push(b.year+(zh?' 新增配对，增速 / 失业率 ':' new pair, growth / unemployment ')+pair(b.g,b.u))
  }
  return notes.join(' · ')
}

function reason(r:Review|undefined,snapshot:Snapshot|undefined,zh:boolean){
  if(!r){
    if(navigator.onLine===false)return zh?'离线，暂无法核对':'Offline, check unavailable'
    if(snapshot?.cached||snapshot?.warning)return zh?'当前为缓存或受限资料，暂无法核对':'Cached or limited data, check unavailable'
    return zh?'缺少同期资料，暂无法核对':'Missing history, check unavailable'
  }
  switch(r.kind){
    case 'lost':return zh?'原样本缺值，暂停核对':'Original readings missing, check paused'
    case 'incompatible':return zh?'来源或口径不可比':'Incompatible source or method'
    case 'waiting':return zh?'仅一方更新，等待同期读数':'One series updated, waiting for its peer'
    case 'gap':return zh?'共同年份不齐，暂停核对':'Missing shared years, check paused'
  }
}

type Leave=(marker:string)=>void
function FindingLink({row,snapshot,home=false,compact=false,onLeave,slot,quick}:{
  row:Row,snapshot?:Snapshot,home?:boolean,compact?:boolean,onLeave?:Leave,slot?:number,quick?:string
}){
  const {zh,tr}=useLanguage()
  const {entry,state}=row
  const v=entry.versions.at(-1)!,e=v.evidence
  const name=(iso:string)=>tr(snapshot?.economies.find(c=>c.iso===iso)?.name??iso)
  const subject=e.kind==='gap'?e.data.order.map(name).join(' / ')+' · '+tr(metrics[e.data.metric].label)+' '+
    (e.data.sample?.[0]??e.data.rows[0].year)+'–'+(e.data.sample?.at(-1)??e.data.rows.at(-1)!.year)+
    (e.data.omit?(zh?' 剔除 ':' except ')+e.data.omit:''):
    e.kind==='cross'?crossTitle(e.data,zh):e.kind==='study'?studyTitle(e.data,zh):name(e.data.country)+(zh?' · 奥肯关系 ':' · Okun ')+e.data.start+'–'+e.data.end
  const r=state?.review
  const issue=reason(r,snapshot,zh)
  const detail=r&&(state?.pending||r.kind==='new')?changes(e,r,zh,name):''
  const original=!!(issue||state?.pending)
  const href=original?journalRoute:reopen(e)
  const label=e.kind==='cross'&&!original?(zh?'继续上次对照':'Resume comparison'):issue?(zh?'看原证据':'View evidence'):original?(zh?'核对原判':'Check original'):(zh?'继续研究':'Resume study')
  const saved=new Date(v.time).toISOString().slice(0,10)+(zh?' 保存':' saved')
  const batch=e.kind==='cross'?e.data.batch_id:e.kind==='okun'?e.data.batch:e.data.stamp.batch
  const status=r?.kind==='unchanged'?
    (batch!==snapshot?.batch_id?(zh?'新批次 · ':'New batch · '):'')+(zh?'已核对，数据未变':'Checked, unchanged'):detail
  const marker=compact?undefined:packetId(['return',entry.id])
  return <a className={quick?undefined:compact?'resumeFinding':'findingReviewLink'} aria-label={quick&&quick+' · '+subject} data-finding={marker} data-slot={slot} href={href} onClick={event=>{
    if(event.defaultPrevented||event.metaKey||event.ctrlKey||event.altKey||event.shiftKey||event.button!==0)return
    event.preventDefault()
    const target='.resumeFinding'+(slot===undefined?'':'[data-slot="'+slot+'"]')
    const selector=quick?'#resume-slot a':home?target+',.storySheet:not(:has('+target+')) .topicTabs a[aria-current]':undefined
    if(selector)history.replaceState({...history.state,restoreCompare:{selector,y:scrollY}},'')
    onLeave?.(marker??'')
    if(!original)return navigate(href,selector,e.kind==='cross'?{crossFrom:true}:null)
    destination(journalRoute,{finding:entry.id})
    window.dispatchEvent(new PopStateEvent('popstate'))
  }}>
    {quick||<><strong>{subject}</strong>
    <span>{(original?[detail,issue]:[saved,conclusion(e,zh),status]).filter(Boolean).join(' · ')}</span>
    <b>{label} →</b></>}
  </a>
}

export function ContinueFinding({group,home,onLeave}:{group:Group,home?:boolean,onLeave?:Leave}){
  const {zh}=useLanguage()
  if(group.invalid)return <a className="resumeFinding" href={journalRoute}>
    {zh?'本机判断暂无法读取，查看记录':'Saved judgments unavailable, inspect records'} →</a>
  return group.last?<FindingLink compact home={home} row={group.last} snapshot={group.snapshot} onLeave={onLeave}/>:null
}
export default function Study({snapshot}:{snapshot:Snapshot}){
  const group=useLocalRows(snapshot)
  const {zh}=useLanguage()
  // One review pass feeds both the quiet top link and the original detailed
  // links. Only public conditions and counts are shown on the home page.
  const [slot,set]=useState<HTMLElement|null>(null)
  useLayoutEffect(()=>{
    const el=document.getElementById('resume-slot')
    if(slot!==el)set(el)
  })
  const {due,unknown,recent,invalid}=group
  const first=due[0]??unknown[0]??recent
  const label=due.length?(zh?'待复查 ':'Review ')+due.length:
    unknown.length||invalid?(zh?'暂不能核对':'Unchecked'):recent?.entry.versions.at(-1)?.evidence.kind==='cross'?
      zh?'继续对照':'Resume':zh?'继续研究':'Resume'
  return <>
    {slot&&(first||invalid)&&createPortal(invalid&&!due.length?<a href={journalRoute}>{label}</a>:
      <FindingLink quick={label} row={first!} compact snapshot={snapshot}/>,slot)}
    {!due.length?<ContinueFinding home group={group}/>:<section className="pendingFindings">
    {group.recent&&!group.recent.state?.pending&&<FindingLink compact home row={group.recent} snapshot={snapshot}/>}
    <h3>{zh?'本机判断待复查':'Local judgments to review'} · {group.due.length}</h3>
    {group.due.map((row,i)=><FindingLink key={row.entry.id} compact home slot={i} row={row} snapshot={snapshot}/>)}
  </section>}
  </>
}

export function ReviewList({group,onLeave,children}:{group:Group,onLeave?:Leave,children?:React.ReactNode}){
  const {zh}=useLanguage()
  const {due,unknown,invalid,snapshot}=group
  if(!due.length&&!unknown.length&&!invalid)return children??null
  return <section className="jUi pendingFindings">
    {!!due.length&&<h3>{zh?'本机判断待复查':'Local judgments to review'} · {due.length}</h3>}
    {[...due,...unknown.slice(0,1)].map(row=>
      <FindingLink key={row.entry.id} row={row} snapshot={snapshot} onLeave={onLeave}/>)}
    {(invalid||unknown.length>1)&&<a href={journalRoute}>{zh?'部分判断暂无法核对，查看本机记录':'Some checks unavailable, inspect records'} →</a>}
  </section>
}
export function PendingFindings({snapshot,onLeave}:{snapshot?:Snapshot,onLeave?:Leave}){
  return <ReviewList group={useLocalRows(snapshot)} onLeave={onLeave}/>
}
