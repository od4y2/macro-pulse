import { useState } from 'react'

// Keep applied display settings in the current history entry. Never store
// observations, a briefing action, or an unsent form in the URL.
export function useOption<T>(name:string, initial:T, valid:(value:T)=>boolean) {
  const key='opt_'+name
  const [value,update]=useState<T>(()=>{
    const raw=new URLSearchParams(location.search).get(key)
    if(raw && raw.length<1400)try{
      const restored=JSON.parse(raw)
      if(valid(restored))return restored
    }catch{ /* malformed links revert to the view defaults */ }
    return initial
  })
  function set(next:T){
    const url=new URL(location.href)
    url.searchParams.set(key,JSON.stringify(next))
    history.replaceState(history.state,'',url)
    update(next)
  }
  return [value,set] as const
}

export function useFields(name:string, keys:string[]){
  return useOption<Record<string,string>>(name,{},obj=>
    !!obj && typeof obj==='object' && !Array.isArray(obj) &&
    Object.entries(obj).every(([k,v])=>keys.includes(k) && typeof v==='string' && v.length<180))
}
