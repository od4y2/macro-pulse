import { useEffect, useRef, useState, type MouseEvent } from 'react'

type Reading={scope:string,selected:string,expanded:string[],trigger?:string,top?:number}

// This state belongs to one history entry. Both translations share the same
// bilingual input ID. Never store report text, AI output or a request payload.
export function useBriefReturn(scope:string,keys:string[]){
  const article=useRef<HTMLElement>(null)
  const [saved]=useState<Reading|undefined>(()=>{
    const s=history.state?.briefReading
    return s?.scope===scope&&Array.isArray(s.expanded)?s:undefined
  })
  const [index,pick]=useState(()=>Math.max(0,keys.findIndex(k=>k===saved?.selected)))
  const [expanded,setExpanded]=useState<string[]>(()=>saved?.expanded??[])

  function remember(selected:number,open:string[],trigger?:HTMLAnchorElement){
    const briefReading:Reading={scope,selected:keys[selected],expanded:open,
      trigger:trigger?.dataset.brLink,top:trigger?.getBoundingClientRect().top}
    history.replaceState({...history.state,briefReading},'')
  }
  function select(i:number){
    pick(i)
    remember(i,expanded)
  }
  function details(id:string){
    const open=expanded.includes(id)
    return {open,onToggle:(e:{currentTarget:HTMLDetailsElement})=>{
      const el=e.currentTarget
      if(!el.isConnected||el.open===open)return
      const next=el.open?[...expanded,id]:expanded.filter(key=>key!==id)
      setExpanded(next)
      remember(index,next)
    }}
  }
  function leave(e:MouseEvent<HTMLElement>){
    if(e.defaultPrevented||e.button||e.altKey||e.metaKey||e.ctrlKey||e.shiftKey)return
    const link=(e.target as Element).closest<HTMLAnchorElement>('a[data-br-link]')
    if(link&&!link.target&&!link.hasAttribute('download'))remember(index,expanded,link)
  }

  useEffect(()=>{
    if(!saved?.trigger||typeof saved.top!=='number'||!Number.isFinite(saved.top))return
    const top=saved.top
    const frame=requestAnimationFrame(()=>{
      const el=article.current
      if(!el||history.state?.briefReading?.scope!==scope||document.activeElement!==document.body)return
      const link=Array.from(el.querySelectorAll('a[data-br-link]')).find(a=>
        a instanceof HTMLAnchorElement&&a.dataset.brLink===saved.trigger&&a.getClientRects().length)
      const target=link instanceof HTMLAnchorElement?link:el.querySelector('h2')
      if(!target)return
      target.focus({preventScroll:true})
      const y=Math.max(72,Math.min(top,innerHeight-target.offsetHeight-80))
      window.scrollBy(0,target.getBoundingClientRect().top-y)
    })
    return ()=>cancelAnimationFrame(frame)
  },[saved,scope])
  return {index,select,details,article,leave}
}
