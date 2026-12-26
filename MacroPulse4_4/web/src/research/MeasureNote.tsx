import { explainMetric } from './IndicatorPlan.tsx'
import { useState } from 'react'
import { useLanguage } from '../shared/Language.tsx'
import { metrics, type Metric, type Economy } from '../shared/model.ts'

export const laborGap = [
  '就业人口占比和劳动参与率都以相应年龄人口为分母，分子分别是就业人口和劳动力。主库缺少这两项。100% 减失业率只得到劳动力中的就业占比。',
  'Employment and participation ratios divide employed people and the labour force respectively by the population of the specified age. Both series are missing. Subtracting unemployment from 100% gives only the employed share of the labour force.'
] as const
const meaning:Partial<Record<Metric,readonly [string,string]>> = {
  gdp_real_level_usa:['美国季度实际产出。与年频数据比较须核对聚合方式和缺季。','US quarterly real output. Check aggregation and missing quarters before annual comparisons.'],
  policy_rate_international:['跨国政策利率来自 BIS，各国政策工具不同。','BIS policy rates track different instruments across economies.'],
}
export function MeasureNote({economies,cross,axes,countries}:{economies:Economy[],cross:boolean,axes:string[],countries?:string[]}){
  const {zh,tr}=useLanguage()
  const [show,toggle]=useState(false)
  const keys=Array.from(new Set(axes)).filter((key):key is Metric=>Object.hasOwn(metrics,key))
  const labor=keys.some(k=>k.includes('unemployment')||k==='neet_rate')
  return <div className="measureNote">
    <label className="labCheck"><input type="checkbox" checked={show} onChange={e=>toggle(e.target.checked)}/>
      {zh?'核对所选指标的口径':'Check measure definitions'}</label>
    {show && <div>
      {keys.map(key=>{
        const iso=countries?.[axes.indexOf(key)]
        const available=economies.filter(e=>(!countries||e.iso===iso)&&e.cards.some(c=>c.indicator_id===key&&c.latest))
        const raw=available[0]?.cards.find(c=>c.indicator_id===key)?.latest
        return <p key={key}><strong>{iso&&iso+' · '}{tr(metrics[key].label)}</strong>　{meaning[key]?.[zh?0:1]??explainMetric(key,zh)}
          {' '}{cross?<>{zh?'有数据的经济体':'Available in'} · {available.map(e=>e.iso).join(', ')||(zh?'无':'None')}</>:
          raw?<>{raw.source.code} · {tr(raw.frequency)} · {tr(raw.unit_display)} · {raw.period}
            {raw.source_url && <> · <a href={raw.source_url} target="_blank" rel="noreferrer">{zh?'查看来源':'Source'}</a></>}</>:
            (zh?'当前经济体缺少该序列。':'No series for this economy.')}</p>
      })}
      {labor && <p>{laborGap[zh?0:1]} {zh?'此处失业率为年度模型估计。月度调查需另行对照。':'Unemployment here uses annual model estimates. Compare monthly surveys separately.'}</p>}
      <small>{cross?(zh?'按所选经济体列出覆盖范围。':'Coverage for the selected economies. '):
        (zh?'以上显示当前经济体的最近观测。':'Latest observations for this economy. ')}
        {zh?'回归样本以运行结果中的配对表为准。':'Check the matched pairs for the fitted sample.'}</small>
    </div>}
  </div>
}
