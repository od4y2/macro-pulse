import { chartLink } from '../charts/chartLink.ts'
import { useState } from 'react'
import { useLanguage } from '../shared/Language.tsx'
import { metrics, type Metric, type Snapshot } from '../shared/model.ts'
import { resumeKey, resumeTarget, startKey, type SavedView } from './resumeView.ts'

function read():unknown{
  try{
    const value=localStorage.getItem(resumeKey)
    if(value)return JSON.parse(value)
  }catch{return null}
}

export function Resume({snapshot}:{snapshot:Snapshot}){
  const {zh,tr}=useLanguage()
  const raw=read(),saved=resumeTarget(raw,snapshot)
  const [error,fail]=useState(false)
  const [,refresh]=useState(0)
  if(raw===undefined)return null
  if(raw===null)return <p className="notice" role="status">{zh?'暂时无法读取上次的条件，未改动本机记录。':'Cannot read saved settings. Local records are unchanged.'}</p>
  if(!saved)return <p className="notice">{zh?'上次的条件在本批不可用，已保留本机记录。':'Saved settings unavailable in this batch. The local record is unchanged.'}</p>
  const p=new URLSearchParams(saved.href)
  // The comparison URL has already passed the canonical basis check.
  const period=p.get('opt_mode')==='"Common period"'&&p.has('opt_basis')?JSON.parse(p.get('opt_basis')!).period:''
  const names=p.get('pair')?.split(',')??[p.get('metric')!]
  const dates=[p.get('cmp_from')??p.get('pairFrom'),p.get('cmp_through')??p.get('pairTo')].filter(Boolean)
  const span=p.get('opt_interval')?.replace(',','–')??p.get('opt_calendar')??p.get('range')??[...new Set(dates)].join('–')
  const group=p.get('opt_group')?JSON.parse(p.get('opt_group')!).join(' / '):[p.get('country'),p.get('peer')??p.get('yCountry')].filter(Boolean).join(' / ')
  let preferLab=false
  try{preferLab=localStorage.getItem(startKey)==='research'}catch{/* No automatic restore. */}
  return <div className="mpStrip resumeStudy">
    <a href={saved.href}>{zh?'继续上次研究':'Resume study'} · {group} · {names.map((k,i)=>tr(metrics[k as Metric].label)+
      (['1',i?'y':'x'].includes(p.get('pairChanges')??'')?(zh?'年变化（百分点）':' annual change (pp)'):'')).join(' × ')}
      {p.has('pairMean')&&(zh?' · 高频转年均':' · Annual means')}
      {period&&<> · {zh?'选中':'Selected'} {period}</>} · {zh?'范围':'Range'} {span||tr('All')}</a>
    {saved.batch!==snapshot.batch_id&&(zh?'版本已变，请复核':'Version changed. Review results.')}
    <label><input type="checkbox" checked={saved.auto&&!preferLab} disabled={preferLab} onChange={event=>{
      try{
        localStorage.setItem(resumeKey,JSON.stringify({...saved,auto:!saved.auto}))
        fail(false)
        refresh(n=>n+1)
      }catch{event.currentTarget.checked=saved.auto&&!preferLab;fail(true)}
    }}/>{preferLab?(zh?'已设为启动时打开「提问与分析」':'Set to open Ask & analyze on launch'):(zh?'下次直接恢复':'Resume on launch')}</label>
    {error&&<span role="status">{zh?'无法保存偏好':'Storage unavailable'}</span>}
  </div>
}

export function restore(snapshot:Snapshot){
  const s=resumeTarget(read(),snapshot)
  if(s?.auto&&s.batch===snapshot.batch_id&&!location.search&&!location.hash&&!history.state&&
    (performance.getEntriesByType('navigation')[0] as PerformanceNavigationTiming)?.type==='navigate'){
    try{if(localStorage.getItem(startKey)!=='research'){
      // Restore the URL before the dashboard mounts. Only an unloaded
      // catalogue needs a separate navigation.
      const metric=new URLSearchParams(s.href).get('metric')
      if(metric&&snapshot.economies.some(e=>e.cards.some(c=>c.indicator_id===metric&&c.latest&&!c.points.length)))location.replace(s.href)
      else history.replaceState(null,'',s.href)
    }}catch{/* default home */}
  }
}

export function SaveView({link,batch}:{link:()=>string|null,batch:string}){
  const {zh}=useLanguage()
  const [status,set]=useState('')
  return <><button type="button" className="secondary" onClick={()=>{
    try{
      const href=chartLink(link(),batch)
      if(!href)throw Error()
      const prev=read() as Partial<SavedView>|null
      if(prev===null){
        set(zh?'暂时无法读取原记录，未覆盖。':'Cannot read the previous record. Nothing overwritten.')
        return
      }
      localStorage.setItem(resumeKey,JSON.stringify({href,batch,auto:prev?.auto===true}))
      set(zh?'已保存，可从首页继续。重开时按当前批次读取。':'Saved. Resume from home using the data available when you reopen.')
    }catch{set(zh?'无法保存，请检查选择与浏览器权限':'Check selection and storage access')}
  }}>{zh?'保存当前视图':'Save current view'}</button><span role="status">{status}</span></>
}
