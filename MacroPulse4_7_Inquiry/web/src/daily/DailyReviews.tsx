import { useLanguage } from '../shared/Language.tsx'
import { dailyHref, type DailyReview, type DailyTimeline, type Issue } from './dailyModel.ts'

const gaps={
  revision:['依据有修订。保留原判断与原线，等待复核。','Evidence revised. Keep the original call and threshold pending review.'],
  source:['来源缺失或滞后，无法核实全部依据。','Missing or stale sources prevent verification.'],
  expired:['观察期已过，后续资料不能补作当时的证据。','The window closed. Later records cannot substitute for missing evidence.'],
  rule:['判据或版本有变化，需要按原规则核对。','The criteria or version changed. Recheck against the original rule.'],
  evidence:['本期缺少可比的复核依据。','No comparable review evidence in this edition.'],
  conflict:['原判据与本期证据无法相互核实。','The evidence does not verify the published call under the original rule.'],
}

export function reviewLabel(state:string,zh:boolean){
  const labels:Record<string,string[]>={
    '待验证':['待验证','Pending'],'支持':['支持原推论','Supports the original hypothesis'],
    '削弱':['削弱原推论','Weakens the original hypothesis'],'证据混合':['证据混合','Mixed evidence'],
    '资料不足':['资料不足','Insufficient data'],'待复核':['待复核','Review required'],'已过期':['已过期','Expired'],
  }
  return labels[state]?.[zh?0:1]??state
}

function Evidence({edition,ids}:{edition:string,ids:string[]}){
  return <div className="reviewSources">{ids.map(id=><a key={id} href={dailyHref(edition,'entry',id)}>{id}</a>)}</div>
}

export function Review({track:t,review:r,compact=false}:{track:DailyTimeline,review:DailyReview,compact?:boolean}){
  const {zh,tr}=useLanguage()
  const funding=t.id==='us-funding'
  const complete=['支持','削弱','证据混合'].includes(r.state)
  const next=r.gap?gaps[r.gap][zh?0:1]:complete?(zh?'本项已完成复核，未另定下一次检查。':'Review complete. No further check has been scheduled.'):tr(t.next)
  const counts=funding&&t.test.limit!==undefined?r.days.filter(d=>d.tail>t.test.limit!&&Math.abs(d.change)<=2).length:0
  const explanation=r.gap?gaps[r.gap][zh?0:1]:!funding?tr(r.update):
    r.state==='支持'?(zh?'三天均未超过原线。':'All three spreads were at or below the original threshold.'):
    r.state==='削弱'?(zh?'高价端反复超线。':'The upper tail repeatedly exceeded the threshold.'):
    r.state==='证据混合'?(zh?'未满足支持或削弱条件。':'Neither decision rule was met.'):tr(r.update)
  return <div className="dailyVerdict">
    <strong>{reviewLabel(r.state,zh)} · {r.through}</strong>
    <p>{explanation}</p>
    {funding && <>
      <p>{zh?'原推论是若利率整体调整，利差不应持续扩大。':'The hypothesis predicts no sustained widening from a general rate shift.'}
        {zh?'按超线次数判断，无需逐日走高。':' Count threshold crossings, regardless of whether spreads rise each day.'}</p>
      <p>{zh?'冻结利差线':'Frozen spread threshold'} {t.test.limit} {tr('基点')} · {t.test.day}
        {' · '}{r.days.length}/3 {zh?'有效日':'effective days'}
        {r.days.length<3?(zh?'，还缺 '+(3-r.days.length)+' 天':', '+(3-r.days.length)+' missing'):
          (zh?'，其中 '+counts+' 天超线且 SOFR 变动绝对值 ≤ 2 基点':', '+counts+' above with |ΔSOFR| ≤ 2 bp')}</p>
      {r.days.map(day=><p key={day.id}>{day.day} · {zh?'利差':'Spread'} {day.tail} {tr('基点')} · ΔSOFR {day.change} {tr('基点')}</p>)}
    </>}
    {!compact && <>
      <p>{zh?'证据截止':'Cutoff'} · {r.cutoff}</p>
      <Evidence edition={r.edition} ids={r.evidence}/>
      {r.gap&&r.archivedState&&<details><summary>{zh?'本期原判与说明':'Published call and rationale'}</summary>
        <p>{reviewLabel(r.archivedState,zh)} · {tr(r.archivedUpdate)}</p></details>}
      <p>{zh?'下一次看':'Next check'} · {next}</p>
    </>}
  </div>
}

export function DailyReviews({issue:d}:{issue:Issue}){
  const {tr,zh}=useLanguage()
  const tracks=d.timelines??[]
  return <section className="gridTable dailyReview">
    <h3>{zh?'跨期复核':'Follow-up reviews'}</h3>
    <p>{zh?'按原判据复查所有猜想，证据变化不能证明因果。':'All questions use their original criteria. Changes in evidence do not establish causation.'}</p>
    {(!tracks.length || d.links.some(c=>!tracks.some(t=>t.id===c.id&&t.editions.includes(d.edition))))&&
      <p>{zh?'部分原期或判据无法核实，请回到原期阅读。':'Some origins or criteria cannot be verified. Read the original edition.'}</p>}
    {tracks.map(t=><article key={t.edition+t.id}>
      <h4><a href={dailyHref(t.edition,'idea',t.id)}>{tr(t.title)}</a></h4>
      <div className="reviewPair">
        <div>
          <strong>{zh?'初判':'Original'} · {t.as_of} · {reviewLabel(t.state,zh)} · v{t.rule_version}</strong>
          <p>{tr(t.hypothesis)}</p>
          <p>{tr('另一种解释')} · {tr(t.alternative)}</p>
          <details><summary>{zh?'原判据与依据':'Original criteria and evidence'}</summary>
            <p>{tr('什么会支持')} · {tr(t.support)}</p>
            <p>{tr('什么会削弱')} · {tr(t.weaken)}</p>
            <Evidence edition={t.edition} ids={t.origin}/>
          </details>
        </div>
        <Review track={t} review={t.reviews.at(-1)!}/>
      </div>
      {t.reviews.length>2&&<details><summary>{zh?'中间变化':'Intervening changes'} · {t.reviews.length-2}</summary>
        {t.reviews.slice(1,-1).map(r=><Review key={r.edition} track={t} review={r}/>)}
      </details>}
    </article>)}
  </section>
}
