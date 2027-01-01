import { inspectObservation, validPoint } from '../charts/chartTools.ts'
import { comparisonContext, deltaValue, emptyBasis } from '../comparison/comparisonModel.ts'
import { rankOf, series, type Card, type Economy, type Metric, type Span } from '../shared/model.ts'
import { annualRates, isRate } from '../shared/evidence.ts'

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
    const cells=c?.points.filter(p=>p.period===(date||c.latest?.period))
    const point=cells?.length===1?cells[0]:undefined
    const v=c?.latest
    const [code,unit]=isRate(metric)?annualRates[metric]:['WS_CBPOL','percent_per_annum']
    // Dated bars require one observation in the declared series, not a
    // same-looking percentage from another source or at another frequency.
    const incompatible=!!v&&(!date||!!cells?.length&&point?.value!==null)&&(!point||!validPoint(point)||!point.vintage||
      (!date&&(v.value!==point.value||point.vintage!==v.vintage))||point.code!==v.source.code||point.provider!==v.source.system||
      v.frequency!==(isRate(metric)?'annual':'monthly')||
      v.source.code!==code||v.unit!==unit||v.source.system!==(isRate(metric)?'world_bank':'bis'))
    const value=incompatible?null:date?(incompatible||!v||point&&!validPoint(point)?null:point?.value):v?.value
    const prior=c&&point?inspectObservation(c,point).prior:undefined
    const delta=value!=null&&prior?deltaValue(value,prior.value):null
    let card:Card|undefined=incompatible?undefined:c
    if(date){
      card=value!=null&&c?.latest&&validPoint(point)?{
        ...c,points:c.points.filter(p=>p.period<=date),
        latest:{...c.latest,period:date,value:point.value,value_display:point.display??String(point.value)},
        change:point.change??null,
      }:undefined
    }
    const outside=!!(c?.latest&&date&&value!=null&&!series(c,range).some(p=>p.period===date))
    return {economy,card,value,delta,outside,incompatible}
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

// Rank by level even if the user sorts by name or by year-on-year change.
// Shared zero and reference coordinates also work for deflation / negative rates.
export function boardScale(rows:ReturnType<typeof boardRows>['rows'],first:string){
  const valid=rows.flatMap(({economy,value})=>value==null?[]:[{economy,value}])
  const values=valid.map(r=>r.value)
  const low=Math.min(0,...values),high=Math.max(0,...values)
  const base=valid.find(r=>r.economy.iso===first)?.value
  const at=(v:number)=>100*(v-low)/(high-low||1)
  return {at,base,n:valid.length,rank:(iso:string)=>rankOf(valid,iso)}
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
