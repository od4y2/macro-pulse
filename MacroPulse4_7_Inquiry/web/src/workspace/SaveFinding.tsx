import type { Confirm } from './SaveStudy.tsx'
import { crossTitle, crossResult } from './crossEvidence.ts'
import { StudyFacts } from './StudyFacts.tsx'
import { useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { Dialog } from '../app/Panels.tsx'
import { useLanguage } from '../shared/Language.tsx'
import { metrics } from '../shared/model.ts'
import { researchNumber } from '../research/researchFormat.ts'
import { goalNames, objectives } from '../research/annualQuestion.ts'
import { originalRows } from '../research/annualGap.ts'
import { annualHeadline } from '../comparison/annualHeadline.ts'
import { backupBoundary, JournalLink } from './JournalLink.tsx'
import { appendFinding } from './findingJournal.ts'
import { reopen, type Evidence } from './findingEvidence.ts'

export function SavedFacts({e}:{e:Evidence}){
  const {zh,tr}=useLanguage()
  if(e.kind==='cross'){
    const d=e.data
    const gaps=d.rows.filter(r=>r.dg===null)
    return <>
      <h3>{crossTitle(d,zh)}</h3>
      <strong>{crossResult(d,zh)}</strong>
      <p>{d.hits&&(zh?'含参照 · ':'Reference included · ')}{zh?'固定年份 · 全部 ':'Fixed year · total '}{d.rows.length}
        {zh?' · 可比 ':' · comparable '}{d.n}{zh?' · 缺口 ':' · missing '}{gaps.length} {gaps.map(r=>r.iso).join(', ')}</p>
      <small>World Bank · ILOEST · cross/{d.version} · {d.batch_id.slice(0,12)} · {d.retrieved}</small>
      <details className="crossFacts"><summary>{zh?'原清单、四格与版本':'Original roster, four inputs and vintages'}</summary>
        <p>{d.year-1} → {d.year} (%) · {zh?'总体 U / 青年 Y':'Overall U / youth Y'} · ΔU / ΔY / Δ(Y−U) (pp)</p>
        {d.rows.map(r=><div key={r.iso}>
          <b>{r.iso} · {[r.du,r.dy,r.dg].map(v=>v??'—').join(' / ')}</b>
          {r.cells.map((c,i)=><small key={i}>{c.year} · {c.code} · {c.value===null?'—':c.value+'%'} · {c.vintage??'—'} {c.issue}</small>)}
        </div>)}
      </details>
    </>
  }
  if(e.kind==='study')return <StudyFacts d={e.data}/>
  if(e.kind==='gap'){
    const d=e.data,{latest:l,move:m,window:w,total:t,intent}=d
    const pp=zh?' 个百分点':' pp'
    const answer=intent&&annualHeadline(d,d.order,tr(metrics[d.metric].label),zh)
    return <>
      <h3>{d.order.join(' / ')} · {tr(metrics[d.metric].label)} · {typeof w==='string'?tr(w):w.from+'–'+w.through}</h3>
      <strong>{intent?goalNames(zh)[objectives.indexOf(intent)]:(zh?'绝对差距':'Absolute gap')}</strong>
      <small> · {t.first}–{t.last} · n = {t.n}</small>
      {d.origin&&<><p><strong>{zh?'五年独立对照 · 固定成员':'Five-year trial · fixed members'}</strong> · {d.rows.map(r=>r.year).join(', ')}</p>
        <details><summary>{zh?'原十年与原结论':'Original decade and conclusion'}</summary><SavedFacts e={{kind:'gap',data:d.origin}}/></details></>}
      {d.omit&&<p><strong>{zh?'独立对照 · 固定成员 · 仅去掉 ':'Independent trial · fixed years · excluding '}{d.omit}</strong> · {d.rows.map(r=>r.year).join(', ')}</p>}
      {answer?<><p>{answer.title}</p><p>{answer.text}</p></>:
      <p>{l.year} · |{l.a}% − {l.b}%| = <b>{l.distance}{pp}</b>
        {m&&<> · {m.before.year} → {l.year} {m.delta>0?'+':''}{m.delta} {zh?'个百分点':'pp'}</>}</p>
      }
      <small>{d.synthetic&&(zh?'合成演示 · ':'Synthetic demo · ')}{d.source} · {d.rule} · {d.stamp.batch.slice(0,12)} · {d.stamp.retrieved}</small>
      <details><summary>{zh?'当时原值与版本':'Original readings and vintages'} · n = {d.total.n}</summary>
        <p>{zh?'年度原值（%），共同年等权，缺年不插补。':'Annual rates (%), equally weighted shared years. No imputation.'}</p>
        {originalRows(d).map((r,i)=><div key={r.year}>{r.year}{d.omit===r.year&&(zh?' × 对照剔除':' × excluded')} · {r.a}% / {r.b}% · {d.references[i]?.vintages.join(' / ')}</div>)}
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

export function SaveFinding({e,question,compose}:{e:Evidence,question?:string,compose?:Confirm}){
  const {zh}=useLanguage()
  const [open,set]=useState(!!compose)
  const cancel=()=>{set(false);compose?.(false)}
  const [saved,done]=useState(false)
  const [failed,fail]=useState(false)
  const [watch,setWatch]=useState(false)
  const [below,setBelow]=useState(false)
  const lock=useRef(false)
  const trial=e.kind==='gap'&&!!(e.data.omit||e.data.origin)
  const cross=e.kind==='cross'
  const title=cross?(zh?'保存这次对照':'Save this comparison'):trial?(zh?'另存为新研究':'Save as a new study'):zh?'存为我的判断':'Save my judgment'
  return <>
    {!compose&&<button className="saveFinding secondary" type="button" onClick={()=>{fail(false);set(true)}}>{title}</button>}
    {saved&&<span role="status">{zh?'已保存 · ':'Saved · '}<JournalLink/></span>}
    {open&&createPortal(<Dialog title={title} kind="judgment" close={cancel}>
      <div className="jUi jCompose">
        <strong>{zh?'当时看到的事实':'Facts at the time'}</strong>
        {question&&<p>{question}</p>}
        <SavedFacts e={e}/>
        <a href={reopen(e)} target="_blank" rel="noopener noreferrer">{zh?'在新标签页重开公开条件':'Open public filters in a new tab'} ↗</a>
        <small>{zh?'仅保存在当前设备的此浏览器和地址下。同一浏览器配置的使用者可以查看。链接只含公开筛选条件，上游版本未锁定。':
          'Only on this device, browser profile and address. Anyone sharing the profile can read it. Links use public filters and may open newer data.'} {backupBoundary(zh)}</small>
        <form onSubmit={async event=>{
          event.preventDefault()
          if(lock.current)return
          const fields=new FormData(event.currentTarget)
          const raw=String(fields.get('view')),reason=String(fields.get('condition'))
          const view=cross?raw:raw.trim(),condition=cross?reason:reason.trim()
          if(!view&&!cross){fail(true);return}
          lock.current=true
          try{
            const limit=fields.get('below')
            if(limit!==null&&(!String(limit).trim()||!Number.isFinite(Number(limit))||Number(limit)<0)){fail(true);return}
            let undo:(()=>Promise<boolean>)|undefined
            if(await appendFinding({evidence:e,view,condition,question,track:fields.has('track'),
              below:limit===null?undefined:Number(limit),rolling:fields.has('rolling'),rank:fields.has('rank')},undefined,entry=>{
                if(cross)undo=()=>appendFinding({view,condition,evidence:e,track:false,rolling:false,rank:false},{entry,action:'withdraw',event:'undo'})
              })){
              done(true);set(false);setWatch(false);setBelow(false);compose?.(true,undo)
            }
            else fail(true)
          }finally{lock.current=false}
        }}>
          <label>{zh?'我认为':'My interpretation'}{cross&&(zh?'（可留空）':' (optional)')}<textarea name="view" autoComplete="off" required={!cross} maxLength={4096}/></label>
          <label>{zh?'什么会让我改变想法（由我判断）':'What would change my mind (manual)'}<textarea name="condition" autoComplete="off" maxLength={4096}/></label>
          <small>{trial?(zh?'只复查保留年份，不滚动、不回填，原研究不变。':'Only retained years are reviewed. No rolling or backfills. Original unchanged.'):
            zh?'默认只核对原样本修订。':'By default check revisions to the original sample only.'}</small>
          {e.kind==='gap'&&e.data.intent==='mean'&&<>
            {!trial&&e.data.total.n===10&&<label className="jCheck"><input name="rolling" type="checkbox"/>
              {zh?'另算滚动十年，列出移入、移出年份':'Also compare a rolling decade and list changes in membership'}</label>}
            <label className="jCheck"><input name="rank" type="checkbox"/>
              {zh?'均值排序明确反转时提示':'Flag a clear reversal in mean rank'}</label>
          </>}
          {e.kind==='gap'&&(!e.data.intent||e.data.intent==='distance')&&<>
            <label className="jCheck"><input name="track" type="checkbox" checked={watch} onChange={ev=>setWatch(ev.target.checked)}/>
              {zh?'紧邻的下一年两国都有读数时，核对绝对差距':'Check the next year’s absolute gap if both report'} · {+e.data.latest.year+1}</label>
            {watch&&<><label>{zh?'提醒条件':'Flag when'}<select value={below?'below':'wider'} onChange={ev=>setBelow(ev.target.value==='below')}>
              <option value="wider">{zh?'严格大于修订后基线':'Strictly above revised baseline'}</option>
              <option value="below">{zh?'严格低于阈值':'Strictly below threshold'}</option>
            </select></label>{below&&<label>{zh?'阈值（百分点，相等不触发）':'Threshold (pp, excludes equality)'}
              <input name="below" type="number" required min="0" step="any"/></label>}</>}
          </>}
          {failed&&<p role="alert">{zh?'未保存。请检查观点和浏览器存储权限或容量。':'Not saved. Check your text, storage permissions and space.'}</p>}
          <div className="jRow"><button type="submit" className="jPrimary">{trial?title:zh?'确认保存':'Confirm save'}</button>
            <button type="button" onClick={cancel}>{zh?'取消':'Cancel'}</button></div>
        </form>
      </div>
    </Dialog>,document.body)}
  </>
}
