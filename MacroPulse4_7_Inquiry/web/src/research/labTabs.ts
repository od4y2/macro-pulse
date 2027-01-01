import { useState } from 'react'
import type { Filter } from '../shared/model.ts'

export const labTabs = ['ask','pair','factors','cases'] as const
export type LabTab = typeof labTabs[number]
export type AnalysisTab = 'pair'|'factors'
export type CsvFlow = {
  tab:LabTab, local:boolean, available:boolean,
  activate:(available:boolean)=>void,
  select:(tab:AnalysisTab|'ask',local?:boolean)=>void
}
export const tabNames = {
  ask:['分析首页','Start'], pair:['双指标分析','Two indicators'],
  factors:['多因素分析','Multiple factors'], cases:['案例库','Cases']
}

export function labTab(p:URLSearchParams):LabTab {
  if(p.get('guide')==='1'&&p.has('factors'))return 'factors'
  const explicit=p.get('lab')
  if(explicit==='ask'||explicit==='pair'||explicit==='cases')return explicit
  if(p.has('opt_report'))return 'cases'
  return p.has('opt_study')||p.get('fromPair')==='1'?'pair':'ask'
}

type Visit={
  entry:number, group:string, target:LabTab|'report',
  csvTab?:AnalysisTab, visitedAsk:boolean,
  pair?:string, factors?:string, pairVersion:number
}

// A visit owns the mounted editors. History stores only the tab names, an
// opaque visit marker and public URL parameters. Notes stay inside the editors.
export function useLabTabs(entry:number,routeTab:LabTab|null,filter:Filter,navigate:(href:string)=>void){
  const [visit,setVisit]=useState<Visit>()
  const [source,setSource]=useState<{entry:number,local:boolean}>()
  const current=visit?.entry===entry?visit:undefined
  const available=source?.entry===entry
  const csvTab=available&&routeTab==='ask'?current?.csvTab:undefined
  const active=csvTab??routeTab
  const present=new URLSearchParams(location.search)
  const factors=routeTab==='factors'?location.search:current?.factors
  const pairMounted=routeTab==='pair'||!!current?.pair
  const previous=labTabs.find(t=>t===history.state?.fromLab&&t!==active)
  const base=()=>new URLSearchParams({page:'research',...filter})
  function route(tab:LabTab){
    if(tab==='factors')return factors??'?page=research&guide=1&factors=1&country='+filter.country+'&start=1992&end=2025'
    if(tab==='pair'&&current?.pair)return current.pair
    const p=base()
    if(tab!=='ask')p.set('lab',tab)
    if(tab==='pair'&&active==='ask'){
      for(const key of ['opt_study','fromPair'])if(present.has(key))p.set(key,present.get(key)!)
    }
    return '?'+p
  }
  function change(target:LabTab|'report',{caseId,example,local}:{caseId?:string,example?:string,local?:boolean}={}){
    const tab=target==='report'?'pair':target
    if(!active)return navigate(route(tab))
    const group=current?.group??String(Date.now())
    const pair=routeTab==='pair'?location.search:current?.pair
    // A private analysis uses the Ask URL. A reload has no CSV and must not
    // silently substitute the default public model for the user's results.
    const nextCsv=available&&(target==='pair'||target==='factors')&&!example&&(local??source.local)?target:undefined
    const same=tab===active&&csvTab===nextCsv
    let query=example??(same?location.search:route(nextCsv?'ask':tab))
    const detail=active==='cases'&&present.has('opt_report')
    if(caseId){
      const p=base()
      p.set('lab','cases')
      p.set('opt_report',JSON.stringify({case:caseId}))
      query='?'+p
    }else if(tab==='cases'&&detail){
      if(history.state?.caseParent)return history.back()
      // A saved report can be the very first entry in this browser.
      history.replaceState({labGroup:group},'',route('cases'))
    }
    if(!same||caseId){
      history.replaceState({...history.state,labGroup:group},'')
      history.pushState({labGroup:group,fromLab:active,caseParent:!!caseId,csvTab:nextCsv},'',query)
    }
    if(available&&(tab==='pair'||tab==='factors'))setSource({entry,local:!!nextCsv})
    setVisit({entry,group,target,csvTab:nextCsv,visitedAsk:!!current?.visitedAsk||active==='ask'||tab==='ask',
      pair:tab==='pair'&&!nextCsv?query:pair,factors:tab==='factors'&&!nextCsv?query:factors,
      pairVersion:current?.pairVersion??0})
    window.scrollTo(0,0)
  }
  function restoreTab(){
    if(!active||!current||history.state?.labGroup!==current.group)return false
    const tab=labTab(new URLSearchParams(location.search))
    const saved=history.state.csvTab
    const local=available&&tab==='ask'&&(saved==='pair'||saved==='factors')?saved:undefined
    if(available&&(local||tab==='pair'||tab==='factors'))setSource({entry,local:!!local})
    // Applying new settings replaces just that pair entry. Older entries
    // with other conditions must restore those conditions on browser Back.
    const different=tab==='pair'&&current.pair&&new URLSearchParams(current.pair).get('opt_study')!==
      new URLSearchParams(location.search).get('opt_study')
    setVisit({...current,target:local??tab,csvTab:local,pair:tab==='pair'?location.search:current.pair,
      factors:tab==='factors'?location.search:current.factors,
      pairVersion:current.pairVersion+(different?1:0)})
    window.scrollTo(0,0)
    return true
  }
  const csv:CsvFlow|null=active&&(active==='ask'||current?.visitedAsk)?{
    tab:active,local:!!csvTab,available,
    activate:ready=>{
      if(!ready)setSource(undefined)
      else if(!available||!source.local)setSource({entry,local:true})
    },
    select:(tab,local=true)=>change(tab,{local})
  }:null
  return {tab:active,csv,change,restoreTab,previous,pairMounted,factors,action:current}
}
