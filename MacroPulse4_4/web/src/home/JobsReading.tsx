import { jobsTitle } from './jobsTitle.ts'
import { ExecutiveLabel } from '../shared/Executive.tsx'
import { ArrowUpRight } from 'lucide-react'
import { useLanguage } from '../shared/Language.tsx'
import { changeDirection, metrics, type Snapshot } from '../shared/model.ts'
import { evidenceStamp } from '../shared/evidence.ts'
import type { Labor, LaborInput } from '../workspace/judgment.ts'
import { gapParts, rateChange } from './jobsSummary.ts'

import './jobsReading.css'

type AvailableInput = LaborInput & {version?:string}
export type JobsData = Labor & {available_inputs?: AvailableInput[]}

const rate=(v:number)=>String(v)+'%'

function movement(value:number,zh:boolean,findings:boolean){
  const {direction,text}=rateChange(value,zh,findings)
  return <strong data-direction={direction}>{text}</strong>
}

export function jobsAnswer(changes:Labor['changes'],zh:boolean,findings:boolean){
  const headline=movement(changes.headline,zh,findings)
  const youth=movement(changes.youth,zh,findings)
  return <p className="storyAnswer" role={findings?'status':undefined}>{zh?
    <>总体失业率{headline}。<br/>15–24 岁青年失业率{youth}。</>:findings?
    <>Overall unemployment {headline}.<br/>The rate for ages 15–24 {youth}.</>:
    <>The headline rate {headline}. For ages 15–24, it {youth}.</>}</p>
}

export function JobsFinding({data}:{data:Labor|null}){
  const {zh}=useLanguage()
  const question=zh?'总体和青年失业率分别怎么变？':'How did overall and youth unemployment change?'
  if(!data)return <div className="storyFinding"><h1>{question}</h1></div>
  const meaning=jobsTitle(data.changes,zh)
  const split=meaning.indexOf('，')
  const {subject,move,amount,unit}=gapParts(data,zh)
  return <div className="storyFinding">
    <p className="storyQuestion"><ExecutiveLabel/> {data.year-1}–{data.year} · {zh?'两组失业率怎么变？':'How did both unemployment rates change?'}</p>
    <h1>{split<0?meaning:<>{meaning.slice(0,split+1)}<span>{meaning.slice(split+1)}</span></>}</h1>
    {jobsAnswer(data.changes,zh,true)}
    <a className="storyProof" href="#story-evidence">
      <span className="storyGap">{subject} <span>{move}{amount&&<b>{amount}</b>}{unit}</span></span>
      <span>{zh?'核对两组原值':'Check both series'} · {data.gaps[0]} → {data.gaps[1]} {zh?'个百分点':'pp'} <ArrowUpRight size={14} aria-hidden="true"/></span>
    </a>
  </div>
}

export function JobsValues({year,inputs,gaps}:{year:number,inputs:LaborInput[],gaps?:number[]}){
  const {zh}=useLanguage()
  const periods=[year-1,year]
  return <table><thead><tr><th scope="col">{zh?'失业率':'Unemployment'}</th>
    {periods.map(y=><th scope="col" key={y}>{y}</th>)}</tr></thead>
    <tbody>{['unemployment_rate','youth_unemployment_rate'].map((indicator,index)=><tr key={indicator}>
      <th scope="row">{index?(zh?'青年':'Youth'):(zh?'总体':'Total')}</th>
      {periods.map(y=>{
        const row=inputs.find(r=>r.indicator_id===indicator&&r.period===y+'-01-01')
        return <td key={y}>{row?rate(row.value):(zh?'缺少':'Unavailable')}</td>
      })}
    </tr>)}</tbody>
    {gaps&&<tfoot><tr><th scope="row">{zh?'青年减总体':'Youth minus overall'}</th>
      {gaps.map((v,i)=><td key={periods[i]}>{v} {zh?'百分点':'pp'}</td>)}</tr></tfoot>}
  </table>
}

export function JobsAvailable({data}:{data:JobsData}){
  const {zh,tr}=useLanguage()
  const inputs=data.available_inputs??[]
  if(!inputs.length)return <p>{zh?'这两年没有可单独核对的原值。':'No individual readings can be verified for these years.'}</p>
  const stamp=evidenceStamp(data)
  return <div className="storyEvidence storyAvailable">
    <h2>{zh?'可核对的原值':'Available original readings'}</h2>
    <JobsValues year={data.year} inputs={inputs}/>
    <p>{zh?'各格按原资料列出。归档版本一致且四个年值齐全时，才计算差值和变化。':
      'Each cell uses its recorded vintage. A common vintage and four annual values are required to calculate the gap and changes.'}</p>
    <details><summary>{zh?'核对每格来源和版本':'Sources and vintages by cell'}</summary>
      <p>{zh?'数据批次':'Data batch'} {stamp.batch} · {zh?'本机读取':'Local read'} {stamp.retrieved}</p>
      {inputs.map(r=><p key={r.period+r.indicator_id}>{tr(metrics[r.indicator_id].label)} · {r.period.slice(0,4)} · {r.source.code} · {r.vintage}{r.version&&r.version!==r.vintage?' · '+r.version:''}</p>)}
    </details>
  </div>
}

