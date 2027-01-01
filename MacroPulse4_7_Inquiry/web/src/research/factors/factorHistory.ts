import { archiveInsights, type InsightArchive } from '../../workspace/insightHistory.ts'

/** Private local history. Public exports should use the live API result only. */
export type FactorRow={
  year:number,delta:number,growth:number,inflation:number,lag_growth:number,
  unemployment:number,previous:number,
}
export type FactorRun={
  schema:'mp-factors-1',id:string,country:string,start:number,end:number,
  batch_id:string,revision:string|null,retrieved:string,rows:FactorRow[],
  [field:string]:unknown,
}
export type FactorNote={text:string,exposure:'first'|'read',draft?:boolean}
export type FactorVersion={run:FactorRun,note:FactorNote|null,savedAt:string,summary?:InsightArchive['summary']}
export type FactorHistory={id:string,original:FactorVersion,reviews:FactorVersion[]}
export type FactorDifference={
  status:'new'|'revision'|'flat'|'unchanged'|'missing'|'failed',
  newYears:number[],revisedYears:number[],flatYears:number[],
  unchangedYears:number[],missingYears:number[],
}

const schema='mp-factor-history-private-1'
export const factorStorageKey='macropulse.factor-history.v1'
const fields=['delta','growth','inflation','lag_growth','unemployment','previous'] as const
const object=(value:unknown):value is Record<string,unknown>=>
  typeof value==='object' && value!==null && !Array.isArray(value)
const nonempty=(value:unknown):value is string=>typeof value==='string' && !!value.trim()
const year=(value:unknown):value is number=>typeof value==='number' &&
  Number.isInteger(value) && value>=1000 && value<=9999
const timestamp=(value:unknown):value is string=>typeof value==='string' &&
  /(?:Z|[+-]\d\d:\d\d)$/.test(value) && Number.isFinite(Date.parse(value))
const finite=(value:unknown):value is number=>typeof value==='number' && Number.isFinite(value)

function validRun(value:unknown):value is FactorRun{
  if(!object(value) || value.schema!=='mp-factors-1' || !nonempty(value.id) ||
    typeof value.country!=='string' || !/^[A-Z]{3}$/.test(value.country) ||
    !year(value.start) || !year(value.end) || value.start>value.end ||
    value.id!==`growth-jobs-1-${value.country}-${value.start}-${value.end}` ||
    !nonempty(value.batch_id) || (value.revision!==null && !nonempty(value.revision)) ||
    !timestamp(value.retrieved) || !Array.isArray(value.rows))return false
  const start=value.start,end=value.end
  const seen=new Set<number>()
  for(const row of value.rows){
    if(!object(row) || !year(row.year) || row.year<start || row.year>end ||
      seen.has(row.year) || !fields.every(field=>finite(row[field])))return false
    seen.add(row.year)
  }
  return true
}

function validNote(value:unknown):value is FactorNote|null{
  return value===null || (object(value) && typeof value.text==='string' &&
    (value.exposure==='first' || value.exposure==='read') &&
    (!Object.hasOwn(value,'draft') || typeof value.draft==='boolean') &&
    Object.keys(value).every(key=>['text','exposure','draft'].includes(key)))
}

function validVersion(value:unknown):value is FactorVersion {
  return object(value) && validRun(value.run) && validNote(value.note) && timestamp(value.savedAt) &&
    (value.summary===undefined||(Array.isArray(value.summary)&&value.summary.length===2&&value.summary.every(nonempty)))
}

function sameStudy(a:FactorRun,b:FactorRun){
  return a.country===b.country && a.start===b.start &&
    (a.method===undefined||b.method===undefined||a.method===b.method)
}

function validHistory(value:unknown):value is FactorHistory{
  if(!object(value) || !validVersion(value.original) ||
    value.id!==value.original.run.id || !Array.isArray(value.reviews))return false
  const original=value.original
  return value.reviews.every(v=>validVersion(v) && sameStudy(original.run,v.run))
}

