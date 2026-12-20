import {laborHref, validYear} from './studyPlan.ts'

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

// Only a completed reading can become the return target for this tab.
const lastStory='macropulse.lastStory.v1'
export function lastStoryHref(economies?:readonly {iso:string}[]){
  try{
    const saved=sessionStorage.getItem(lastStory)
    if(saved){
      const params=new URLSearchParams(saved)
      const iso=params.get('country')??''
      const year=Number(params.get('year'))
      if(year>=2011&&year<=2025&&(!economies||economies.some(e=>e.iso===iso))&&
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
