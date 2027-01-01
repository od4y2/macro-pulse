import {annualFields,readAnnual,writeAnnual} from '../research/annualQuestion.ts'
import { homeStory, studyInput } from '../home/storyRoute.ts'
import { firstExploreMetric, metricOrder } from './metricIndex.ts'
import { metrics, readFilter, windows, type Economy, type Filter } from '../shared/model.ts'
import { calendarWindow, comparisonBasis, comparisonContext } from '../comparison/comparisonModel.ts'

const sessionKey='macropulse.explore.v1'
export function rememberFilter(filter:Filter){
  try{sessionStorage.setItem(sessionKey,new URLSearchParams(filter).toString())}catch{/* Navigation also carries these in the URL. */}
}

function previous(){
  try{return new URLSearchParams(sessionStorage.getItem(sessionKey)??'')}catch{return new URLSearchParams()}
}

// Only a generic Explore entry resets the metric. Other pages can resume their series.
function opensExplore(p:URLSearchParams){
  return !p.has('metric')&&!p.has('daily')&&!p.has('plan')&&!homeStory(p)&&
    (!p.has('page')||p.get('page')==='overview')
}

export function initialMetric(search:string):Filter['metric']{
  const p=new URLSearchParams(search)
  if(homeStory(p)==='rates')return 'policy_rate_international'
  if(opensExplore(p))return metricOrder[0]
  const key=p.get('metric')??(search&&!homeStory(p)?previous().get('metric'):null)
  return p.getAll('metric').length<=1&&key&&Object.hasOwn(metrics,key)?key as Filter['metric']:'gdp_real_growth'
}

export function explore(search:string,economies:Economy[]){
  const p=new URLSearchParams(search)
  const story=!search||!!homeStory(p)
  const q=new URLSearchParams()
  const prior=previous()
  const invalid:string[]=[]
  for(const k of ['country','metric','range'] as const){
    const explicit=p.get(k)
    const value=explicit??(story&&k==='country'?studyInput(p,economies).country:story&&k==='metric'?(homeStory(p)==='rates'?'policy_rate_international':'unemployment_rate'):prior.get(k))
    if(value===null)continue
    const valid=k==='country'?economies.some(e=>e.iso===value.toUpperCase()):
      k==='metric'?Object.hasOwn(metrics,value):windows.some(w=>w===value)
    if(p.getAll(k).length<=1&&valid)q.set(k,value)
    else if(explicit!==null)invalid.push(k)
  }
  const filter=readFilter(q.toString(),economies)
  if(!story&&opensExplore(p)){
    filter.metric=firstExploreMetric(economies.find(e=>e.iso===filter.country)?.cards)
  }
  return {filter,invalid}
}

const groupKey=(country:string)=>'macropulse.group.v1.'+country
export function rememberGroup(country:string,group:string[]){
  try{sessionStorage.setItem(groupKey(country),JSON.stringify(group))}catch{/* URL remains usable */}
}
export function rememberPeer(country:string,peer:string){
  rememberGroup(country,[country,peer])
}

function decode(raw:string|null):unknown{
  if(raw && raw.length<1400)try{return JSON.parse(raw)}catch{/* invalid option */}
}

// undefined = no selection, [] = explicitly cleared, null = invalid link.
// A previous version left a stale peer in the URL after the group was edited.
function selectedGroup(p:URLSearchParams,country:string,economies:Economy[]):string[]|null|undefined{
  const known=(iso:unknown):iso is string=>economies.some(e=>e.iso===iso)
  const valid=(list:unknown):list is string[]=>Array.isArray(list)&&list.length<=economies.length&&
    new Set(list).size===list.length&&list.every(known)
  if(p.has('opt_group')){
    const group=decode(p.get('opt_group'))
    return p.getAll('opt_group').length===1&&valid(group)?group:null
  }
  if(p.has('peer')||p.has('opt_peer')){
    if(p.getAll('peer').length+p.getAll('opt_peer').length!==1)return null
    const other=p.get('peer')??decode(p.get('opt_peer'))
    return known(other)&&other!==country?[country,other]:null
  }
  try{
    const last=sessionStorage.getItem(groupKey(country))
    if(last!=null){
      const stored=decode(last)
      return valid(stored)?stored:undefined
    }
    const legacy=sessionStorage.getItem('macropulse.peer.v1.'+country)
    if(known(legacy)&&legacy!==country)return [country,legacy]
  }catch{/* storage unavailable */}
}