export function decode(raw:string):FactorHistory[]{
  const value:unknown=JSON.parse(raw)
  if(!object(value) || value.schema!==schema || !Array.isArray(value.histories) ||
    !value.histories.every(validHistory) ||
    new Set(value.histories.map(history=>history.id)).size!==value.histories.length){
    throw Error('Invalid private factor history')
  }
  return value.histories
}

export function encode(histories:FactorHistory[]){
  return JSON.stringify({schema,histories})
}

function read(){
  const raw=globalThis.localStorage.getItem(factorStorageKey)
  return raw===null?[]:decode(raw)
}

function write(histories:FactorHistory[]){
  const raw=encode(histories)
  decode(raw)
  globalThis.localStorage.setItem(factorStorageKey,raw)
  if(globalThis.localStorage.getItem(factorStorageKey)!==raw)throw Error('Factor history could not be stored')
  globalThis.window?.dispatchEvent?.(new Event(factorStorageKey))
}

async function locked<T>(work:()=>T):Promise<T>{
  const locks=globalThis.window?.navigator.locks
  return locks?await locks.request(factorStorageKey,work):work()
}

function capture(run:FactorRun,note:FactorNote|null):FactorVersion{
  const summary=archiveInsights(run)?.summary
  const version=JSON.parse(JSON.stringify({run,note,summary,savedAt:new Date().toISOString()}))
  if(!validVersion(version))throw Error('Invalid factor run or note')
  return version
}

// The raw snapshot already lives on run.insights. Only duplicate the
// two rendered sentences so a new wording can never rewrite an old reading.
export function savedAnalysis(version:FactorVersion){
  const archive=archiveInsights(version.run)
  return archive&&version.summary?{...archive,summary:version.summary}:undefined
}

// An original-cutoff recheck after an extension must never shorten the
// followed sample. A manually edited range still receives a separate root id.
export function latestConfirmed(history:FactorHistory,cutoff?:number):FactorVersion{
  return history.reviews.reduce((prior,row)=>{
    if(row.note?.draft)return prior
    if(cutoff!==undefined)return row.run.end===cutoff?row:prior
    return row.run.end>=prior.run.end?row:prior
  },history.original)
}

export function listHistory():FactorHistory[]{
  return read()
}

export function getHistory(id:string):FactorHistory|null{
  return read().find(record=>record.id===id)??null
}

export async function follow(run:FactorRun,note:FactorNote|null=null):Promise<FactorHistory>{
  const original=capture(run,note)
  return locked(()=>{
    const histories=read()
    const existing=histories.find(record=>record.id===original.run.id)
    if(existing){
      if(original.note!==null && !equal(original.note,existing.original.note)){
        throw Error('Add a judgment as a confirmed review')
      }
      return existing
    }
    const history={id:original.run.id,original,reviews:[]}
    write([...histories,history])
    return history
  })
}

export async function confirm(id:string,run:FactorRun,note:FactorNote|null=null,expected?:FactorHistory):Promise<FactorHistory>{
  const review=capture(run,note)
  return locked(()=>{
    const histories=read()
    const current=histories.find(record=>record.id===id)
    if(!current || !sameStudy(current.original.run,review.run))throw Error('Factor review does not match the study')
    if(expected&&!equal(current,expected))throw Error('History changed during review')
    const prior=latestConfirmed(current,run.end)
    if(!note&&!prior.note?.draft&&prior.run.id===review.run.id&&prior.run.batch_id===review.run.batch_id&&
      equal(prior.run.rows,review.run.rows)&&equal(prior.run.insights,review.run.insights))return current
    const history={...current,reviews:[...current.reviews,review]}
    write(histories.map(record=>record.id===id?history:record))
    return history
  })
}

export async function appendHistory(history:FactorHistory,run:FactorRun){
  const prior=latestConfirmed(history).run
  const diff=compareRuns(prior,run)
  const years=new Set(diff.newYears)
  if(diff.status==='failed'||diff.status==='missing'||run.end<=prior.end||
    run.end>=new Date(run.retrieved).getUTCFullYear()||run.end-run.start>=100)
    throw Error('Incompatible or unfinished period')
  for(let y=prior.end+1;y<=run.end;y++)if(!years.has(y))throw Error('Incomplete extension')
  return confirm(history.id,run,null,history)
}

