import { laborHref } from '../research/studyLinks.ts'
import { validYear } from '../research/guideRoute.ts'

export const topics=['jobs','prices','growth','rates'] as const
export const homeStory=(params:URLSearchParams)=>topics.find(key=>params.get('story')===key)

// Current ILOEST archive starts in 1991. A change uses two years.
// The slider is a shortcut, never an admission test for direct links.
export const laborWindow={first:1992,last:2025}

export function studyInput(params:URLSearchParams,economies:readonly {iso:string}[]){
  const country=params.get('country')??'CHN'
  const end=params.get('year')??'2023'
  const valid=economies.some(e=>e.iso===country)&&validYear(end)&&
    ['story','country','year'].every(key=>params.getAll(key).length<=1)
  const path=valid?'/api/labor?'+new URLSearchParams({country,year:end}):null
  return {country,year:Number(end),path}
}
export const pointDelta=(v:number)=>v!==0&&Math.abs(v)<.001?String(Math.abs(v)):Math.abs(v).toFixed(3)

function countryCode(country:string){
  const code=country.toUpperCase()
  return /^[A-Z]{3}$/.test(code)?code:null
}

function storyParameters(country:string,year:number){
  return {country:countryCode(country)??'CHN',year:validYear(String(year))?String(year):'2023'}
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
export function lastStoryHref(economies?:readonly {iso:string}[]){
  try{
    const saved=sessionStorage.getItem(lastStory)
    if(saved){
      const params=new URLSearchParams(saved)
      const iso=params.get('country')??''
      const year=Number(params.get('year'))
      if(validYear(String(year))&&year<=laborWindow.last&&(!economies||economies.some(e=>e.iso===iso))&&
        saved===storyHref(iso,year))return saved
    }
  }catch{/* The in-memory return link still works when storage is blocked. */}
  return '?story=jobs'
}

export function rememberStory(country:string,year:number){
  const href=storyHref(country,year)
  try{sessionStorage.setItem(lastStory,href)}catch{/* Session storage is optional. */}
  return href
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
