import { createContext, useContext, useLayoutEffect, useRef, useState, type ReactNode, type MouseEventHandler } from 'react'
import { createPortal } from 'react-dom'

// A slow overview allows the archive to render before the dashboard. The
// dashboard replaces that outer shell. Keep the reader's React parent, key
// and portal target stable while the shell supplies its updated actions.
type Outlet={target:HTMLDivElement,render:(reader:ReactNode)=>void,focused?:HTMLElement}
const ReaderOutlet=createContext<Outlet|null>(null)

export function DailyFrame({children,onClick}:{children:ReactNode,onClick?:MouseEventHandler}){
  const [reader,render]=useState<ReactNode>(null)
  const [outlet]=useState<Outlet>(()=>({target:document.createElement('div'),render}))
  return <ReaderOutlet value={outlet}>
    {children}
    {createPortal(<div onClick={onClick}>{reader}</div>,outlet.target)}
  </ReaderOutlet>
}

export function DailySlot({children}:{children:ReactNode}){
  const outlet=useContext(ReaderOutlet)
  const host=useRef<HTMLDivElement>(null)
  useLayoutEffect(()=>{
    if(!outlet)return
    host.current!.append(outlet.target)
    outlet.focused?.focus({preventScroll:true})
    outlet.focused=undefined
    return ()=>{
      const active=document.activeElement
      if(active instanceof HTMLElement&&outlet.target.contains(active))outlet.focused=active
      outlet.render(null)
    }
  },[outlet])
  useLayoutEffect(()=>{outlet?.render(children)},[outlet,children])
  return outlet?<div ref={host}/>:children
}
