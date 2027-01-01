import { originalQuestion,passQuestion } from '../research/annualQuestion.ts'
import { SaveFinding } from '../workspace/SaveFinding.tsx'
import { features } from '../shared/features.ts'
import { questionHref } from '../research/okun.ts'
import { Challenge, Trial, type ChangeTrial } from './Challenge.tsx'
import { useLanguage } from '../shared/Language.tsx'
import { metrics, type Snapshot } from '../shared/model.ts'
import { guideHref } from '../research/guideRoute.ts'
import { researchNumber } from '../research/researchFormat.ts'
import type { RateEvidence } from '../research/annualGap.ts'
import type { Styles } from './comparisonTypes.ts'
import { executiveSummary } from './executiveSummary.ts'
import './finding.css'
import './comparisonReading.css'

type Props={e:RateEvidence,snapshot:Snapshot}

function useNames({e,snapshot}:Props){
  const {tr}=useLanguage()
  return e.order.map(id=>tr(snapshot.economies.find(a=>a.iso===id)?.name??id))
}

// The figures support the narrative, but do not compete with the headline.
// This is the last shared observation, independent of the plot cursor.
function AnnualEvidence({e,names,styles}:{e:RateEvidence,names:string[],styles?:Styles}){
  const {zh}=useLanguage()
  const {latest,move,order,streak}=e
  const number=(n:number)=>researchNumber(n,3)
  const amount=(n:number)=>n===0?(zh?'持平':'Flat'):(n<0?'−':'+')+number(Math.abs(n))
  const unit=zh?'个百分点':'pp'
  return <div className="annualEvidence">
    <table>
      <caption>{e.intent?(zh?'最近共同年':'Latest matched readings'):(zh?'摘要依据':'Figures behind the summary')}</caption>
      <thead><tr>
        <th scope="col">{zh?'年度读数':'Annual rates'}</th>
        {move&&<th scope="col">{move.before.year}</th>}
        <th scope="col">{latest.year}</th>
        {move&&<th scope="col">{zh?'变化':'Change'} <small>({unit})</small></th>}
      </tr></thead>
      <tbody>
        {names.map((name,i)=><tr key={order[i]}>
          <th scope="row">{styles&&<span className="readingName" aria-hidden="true"><i style={{background:styles[order[i]].color}}/></span>}{name}</th>
          {move&&<td>{number(i?move.before.b:move.before.a)}%</td>}
          <td>{number(i?latest.b:latest.a)}%</td>
          {move&&<td>{amount(i?move.b:move.a)}</td>}
        </tr>)}
        <tr className="gapHistory">
          <th scope="row">{zh?'差距':'Gap'} <small>({unit})</small></th>
          {move&&<td>{number(move.before.distance)}</td>}
          <td>{number(latest.distance)}</td>
          {move&&<td>{amount(move.delta)}</td>}
        </tr>
      </tbody>
    </table>
    <small>{streak&&streak.steps>=2&&<>{streak.start.year}{zh?' 年两国相差 ':' gap '}{number(streak.start.distance)} {unit}{zh?'。':'. '}</>}
      {zh?'差距取两国读数之差的绝对值。所有变化均按原值计算后再四舍五入。':
        'The gap is the absolute difference. Changes use unrounded values.'}</small>
  </div>
}

