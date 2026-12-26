import {useState} from 'react'
import type {Filter} from './model.ts'

export const labTabs = ['ask','pair','factors','cases'] as const
export type LabTab = typeof labTabs[number]
export const tabNames = {
  ask:['中文提问','Ask in Chinese'], pair:['指标配对','Pair study'],
  factors:['多因素研究','Multiple factors'], cases:['案例库','Cases']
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
  pair?:string, factors?:string, pairVersion:number
}

// A visit owns the mounted editors. History stores only the tab names, an
// opaque visit marker and public URL parameters. Notes stay inside the editors.
export function useLabTabs(entry:number,active:LabTab|null,filter:Filter,navigate:(href:string)=>void){
  const [visit,setVisit]=useState<Visit>()
  const current=visit?.entry===entry?visit:undefined
  const present=new URLSearchParams(location.search)
  const factors=active==='factors'?location.search:current?.factors
  const pairMounted=active==='pair'||!!current?.pair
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
  function change(target:LabTab|'report',{caseId,example}:{caseId?:string,example?:string}={}){
    const tab=target==='report'?'pair':target
    if(!active)return navigate(route(tab))
    const group=current?.group??String(Date.now())
    const pair=active==='pair'?location.search:current?.pair
    let query=example??(tab===active?location.search:route(tab))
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
    if(tab!==active||caseId){
      history.replaceState({...history.state,labGroup:group},'')
      history.pushState({labGroup:group,fromLab:active,caseParent:!!caseId},'',query)
    }
    setVisit({entry,group,target,pair:tab==='pair'?query:pair,
      factors:tab==='factors'?query:factors,pairVersion:current?.pairVersion??0})
    window.scrollTo(0,0)
  }
  function restoreTab(){
    if(!active||!current||history.state?.labGroup!==current.group)return false
    const tab=labTab(new URLSearchParams(location.search))
    // Applying new settings replaces just that pair entry. Older entries
    // with other conditions must restore those conditions on browser Back.
    const different=tab==='pair'&&current.pair&&new URLSearchParams(current.pair).get('opt_study')!==
      new URLSearchParams(location.search).get('opt_study')
    setVisit({...current,target:tab,pair:tab==='pair'?location.search:current.pair,
      factors:tab==='factors'?location.search:current.factors,
      pairVersion:current.pairVersion+(different?1:0)})
    window.scrollTo(0,0)
    return true
  }
  return {change,restoreTab,previous,pairMounted,factors,action:current}
}
