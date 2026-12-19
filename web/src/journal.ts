import {useSyncExternalStore} from 'react'
import {slots, type Advice, type Followup, type Note, type Packet} from './judgment.ts'
import {isOriginalClaim,packetId} from './judgmentEvidence.ts'
import {ruleAdvice} from './judgmentAdvisor.ts'
import {metrics} from './model.ts'
import {validYear} from './studyPlan.ts'

export type Version = {
  id:string, parentId:string|null, createdAt:string, note:Note, packet:Packet,
  action:'initial'|'maintain'|'revise'|'withdraw'|'defer', lesson:string, eventId?:string
}
type Event = Followup & {versionId:string, checkedAt:string}
export type Entry = {id:string, title:string, archived:boolean, versions:Version[], events:Event[], exposures:{versionId:string, advice:Advice}[]}
export type Preview = {added:number, repeated:number, conflicts:number, unrecognized:number}
type State = {entries:Entry[], temporary:boolean, conflict:boolean}
const storageKey='macropulse.personal.judgments.v1'
const format='macropulse-personal-judgments'
export const maxJournalBytes=16*1024*1024

// Persistence and file imports cross the same boundary. Reject a whole entry on
// any broken reference, unknown field, or invalid version rather than repairing history.
const object=(v:unknown):v is Record<string,unknown>=>!!v && typeof v==='object' && !Array.isArray(v)
function fields(v:unknown,names:string):v is Record<string,unknown>{
  const allowed=names.split(' ')
  return object(v) && Object.keys(v).every(k=>allowed.includes(k))
}
const text=(v:unknown,max=4096):v is string=>typeof v==='string' && v.length<=max
const present=(v:unknown,max=4096):v is string=>text(v,max) && !!v.trim()
const token=(v:unknown):v is string=>present(v,512) && /^[a-zA-Z0-9_.:~+/-]+$/.test(v) &&
  !v.includes('//') && !v.includes('..') && !(v in Object.prototype)
const oneOf=(v:unknown,names:string)=>typeof v==='string' && names.split(' ').includes(v)
const words=(v:unknown)=>Array.isArray(v) && v.length===2 && v.every(s=>text(s))
const strings=(v:unknown)=>Array.isArray(v) && v.length<=256 && v.every(s=>present(s))
const date=(v:unknown)=>text(v,10) && /^\d{4}-\d\d-\d\d$/.test(v) &&
  Number.isFinite(Date.parse(v)) && new Date(v).toISOString().slice(0,10)===v
const instant=(v:unknown)=>text(v,48) && date(v.slice(0,10)) && /^\d{4}-\d\d-\d\dT.*(Z|[+-]\d\d:\d\d)$/.test(v) && Number.isFinite(Date.parse(v))

