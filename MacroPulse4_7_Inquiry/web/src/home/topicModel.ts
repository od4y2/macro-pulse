import { validPoint } from '../charts/chartTools.ts'
import type { Card, Economy, Point } from '../shared/model.ts'
import { deltaValue } from '../comparison/comparisonModel.ts'
import { contributions } from '../research/paired/pairReading.ts'
import type { topics } from './storyRoute.ts'
import { annualRates, isRate } from '../shared/evidence.ts'

export type Topic=Exclude<typeof topics[number],'jobs'>
export function topicLink(topic:Topic,country:string,year?:number,end?:number,alternate=false){
  return '?'+new URLSearchParams({story:topic,country,...(year?{year:String(year)}:{}),...(end?{topicEnd:String(end)}:{}),...(alternate?{topicMode:'1'}:{})})
}

export function growthPlan(from:number,end:number,alternate:boolean,swapped=false){
  const g='gdp_real_growth',u='unemployment_rate'
  return {mode:'time_series',x:swapped?u:g,y:swapped?g:u,
    tx:swapped&&!alternate?'pp_change':'level',ty:!swapped&&!alternate?'pp_change':'level',
    lag:'0',annual:'',start:from+'-01-01',end:end+'-12-31'}
}

export function read(c:Card|undefined,month=1){
  const period=new Map<number,Input>()
  const duplicates=new Set<number>(),seen=new Set<number>()
  const v=c?.latest
  const [code,unit]=c&&isRate(c.indicator_id)?annualRates[c.indicator_id]:['WS_CBPOL','percent_per_annum']
  const source=month===1?'world_bank':'bis'
  if(c&&v)for(const p of c.points){
    if(Number(p.period.slice(5,7))!==month)continue
    const y=Number(p.period.slice(0,4))
    if(seen.has(y)||p.period!==y+(month===1?'-01-01':'-12-01')||
      v.frequency!==(month===1?'annual':'monthly')||v.unit!==unit||
      v.source.system!==source||v.source.code!==code||p.provider!==source||p.code!==code||
      (p.value!=null&&(!p.vintage||!/^\d{4}-\d{2}-\d{2}$/.test(p.vintage)||!Number.isFinite(Date.parse(p.vintage))||
        c.indicator_id.endsWith('unemployment_rate')&&(p.value<0||p.value>100)||
        p.period===v.period&&(p.vintage!==v.vintage||p.value!==v.value))))duplicates.add(y)
    seen.add(y)
    if(!validPoint(p))continue
    period.set(y,p)
  }
  for(const y of duplicates)period.delete(y)
  return {period,duplicates}
}

type Input=Point & {value:number}
export type TopicRow={year:number,a:number|null,b:number|null,inputs:(Input|undefined)[],conflict?:boolean}
export function topicSeries(economy:Economy,topic:Topic,through?:number,from?:number,alternate=false){
  const metric=topic==='prices'?'cpi_inflation':'gdp_real_growth'
  const {period:values,duplicates:bad}=read(economy.cards.find(c=>c.indicator_id===metric))
  const rates=topic==='rates'
  const {period:other,duplicates:wrong}=read(topic==='prices'?undefined:economy.cards.find(c=>c.indicator_id===(rates?'policy_rate_international':'unemployment_rate')),rates?12:1)
  // Hold the policy years fixed when the outcome moves one year forward.
  const last=rates?Math.min(Math.max(...other.keys(),...wrong),Math.max(...values.keys(),...bad)-1):Math.max(...values.keys(),...bad)
  const end=through??last
  if(!Number.isInteger(end)||end<1801||end>2200||
    (from!=null&&(!Number.isInteger(from)||from<1801)))return []
  const rows:TopicRow[]=[]
  let index:number|null=100
  for(let year=from??end-9;year<=end;year++){
    const t=rates&&alternate?year+1:year,input=values.get(t)
    if(topic!=='prices'){
      const now=other.get(year),prior=other.get(year-1),next=values.get(year+(alternate?2:1))
      if(!rates&&alternate){
        rows.push({year,inputs:[input,now],a:input?.value??null,b:now?.value??null,conflict:bad.has(year)||wrong.has(year)})
        continue
      }
      const mismatch=!!(now&&prior&&prior.vintage!==now.vintage)
      const diff=now&&prior&&!mismatch?deltaValue(now.value,prior.value):null
      // Fixed slots retain which original observation was unavailable.
      const inputs=rates?[prior,now,input,next]:[input,prior,now]
      const mixed=rates&&!!(input&&next&&input.vintage!==next.vintage)
      rows.push({year,inputs,a:rates?diff:input?.value??null,
        conflict:mismatch||mixed||bad.has(t)||rates&&bad.has(t+1)||wrong.has(year)||wrong.has(year-1),
        b:rates?(input&&next&&!mixed?deltaValue(next.value,input.value):null):diff})
      continue
    }
    const a=input?.value??null
    // Each rate is already annual, from latest_by_indicator in this batch.
    // Its row vintage need not equal another year's. Missing rates break the chain.
    index=a===null||index===null?null:index*(1+a/100)
    rows.push({year,a,b:index,inputs:[input],conflict:bad.has(year)})
  }
  return rows
}

export function growthPlot(rows:TopicRow[],country_iso3:string){
  const points=rows.flatMap(({a,b,year},i)=>a==null||b==null?[]:[
    {country_iso3,x_value:a,y_value:b,x_period:String(year),y_period:String(year),i}])
  const stats=contributions(points)
  return {points,r:stats?.r,fit:points.length>=5?stats:null}
}

export function exceptions(topic:Topic,rows:TopicRow[],level=false,hikes=false){
  const hits:TopicRow[]=[]
  const observed=level?rows.flatMap(r=>r.a!=null&&r.b!=null?[r.b]:[]):[]
  const limit=level?observed.reduce((sum,b)=>sum+b,0)/observed.length:0
  let n=0,count=0
  rows.forEach((row,i)=>{
    const {a,b,year}=row,prior=rows[i-1]
    if(a==null)return
    if(topic==='prices'){
      if(prior?.year!==year-1||prior.a==null||row.conflict)return
      n++
      if(a>=prior.a)return
      if(a>0)hits.push(row)
    }else{
      if(b==null)return
      n++
      if(topic==='rates'&&!hikes?a>=0:a<=0)return
      if(topic==='rates'&&!hikes?b<0:level?b>limit:b>=0)hits.push(row)
    }
    count++
  })
  return {n,count,hits,...(level&&n?{limit}:{})}
}