export function privateBackup():string{
  return encode(read())
}

function equal(a:unknown,b:unknown):boolean{
  if(a===b)return true
  if(Array.isArray(a) && Array.isArray(b)){
    return a.length===b.length && a.every((value,index)=>equal(value,b[index]))
  }
  return object(a) && object(b) && Object.keys(a).length===Object.keys(b).length &&
    Object.keys(a).every(key=>Object.hasOwn(b,key) && equal(a[key],b[key]))
}

function privateMerge(current:FactorHistory[],imports:FactorHistory[]){
  const merged=new Map(current.map(record=>[record.id,record]))
  const counts={added:0,extended:0,repeated:0,conflicts:0}
  for(const incoming of imports){
    const previous=merged.get(incoming.id)
    if(previous){
      const shared=Math.min(previous.reviews.length,incoming.reviews.length)
      if(!equal(previous.original,incoming.original) ||
        !equal(previous.reviews.slice(0,shared),incoming.reviews.slice(0,shared))){
        counts.conflicts++
        continue
      }
      if(previous.reviews.length>=incoming.reviews.length){counts.repeated++;continue}
      counts.extended++
    }else counts.added++
    merged.set(incoming.id,incoming)
  }
  return {counts,histories:[...merged.values()]}
}

/** Keep the private file and its local baseline out of the visible counts. */
export function previewPrivate(raw:string){
  const current=read()
  const {counts}=privateMerge(current,decode(raw))
  return {...counts,confirm:()=>restorePrivate(raw,current)}
}

/** Accept new histories or compatible prefixes. Reject all conflicting restores. */
export async function restorePrivate(raw:string,expected?:FactorHistory[]):Promise<FactorHistory[]>{
  const imports=decode(raw)
  return locked(()=>{
    const current=read()
    if(expected&&!equal(expected,current))throw Error('Private history changed after preview')
    const {counts,histories}=privateMerge(current,imports)
    if(counts.conflicts){
      throw Error('Private factor history has conflicting versions')
    }
    write(histories)
    return histories
  })
}

function sameValues(a:FactorRow,b:FactorRow){
  return fields.every(key=>a[key]===b[key])
}

/** Compare evidence values by observation year, keeping simultaneous changes. */
export function compareRuns(original:FactorRun,latest:FactorRun|null|Error):FactorDifference{
  const diff:FactorDifference={
    status:'unchanged',newYears:[],revisedYears:[],flatYears:[],unchangedYears:[],missingYears:[],
  }
  if(!validRun(original) || (latest!==null && (!validRun(latest) || !sameStudy(original,latest)))){
    return {...diff,status:'failed'}
  }
  const previous=new Map(original.rows.map(row=>[row.year,row]))
  if(latest===null)return {...diff,status:'missing',missingYears:[...previous.keys()].sort((a,b)=>a-b)}
  const current=new Map(latest.rows.map(row=>[row.year,row]))
  const lastOld=Math.max(...previous.keys())
  let preceding:FactorRow|undefined
  const years=[...new Set([...previous.keys(),...current.keys()])].sort((a,b)=>a-b)
  for(const year of years){
    const before=previous.get(year),now=current.get(year)
    if(!now)diff.missingYears.push(year)
    else if(before){
      const years=sameValues(before,now)?diff.unchangedYears:diff.revisedYears
      years.push(year)
    }else{
      diff.newYears.push(year)
      if(year>lastOld && preceding && sameValues(preceding,now))diff.flatYears.push(year)
    }
    if(now)preceding=now
  }
  diff.status=diff.missingYears.length || !current.size?'missing':diff.revisedYears.length?'revision':
    diff.newYears.length>diff.flatYears.length?'new':diff.flatYears.length?'flat':'unchanged'
  return diff
}