const studyFields='mode x y tx ty lag peers annual start end windows bandwidth common other'
const receiptFields={
  labor:'country period batch_id method revision cached vintage row1 row2 row3 row4 published1 published2 published3 published4 ingested1 ingested2 ingested3 ingested4',
  daily:'edition kind id linked_idea published version observed origin0 origin1 origin2 published0 published1 published2 through as_of first_edition rule_version fingerprint claim_id cutoff',
  study:studyFields+' country frequency unitX unitY sample_id research_run_id batch_id upstream code cached',
}
function route(value:unknown,kind:Packet['kind']='daily',metadata?:Packet['metadata']) {
  if(!text(value,4096) || !value.startsWith('?') || /[#\r\n]/.test(value))return false
  const q=new URLSearchParams(value)
  const keys=[...q.keys()]
  const only=(names:string)=>keys.every(k=>oneOf(k,names))
  if(keys.length!==new Set(keys).size)return false
  const research=q.get('page')==='research'
  if(kind==='daily'){
    const field=q.has('record')?'record':'idea'
    if(metadata && (metadata.edition!==q.get('edition') || metadata.id!==q.get(field) ||
        (q.has('linkedIdea') && metadata.linked_idea!==q.get('linkedIdea'))))return false
    return token(q.get('edition')) && token(q.get(field)) &&
      (research ? only('page edition '+field+' linkedIdea') && (!q.has('linkedIdea') || (field==='record' && token(q.get('linkedIdea'))))
        : q.get('daily')==='1' && only('daily edition '+field))
  }
  if(!research || !/^[A-Z0-9]{3}$/.test(q.get('country')??'') || metadata?.country!==q.get('country'))return false
  if(kind==='labor'){
    const year=q.get('laborYear')??q.get('draftYear')??''
    return q.get('guide')==='1' && validYear(year) && metadata?.period===String(+year-1)+'–'+year && (
      (only('page guide country laborYear laborMethod') && q.get('laborMethod')==='1') ||
      (only('page guide country topic draftYear') && q.get('topic')==='labor'))
  }
  if(!only('page country opt_study'))return false
  try{
    const plan=JSON.parse(q.get('opt_study')??'')
    return fields(plan,studyFields) &&
      Object.entries(plan).every(([k,x])=>metadata?.[k]===x && text(x,1024) && /^[a-zA-Z0-9_.,-]*$/.test(x)) &&
      ['x','y'].every(k=>text(plan[k]) && Object.hasOwn(metrics,plan[k])) &&
      ['tx','ty'].every(k=>oneOf(plan[k],'level yoy pp_change')) &&
      oneOf(plan.mode,'time_series cross_section') && text(plan.lag,3) && /^\d+$/.test(plan.lag) && +plan.lag<=120 &&
      ['start','end'].every(k=>!plan[k] || date(plan[k])) &&
      ['annual','common'].every(k=>!plan[k] || plan[k]==='1') &&
      ['other','bandwidth'].every(k=>!plan[k] || (text(plan[k],8) && /^\d+$/.test(plan[k]))) &&
      (!plan.peers || (text(plan.peers) && /^[A-Z0-9]{3}(,[A-Z0-9]{3})*$/.test(plan.peers))) &&
      (!plan.windows || (text(plan.windows) && /^\d+-\d+(,\d+-\d+)*$/.test(plan.windows)))
  }catch{return false}
}

function validPacket(p:Packet) {
  if(!fields(p,'schema packet_id kind state as_of use question target facts options route metadata rule blocked remoteEligible') ||
    p.schema!=='mp-j1' || !token(p.packet_id) || !oneOf(p.kind,'labor daily study') ||
    !oneOf(p.state,'observed waiting reviewed blocked') || !route(p.route,p.kind,p.metadata) ||
    !text(p.as_of,128) || !words(p.use) || !words(p.question) || !words(p.target) ||
    (p.blocked!==undefined && !words(p.blocked)) || typeof p.remoteEligible!=='boolean' ||
    !fields(p.metadata,receiptFields[p.kind]) ||
    !Object.entries(p.metadata).every(([k,v])=>token(k) && text(v)) ||
    !object(p.facts) || !Object.entries(p.facts).every(([k,v])=>token(k) && words(v)) ||
    !fields(p.options,slots.join(' ')))return false
  const r=p.rule
  if(r!==undefined && !(p.kind==='daily' && p.state==='waiting' && fields(r,'edition idea asOf origin day limit version fingerprint support weaken') &&
    token(r.edition) && token(r.idea) && text(r.asOf,128) && strings(r.origin) && date(r.day) &&
    Number.isFinite(r.limit) && Number.isInteger(r.version) && token(r.fingerprint) && words(r.support) && words(r.weaken)))return false
  return slots.every(s=>object(p.options[s]) && Object.keys(p.options[s]).length<=4 &&
    Object.entries(p.options[s]).every(([k,c])=>
      token(k) && fields(c,'text refs') && words(c.text) && strings(c.refs) && c.refs.length<=16 &&
      c.refs.every(ref=>Object.hasOwn(p.facts,ref)))) &&
    p.packet_id===packetId({...p,packet_id:''})
}

function validAdvice(a:Advice,p:Packet) {
  if(!fields(a,'source packetId selection policy shownAt') || a.packetId!==p.packet_id ||
    a.source!=='rule' || !instant(a.shownAt) || !fields(a.selection,slots.join(' ')))return false
  // The local edition can reproduce exactly one selection. Never let a file
  // supply its own attribution, option choices, or policy version.
  const expected=ruleAdvice(p)
  return !!expected && a.policy===expected.policy && slots.every(s=>a.selection[s]===expected.selection[s])
}
function matchesOriginal(n:Note,p:Packet) {
  const r=p.rule
  return n.binding==='original' && n.stance==='agree' && n.status==='confirmed' &&
    isOriginalClaim(p) && !!r && p.target.some((target,i)=>
      n.text===target && n.condition===r.support[i]+' '+r.weaken[i])
}
function validNote(n:Note,p:Packet) {
  return fields(n,'text reason condition deadline topic stance binding status exposure firstSeen advice') &&
    present(n.text,1000) && text(n.reason,1200) && text(n.condition,1200) &&
    (n.deadline==='' || date(n.deadline)) && text(n.topic,60) &&
    oneOf(n.stance,'agree doubt unsure custom') && (n.binding==='manual' || matchesOriginal(n,p)) &&
    oneOf(n.status,'draft confirmed') && oneOf(n.exposure,'first interpreted assisted unknown') &&
    (n.firstSeen===null || instant(n.firstSeen)) && (n.advice===undefined || validAdvice(n.advice,p))
}
function validEvent(e:Event) {
  return fields(e,'id versionId checkedAt status direction detail when route evidence') && instant(e.checkedAt) && token(e.id) && token(e.versionId) &&
    oneOf(e.status,'waiting ready missing revision expired manual') && oneOf(e.direction,'support weaken mixed none') &&
    words(e.detail) && text(e.when,128) && (e.route===undefined || route(e.route)) && strings(e.evidence)
}

function validEntry(e:Entry) {
  if(!fields(e,'id title archived versions events exposures') || !token(e.id) || !present(e.title,120) ||
    typeof e.archived!=='boolean' || !Array.isArray(e.versions) || !e.versions.length || !Array.isArray(e.events) || !Array.isArray(e.exposures))return false
  const ids=new Set<string>()
  const events=new Set<string>()
  for(const ev of e.events){
    if(!validEvent(ev))return false
    const key=ev.versionId+'#'+ev.id
    if(events.has(key))return false
    events.add(key)
  }
  let parent:string|null=null
  for(const v of e.versions){
    if(!fields(v,'id parentId createdAt note packet action lesson eventId') || !token(v.id) || ids.has(v.id) ||
      v.parentId!==parent || !instant(v.createdAt) || !text(v.lesson,1000) ||
      !(parent===null ? v.action==='initial' : oneOf(v.action,'maintain revise withdraw defer')) ||
      (v.eventId!==undefined && !(parent && token(v.eventId) && events.has(parent+'#'+v.eventId))) ||
      !validPacket(v.packet) || !validNote(v.note,v.packet))return false
    ids.add(v.id)
    parent=v.id
  }
  const versions=new Map(e.versions.map(v=>[v.id,v]))
  const seen=new Set<string>()
  for(const x of e.exposures){
    if(!fields(x,'versionId advice') || !token(x.versionId) || seen.has(x.versionId))return false
    const v=versions.get(x.versionId)
    if(!v || !validAdvice(x.advice,v.packet))return false
    seen.add(x.versionId)
  }
  return e.events.every(ev=>ids.has(ev.versionId))
}

function encode(entries:Entry[]) {
  return JSON.stringify({format,version:1,entries})
}
function decode(raw:string):Entry[] {
  if(raw.length>maxJournalBytes || new TextEncoder().encode(raw).length>maxJournalBytes)throw Error('size')
  const data=JSON.parse(raw)
  if(!fields(data,'format version entries') || data.format!==format || data.version!==1 || !Array.isArray(data.entries))
    throw Error('format')
  return data.entries
}

function freeze<T>(value:T):T {
  if(value && typeof value==='object' && !Object.isFrozen(value)){
    Object.freeze(value)
    Object.values(value).forEach(freeze)
  }
  return value
}
const empty:State=freeze({entries:[],temporary:false,conflict:false})
const listeners=new Set<()=>void>()
let state:State|undefined
let lastRaw:string|null=null
let sessionOnly=false
let persistedIds=new Set<string>()
let pending=new WeakMap<Preview,{base:Entry[],additions:Entry[]}>()

function read():State {
  if(sessionOnly && state)return state
  try{
    const raw=localStorage.getItem(storageKey)
    if(state && !state.temporary && raw===lastRaw)return state
    const entries=raw===null ? [] : decode(raw)
    const ids=new Set(entries.map(e=>e?.id))
    if(ids.size!==entries.length || !entries.every(validEntry))throw Error('history')
    persistedIds=ids
    lastRaw=raw
    return freeze({entries,temporary:false,conflict:false})
  }catch{
    // Even a single invalid history makes the entire stored document read-only.
    return freeze({entries:state?.entries??[],temporary:true,conflict:false})
  }
}
export function snapshot(){return state??=read()}
function publish(next:State) {
  if(next===state)return
  // Drop stale previews, including any references to permanently removed notes.
  if(next.entries!==state?.entries)pending=new WeakMap()
  state=freeze(next)
  listeners.forEach(fn=>fn())
}
function onStorage(event:StorageEvent) {
  if(event.key===null || event.key===storageKey)publish(read())
}
export function subscribe(fn:()=>void) {
  if(!listeners.size){
    window.addEventListener('storage',onStorage)
    publish(read())
  }
  listeners.add(fn)
  return ()=>{
    listeners.delete(fn)
    if(!listeners.size)window.removeEventListener('storage',onStorage)
  }
}
export function useJournal() {
  return useSyncExternalStore(subscribe,snapshot,()=>empty)
}

// Hold one origin-wide lock across read, compare, and replacement. Without Web
// Locks a browser can still edit and export in memory, but never race another tab.
type Change=(entries:Entry[])=>Entry[]|null
async function write(change:Change,strict=false):Promise<boolean> {
  function apply(canPersist:boolean){
    const base=read()
    const entries=change(base.entries)
    if(!entries){publish({...base,conflict:true});return false}
    if(entries===base.entries){publish(base);return true}
    const raw=encode(entries)
    if(raw.length>maxJournalBytes || new TextEncoder().encode(raw).length>maxJournalBytes){publish(base);return false}
    if(canPersist && !base.temporary){
      try{
        if(localStorage.getItem(storageKey)!==lastRaw){
          publish({...read(),conflict:true})
          return false
        }
        localStorage.setItem(storageKey,raw)
        lastRaw=raw
        persistedIds=new Set(entries.map(e=>e.id))
        publish({entries,temporary:false,conflict:false})
        return true
      }catch{ /* Quota or permission changed. Never retry with a stale base. */ }
    }
    if(strict){publish({...base,temporary:true});return false}
    sessionOnly=true
    publish({entries,temporary:true,conflict:base.conflict})
    return true
  }
  if(sessionOnly)return apply(false)
  if(typeof window==='undefined')return apply(true)
  let entered=false
  try{
    if(navigator.locks)return await navigator.locks.request(storageKey,()=>{
      entered=true
      return apply(true)
    })
  }catch(error){if(entered)throw error}
  return apply(false)
}

function addEvent(entry:Entry,versionId:string,event:Followup) {
  if(entry.events.some(e=>e.id===event.id && e.versionId===versionId))return entry
  return {...entry,events:[...entry.events,{...event,versionId,checkedAt:new Date().toISOString()}]}
}

type Input = {
  id?:string, parent?:Version, title?:string, note:Note, packet:Packet,
  action?:Version['action'], lesson?:string, event?:Followup
}
function newId() {
  // Non-secure local origins may support getRandomValues but not randomUUID.
  return crypto.randomUUID?.()??Array.from(crypto.getRandomValues(new Uint8Array(16)),
    value=>value.toString(16).padStart(2,'0')).join('')
}
export async function saveVersion(input:Input) {
  const {id,parent,title,note,packet,action,lesson,event}=structuredClone(input)
  const parentId=parent?.id
  const entryId=id??newId()
  const version:Version={
    id:newId(),parentId:parentId??null,createdAt:new Date().toISOString(),
    note,packet,action:action??(id?'revise':'initial'),lesson:lesson??'',
    ...(event?{eventId:event.id}:{}),
  }
  const done=await write(entries=>{
    const prior=entries.find(e=>e.id===entryId)
    const latest=prior?.versions.at(-1)
    // A restored backup can keep a version ID while redacting its contents.
    if(id && (!prior || prior.archived || !latest || !parent || latest.id!==parentId ||
      canonical(latest)!==canonical(parent)))return null
    if(!id && (prior || parent || event))return null
    const entry:Entry=prior??{id:entryId,title:(title??note.text).trim().slice(0,120),archived:false,versions:[],events:[],exposures:[]}
    const next={...(event && parentId?addEvent(entry,parentId,event):entry),versions:[...entry.versions,version]}
    return validEntry(next)?[next,...entries.filter(e=>e.id!==entryId)]:null
  })
  return done?{id:entryId,version}:null
}

function edit(id:string,change:(entry:Entry)=>Entry|null,strict=false) {
  const before=snapshot().entries.find(e=>e.id===id)
  return write(entries=>{
    const entry=entries.find(e=>e.id===id)
    if(!entry || (before!==entry && JSON.stringify(before)!==JSON.stringify(entry)))return null
    const next=change(entry)
    if(next===entry)return entries
    if(!next)return entries.filter(e=>e!==entry)
    return validEntry(next)?entries.map(e=>e===entry?next:e):null
  },strict)
}
export function recordExposure(id:string,versionId:string,advice:Advice) {
  const copy=structuredClone(advice)
  return edit(id,e=>e.exposures.some(x=>x.versionId===versionId)
    ? e : {...e,exposures:[...e.exposures,{versionId,advice:copy}]})
}
export function recordEvent(id:string,versionId:string,event:Followup) {
  const copy=structuredClone(event)
  return edit(id,e=>addEvent(e,versionId,copy))
}
export function renameEntry(id:string,title:string){return edit(id,e=>({...e,title:title.trim()}))}
export function archiveEntry(id:string,archived:boolean){return edit(id,e=>({...e,archived}))}
export function deleteEntry(id:string) {
  snapshot()
  return edit(id,()=>null,persistedIds.has(id))
}

export function exportJournal(includeJudgments=false,includeReasons=false) {
  if(!includeJudgments)return encode([])
  const {entries}=snapshot()
  if(includeReasons)return encode(entries)
  return encode(entries.map(e=>({...e,versions:e.versions.map(v=>({...v,note:{...v.note,reason:''},lesson:''}))})))
}

// Keep the parsed records private. A counts-only copy or stale dialog cannot
// authorize a merge, even when both previews have identical counts.
function canonical(value:Entry|Version) {
  return JSON.stringify(value,(_,v)=>object(v)?Object.fromEntries(Object.entries(v).sort(([a],[b])=>a<b?-1:a>b?1:0)):v)
}
export function previewJournal(raw:string):Preview {
  const parsed=decode(raw)
  publish(read())
  const base=snapshot().entries
  const index=new Map(base.map(e=>[e.id,e]))
  const counts:Preview={added:0,repeated:0,conflicts:0,unrecognized:0}
  const additions:Entry[]=[]
  for(const e of parsed){
    if(!validEntry(e)){counts.unrecognized++;continue}
    const prior=index.get(e.id)
    if(!prior){
      additions.push(e)
      index.set(e.id,e)
      counts.added++
    }else if(canonical(prior)===canonical(e))counts.repeated++
    else counts.conflicts++
  }
  pending.set(counts,{base,additions})
  return Object.freeze(counts)
}
export async function restoreJournal(preview:Preview) {
  const plan=pending.get(preview)
  if(!plan)return false
  pending.delete(preview)
  return write(entries=>{
    if(entries!==plan.base)return null
    return plan.additions.length?[...plan.additions,...entries]:entries
  },true)
}