export function Finding({e,snapshot,lab=false,onOmit,five}:Props&{lab?:boolean,onOmit?:(y?:string)=>void,five?:ChangeTrial['five']}){
  const {zh,tr}=useLanguage()
  const names=useNames({e,snapshot})
  const {metric,total,window,latest,lastYear}=e
  const label=tr(metrics[metric].label)
  const story=executiveSummary(e,names,label,zh)
  const years=total.first===total.last?total.first:total.first+'–'+total.last
  const selected=typeof window==='string'?tr(window):window.from+'–'+window.through
  const missing=e.missing.includes(lastYear!)
  const lastMissing=e.excluded.find(row=>row.year===lastYear)?.missing.map(iso=>names[e.order.indexOf(iso)])
  const clause=story.title.indexOf('，')
  const trial=e.intent==='mean'&&onOmit&&<Trial e={e} names={names} change={onOmit} five={five}/>
  return <div className="finding41" data-gap-years={!lab&&!e.intent&&e.move?true:undefined}>
    <div className="insightStamp">
      <strong>{e.origin?(zh?'五年对照':'Five-year trial'):e.omit?(zh?'临时对照 · 去掉 ':'Trial · excluding ')+e.omit:zh?'执行摘要':'Executive summary'}</strong>
      <span>{e.synthetic&&(zh?'合成演示 · ':'Synthetic demo · ')}{names.join(zh?'与':' / ')} · {label}</span>
      <span>{e.timeMode==='matched'&&e.rows.map(r=>r.year).join(' / ')+' · '}{(e.missing.length>0||e.omit)&&<>{selected} · {zh?'共同期 ':'Matched '}</>}{years} · {total.n}{typeof window!=='string'&&(e.missing.length>0||e.omit)?'/'+(+window.through- +window.from+1):''}{zh?' 期':' yrs'}</span>
    </div>
    <div className="summaryText" aria-live="polite" aria-atomic="true">
      <h3 data-goal={total.n===1?'last':e.intent} id={lab?undefined:'cmp-finding'} tabIndex={lab?undefined:-1}>
        {missing&&total.n>1&&<small>{zh?'最近共同年 ':'Latest matched year '}{latest.year}</small>}
        {clause<0?story.title:<>{story.title.slice(0,clause+1)}<strong>{story.title.slice(clause+1)}</strong></>}
      </h3>
      {!e.omit&&!e.origin&&trial}
      <p>{story.text}</p>
      {!e.intent&&total.n>1&&Math.abs(total.gap)<.005&&<small>
        {total.gap?(zh?'均值近似持平':'Means nearly tied'):zh?'均值完全持平':'Equal means'} · {e.order.join(' − ')} {researchNumber(total.gap,10)} {zh?'个百分点':'pp'}
      </small>}
      {story.perspective&&!e.omit&&<p>{story.perspective}</p>}
      {!!e.missing.length&&<small>{missing&&<>{lastYear}{zh?' 年缺少'+lastMissing?.join('、')+'的数据。':' data missing for '+lastMissing?.join(' and ')+'. '}</>}
        {e.missing.join(', ')} · {zh?'缺失年份不计入均值，连续变化从缺口后重算。':'Unmatched years are excluded from averages and interrupt consecutive changes.'}</small>}
    </div>
    {(e.omit||e.origin)&&trial}
    {!lab&&!e.intent&&e.move&&<div className="gapYears">
      <span>{zh?'两国差距 · 百分点':'Gap · percentage points'}</span>
      <div><time>{e.move.before.year}</time><b>{researchNumber(e.move.before.distance,3)}</b></div>
      <span aria-hidden="true">→</span>
      <div><time>{latest.year}</time><b>{researchNumber(latest.distance,3)}</b></div>
    </div>}
    {lab&&<AnnualEvidence e={e} names={names}/>}
    {lab&&features.B&&<SaveFinding key={e.id} question={originalQuestion()||undefined} e={{kind:'gap',data:e}}/>}
  </div>
}

export function FindingNext({e,snapshot,styles}:Props&{styles:Styles}){
  const {zh}=useLanguage()
  const names=useNames({e,snapshot})
  const {order,metric,total,window}=e
  const question=features.B&&questionHref(e)
  const href=guideHref({topic:'economies',country:order[0],peer:order[1],metric,
    intent:e.intent,timeMode:typeof window==='string'?undefined:e.timeMode,members:e.members,omit:e.omit,sample:e.sample,ten:e.ten,requested:e.requested,
    period:typeof window==='string'?{from:e.sample?.[0]??total.first,through:e.sample?.at(-1)??total.last}:window})
  return <>
    <AnnualEvidence e={e} names={names} styles={styles}/>
    <div className="findingActions"><Challenge e={e} names={names}/></div>
    <div className="findingNext">
      {features.B&&<SaveFinding question={originalQuestion()||undefined} e={{kind:'gap',data:e}}/>}
      {question&&<a className="okunLink" href={question}>{zh?'检验增长与失业率变化':'Test growth and unemployment'} →</a>}
      <a href={href} onClick={()=>passQuestion(href,originalQuestion())}>{e.omit||e.origin?(zh?'核对所选样本':'Check the selected sample'):zh?'核对两国差距':'Check the gap'} →</a>
    </div>
  </>
}