export function counterpart(p:URLSearchParams,country:string,economies:Economy[]){
  const group=selectedGroup(p,country,economies)
  const available=economies.filter(e=>e.iso!==country)
  const fallback=available.find(e=>e.iso===(country==='USA'?'CHN':'USA'))??available[0]
  // The country page previews just one peer. Never treat that preview as a group edit.
  const peer=group===null?'':group?.find(iso=>iso!==country)??fallback?.iso??''
  return {group,peer,invalid:group===null}
}

// Only a focus-first pair can round-trip through the old peer format.
export function writeComparison(p:URLSearchParams,country:string,group:string[]){
  p.delete('peer')
  p.delete('opt_peer')
  p.delete('opt_group')
  if(group.length===2&&group[0]===country){
    if(p.get('page')==='country')p.set('opt_peer',JSON.stringify(group[1]))
    else p.set('peer',group[1])
  }else p.set('opt_group',JSON.stringify(group))
}

export function carryComparison(next:URLSearchParams,current:URLSearchParams,country:string,economies:Economy[],other?:string){
  const focus=next.get('country')!
  if(other && other!==focus && economies.some(e=>e.iso===other)){
    rememberPeer(focus,other)
    writeComparison(next,focus,[focus,other])
    return
  }
  const group=selectedGroup(focus===country?current:new URLSearchParams(),focus,economies)
  if(group===null)next.set('opt_group','null')
  else if(group)writeComparison(next,focus,group)
}

// Only the comparison page applies calendar years. Keep them dormant in a
// preview until returning to comparison, without altering the preview's range.
export function carryCalendar(next:URLSearchParams,current:URLSearchParams,chooseRange:boolean){
  const active=current.get('page')==='comparison'
  const target=next.get('page')==='comparison'
  if(chooseRange&&target){
    // Re-selecting the same rolling window must leave the displayed period
    // and base pinned to this history entry, including for copied links.
    if(!active||calendarWindow(current)!==undefined||current.getAll('range').length!==1||
        next.get('range')!==current.get('range'))next.delete('opt_basis')
    return
  }
  const source=new URLSearchParams(active?current:undefined)
  if(!active)for(const key of ['cmp_from','cmp_through',...annualFields]){
    for(const value of current.getAll('return_'+key))source.append(key,value)
  }
  const dates=calendarWindow(source)
  const prefix=target?'':'return_'
  if(['2','3'].includes(source.get('mp_v')??'')&&['country','metric'].some(k=>current.get(k)!==next.get(k))){
    source.delete('mp_origin')
    source.delete('mp_n')
    source.delete('mp_omit')
    source.delete('mp_sample')
    source.set('mp_v','1')
  }
  for(const key of annualFields)for(const v of source.getAll(key))next.append(prefix+key,v)
  if(dates===undefined)return
  if(target)next.delete('range')
  // A malformed link stays blocked until an explicit range is chosen.
  next.set(prefix+'cmp_from',dates?.from??'')
  next.set(prefix+'cmp_through',dates?.through??'')
}

// Publish only applied controls. Never forward arbitrary query text, private
// annotations or an unvalidated option object to the clipboard.
export function comparisonLink(current:URLSearchParams,filter:Filter,economies:Economy[]){
  const dates=calendarWindow(current),group=selectedGroup(current,filter.country,economies)
  const goal=readAnnual(current)
  if(!goal||dates===null||group==null)return null
  const p=new URLSearchParams({page:'comparison',country:filter.country,metric:filter.metric})
  writeComparison(p,filter.country,group)
  if(dates){p.set('cmp_from',dates.from);p.set('cmp_through',dates.through)}
  else p.set('range',filter.range)
  writeAnnual(p,goal)
  const mode=decode(current.get('opt_mode')),lines=decode(current.get('opt_waveLines'))
  if(typeof mode==='string'&&['Trend','Common period','Indexed','Heatmap'].includes(mode))p.set('opt_mode',JSON.stringify(mode))
  if(typeof lines==='boolean')p.set('opt_waveLines',JSON.stringify(lines))
  if(current.has('opt_basis')){
    const context=comparisonContext(filter.metric,filter.range,group,dates)
    const basis=comparisonBasis(decode(current.get('opt_basis')),context,dates)
    if(!basis||current.getAll('opt_basis').length!==1)return null
    if(basis.context)p.set('opt_basis',JSON.stringify(basis))
  }
  return '?'+p
}
