import { useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { Dialog } from '../app/Panels.tsx'
import { useLanguage } from '../shared/Language.tsx'
import { metrics } from '../shared/model.ts'
import { researchNumber } from '../research/researchFormat.ts'
import { backupBoundary, JournalLink } from './JournalLink.tsx'
import { appendFinding } from './findingJournal.ts'
import { reopen, type Evidence } from './findingEvidence.ts'

export function SavedFacts({e}:{e:Evidence}){
  const {zh,tr}=useLanguage()
  if(e.kind==='gap'){
    const d=e.data,{latest:l,move:m,window:w}=d
    return <>
      <h3>{d.order.join(' / ')} · {tr(metrics[d.metric].label)} · {typeof w==='string'?tr(w):w.from+'–'+w.through}</h3>
      <p>{zh?'两国的差距如何变化？':'How has the distance between the two rates changed?'}</p>
      <p>{l.year} · |{l.a}% − {l.b}%| = <b>{l.distance} {zh?'个百分点':'pp'}</b>
        {m&&<> · {m.before.year} → {l.year} {m.delta>0?'+':''}{m.delta} {zh?'个百分点':'pp'}</>}</p>
      <small>{d.synthetic&&(zh?'合成演示 · ':'Synthetic demo · ')}{d.source} · {d.rule} · {d.stamp.batch.slice(0,12)} · {d.stamp.retrieved}</small>
      <details><summary>{zh?'当时原值与版本':'Original readings and vintages'} · n = {d.total.n}</summary>
        <p>{zh?'年度原值（%），差距取绝对值。缺年不插补。':'Annual rates (%), absolute distance. No imputation.'}</p>
        {d.rows.map((r,i)=><div key={r.year}>{r.year} · {r.a}% / {r.b}% · {d.references[i]?.vintages.join(' / ')}</div>)}
        {!!d.missing.length&&<p>{zh?'缺年':'Missing'} · {d.missing.join(', ')}</p>}
      </details>
    </>
  }
  const d=e.data,f=d.diagnostics
  return <>
    <h3>{d.country} · {d.start}–{d.end} · n = {d.n}</h3>
    <p>{zh?'增长较快的年份，失业率的年度变化是否更低？':'Is the annual change in unemployment lower in faster growth years?'}</p>
    <p>{d.formula} · β = {researchNumber(f?.slope,6)} · 95% {f?.lower!=null?
      '['+researchNumber(f.lower,6)+', '+researchNumber(f.upper,6)+']':zh?'区间不可用':'interval unavailable'}</p>
    <small>{d.synthetic&&(zh?'合成演示 · ':'Synthetic demo · ')}{d.method} · {d.batch.slice(0,12)} · {d.retrieved}</small>
    <details><summary>{zh?'原值与估计方法':'Inputs and method'}</summary>
      {d.sources.map(s=><p key={s.code}>{s.system} {s.code} · {s.adjustments?.join(', ')} · {s.versions.join(', ')}</p>)}
      <p>{zh?'增速 / 上年总体失业率 / 当年总体失业率（%）。区间采用带宽 1 的 HAC，只反映样本关联。':
        'Growth / prior / current unemployment (%). HAC with lag 1. Sample association only.'}</p>
      {d.rows.map(r=><div key={r.year}>{r.year} · {r.g} / {r.previous} / {r.u}</div>)}
    </details>
  </>
}

export function SaveFinding({e}:{e:Evidence}){
  const {zh}=useLanguage()
  const [open,set]=useState(false)
  const [saved,done]=useState(false)
  const [failed,fail]=useState(false)
  const lock=useRef(false)
  const title=zh?'存为我的判断':'Save my judgment'
  return <>
    <button className="saveFinding secondary" type="button" onClick={()=>{fail(false);set(true)}}>{title}</button>
    {saved&&<span role="status">{zh?'已保存 · ':'Saved · '}<JournalLink/></span>}
    {open&&createPortal(<Dialog title={title} kind="judgment" close={()=>set(false)}>
      <div className="jUi jCompose">
        <strong>{zh?'当时看到的事实':'Facts at the time'}</strong>
        <SavedFacts e={e}/>
        <a href={reopen(e)} target="_blank" rel="noopener noreferrer">{zh?'在新标签页重开公开条件':'Open public filters in a new tab'} ↗</a>
        <small>{zh?'仅保存在当前设备的此浏览器和地址下。同一浏览器配置的使用者可以查看。链接只含公开筛选条件，上游版本未锁定。':
          'Only on this device, browser profile and address. Anyone sharing the profile can read it. Links use public filters and may open newer data.'} {backupBoundary(zh)}</small>
        <form onSubmit={async event=>{
          event.preventDefault()
          if(lock.current)return
          const fields=new FormData(event.currentTarget)
          const view=String(fields.get('view')).trim(),condition=String(fields.get('condition')).trim()
          if(!view){fail(true);return}
          lock.current=true
          try{
            if(await appendFinding({evidence:e,view,condition,track:fields.has('track')})){done(true);set(false)}
            else fail(true)
          }finally{lock.current=false}
        }}>
          <label>{zh?'我认为':'My interpretation'}<textarea name="view" autoComplete="off" required maxLength={4096}/></label>
          <label>{zh?'什么会让我改变想法':'What would change my mind'}<textarea name="condition" autoComplete="off" maxLength={4096}/></label>
          {e.kind==='gap'&&<label className="jCheck"><input name="track" type="checkbox"/>
            {zh?'保留原起年。紧邻的下一年两国都有读数，且绝对差距较更新后的基线扩大时，在此提示复查。未选时只核查原窗修订。':
              'Keep the start year. Flag a wider absolute gap here against the updated baseline only if both readings exist for the immediately following year. Unchecked, only revisions to the original window are reviewed.'}</label>}
          {failed&&<p role="alert">{zh?'未保存。请检查观点和浏览器存储权限或容量。':'Not saved. Check your text, storage permissions and space.'}</p>}
          <div className="jRow"><button type="submit" className="jPrimary">{zh?'确认保存':'Confirm save'}</button>
            <button type="button" onClick={()=>set(false)}>{zh?'取消':'Cancel'}</button></div>
        </form>
      </div>
    </Dialog>,document.body)}
  </>
}
