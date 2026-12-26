import { bilingual, translate } from '../shared/messages.ts'
import { metrics, type Card, type Economy, type Metric } from '../shared/model.ts'

const groups = {
  core:['gdp_real_growth','cpi_inflation','unemployment_rate','policy_rate'],
  output:['gdp_real_level','gdp_real_level_usa','policy_rate_international'],
  social:['youth_unemployment_rate','neet_rate','tertiary_enrollment','health_expenditure_pct_gdp'],
  access:['account_ownership_pct','digital_payments_made_pct','internet_users_pct','mobile_subscriptions_per100'],
} satisfies Record<string,Metric[]>
export const metricOrder:Metric[]=Object.values(groups).flat()

// The fourth shortcut follows coverage. Both rate definitions remain selectable
// and a requested series is never substituted when the country changes.
export function metricGroups<T extends {indicator_id:Metric}>(items:readonly T[], available:(item:T)=>boolean) {
  const byId=new Map(items.map(item=>[item.indicator_id,item]))
  const include=(ids:Metric[],hasData=true)=>ids.flatMap(id=>{
    const item=byId.get(id)
    return item && available(item)===hasData?[item]:[]
  })
  const rate=byId.get('policy_rate')
  const preferBIS=!rate || !available(rate)
  return {
    core:include(preferBIS?[...groups.core,'policy_rate_international']:groups.core),
    output:include(preferBIS?groups.output.filter(id=>id!=='policy_rate_international'):groups.output),
    social:include(groups.social),
    access:include(groups.access),
    missing:include(metricOrder,false),
  }
}

export const cardGroups=(cards:Card[])=>metricGroups(cards,c=>c.latest!==null)
export const coreCards=(cards:Card[]):Card[]=>cardGroups(cards).core
export const orderedCards=(cards:Card[]):Card[]=>Object.values(cardGroups(cards)).flat()
export const firstExploreMetric=(cards:Card[]=[])=>orderedCards(cards)[0]?.indicator_id??metricOrder[0]

// Coverage is a property of the whole catalogue. A country-specific reading
// cannot serve as a value, or as a reason to hide a series, in comparison.
export function comparisonCatalog(economies:Economy[]){
  const records=new Map<Metric,Card>()
  const coverage=new Map<Metric,Economy[]>()
  for(const economy of economies){
    for(const card of economy.cards){
      const id=card.indicator_id
      if(!records.has(id)||!records.get(id)?.latest)records.set(id,card)
      if(!card.latest)continue
      const available=coverage.get(id)??[]
      if(!available.includes(economy))available.push(economy)
      coverage.set(id,available)
    }
  }
  const cards=[...records.values()]
  const groups=metricGroups(cards,c=>(coverage.get(c.indicator_id)?.length??0)>1)
  return {cards,groups,coverage}
}
export type ComparisonCatalog=ReturnType<typeof comparisonCatalog>

export function coverageLabel(catalog:ComparisonCatalog,id:Metric,zh:boolean){
  const covered=catalog.coverage.get(id)??[]
  if(!covered.length)return zh?'暂无数据':'No data'
  if(covered.length===1)return zh?'仅'+translate.zh(covered[0].name):translate.en(covered[0].name)+' only'
  return zh?'覆盖 '+covered.length+' 个经济体':covered.length+' economies'
}

const aliases:Record<Metric,string>={
  gdp_real_growth:'经济增长 经济增速 国内生产总值 增长率 gdp增速 gdp增长率',
  cpi_inflation:'通胀率 通货膨胀率 物价 涨价 居民消费价格 cpi涨幅 cpi同比 yoy',
  unemployment_rate:'就业 找工作 工作 总体失业率 劳动力 就业市场 jobs labor labour',
  policy_rate:'联邦基金利率 美联储 美国利率 加息 降息 fed funds fedfunds fred',
  policy_rate_international:'央行利率 国际利率 加息 降息 bis central bank',
  gdp_real_level:'经济总量 经济规模 国内生产总值 实际GDP 本币',
  gdp_real_level_usa:'美国季度GDP 实际GDP 季度 GDPC1 FRED',
  youth_unemployment_rate:'青年就业 年轻人 找工作 劳动力 youth jobs labor labour',
  neet_rate:'青年就业 青年NEET 未就业 未在学',
  tertiary_enrollment:'大学 高校 教育 education university college',
  health_expenditure_pct_gdp:'医疗 卫生 健康 healthcare',
  account_ownership_pct:'银行账户 金融服务 普惠金融 finance banking',
  digital_payments_made_pct:'移动支付 电子支付 金融服务 普惠金融 finance',
  internet_users_pct:'上网 网络 联网 数字化 connectivity',
  mobile_subscriptions_per100:'手机 移动电话 通信 数字化 connectivity',
}

export function matchesIndicator(card:Card,query:string):boolean {
  const {indicator_id:id,title,latest}=card
  const fields=[id,bilingual(title),bilingual(metrics[id].label),aliases[id],latest?.source?.code,latest?.source?.system]
  const content=fields.join(' ').toLowerCase()
  return query.normalize('NFKC').replaceAll('失業','失业').trim().toLowerCase().split(/\s+/).every(term=>content.includes(term))
}
