import { CrossPlan, type Cross } from './CrossPlan.tsx'
import { useLanguage } from '../shared/Language.tsx'
import { parseQuestion, validYear } from '../research/studyPlan.ts'
import { metrics, type Filter, type Snapshot } from '../shared/model.ts'
import { counterpart } from '../explore/exploration.ts'

const yearOnly=/^(?:那|改成|换成|只看|比较|compare\s+|in\s+)?(\d{4})(?:\s*年)?(?:呢|的?差距|差多少|谁更高|\s*gap)?[?？]?$/i

export function Command({snapshot,scope,text,fill}:{
  snapshot:Snapshot,scope?:Filter,text:string,fill:(s:string)=>void
}){
  const {tr,zh}=useLanguage()
  const params=new URLSearchParams(location.search)
  const asOf=Number(snapshot.retrieved.slice(0,4))
  const {economies}=snapshot
  const pair=scope&&params.get('page')==='comparison'?counterpart(params,scope.country,economies).group:null
  const name=(iso:string)=>tr(economies.find(e=>e.iso===iso)?.name??iso)
  const raw=text.trim()
  const year=raw.match(yearOnly)?.[1]
  const plan=raw.length<=150&&raw.length>0?parseQuestion(raw,asOf):null
  const scoped=year&&scope&&pair?.length===2&&validYear(year)&&Number(year)<=asOf&&
    economies.find(e=>e.iso===pair[0])?.cards.find(c=>c.indicator_id===scope.metric)?.latest?.frequency==='annual'
  const cross:Cross|null=scoped?{topic:'economies',country:pair[0],peer:pair[1],metric:scope.metric,period:{from:year,through:year}}:
    plan&&'topic' in plan&&plan.topic==='economies'?plan:null
  const dates=params.get('opt_interval')?.replace(',',' – ')||
    (params.has('cmp_from')?[params.get('cmp_from'),params.get('cmp_through')].join(' – '):scope?.range)
  return <>
    {scope&&<div className="cmdContext">
      <b>{zh?'当前图':'Current view'}</b>
      {(pair?.length?pair:[scope.country]).map(name).join(' / ')} · {tr(metrics[scope.metric].label)} · {tr(dates??'')}
    </div>}
    {!raw&&<div className="cmdExamples">
      <button onClick={()=>fill(zh?'日本和德国 2023 年的通胀差多少':'What was the 2023 CPI gap between Japan and Germany?')}>{zh?'日德 2023 年通胀差距':'Japan / Germany · CPI 2023'}</button>
      <button onClick={()=>fill(zh?'中国失业率和通胀有什么关系':'How are unemployment and inflation related in China?')}>{zh?'中国失业率与通胀':'China · Jobs and CPI'}</button>
      {pair?.length===2&&<button onClick={()=>fill('2023')}>{zh?'只看 2023 年':'2023 only'}</button>}
    </div>}
    {cross&&<CrossPlan key={text} initial={cross} snapshot={snapshot}/>}
  </>
}
