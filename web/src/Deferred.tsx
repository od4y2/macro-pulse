import {useLanguage} from './Language.tsx'
import {Component, useEffect, useState, type ComponentType, type ReactNode} from 'react'

// Render as soon as the module is ready so its data request can begin without
// waiting for a Suspense fallback to finish. Cache code only, never page props.
export function loadView<P extends object>(load:()=>Promise<ComponentType<P>>){
  let ready:ComponentType<P>|undefined
  return function View(props:P){
    const {zh}=useLanguage()
    const [Screen,set]=useState(()=>ready)
    const [failed,fail]=useState(false)
    useEffect(()=>{
      if(Screen)return
      let active=true
      load().then(view=>{
        ready=view
        if(active)set(()=>view)
      },()=>{if(active)fail(true)})
      return ()=>{active=false}
    },[Screen])
    if(failed)throw new Error('View unavailable')
    if(!Screen)return <p role="status">{zh?'正在加载…':'Loading…'}</p>
    return <Screen {...props}/>
  }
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
    {zh?'这部分暂时无法显示。请检查本机服务后重新加载。':'This view is unavailable. Check the local service and reload.'}
    {' '}<button className="secondary" onClick={()=>location.reload()}>{zh?'重新加载':'Reload'}</button>
  </p>
  return <ModuleBoundary key={view} failed={failed}>
    {children}
  </ModuleBoundary>
}
