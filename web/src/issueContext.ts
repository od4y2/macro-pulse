import {pairedHistory,type Readings} from './briefingEvidence.ts'
import {percent, type BriefingStory} from './briefingStory.ts'

// Match the dated question to a separate, live, like-for-like comparison.
// Keep publication vintages and survey definitions out of the local arithmetic.
export function issueContext(iso:string,data:Readings,chart:BriefingStory['chart'],zh:boolean){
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
  const rate=percent(other.value)
  const growth=percent(g.value)
  const initial=percent(first.b)
  const start=percent(first.a)
  let note:string|null=null
  switch(iso){
    case 'CHN':
      note=zh?`${base}–${end} 年，实际产出累计变化 ${compound('a')}，居民消费价格累计变化 ${compound('b')}。消费价格无法反映工厂收款速度，所以上文另查了账期。`:
        `In ${base}–${end} output changed by ${compound('a')} and consumer prices by ${compound('b')}. Consumer prices cannot measure collection delays, which is why the feature checks receivables directly.`
      break
    case 'JPN':
      note=zh?`以 ${base} 年为起点，到 ${end} 年消费价格累计变化 ${compound('b')}。比较长期购买力，要把工资也换算到同一基期，并用同一物价口径。`:
        `Consumer prices changed by ${compound('b')} from ${base} to ${end}. Long-run real pay needs a common base and a consistent price index.`
      break
    case 'DEU':
      note=zh?`把 ${base} 年的实际 GDP 设为 100，按各年增速连乘，${end} 年为 ${window.reduce((v,p)=>v*(1+p.a/100),100).toFixed(2)}。回到 100 才算收复这段时间的产出损失。`:
        `Indexing real GDP to 100 in ${base} puts ${end} at ${window.reduce((v,p)=>v*(1+p.a/100),100).toFixed(2)}. A positive annual growth rate can still leave output below its earlier level.`
      break
    case 'USA':
      note=zh?`${first.year} 到 ${end} 年，失业率从 ${initial} 变为 ${rate}，同期 GDP 年增速从 ${start} 变为 ${growth}。失业率只显示结果，招聘和离职记录揭示岗位如何流动。`:
        `In ${first.year}–${end}, unemployment moved from ${initial} to ${rate} and growth from ${start} to ${growth}. Hiring and separation flows show how people move between jobs.`
      break
    case 'GBR':
      note=zh?`本批世界银行序列的 ${end} 年 GDP 增速为 ${growth}。上文人均指标统一采用英国蓝皮书版本，版本修订会影响总量增速，不能跨版本倒算人口变化。`:
        `World Bank GDP growth for ${end} is ${growth} here. The per-person figures use one ONS Blue Book vintage. Mixing releases can distort implied population growth.`
      break
    case 'BRA':
      note=zh?`${end} 年消费价格上涨幅度为 ${rate}，${base}–${end} 年累计变化 ${compound('b')}。丰收影响的是部分商品，房租和服务价格也进入家庭账单。`:
        `Consumer inflation was ${rate} in ${end}, with a cumulative change of ${compound('b')} since ${base}. The harvest affects only part of a household budget that includes rent and services.`
      break
    case 'KOR': {
      const youth=data.youth_unemployment_rate
      if(youth && youth.year===end && youth.source===other.source)
        note=zh?`${end} 年青年失业率为 ${percent(youth.value)}，总体为 ${rate}。这里按劳动力计算，上文的就业率看的是同龄人口中有工作的人占多少。`:
          `In ${end}, youth unemployment was ${percent(youth.value)} versus ${rate} overall. The denominator here is the labour force. The employment shares above use the population of each age group.`
      break
    }
    case 'MEX':
      note=zh?`${first.year} 到 ${end} 年，GDP 年增速从 ${start} 变为 ${growth}，失业率从 ${initial} 变为 ${rate}。这两条线都不记录工时是否充足。`:
        `From ${first.year} to ${end} annual growth moved from ${start} to ${growth}, and unemployment from ${initial} to ${rate}. Neither series measures unmet demand for hours.`
      break
    case 'ZAF':
      note=zh?`最近三个可比年度中，失业率最低也有 ${percent(Math.min(...window.map(p=>p.b)))}。季度失业率变动要放在这一长期背景下理解。`:
        `The lowest unemployment rate in these three years was ${percent(Math.min(...window.map(p=>p.b)))}. Quarterly changes need to be read against that persistent level.`
      break
    case 'IND':
      note=zh?`${end} 年实际 GDP 增速为 ${growth}。国际口径失业率为 ${rate}，与印度 PLFS 的活动状态和调查范围有区别。两者都无法单独说明有多少人能按月领薪。`:
        `Growth was ${growth} in ${end}. International unemployment of ${rate} uses a different definition from PLFS. Neither figure identifies regular wage earners.`
  }
  return {chart:{g,other,pairs},note}
}
