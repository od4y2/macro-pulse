import { pairedHistory, type Readings } from './briefingEvidence.ts'
import { percent, type BriefingStory } from './briefingStory.ts'

// Match the dated question to a separate, live, like-for-like comparison.
// Keep publication vintages and survey definitions out of the local arithmetic.
export function issueContext(iso:string,data:Readings,chart:BriefingStory['chart'],zh:boolean,copy?:string[]){
  const {g}=chart
  const jobs=data.unemployment_rate
  const labour=['USA','MEX','KOR','IND','ZAF','DEU'].includes(iso)
  const other=labour?jobs:data.cpi_inflation
  if(!other || other.year!==g.year)return {chart,note:null}
  const pairs=pairedHistory(g,other)
  if(pairs.length<3)return {chart,note:null}
  const window=pairs.slice(-3)
  const [first]=window
  const end=g.year
  const base=first.year-1
  const compound=(k:'a'|'b')=>percent((window.reduce((p,v)=>p*(1+v[k]/100),1)-1)*100)
  const youth=data.youth_unemployment_rate
  const values:Record<string,string>={
    base:String(base),first:String(first.year),end:String(end),
    output:compound('a'),prices:compound('b'),start:percent(first.a),
    rate:percent(other.value),initial:percent(first.b),growth:percent(g.value),
    low:percent(Math.min(...window.map(p=>p.b))),
  }
  if(youth && youth.year===end && youth.source===other.source)values.youth=percent(youth.value)
  const text=copy?.[zh?0:1]
  const note=text&&Array.from(text.matchAll(/{(\w+)}/g)).every(m=>Object.hasOwn(values,m[1]))?
    text.replace(/{(\w+)}/g,(_,key)=>values[key]):null
  return {chart:{g,other,pairs},note}
}
