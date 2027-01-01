import {keepQuestion,takeQuestion} from '../research/annualQuestion.ts'
import { initialMetric } from '../explore/exploration.ts'
import { readEdition } from '../daily/dailyModel.ts'
import { pages, type Page } from './navigation.ts'

export const currentMetric=()=>initialMetric(location.search)

export function view():Page{
  const params=new URLSearchParams(location.search)
  // Let the guide reject conflicting links before another view can run a query.
  if(params.has('plan'))return 'research'
  const page=params.get('page')
  return page && Object.hasOwn(pages,page)?page as Page:'overview'
}
export function dashboardEdition(){
  return new URLSearchParams(location.search).has('plan')?null:readEdition()
}
export const panels = {
  table:'Indicator details', sources:'Indicator details', country:'Select economy',
  search:'Quick search', nav:'MacroPulse',desk:'My workspace',saved:'My workspace'
}
export type Panel = keyof typeof panels | null
export type Overlay = 'nav'|'search'|'table'|'sources'
export function isOverlay(value:unknown):value is Overlay{
  return value==='nav'||value==='search'||value==='table'||value==='sources'
}
export function overlay():Overlay|null{
  const value=history.state?.mpOverlay
  if((value==='table'||value==='sources')&&history.state?.mpOrigin!==location.search)return null
  return isOverlay(value)?value:null
}
export function linkedPanel():Panel {
  return new URLSearchParams(location.search).get('panel')==='desk'?'desk':null
}
export function deskParent():string{
  return linkedPanel()&&typeof history.state?.deskFrom==='string'?history.state.deskFrom:''
}
export function deskQuery(href:string){
  return (new URL(href).search||'?story=home')+'&panel=desk'
}
// A selection consumes the temporary history entry, so Back reaches the source page.
export function destination(query:string,state:unknown=null,trigger?:string){
  // Store only a public destination and focus marker. An unopened or shared
  // comparison has no parent. Never place a draft or personal note in a link.
  if(!state&&new URLSearchParams(query).get('page')==='comparison'&&view()!=='comparison'&&!linkedPanel()){
    const origin=new URLSearchParams(location.search)
    const from=!location.search||origin.has('story')?'story':view()
    if(['research','overview','country','story'].includes(from)&&readEdition()===null&&!origin.has('journal')){
      const selector=trigger??(from==='research'?'.economyOffer a':from==='story'?'.storyTypes a[href*="comparison"]':from==='country'?'.countryLead .openComparison':'.compareLink')
      state={compareFrom:from}
      const offer=from==='research'&&origin.get('guide')==='1'&&document.querySelector('.economyOffer a')
        ?query:undefined
      if(!overlay())history.replaceState({...history.state,restoreCompare:{selector,y:window.scrollY,offer}},'')
    }
  }
  if(!state&&(trigger?.startsWith('.jobsContext ')||trigger?.startsWith('#why-'))&&!overlay()){
    history.replaceState({...history.state,restoreCompare:{selector:trigger,y:scrollY}},'')
    state={fromJobs:true}
  }
  if(overlay()==='search'&&document.querySelector('.storyPage')&&new URLSearchParams(query).get('plan')==='shares')state={fromJobs:true}
  if(overlay())history.replaceState(state,'',query)
  else if(location.search!==query)history.pushState(state,'',query)
  const original=takeQuestion(query)
  if(original)keepQuestion(original)
}
export function navigate(query:string,trigger?:string,state:unknown=null){
  destination(query,state,trigger)
  window.dispatchEvent(new PopStateEvent('popstate'))
  window.scrollTo(0,0)
}
export function localLink(e:React.MouseEvent){
  if(e.defaultPrevented||e.metaKey||e.ctrlKey||e.shiftKey||e.altKey||e.button!==0)return
  // A browser-created fragment entry has no state. Keep the study cursor
  // and give the system Back gesture the same destination as the return button.
  const jump=(e.target as Element).closest<HTMLAnchorElement>('.feature a[href^="#"]')
  const section=jump&&document.getElementById(jump.hash.slice(1))
  if(section&&jump){
    e.preventDefault()
    if(location.hash!==jump.hash){
      history.replaceState({...history.state,restoreCompare:{selector:'.feature h1',y:scrollY}},'')
      history.pushState({...history.state,chartJump:jump.hash,restoreCompare:undefined},'',jump.hash)
    }
    section.focus({preventScroll:true})
    section.scrollIntoView({block:'start'})
    return
  }
  const link=(e.target as Element).closest<HTMLAnchorElement>('a[href^="?"]')
  if(!link||link.target||link.hasAttribute('download'))return
  e.preventDefault()
  const dest=new URLSearchParams(link.search)
  if(link.id==='analyze-setup'){
    history.replaceState({...history.state,restoreCompare:{selector:'#analyze-setup',y:scrollY}},'')
    return navigate(link.search,undefined,{fromAnalysis:true})
  }
  if(dest.has('match')||link.hasAttribute('data-inquiry')||link.closest('.crossProof')){
    // Preserve a local answer as a distinct step. Only public conditions are
    // copied into the address. A reload in a new tab cannot invent an origin.
    const selector=link.id?'#'+link.id:link.closest('dialog')?'dialog.search .inquiry a':'.guideAsk input'
    history.replaceState({...history.state,restoreCompare:{selector,y:scrollY}},'')
    history.pushState({crossFrom:dest.has('match'),fromCross:!!link.closest('.crossProof')},'',link.search+link.hash)
    window.dispatchEvent(new PopStateEvent('popstate'))
    window.scrollTo(0,0)
    return
  }
  // Only an unchanged in-app verification has a matching study behind it.
  // A new tab or a different country/year uses the ordinary public href.
  if(link.matches('.jobWindows a,.storyInputs+a')&&link.search===history.state?.returnStudy){
    history.back()
    return
  }
  if(link.closest('.marketRow,.tape,.discoveryList')&&link.id&&!overlay()){
    history.replaceState({...history.state,restoreCompare:{selector:'#'+link.id,y:scrollY}},'')
  }
  if(link.matches('.storyTrend,.storyAction,.storyCatalog')&&!overlay()){
    const selector='.'+link.classList[0]
    history.replaceState({...history.state,restoreCompare:{selector,y:scrollY}},'')
  }
  const anchor=link.hash.startsWith('#brief-net-exports-')?link.hash:''
  const jobLink=link.closest('.jobsContext')?'.jobsContext .'+(link.matches('.jointLink')?'jointLink':'alsoCheck'):
    link.closest('#jobs-why')&&link.id?'#'+link.id:undefined
  const trigger=link.closest('.marketRow,.tape')&&link.id?'#'+link.id:link.id==='jobCompare'?'#jobCompare':jobLink
  navigate(link.search+anchor,trigger,link.dataset.studyPair?{returnStudy:link.dataset.studyPair}:null)
}
