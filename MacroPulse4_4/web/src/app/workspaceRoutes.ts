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
  return (new URL(href).search||'?story=jobs')+'&panel=desk'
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
  if(overlay())history.replaceState(state,'',query)
  else if(location.search!==query)history.pushState(state,'',query)
}
export function navigate(query:string,trigger?:string){
  destination(query,null,trigger)
  window.dispatchEvent(new PopStateEvent('popstate'))
  window.scrollTo(0,0)
}
export function localLink(e:React.MouseEvent){
  if(e.defaultPrevented||e.metaKey||e.ctrlKey||e.shiftKey||e.altKey||e.button!==0)return
  const link=(e.target as Element).closest<HTMLAnchorElement>('a[href^="?"]')
  if(!link||link.target||link.hasAttribute('download'))return
  e.preventDefault()
  if(link.closest('.marketRow,.tape')&&link.id&&!overlay()){
    history.replaceState({...history.state,restoreCompare:{selector:'#'+link.id,y:scrollY}},'')
  }
  const anchor=link.hash.startsWith('#brief-net-exports-')?link.hash:''
  navigate(link.search+anchor,link.closest('.marketRow,.tape')&&link.id?'#'+link.id:undefined)
}
