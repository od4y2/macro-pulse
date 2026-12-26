import { validPoint } from '../charts/chartTools.ts'
import type { Card, Economy, Point } from '../shared/model.ts'
import { deltaValue } from '../comparison/comparisonModel.ts'
import type { topics } from './storyRoute.ts'

export type Topic=Exclude<typeof topics[number],'jobs'>
export function topicLink(topic:Topic,country:string,year?:number){
  return '?'+new URLSearchParams({story:topic,country,...(year?{year:String(year)}:{})})
}

function read(c:Card|undefined,month=1){
  const period=new Map<number,Point & {value:number}>()
  const duplicates=new Set<number>()
  if(c?.latest)for(const p of c.points){
    if(!validPoint(p)||Number(p.period.slice(5,7))!==month)continue
    const y=Number(p.period.slice(0,4))
    if(period.has(y)||p.provider!==c.latest.source.system||p.code!==c.latest.source.code)duplicates.add(y)
    period.set(y,p)
  }
  for(const y of duplicates)period.delete(y)
  return period
}

type Input=Point & {value:number}
export type TopicRow={year:number,a:number|null,b:number|null,inputs:Input[]}
export function topicSeries(economy:Economy,topic:Topic){
  const metric=topic==='prices'?'cpi_inflation':'gdp_real_growth'
  const values=read(economy.cards.find(c=>c.indicator_id===metric))
  const rates=topic==='rates'
  const other=read(economy.cards.find(c=>c.indicator_id===(rates?'policy_rate_international':'unemployment_rate')),rates?12:1)
  // December-to-December policy move paired with the next calendar year's change in GDP growth.
  const end=rates?Math.min(Math.max(...other.keys()),Math.max(...values.keys())-1):Math.max(...values.keys())
  if(!Number.isFinite(end))return []
  const rows:TopicRow[]=[]
  let index:number|null=100
  for(let year=end-9;year<=end;year++){
    const input=values.get(year)
    if(topic!=='prices'){
      const now=other.get(year),prior=other.get(year-1),next=values.get(year+1)
      const diff=now&&prior?deltaValue(now.value,prior.value):null
      const inputs=(rates?[prior,now,input,next]:[input,prior,now]).filter(validPoint)
      rows.push({year,inputs,a:rates?diff:input?.value??null,
        b:rates?(input&&next?deltaValue(next.value,input.value):null):diff})
      continue
    }
    const a=input?.value??null
    // One constant base. A missing rate breaks the chain for all following levels.
    index=a===null||index===null?null:index*(1+a/100)
    rows.push({year,a,b:index,inputs:input?[input]:[]})
  }
  return rows
}
