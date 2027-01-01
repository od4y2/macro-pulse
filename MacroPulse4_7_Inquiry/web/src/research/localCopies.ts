import { fields, header, parseCsv, inferColumns, canonicalHeader } from './localCsv.ts'

const example=header+'\n'+Array.from({length:24},(_,i)=>['SYN',2000+i,'annual','%',5+i%5,3+i%4,4+i%7].join(',')).join('\n')
export const initial={csv:example,start:2000,end:2023,lag:0,window:5,x:'wage',y:'real',z:'jobs',change:false,formula:'real',
  columns:fields.map((_,i)=>i),country:'',a:'wage',b:'cpi',weight:50}
export type Settings=typeof initial
export type Result={
  input:string, iso:string, version:number, points:number[][], common:number[][],
  data:Record<string,Record<string,number|null>>,r:number|null,rolling:[number,number|null][],
  excluded:[number,string,string][],reasons:Record<number,[string,number,string][]>,
  model:{status:string,n:number,r2:number|null,terms:{name:string,estimate:number,low:number,high:number,se:number}[]}
  batch?:string,official?:Record<string,Record<string,{code:string,vintage:string,version:string,publication:string|null}>>
}

const storage='mp4.private.1'
const prefix='mp4.private.model.'
export function copies(){
  try{
    return Object.keys(localStorage).filter(k=>k===storage||k.startsWith(prefix)).sort().reverse().map(key=>{
      try{
        const {name,stamp}=JSON.parse(localStorage.getItem(key)!)
        if(typeof name==='string'&&typeof stamp==='string')return {key,title:name+' · '+stamp}
      }catch{/* A broken copy stays available for explicit deletion. */}
      return {key,title:key}
    })
  }catch{return []}
}

export function saveCopy(p:Settings,result:Result,name:string){
  const stamp=new Date().toISOString()
  const key=copies().length?prefix+stamp:storage
  if(localStorage.getItem(key)!==null)throw Error()
  localStorage.setItem(key,JSON.stringify({stamp,name,p,result}))
  return key
}

export function loadCopy(key:string){
  const saved=JSON.parse(localStorage.getItem(key)??'null')
  // The original one-slot format always used the seven canonical fields.
  const p:Settings={formula:'real',country:'',a:'wage',b:'cpi',weight:50,columns:initial.columns,...saved.p}
  if(![1,2,3].includes(saved.result.version)||Object.keys(p).length!==Object.keys(initial).length||
    Object.entries(initial).some(([key,v])=>typeof p[key as keyof Settings]!==typeof v)||
    !Array.isArray(p.columns)||p.columns.length!==fields.length||!p.columns.every(Number.isInteger)||
    ![p.x,p.y,p.z].every(v=>[...fields.slice(4),p.formula].includes(v))||p.csv.length>60000||!['real','spread','blend'].includes(p.formula))throw Error()
  const legacy=!saved.p.columns
  if(legacy&&!canonicalHeader(parseCsv(p.csv)?.head))throw Error()
  return {p,result:saved.result as Result,legacy,name:typeof saved.name==='string'?saved.name:''}
}

export function replaceFile(p:Settings,csv:string){
  const next=parseCsv(csv)?.head??[]
  const old=parseCsv(p.csv)?.head
  return {...p,csv,columns:JSON.stringify(old)===JSON.stringify(next)?p.columns:inferColumns(next)}
}
