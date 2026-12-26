import { inspectObservation, validPoint } from '../charts/chartTools.ts'
import { comparisonContext, deltaValue, emptyBasis } from '../comparison/comparisonModel.ts'
import { series, type Card, type Economy, type Metric, type Span } from '../shared/model.ts'

export const measures=['gdp_real_growth','cpi_inflation','unemployment_rate','policy_rate_international'] as const
export const sorts=['default','name','high','low','rise','fall'] as const
const order=['CHN','USA','JPN','DEU','GBR','IND','BRA','KOR','MEX','ZAF']

export function boardRows(economies:Economy[],metric:Metric,range:Span,date:string,sort:typeof sorts[number],name:(s:string)=>string,zh:boolean){
  const list=[...economies].sort((a,b)=>order.indexOf(a.iso)-order.indexOf(b.iso))
  const cards=list.map(e=>e.cards.find(c=>c.indicator_id===metric))
  const periods=new Set<string>()
  const latest=new Set<string>()
  for(const c of cards)if(c?.latest){
    latest.add(c.latest.period)
    for(const p of series(c,range))if(validPoint(p))periods.add(p.period)
  }
  const rows=list.map((economy,i)=>{
    const c=cards[i]
    const point=c?.points.find(p=>p.period===(date||c.latest?.period))
    const value=date?point?.value:c?.latest?.value
    const prior=c&&point?inspectObservation(c,point).prior:undefined
    const delta=value!=null&&prior?deltaValue(value,prior.value):null
    let card:Card|undefined=c
    if(date){
      card=c?.latest&&validPoint(point)?{
        ...c,points:c.points.filter(p=>p.period<=date),
        latest:{...c.latest,period:date,value:point.value,value_display:point.display??String(point.value)},
        change:point.change??null,
      }:undefined
    }
    const outside=!!(c?.latest&&date&&value!=null&&!series(c,range).some(p=>p.period===date))
    return {economy,card,value,delta,outside}
  })
  if(sort!=='default'){
    const change=sort==='rise'||sort==='fall'
    const direction=sort==='low'||sort==='fall'?1:-1
    rows.sort((a,b)=>{
      if(sort==='name')return name(a.economy.name).localeCompare(name(b.economy.name),zh?'zh-CN':'en')
      const x=change?a.delta:a.value,y=change?b.delta:b.value
      return x==null||y==null?Number(x==null)-Number(y==null):direction*(x-y)
    })
  }
  return {rows,dates:[...periods].sort().reverse(),mixed:latest.size>1}
}

export function boardComparison(country:string,peer:string,metric:Metric,range:Span,period:string){
  const params=new URLSearchParams({page:'comparison',country,peer,metric,range})
  if(period){
    const context=comparisonContext(metric,range,[country,peer])
    params.set('opt_mode',JSON.stringify('Common period'))
    params.set('opt_basis',JSON.stringify({...emptyBasis,context,period}))
  }
  return '?'+params
}
