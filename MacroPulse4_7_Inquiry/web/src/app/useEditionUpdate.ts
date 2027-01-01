import { useEffect, useEffectEvent, useRef, useState } from 'react'

export type UpdateStatus={
  state:string, checked?:number, total?:number, last_check?:string, pending?:number
}

export async function currentEdition(signal:AbortSignal):Promise<{batch:string,updates?:UpdateStatus}|null>{
  try{
    const response=await fetch('/ready',{cache:'no-store',referrerPolicy:'no-referrer',
      signal:AbortSignal.any([signal,AbortSignal.timeout(10_000)])})
    if(!response.ok)return null
    const data=await response.json()
    if(data.status==='ok'&&typeof data.batch==='string'&&/^[a-f0-9]{12}$/.test(data.batch))return data
  }catch{/* A failed background check leaves the current edition usable. */}
  return null
}

const interval=30*60_000
const idle=60_000

export function useEditionUpdate(batch:string,home:boolean,load:(guard:()=>boolean)=>void){
  const [update,setUpdate]=useState<{from:string}>()
  const sync=useEffectEvent(load)
  const idleAt=useRef(0)
  useEffect(()=>{
    setUpdate(undefined)
    if(!batch)return
    const controller=new AbortController()
    let due=Date.now()+interval,timer=0
    function schedule(){
      clearTimeout(timer)
      if(document.hidden)return
      if(Date.now()>=due){
        due=Date.now()+interval
        void currentEdition(controller.signal).then(data=>{
          if(data&&!controller.signal.aborted)setUpdate(data.batch===batch.slice(0,12)?undefined:{from:batch})
        })
      }
      timer=window.setTimeout(schedule,due-Date.now())
    }
    schedule()
    document.addEventListener('visibilitychange',schedule,{signal:controller.signal})
    return ()=>{controller.abort();clearTimeout(timer)}
  },[batch])

  // Count quiet time before the check too. Returning to a tab starts a new quiet period.
  const watching=home&&!!batch
  const available=update?.from===batch
  useEffect(()=>{
    if(!watching){idleAt.current=0;return}
    const controller=new AbortController()
    let timer=0
    function attempt(){
      const href=location.href,deadline=idleAt.current
      const allowed=()=>!controller.signal.aborted&&location.href===href&&idleAt.current===deadline&&
        !document.hidden&&!document.querySelector('dialog[open],input:focus,textarea:focus,select:focus,[contenteditable]:focus')&&
        !window.getSelection()?.toString()
      if(allowed())sync(allowed)
    }
    function touch(){
      idleAt.current=Date.now()+idle
      clearTimeout(timer)
      if(available&&!document.hidden)timer=window.setTimeout(attempt,idle)
    }
    for(const type of ['pointerdown','pointermove','keydown','wheel','scroll','input','focusin','focusout','visibilitychange','selectionchange']){
      window.addEventListener(type,touch,{capture:true,passive:true,signal:controller.signal})
    }
    if(!idleAt.current)touch()
    else if(available)timer=window.setTimeout(attempt,Math.max(0,idleAt.current-Date.now()))
    return ()=>{controller.abort();clearTimeout(timer)}
  },[watching,available,update])
  return available
}
