import { useLanguage } from '../shared/Language.tsx'
import { studyAnswer, studyDetails } from './studyReading.ts'
import type { StudyData } from './studyEvidence.ts'

export function StudyFacts({d}:{d:StudyData}){
  const {zh}=useLanguage()
  const {topic,country,year,start,end,rows,supplement:s,stamp}=d
  const n=rows.filter(r=>r.a!==null&&r.b!==null).length
  return <>
    <h3>{country} · {topic==='jobs'&&rows.length===1?(zh?'未记录历史窗':'No historical window'):start+'–'+end} · {year} · n = {n}/{rows.length}</h3>
    <strong>{studyAnswer(d,zh)}</strong>
    {studyDetails(d,zh).map(line=><p key={line}>{line}</p>)}
    <small>{d.rule} · {stamp.batch.slice(0,12)} · {stamp.retrieved} {d.sample} {s&&'WDI / ILOEST · '+s.source+' · '+s.collected}</small>
    <details><summary>{zh?'逐年原值与版本':'Annual inputs and vintages'}</summary>
      <p>{topic==='jobs'?'ΔU / ΔY (pp)':topic==='shares'?(zh?'推算值 % / 残差（百分点）':'Implied % / residual (pp)'):
        topic==='prices'?(zh?'通胀率 % / 指数':'Inflation % / index'):topic==='rates'?(zh?'利率变化 / 增速变化（百分点）':'Δ policy / Δ growth (pp)'):
        'GDP % / '+(d.alternate?'U %':'ΔU (pp)')}</p>
      {rows.map(r=><div key={r.year}>
        <b>{r.year} · {r.a??'—'} / {r.b??'—'}</b>{' '}{r.issue?(r.issue==='vintage'?(zh?'归档版本不一致':'Vintages differ'):(zh?'缺值或冲突':'Missing or conflicting')+' · '+r.issue):r.a===null||r.b===null?(zh?'缺值或断链':'Gap or broken chain'):''}
        {r.inputs.map((p,i)=><small key={i}>{p?p.period.slice(0,7)+' · '+p.value+'% · '+p.provider+' '+p.code+' · '+p.vintage+
          ('version' in p&&p.version!==p.vintage?' · '+p.version:'')+(p.evidence_label==='synthetic'?' · synthetic':''):'—'}</small>)}
      </div>)}
    </details>
  </>
}
