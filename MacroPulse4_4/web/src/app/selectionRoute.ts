import { carryCalendar, carryComparison } from '../explore/exploration.ts'
import type { Dates } from '../explore/exploreInterval.ts'
import { jobYear } from '../home/storyRoute.ts'
import type { Economy, Filter } from '../shared/model.ts'
import type { Page } from './navigation.ts'

type Origin = {
  params:URLSearchParams, filter:Filter, page:Page, daily:boolean, independent:boolean,
  economies:Economy[], source:Record<string,string>, interval?:{dates:Dates,annual:boolean}
}

// Peer/group selection has its own storage and validation rules. Keep duplicates
// of other options intact so malformed links cannot silently pick a last value.
function carryOptions(search:URLSearchParams,{params,filter,page}:Origin,next:Filter){
  const sameCountry=next.country===filter.country
  const sameSeries=sameCountry&&next.metric===filter.metric
  const sameWindow=sameSeries&&next.range===filter.range
  if(page==='comparison'&&!sameCountry||page==='provenance'&&!sameSeries)return
  for(const [key,value] of params){
    if(!key.startsWith('opt_')||key==='opt_group'||key==='opt_peer')continue
    if(key==='opt_interval'&&(page!=='overview'||!sameWindow))continue
    if(key==='opt_basis'&&page==='comparison'&&!sameWindow)continue
    search.append(key,value)
  }
}

function carryChart(search:URLSearchParams,origin:Origin,next:Filter,target:Page,chooseRange:boolean,other?:string){
  const {params,filter,economies,interval}=origin
  carryComparison(search,params,filter.country,economies,other)
  const year=jobYear(params,filter.country)
  if(year&&target==='overview'&&next.country===filter.country&&next.metric==='unemployment_rate'){
    search.set('job_year',String(year))
  }
  // A deliberate chart interval takes precedence over dormant comparison years.
  // Monthly and quarterly dates must not silently become annual endpoints.
  if(target==='comparison'&&interval&&next.metric===filter.metric){
    if(interval.annual){
      search.delete('range')
      search.set('cmp_from',interval.dates[0].slice(0,4))
      search.set('cmp_through',interval.dates[1].slice(0,4))
    }
    return
  }
  carryCalendar(search,params,chooseRange)
}

// Compute the destination from the current entry. The view owns browser history,
// focus and loading, while carryComparison owns per-economy peer preferences.
export function selectionRoute(origin:Origin,patch:Partial<Filter>,target:Page,other?:string){
  const {filter,params,page,daily,independent,source}=origin
  const next={...filter,...patch}
  const search=new URLSearchParams(next)
  const background=target==='overview'||target==='provenance'
  const retainSource=daily||(!patch.country&&!patch.metric&&page===target)
  if(background&&retainSource&&(params.has('record')||params.has('idea'))){
    for(const [key,value] of Object.entries(source))search.set(key,value)
  }
  if(target!=='overview')search.set('page',target)
  if(!daily&&target===page&&!independent)carryOptions(search,origin,next)
  if(target==='overview'||target==='country'||target==='comparison'){
    carryChart(search,origin,next,target,patch.range!==undefined,other)
  }
  return {next,query:'?'+search}
}
