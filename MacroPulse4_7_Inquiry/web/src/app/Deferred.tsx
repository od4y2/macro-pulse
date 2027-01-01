import { Loading, type LoadingKind } from '../shared/Loading.tsx'
import { useLanguage } from '../shared/Language.tsx'
import { Component, useLayoutEffect, useState, type ComponentType, type ReactNode } from 'react'

// Render as soon as the module is ready so its data request can begin without
// waiting for a Suspense fallback to finish. Cache code only, never page props.
export function loadView<P extends object>(load:()=>Promise<ComponentType<P>>,placeholder?:LoadingKind|'spread'|'silent'){
  let ready:ComponentType<P>|undefined
  let pending:Promise<ComponentType<P>>|undefined
  function preload(){
    return pending??=load().then(view=>ready=view,error=>{
      pending=undefined
      throw error
    })
  }
  function View(props:P){
    const {zh}=useLanguage()
    const [Screen,set]=useState(()=>ready)
    const [failed,fail]=useState(false)
    useLayoutEffect(()=>{
      if(Screen)return
      if(ready){set(()=>ready);return}
      let active=true
      preload().then(view=>{
        if(active)set(()=>view)
      },()=>{if(active)fail(true)})
      return ()=>{active=false}
    },[Screen])
    if(failed)throw new Error('View unavailable')
    if(!Screen){
      if(placeholder==='silent')return null
      if(placeholder==='spread')return <Loading kind="study" spread/>
      return placeholder?<Loading kind={placeholder}/>:<p role="status">{zh?'正在加载…':'Loading…'}</p>
    }
    return <Screen {...props}/>
  }
  View.preload=preload
  return View
}

// Keep the surrounding navigation and the loaded pages usable if an optional
// module is missing, for example after the local server goes offline.
class ModuleBoundary extends Component<{children:ReactNode,failed:ReactNode}>{
  state={failed:false}
  static getDerivedStateFromError(){return {failed:true}}
  render(){return this.state.failed?this.props.failed:this.props.children}
}

export function Deferred({children,view}:{children:ReactNode,view:string}){
  const {zh}=useLanguage()
  const failed=<p role="alert" className="notice">
    {zh?'这部分暂时无法显示。请检查连接后重新加载。':'This view is unavailable. Check the connection and reload.'}
    {' '}<button className="secondary" onClick={()=>location.reload()}>{zh?'重新加载':'Reload'}</button>
  </p>
  return <ModuleBoundary key={view} failed={failed}>
    {children}
  </ModuleBoundary>
}
