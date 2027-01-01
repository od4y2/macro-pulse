import { useSyncExternalStore } from 'react'
import { pinnedKey, type Pin } from '../daily/dailyModel.ts'
import { findResearch, localDesk, mergeBackup, metricKey, metricWatch, pinKey, pinWatch, readResearch, readSavedFilter, type Backup, type BackupPreview, type DeskData, type ResearchDraft, type SavedFilter } from './deskModel.ts'

export type { ResearchDraft } from './deskModel.ts'

export const storageKey='macropulse.personal.desk.v2'
const countriesKey='macropulse.watchlist.v1'
type DeskStore = {data:DeskData,temporary:boolean}
const emptyStore:DeskStore={data:localDesk(null,null,null),temporary:false}
let store:DeskStore|undefined
let sessionChanges=false
const listeners=new Set<()=>void>()

function parse(raw:string|null) {
  try{return raw===null?null:JSON.parse(raw)}catch{return null}
}

export function readStorage():DeskStore {
  try{
    const raw=localStorage.getItem(storageKey)
    const parsed=parse(raw)
    const unsupported=raw!==null&&(!parsed||parsed.version!==1||
      !['countries','pins','indicators','research'].every(k=>Array.isArray(parsed[k]))||
      parsed.research.some((row:unknown)=>!readResearch(row)))
    return {data:localDesk(parsed,parse(localStorage.getItem(countriesKey)),
      parse(localStorage.getItem(pinnedKey))),temporary:unsupported}
  }catch{return {...emptyStore,temporary:true}}
}

function current() {return store ??= readStorage()}
function updateStore(next:DeskStore) {
  store=next
  listeners.forEach(listener=>listener())
}

function refresh(event:StorageEvent) {
  if((event.key===null || [storageKey,countriesKey,pinnedKey].includes(event.key)) && !sessionChanges)
    updateStore(readStorage())
}

function subscribe(listener:()=>void) {
  if(!listeners.size){
    window.addEventListener('storage',refresh)
    if(!sessionChanges)store=readStorage()
  }
  listeners.add(listener)
  return ()=>{
    listeners.delete(listener)
    if(!listeners.size)window.removeEventListener('storage',refresh)
  }
}

export function useDesk() {
  return useSyncExternalStore(subscribe,current,()=>emptyStore)
}

function fresh() {
  if(sessionChanges)return current()
  const saved=readStorage()
  return saved.temporary ? {...current(),temporary:true} : saved
}

function write(next:DeskData,strict=false) {
  if(sessionChanges||readStorage().temporary){
    sessionChanges=true
    if(!strict)updateStore({data:next,temporary:true})
    return false
  }
  try{
    localStorage.setItem(storageKey,JSON.stringify({version:1,...next}))
    sessionChanges=false
    updateStore({data:next,temporary:false})
    return true
  }catch{
    if(!strict){
      sessionChanges=true
      updateStore({data:next,temporary:true})
    }
    return false
  }
}

// All writers share the same document. Read it *after* acquiring the lock.
// Private browsing may lack Web Locks, in which case still re-read on each edit.
function coordinated<T>(work:()=>T) {
  const locks=globalThis.window?.navigator?.locks
  return locks?locks.request(storageKey,work):work()
}

export function editDesk(change:(data:DeskData)=>DeskData) {
  return coordinated(()=>write(change(fresh().data)))
}

export function restoreBackup(input:Backup,expected:BackupPreview) {
  return coordinated(()=>{
    const latest=fresh()
    const preview=mergeBackup(latest.data,input)
    const same=preview.unrecognized===expected.unrecognized && preview.changes.length===expected.changes.length &&
      preview.changes.every(({kind,item},index)=>kind===expected.changes[index].kind && item===expected.changes[index].item)
    if(!same){
      updateStore(latest)
      return {done:false,changed:true,preview}
    }
    return {done:(!preview.added || write(preview.data,true)),changed:false,preview}
  })
}

export function usePins() {
  const {data,temporary}=useDesk()
  function toggle(pin:Pin){
    const target=pinKey(pin)
    editDesk(data=>{
      if(!data.pins.some(item=>pinKey(item)===target))return {...data,pins:[...data.pins,pin]}
      return {...data,pins:data.pins.filter(item=>pinKey(item)!==target),
        alerts:{...data.alerts,enabled:data.alerts.enabled.filter(watch=>watch!==pinWatch(pin))}}
    })
  }
  return {pins:data.pins,temporary,toggle}
}

export function useCountries() {
  const {data,temporary}=useDesk()
  function toggle(iso:string){
    return editDesk(data=>({...data,countries:data.countries.includes(iso) ?
      data.countries.filter(item=>item!==iso) : [...data.countries,iso]}))
  }
  return {countries:data.countries,temporary,toggle}
}

// Use explicit intent so concurrent saves and removals are idempotent.
export function saveIndicator(input:SavedFilter,restoreWatch=false) {
  const filter=readSavedFilter(input)
  if(!filter)throw new Error('Invalid saved indicator')
  return editDesk(data=>{
    if(data.indicators.some(item=>metricKey(item)===metricKey(filter)))return data
    const alerts=restoreWatch && !data.alerts.enabled.includes(metricWatch(filter))
      ? {...data.alerts,enabled:[...data.alerts.enabled,metricWatch(filter)]} : data.alerts
    return {...data,alerts,indicators:[...data.indicators,{...filter}]}
  })
}

export function removeIndicator(filter:SavedFilter) {
  const target=metricKey(filter)
  return editDesk(data=>{
    return {...data,indicators:data.indicators.filter(item=>metricKey(item)!==target),
      alerts:{...data.alerts,enabled:data.alerts.enabled.filter(watch=>watch!==metricWatch(filter))}}
  })
}

export function saveResearch(input:ResearchDraft) {
  const saved=readResearch({...input,id:crypto.randomUUID(),name:input.question.slice(0,160),savedAt:new Date().toISOString()})
  if(!saved)throw new Error('Invalid saved research configuration')
  return coordinated(()=>{
    const latest=fresh()
    const prior=findResearch(latest.data.research,saved)
    if(prior){
      updateStore(latest)
      return {saved:prior,temporary:latest.temporary,existing:true}
    }
    const persisted=write({...latest.data,research:[saved,...latest.data.research]})
    return {saved,temporary:!persisted,existing:false}
  })
}