export function JobsIssues({issues}:{issues:Labor['issues']}){
  const {zh,tr}=useLanguage()
  return <>{issues.map(i=>{
    const reason=i.reason==='missing'?(zh?'缺少年度观测':'Annual observation missing'):
      i.reason==='vintage'?(zh?'归档版本不一致':'Vintages differ'):
      i.reason==='conflict'?(zh?'记录冲突':'Conflicting records'):
      (zh?'观测未通过口径核对':'Observation failed validation')+' ('+i.reason+')'
    return <p key={i.indicator_id+i.period}>{tr(metrics[i.indicator_id].label)} · {i.period.slice(0,4)} · {reason}</p>
  })}</>
}

export function StoryReading({d,snapshot,findings}:{d:Labor,snapshot:Snapshot,findings:boolean}){
  const {zh}=useLanguage()
  const {gap}=d.changes
  const stamp=findings?evidenceStamp(d):null
  return <section className="storyReading">
    <div>
      <small className="folioLabel">{zh?'02　理解差距':'02　INTERPRETATION'}</small>
      <h2>{zh?'两组数字，两个分母':'Two different denominators'}</h2>
      {!findings&&<p>{zh?'青年失业率与总体失业率的差值（青年减总体）从 '+(d.year-1)+' 年的 '+d.gaps[0]+' 个百分点变为 '+d.year+' 年的 '+d.gaps[1]+' 个百分点。':
        'The youth rate minus the headline rate was '+d.gaps[0]+' percentage points in '+(d.year-1)+' and '+d.gaps[1]+' in '+d.year+'.'}</p>}
      <p>{zh?'总体以全部劳动力为分母，已包含青年。青年指标只看 15–24 岁劳动力。即使失业率下降，也可能有人暂时退出求职。要知道就业人口是否增加，还需要就业人数和劳动参与率。':
        'The headline rate includes young people. The youth rate covers only the labour force aged 15–24. People leaving the labour force can lower unemployment. Check employment counts and participation before concluding that more people found work.'}</p>
      <h3>{zh?'什么会改变这个判断？':'What could change this reading?'}</h3>
      <p>{zh?'等两组年值同时更新，再用相同口径比较。若差距反向变化，或修订改变了原来的方向，就需要重看解释。两年数据无法确认长期趋势或政策效果。':
        'Compare again when both annual rates update. Revisit the interpretation if the gap changes direction or a revision reverses either move. Two years cannot establish a trend or policy effect.'}</p>
    </div>
    <div className="storyEvidence" id="story-evidence" tabIndex={-1}>
      <small className="folioLabel">{zh?'03　核对依据':'03　EVIDENCE'}</small>
      <h2>{zh?'原值与来源':'Values and sources'}</h2>
      <JobsValues year={d.year} inputs={d.inputs} gaps={findings?d.gaps:undefined}/>
      <p>{zh?'图上读数通常保留至多三位小数，变化量和差距都用原值计算。':
        'Chart labels usually show up to three decimals. Changes and gaps use the original values.'}</p>
      <p>{zh?'世界银行 · ILO 年度模型估计':'World Bank · Annual ILO model estimates'}</p>
      {[d.inputs[0],d.inputs[2]].map(r=><a href={'https://data.worldbank.org/indicator/'+r.source.code} target="_blank" rel="noreferrer" key={r.source.code}>
        {r.source.code} <ArrowUpRight size={14}/></a>)}
      <details>
        <summary>{zh?'核对计算与时间':'Check calculations and timing'}</summary>
        <p>{zh?'年变化为本年减上年，差距为青年减总体。差距变动为 ':'Changes are current minus prior. The gap is youth minus headline. Change in gap '} <span data-direction={changeDirection(gap)}>{gap>0?'+':''}{gap} {zh?'个百分点。':'pp.'}</span></p>
        <p>{zh?'资料版本':'Vintage'} {d.inputs[0].vintage} · {zh?'本机读取':'Local read'} {stamp?.retrieved??snapshot.retrieved}</p>
        {stamp&&<p>{zh?'数据批次':'Data batch'} {stamp.batch} · {zh?'方法':'Method'} {d.method}
          {stamp.revision&&' · '+(zh?'批次修订 ':'Batch revision ')+stamp.revision}</p>}
        {d.inputs.map(r=><p key={r.period+r.indicator_id}>{r.source.code} · {r.period.slice(0,4)} · {zh?'发布':'Release'} {r.publication??(zh?'无法核实':'Unverified')} · {zh?'收录':'Collected'} {r.retrieval_time??'—'}</p>)}
      </details>
    </div>
  </section>
}
