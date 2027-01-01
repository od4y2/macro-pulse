import { ChartColumn, ChartLine, ChartScatter, ChevronRight, SlidersHorizontal } from 'lucide-react'
import { useLanguage } from '../shared/Language.tsx'

export type AnalysisTool='overview'|'comparison'|'pair'|'factors'

// Each destination is the actual tool, with the current filters or editor.
// No sample question is submitted and no analysis runs on hover.
export function AnalysisIndex({start,resumePair,resumeFactors}:{
  start:(tool:AnalysisTool)=>void, resumePair?:boolean, resumeFactors?:boolean
}){
  const {zh}=useLanguage()
  const tools=[
    {key:'overview',Icon:ChartLine,
      title:zh?'查指标走势':'Track a trend',
      output:zh?'看原始数值和来源':'Values and sources over time'},
    {key:'comparison',Icon:ChartColumn,
      title:zh?'跨国比较':'Compare countries',
      output:zh?'看同一指标的国家差距':'Gaps in one indicator'},
    {key:'pair',Icon:ChartScatter,
      title:resumePair?(zh?'继续双指标分析':'Resume pair'):(zh?'分析两项指标':'Compare indicators'),
      output:zh?'看变化是否同步或滞后':'Correlation and time lags'},
    {key:'factors',Icon:SlidersHorizontal,
      title:resumeFactors?(zh?'继续多因素分析':'Resume model'):(zh?'分析多个因素':'Model several factors'),
      output:zh?'结合通胀看增长与就业':'Growth and jobs, adjusting for inflation'}
  ] as const
  return <div className="analysisIndex" role="group" aria-label={zh?'按分析目标选择工具':'Choose an analysis by goal'}>
    {tools.map(({key,Icon,title,output})=><button type="button" key={key} id={'analyze-'+key}
      className={key==='pair'?'openPair':undefined} onClick={()=>start(key)}>
      <Icon aria-hidden="true" size={24} strokeWidth={1.7}/>
      <strong>{title}</strong>
      <small>{output}</small>
      <ChevronRight aria-hidden="true" size={16}/>
    </button>)}
  </div>
}
