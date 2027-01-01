import { useCallback, useRef, useState } from 'react'
import { deskParent, deskQuery, destination, linkedPanel, isOverlay, overlay, type Overlay, type Panel } from './workspaceRoutes.ts'

// Menu, search and indicator details share a temporary entry. The desk has its own public
// link, which may also sit under an overlay. Keep the parent page mounted.
export function usePanelHistory(){
  const [panel,open]=useState<Panel>(()=>overlay()??linkedPanel())
  const drafts=useRef(new Map<number,string>())
  // A search session can return via several history entries. Keep question
  // text out of history.state, storage and requests, even during navigation.
  function edit(value:string){
    const id=history.state?.askSeq
    if(id==null||overlay()!=='search')return
    const items=drafts.current
    items.delete(id)
    items.set(id,value)
    if(items.size>10)items.delete(items.keys().next().value!)
  }
  const closing=useRef(false)
  const overlayOrigin=useRef(overlay()?location.href:'')
  const deskOrigin=useRef(deskParent())
  const afterDismiss=useRef<(()=>void)|null>(null)
  const revisedParent=useRef('')

  // replaceState cannot update a panel ahead of the mounted guide. Update that
  // entry only if Forward reopens it.
  const reviseParent=useCallback((href:string)=>{
    if(location.search===href)return
    history.replaceState(history.state,'',href)
    revisedParent.current=location.href
  },[])

  function showOverlay(kind:Overlay,query='',example=''){
    revisedParent.current=''
    overlayOrigin.current=location.href
    if(kind==='search'&&!overlay()&&document.querySelector('.storyPage')){
      // Store only the public example key. On return the visible copy
      // can be in either column, even after a resize.
      const selector=example==='quick'?'#study-ask':['ask','mean','growth'].includes(example)
        ?'.askExamples [data-example="'+example+'"]':'button.search'
      history.replaceState({...history.state,restoreCompare:{selector,y:scrollY}},'')
    }
    const state={...history.state,askSeq:performance.now(),askExample:example,mpOverlay:kind,mpOrigin:location.search}
    if(overlay())history.replaceState(state,'')
    else history.pushState(state,'')
    if(kind==='search')edit(query)
    open(kind)
  }

  function showDesk(tab:'desk'|'saved'){
    revisedParent.current=''
    deskOrigin.current=location.href
    if(!linkedPanel())destination(deskQuery(location.href),{deskFrom:location.href,deskTab:tab})
    open(tab)
  }

  function dismissPanel(){
    if(overlay()||linkedPanel()&&history.state?.deskFrom){
      if(!closing.current){
        closing.current=true
        history.back()
      }
      return
    }
    if(linkedPanel()){
      const url=new URL(location.href)
      url.searchParams.delete('panel')
      if(!url.search)url.searchParams.set('page','overview')
      history.replaceState(history.state,'',url)
    }
    open(null)
  }

  function dismissThen(action:()=>void){
    afterDismiss.current=action
    dismissPanel()
  }

  function restoreOverlay(layer:Overlay|null,revised:string){
    if(layer&&revised){
      history.replaceState(history.state,'',revised)
      overlayOrigin.current=revised
    }
    const desk=linkedPanel()
    open(layer??(desk&&history.state?.deskTab==='saved'?'saved':desk))
    const run=afterDismiss.current
    afterDismiss.current=null
    if(run&&!layer)requestAnimationFrame(run)
  }

  function restoreDesk(revised:string){
    if(revised){
      history.replaceState({...history.state,deskFrom:revised},'',deskQuery(revised))
      deskOrigin.current=revised
    }
    open(history.state.deskTab==='saved'?'saved':'desk')
  }

  // Return true for an in-page transition. A different page needs full state
  // restoration, even when its destination includes a desk.
  function restorePanel(restoreTab:()=>boolean){
    closing.current=false
    const layer=overlay()
    const revised=revisedParent.current
    revisedParent.current=''
    if(location.href===overlayOrigin.current&&(layer||isOverlay(panel))){
      restoreOverlay(layer,revised)
      // On return from a different screen the original trigger was unmounted.
      // Wait for its current, visible counterpart, including a resized layout.
      if(!layer&&panel==='search'&&history.state?.restoreCompare){
        const {selector,y}=history.state.restoreCompare,at=location.href
        const restore=()=>{
          if(location.href!==at||overlay())return
          const item=Array.from(document.querySelectorAll<HTMLElement>(selector)).find(e=>e.getClientRects().length)
          if(item){
            window.scrollTo(0,y)
            item.focus({preventScroll:true})
            const box=item.getBoundingClientRect()
            if(box.top<55||box.bottom>innerHeight-65)item.scrollIntoView({block:'center'})
          }else if(++frames<120)requestAnimationFrame(restore)
        }
        let frames=0
        requestAnimationFrame(restore)
      }
      return true
    }
    overlayOrigin.current=layer?location.href:''
    if((panel==='desk'||panel==='saved')&&!linkedPanel()&&location.href===deskOrigin.current){
      open(null)
      return true
    }
    if(!layer&&deskOrigin.current&&deskParent()===deskOrigin.current){
      restoreDesk(revised)
      return true
    }
    if(!layer&&!linkedPanel()&&restoreTab()){
      open(null)
      return true
    }
    deskOrigin.current=deskParent()
    open(layer??linkedPanel())
    return false
  }

  return {panel,open,edit,draft:drafts.current.get(history.state?.askSeq),showOverlay,showDesk,dismissPanel,dismissThen,reviseParent,restorePanel}
}
