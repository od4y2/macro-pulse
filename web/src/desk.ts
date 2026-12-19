import { useSyncExternalStore } from 'react'
import { pinnedKey, type Pin } from './dailyModel.ts'
import { localDesk, mergeBackup, metricKey, metricWatch, pinKey, pinWatch, readResearch, type Backup, type DeskData, type ResearchDraft } from './deskModel.ts'
import type { Filter } from './model.ts'

export type { ResearchDraft, SavedResearch } from './deskModel.ts'

const storageKey='macropulse.personal.desk.v2'
const countriesKey='macropulse.watchlist.v1'
type DeskStore = {data:DeskData,temporary:boolean}
const emptyStore:DeskStore={data:localDesk(null,null,null),temporary:false}
let store:DeskStore|undefined
let sessionChanges=false
const listeners=new Set<()=>void>()

function parse(raw:string|null) {
  try{return raw===null?null:JSON.parse(raw)}catch{return null}
}

function readStorage():DeskStore {
  try{
    const raw=localStorage.getItem(storageKey)
    const parsed=parse(raw)
    const unsupported=raw!==null&&(!parsed||parsed.version!==1||
      !['countries','pins','indicators','research'].every(k=>Array.isArray(parsed[k])))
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

export function editDesk(change:(data:DeskData)=>DeskData) {
  return write(change(fresh().data))
}

export function restoreBackup(input:Backup,expected:{added:number,repeated:number,conflicts:number}) {
  const latest=fresh()
  const preview=mergeBackup(latest.data,input)
  if(preview.added!==expected.added || preview.repeated!==expected.repeated || preview.conflicts!==expected.conflicts){
    updateStore(latest)
    return {done:false,changed:true,preview}
  }
  return {done:(!preview.added || write(preview.data,true)),changed:false,preview}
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

export function toggleIndicator(filter:Filter) {
  const target=metricKey(filter)
  return editDesk(data=>{
    if(!data.indicators.some(item=>metricKey(item)===target))return {...data,indicators:[...data.indicators,{...filter}]}
    return {...data,indicators:data.indicators.filter(item=>metricKey(item)!==target),
      alerts:{...data.alerts,enabled:data.alerts.enabled.filter(watch=>watch!==metricWatch(filter))}}
  })
}

export function saveResearch(input:ResearchDraft) {
  const saved=readResearch({...input,id:crypto.randomUUID(),name:input.question.slice(0,160),savedAt:new Date().toISOString()})
  if(!saved)throw new Error('Invalid saved research configuration')
  const persisted=editDesk(data=>({...data,research:[saved,...data.research]}))
  return {saved,temporary:!persisted}
}
