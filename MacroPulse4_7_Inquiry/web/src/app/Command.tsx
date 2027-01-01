import { useInquiry } from '../research/Inquiry.tsx'
import { CrossPlan, type Cross } from './CrossPlan.tsx'
import { useLanguage } from '../shared/Language.tsx'
import { parseQuestion, validYear } from '../research/studyPlan.ts'
import { metrics, validCalendar, type Filter, type Snapshot } from '../shared/model.ts'
import { counterpart } from '../explore/exploration.ts'
import { exploreInterval } from '../explore/exploreInterval.ts'
import { calendarWindow } from '../comparison/comparisonModel.ts'
import { studyInput } from '../home/storyRoute.ts'
import { shareLabels, shareLink } from '../explore/laborShares.ts'
import { passQuestion,readAnnual } from '../research/annualQuestion.ts'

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
  const lookup=plan&&'topic' in plan&&plan.topic==='shares'?plan:null
  const country=lookup?.country||scope?.country||studyInput(params,economies).country
  const current=scope&&economies.find(e=>e.iso===scope.country)?.cards.find(c=>c.indicator_id===scope.metric)
  const scoped=year&&scope&&pair?.length===2&&validYear(year)&&Number(year)<=asOf&&current?.latest?.frequency==='annual'
  const settings=readAnnual(params)
  const window=pair&&calendarWindow(params)
  let period=lookup?.period
  if(lookup&&!period&&scope?.country===country&&current?.latest?.frequency==='annual'){
    // Never turn a sparse list of shared years into a continuous interval.
    if(params.get('page')==='comparison'){
      if(window&&settings&&(!settings.members||settings.members.length===+window.through-+window.from+1))period=window
    }else{
      const cal=params.get('opt_calendar')
      if(!cal||validCalendar(cal,scope.range)&&params.getAll('opt_calendar').length===1){
        const interval=exploreInterval(cal?{...current,calendar:cal}:current,scope.range,params)
        if(!interval.invalid&&!interval.reason)period={from:interval.start.period.slice(0,4),through:interval.end.period.slice(0,4)}
      }
    }
  }
  const parsedCross=plan&&'topic' in plan&&plan.topic==='economies'?plan:null
  const cross:Cross|null=scoped?{topic:'economies',country:pair[0],peer:pair[1],metric:scope.metric,period:{from:year,through:year},timeMode:'fixed',intent:settings?.intent??'last'}:
    parsedCross&&!parsedCross.timeMode&&settings?.timeMode&&window&&pair?.[0]===parsedCross.country&&pair[1]===parsedCross.peer&&
    parsedCross.metric===scope?.metric&&parsedCross.period?.from===window.from&&parsedCross.period.through===window.through
      ?{...parsedCross,timeMode:settings.timeMode,members:settings.members,
        ...(parsedCross.intent===settings.intent?{ten:settings.ten,requested:settings.requested}:{})}:parsedCross
  const answer=useInquiry(snapshot,cross||lookup?'':raw,true)
  const dates=params.get('opt_interval')?.replace(',',' – ')||
    (params.has('cmp_from')?[params.get('cmp_from'),params.get('cmp_through')].join(' – '):scope?.range)
  return <>
    {answer.result}
    {scope&&!answer.result&&!cross&&!lookup&&<div className="cmdContext">
      <b>{zh?'当前图':'Current view'}</b>
      {(pair?.length?pair:[scope.country]).map(name).join(' / ')} · {tr(metrics[scope.metric].label)} · {tr(dates??'')}
    </div>}
    {plan&&'topic' in plan&&plan.topic==='okun'&&!plan.period&&!plan.omitYear&&
      economies.some(e=>e.iso===plan.country)&&<section className="cmdPlan">
        <strong>{name(plan.country)} · {zh?'实际 GDP 增速与失业率':'Real GDP growth and unemployment'}</strong>
        <div><a href={'?story=growth&country='+plan.country}>{zh?'比较失业率年差与水平':'Compare changes and levels'} →</a></div>
      </section>}
    {!cross&&/^(?:去掉|剔除|排除|omit |exclude |remove )\s*\d{4}/i.test(raw)&&
      <p role="status">{zh?'先选两个经济体、年度指标和比较期。在均值结果中点要去掉的共同年份。':'Choose two economies, an annual indicator and a period. Omit a shared year from the average result.'}</p>}
    {lookup&&economies.some(e=>e.iso===country)&&<section className="cmdPlan">
      <strong>{zh?'补充资料':'Supplement'} · {name(country)} · {shareLabels[lookup.share][zh?0:1]}</strong>
      <div><a href={shareLink(lookup.share,country,period)} onClick={e=>passQuestion(e.currentTarget.search,raw)}>
        {zh?'核对年值':'View annual data'} {period&&[...new Set([period.from,period.through])].join('–')} →</a></div>
    </section>}
    {!raw&&<div className="cmdExamples">
      {economies.some(e=>e.iso===country)&&<button onClick={()=>fill(zh?name(country)+shareLabels.check[0]:shareLabels.check[1].slice(0,-1)+' in '+name(country)+'?')}>
        {name(country)} · {zh?'失业率与就业占比':'Unemployment & employment share'}</button>}
      {['CHN','JPN'].every(iso=>economies.find(e=>e.iso===iso)?.cards.some(c=>c.indicator_id==='cpi_inflation'&&c.latest))&&
        <button onClick={()=>fill(zh?'中国和日本过去十年平均通胀率谁高？':'Which had higher average inflation over the past ten years, China or Japan?')}>
          {zh?'中日十年通胀均值':'China vs Japan · 10-year mean inflation'}</button>}
      <button onClick={()=>fill(zh?'日本和德国 2023 年的通胀差多少':'What was the 2023 CPI gap between Japan and Germany?')}>{zh?'日德 2023 年通胀差距':'Japan / Germany · CPI 2023'}</button>
      <button onClick={()=>fill(zh?'中国失业率和通胀有什么关系':'How are unemployment and inflation related in China?')}>{zh?'中国失业率与通胀':'China · Jobs and CPI'}</button>
      {pair?.length===2&&<button onClick={()=>fill('2023')}>{zh?'只看 2023 年':'2023 only'}</button>}
    </div>}
    {!answer.result&&plan&&'error' in plan&&(plan.repair?<CrossPlan key={text} question={raw} initial={plan.repair} snapshot={snapshot}/>:
      plan.mismatch&&<p role="status">{plan.mismatch.label[zh?0:1]}</p>)}
    {cross&&<CrossPlan key={text} question={raw} initial={cross} snapshot={snapshot}/>}
  </>
}
