import { useLanguage } from '../../shared/Language.tsx'
import { paceSummary, type growthPace } from '../../workspace/insights.ts'
import { researchNumber } from '../researchFormat.ts'
import type { PairView } from './pairReading.ts'
import { showInsights } from '../../shared/display.ts'
import '../../workspace/insights.css'

type Evidence={
  version:string,n:number,r:number|null,full:number,first:string|null,last:string|null,
  countries:string[],frequency:string,annual:boolean,gaps:number[],removed:string[],
  aggregation:{axis:string,size:number,members:{country:string,year:string,count:number|null}[]}[],
  complete:boolean,synthetic:boolean,opposite:string[]|null,
  sensitivity:{years:number[],n:number,r:number|null}|null,
  outliers:{axis:string,year:number,value:number,n:number,median:number,mad:number}[],
  pace:(NonNullable<ReturnType<typeof growthPace>>&{unmatched:number[]})|null,
}
export type PairEvidence={all:Evidence}&Partial<Record<PairView,Evidence>>

export function PairAudit({evidence:d,sources,embedded=false}:{evidence?:Evidence,sources?:string[][],embedded?:boolean}){
  const {tr,zh}=useLanguage()
  if(!d)return null
  const {pace,sensitivity:trial}=d
  const list=(items:(string|number)[])=>items.join(zh?'、':', ')||(zh?'无':'None')
  const dates=(items:string[])=>list(items.map(s=>d.annual?s.slice(0,4):s))
  const given=(n:number|null)=>n===null?'—':researchNumber(n,3)
  const ref=(label:string,years:number[])=><p>{label} · n = {years.length} · {list(years)}</p>
  return <div className="pairAudit" data-reading={d.version}>
    {!embedded&&<strong>{list(d.countries)} · {tr(d.frequency)} · {d.first??'—'} – {d.last??'—'} · n = {d.n}/{d.full} · r = {given(d.r)}</strong>}
    {!!d.removed.length&&<p>{zh?'本次筛选排除的 Y 期':'Y periods excluded by this check'} · {dates(d.removed)}</p>}
    {!!d.gaps.length&&<p>{zh?'完整样本中间缺少配对的年份':'Gaps within the full sample'} · {list(d.gaps)} · {zh?
      '滞后和变化按日历计算，缺年不补零、不跨缺口接续。':
      'Lags and changes follow the calendar. Missing years are never filled with zeros or bridged.'}</p>}
    {showInsights&&(d.opposite?<p className="pairContrary">{zh?'反例':'Exceptions'} · {d.opposite.length}/{d.n} · {dates(d.opposite)}
      {!embedded&&(zh?'。两项相对各自均值的偏差乘积与 r 异号。':'. The product of deviations from the two means has the opposite sign to r.')}</p>:
      !embedded&&<p>{zh?'少于 5 组、无有效系数或 |r| 小于 0.1 时，不判断方向或统计反例。':
        'Direction and exceptions require at least five pairs and a defined |r| of 0.1 or more.'}</p>)}
    {d.aggregation.map(leg=><div key={leg.axis} className="pairMembers">
      <strong>{leg.axis.toUpperCase()} · {leg.size===12?(zh?'各年纳入月份数':'Months contributing to each annual mean'):
        (zh?'各年纳入季度数':'Quarters contributing to each annual mean')}</strong>
      <p>{d.complete?(zh?'要求全年观测齐全。':'Complete years only. '):
        (zh?'仅按实际观测期求年均，允许不足全年。':'Means use available periods, including partial years. ')}
        {leg.size===12&&(zh?'跨国比较页要求每年 12 个月齐全，同一年的入样结果可能不同。':
          'The country comparison page requires all 12 months, so it may include different years.')}</p>
      <p>{leg.members.map(m=>m.country+' '+m.year+' ('+(m.count??'—')+'/'+leg.size+')').join(' · ')}</p>
    </div>)}
    {showInsights&&!!d.outliers.length&&<>
      <strong>{zh?'哪些观测偏离了此前的常见水平？':'Which values stand out from the preceding years?'}</strong>
      {d.outliers.map(e=><p className="pairOutlier" key={e.axis+e.year}>{e.year} · {e.axis.toUpperCase()} = {researchNumber(e.value,3)}
        {' · '}{zh?'前期中位数':'Prior median'} {researchNumber(e.median,3)} · MAD {researchNumber(e.mad,3)} · n = {e.n}</p>)}
      <small>{zh?'每个指标分别看此前十个日历年。至少八年有值且中位绝对偏差 MAD 大于零，偏离中位数超过 3 × 1.4826 × MAD 时标记。标记不改变样本，不能据此判定数据有误。':
        'For each measure we require eight of the prior ten calendar years and a positive median absolute deviation (MAD). Values over 3 × 1.4826 × MAD from the median are flagged. They remain in the sample and may be valid.'}</small>
    </>}
    {showInsights&&d.annual&&d.opposite&&<>
      <strong>{zh?'逐年试删会改变相关系数吗？':'How sensitive is the correlation to individual years?'}</strong>
      <p className="pairTrial">{trial?<>{zh?'首次触发条件的 Y 年为 '+trial.years[0]+'。试删 '+list(trial.years)+' 年':
        'First trigger in '+trial.years[0]+'. Omitted Y years · '+list(trial.years)}
        {' · n = '}{d.n} → {trial.n} · r = {given(d.r)} → {given(trial.r)}
        {trial.years.length>1&&(zh?'。紧邻次年共用变化基期，一并剔除。':'. The next year shares the base and is omitted too.')}</>:
        (zh?'逐年试删未触发敏感性条件。':'No omission triggered the sensitivity rule.')}</p>
      <small>{zh?'按 Y 年先后复算，r 变号、归零、无法计算或变化幅度超过原绝对值的一半时停止。敏感年份与单项异常分开检查，均不能证明因果。':
        'We stop at the first sign change, zero, undefined result or shift exceeding half the original |r|. Sensitivity and unusual values are separate checks. Neither establishes cause.'}</small>
    </>}
    {showInsights&&pace&&<div className="pairPace">
      <strong>{zh?'增长速度与失业率年度变化':'Growth and annual changes in unemployment'}</strong>
      <p>{paceSummary(pace,zh)}</p>
      {ref(zh?'正增长且放缓':'Positive and slower',pace.slower.years)}
      {ref(zh?'正增长且持平或加快':'Positive and steady or faster',pace.steady.years)}
      {ref(zh?'零增长或负增长':'Zero or negative growth',pace.nonpositive)}
      {!!pace.unmatched.length&&ref(zh?'缺少相邻年份':'Missing adjacent years',pace.unmatched)}
      <small>{zh?'与上一公历年实际 GDP 增速比较。描述性分组不能划定官方经济周期或证明因果。':
        'Compared with real GDP growth in the previous calendar year. These groups neither define official cycles nor establish cause.'}</small>
    </div>}
    {sources?.map((records,index)=><p key={index}>{zh?'来源':'Source'} {index?'Y':'X'} · {list(records)}</p>)}
    <small>{d.version} · {zh?'按未舍入值判断，r 通常显示三位小数。复核 ZIP 从完整样本开始，请恢复相同筛选。':
      'Checks use unrounded values. We usually show r to three decimals. ZIP review starts with the full sample. Restore the same filter to compare.'}</small>
  </div>
}
