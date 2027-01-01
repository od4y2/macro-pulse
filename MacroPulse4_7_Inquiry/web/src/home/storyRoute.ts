import { laborHref } from '../research/studyLinks.ts'
import { validYear } from '../research/guideRoute.ts'
import type { Card } from '../shared/model.ts'

export const topics=['jobs','prices','growth','rates'] as const
export function topicLabel(params:URLSearchParams,zh:boolean){
  if(!params.size||params.get('story')==='home'||params.get('home')==='1')return zh?'经济发现':'Discovery'
  const index=topics.indexOf(homeStory(params)??'jobs')
  return (zh?['就业专题','通胀专题','增长专题','利率专题']:['Jobs','Prices','Growth','Rates'])[index]
}
export const homeStory=(params:URLSearchParams)=>params.get('story')==='home'?'jobs':topics.find(key=>params.get('story')===key)

// Current ILOEST archive starts in 1991. A change uses two years.
// The slider is a shortcut, never an admission test for direct links.
export const laborWindow={first:1992,last:2025}

type Places=readonly {iso:string,cards?:Card[]}[]
export function studyInput(params:URLSearchParams,economies:Places){
  if(!params.size)params=new URLSearchParams(lastStoryHref(economies))
  const country=params.get('country')??'CHN'
  const end=params.get('year')
  const valid=economies.some(e=>e.iso===country)&&(end===null||validYear(end))&&
    ['story','country','year'].every(key=>params.getAll(key).length<=1)
  const path=valid?'/api/labor?'+new URLSearchParams({country,year:end??'latest'}):null
  const until=params.get('jobEnd')??''
  const anchor=end&&validYear(until)&&params.getAll('jobEnd').length===1&&
    +until>+end&&+until-+end<10?+until:0
  const resume=!!anchor&&params.getAll('jobFollow').length===1&&params.get('jobFollow')==='1'
  return {country,year:end===null?null:Number(end),path,anchor,resume}
}
export const pointDelta=(v:number)=>v!==0&&Math.abs(v)<.001?String(Math.abs(v)):Math.abs(v).toFixed(3)

function countryCode(country:string){
  const code=country.toUpperCase()
  return /^[A-Z]{3}$/.test(code)?code:null
}

function storyParameters(country:string,year:number){
  return {country:countryCode(country)??'',year:validYear(String(year))?String(year):''}
}

export function storyHref(country:string,year:number):string{
  return '?'+new URLSearchParams({story:'jobs',...storyParameters(country,year)})
}

export function jobTrendHref(country:string,year:number,latest:number){
  const scope=storyParameters(country,year)
  const range=latest-(year-1)>10?'All':'10Y'
  return '?'+new URLSearchParams({page:'overview',country:scope.country,metric:'unemployment_rate',range,job_year:scope.year})
}

export function jobYear(params:URLSearchParams,country:string):number|undefined{
  const year=params.get('job_year')??''
  if((!params.has('page')||params.getAll('page').length===1&&params.get('page')==='overview')&&
    !params.has('story')&&params.get('metric')==='unemployment_rate'&&
    params.get('country')===country&&validYear(year)&&
    ['country','metric','job_year'].every(key=>params.getAll(key).length===1))return Number(year)
}

// Only a completed reading can become the return target for this tab.
const lastStory='macropulse.lastStory.v1'
const follow='&follow=1'
const latestHref=(country:string)=>'?story=jobs&country='+(countryCode(country)??'CHN')
export function lastStoryHref(economies?:Places,actual=false){
  try{
    const saved=sessionStorage.getItem(lastStory)
    if(saved){
      const params=new URLSearchParams(saved)
      const iso=params.get('country')??''
      const year=Number(params.get('year'))
      const economy=economies?.find(e=>e.iso===iso)
      const covered=year<=laborWindow.last||['unemployment_rate','youth_unemployment_rate'].every(id=>
        Number(economy?.cards?.find(c=>c.indicator_id===id)?.latest?.period.slice(0,4))>=year)
      if(validYear(String(year))&&(!economies||economy)){
        const {anchor,resume}=studyInput(params,[{iso}])
        const pinned=storyHref(iso,year)+lensQuery(anchor,resume)
        if(saved===pinned+follow&&!actual)return latestHref(iso)
        if(covered&&(saved===pinned||saved===pinned+follow))return pinned
      }
    }
  }catch{/* The in-memory return link still works when storage is blocked. */}
  return '?story=jobs'
}

export const lensQuery=(anchor:number,resume:boolean)=>anchor?'&jobEnd='+anchor+(resume?'&jobFollow=1':''):''
export function rememberStory(country:string,year:number,following=false,lens=''){
  const href=storyHref(country,year)+lens
  // Keep the verified example year for the lab, separately from the home mode.
  try{sessionStorage.setItem(lastStory,href+(following?follow:''))}catch{/* Session storage is optional. */}
  return following?latestHref(country):href
}

export function verifyHref(country:string,year:number):string{
  const options=storyParameters(country,year)
  return laborHref(options.country,options.year,true)+'&fromStory=jobs'
}

// The established labor key also covers results previously opened in the lab.
function seenKey(country:string,year:number){
  const code=countryCode(country)
  return code&&validYear(String(year))?'macropulse.seen.v1.'+code+'.'+(year-1)+'–'+year:null
}
const probe='macropulse.seen.probe'
const session=new WeakMap<Storage,Map<string,string>>()

// null means a writable history with no exposure. undefined means unknown.
export function readTime(country:string,year:number):string|null|undefined{
  const key=seenKey(country,year)
  if(!key)return undefined
  try{
    const storage=globalThis.localStorage
    const shown=storage.getItem(key)??session.get(storage)?.get(key)
    if(shown!=null)return Number.isFinite(Date.parse(shown))?shown:undefined
    storage.setItem(probe,'1')
    const writable=storage.getItem(probe)==='1'
    storage.removeItem(probe)
    return writable?null:undefined
  }catch{return undefined}
}

export function readBefore(country:string,year:number):boolean{
  return readTime(country,year)!==null
}

export function markRead(country:string,year:number):string|undefined{
  const key=seenKey(country,year)
  if(!key)return undefined
  try{
    const storage=globalThis.localStorage
    const first=storage.getItem(key)??session.get(storage)?.get(key)
    if(first!=null)return Number.isFinite(Date.parse(first))?first:undefined
    const now=new Date().toISOString()
    const saved=session.get(storage)??new Map<string,string>()
    saved.set(key,now)
    session.set(storage,saved)
    storage.setItem(key,now)
    return now
  }catch{return undefined}
}
