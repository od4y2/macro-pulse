import { useEffect, useState } from 'react'
import { showRechecks } from '../../shared/display.ts'
import { useLanguage } from '../../shared/Language.tsx'
import { editDesk, useDesk } from '../../workspace/desk.ts'
import { useFactorHistory } from './factorState.ts'
import { latestConfirmed, type FactorHistory } from './factorHistory.ts'
import { factorReviewHref } from './factorRecheck.ts'
import { selectFactor, type factorNotice } from './factorNotice.ts'
import type { Snapshot } from '../../shared/model.ts'
import './factorReturn.css'

type Selected=Awaited<ReturnType<typeof selectFactor>>
type Result={snapshot:Snapshot,records:FactorHistory[],item:Selected}

function changeText(notice:NonNullable<ReturnType<typeof factorNotice>>,zh:boolean){
  const labels=zh?{unemployment:'失业率',previous:'上年失业率',growth:'GDP 增速',inflation:'通胀率',lag_growth:'上年 GDP 增速',delta:'失业率变化'}:
    {unemployment:'Unemployment',previous:'Previous unemployment',growth:'GDP growth',inflation:'Inflation',lag_growth:'Previous growth',delta:'Unemployment change'}
  const unit=notice.metric==='delta'?(zh?' 个百分点':' pp'):'%'
  const after=notice.after===undefined?(zh?'缺失':'Missing'):notice.after+unit
  return notice.year+' '+labels[notice.metric]+' '+notice.before+unit+' → '+after
}

export function FactorReturn({snapshot,home=false,showRead=false}:{snapshot:Snapshot,home?:boolean,showRead?:boolean}){
  const {zh,tr}=useLanguage()
  const {data,temporary}=useDesk()
  const records=useFactorHistory()
  const [result,set]=useState<Result>()
  const {alerts}=data
  const seen=JSON.stringify(showRead?[]:Object.keys(alerts.states).filter(k=>k.startsWith('["factor",')&&alerts.states[k].mode==='read'))
  useEffect(()=>{
    if(!showRechecks||!records?.length)return
    const controller=new AbortController()
    selectFactor(records,snapshot,controller.signal,new Set(JSON.parse(seen))).then(item=>{
      if(!controller.signal.aborted)set({snapshot,records,item})
    })
    return ()=>controller.abort()
  },[records,snapshot,seen])
  const selected=result?.records===records&&result?.snapshot===snapshot?result.item:undefined
  const read=(key:string)=>alerts.states[key]?.mode==='read'
  function mark(key:string){
    void editDesk(current=>({...current,alerts:{...current.alerts,
      states:{...current.alerts.states,[key]:{mode:'read'}}}}))
  }
  const unread=alerts.rows.find(row=>(row.watches??[row.watch]).some(w=>alerts.enabled.includes(w))&&
    (!alerts.states[row.id]||(alerts.states[row.id].mode==='later'&&(alerts.states[row.id].until??0)<=Date.now())))
  function card(title:string,message:string,href:string,key?:string){
    const content=<div><strong>{title}</strong><p>{message}</p></div>
    const action=<>{zh?'复查':'Review'} ↗</>
    const note=temporary&&<small>{zh?'仅本页有效':'This tab only'}</small>
    return <section className="factorReturn" aria-label={zh?'回访研究':'Revisit research'}>
      {key&&!read(key)?<>
        {content}
        <div className="factorReturnActions">
          <a href={href}>{action}</a>
          <button type="button" onClick={()=>mark(key)}>{zh?'标为已读':'Mark as read'}</button>
          {note}
        </div>
      </>:<a className="factorReturnRow" href={href}>
        {content}
        <div className="factorReturnActions"><span>{action}</span>{note}</div>
      </a>}
    </section>
  }
  if(!showRechecks)return null
  if(!records)return <p role="status">{zh?'无法读取本机研究，未核对更新。':'Could not read local studies to check for updates.'}</p>
  if(records.length&&!selected)return <p role="status">{zh?'正在核对上次研究…':'Checking your last study…'}</p>
  if(home&&unread&&(!selected||selected.check&&(!selected.notice||read(selected.notice.key)))){
    return card(tr(unread.title),tr(unread.before)+' → '+tr(unread.after),unread.href,unread.id)
  }
  if(!selected){
    if(!home||!data.research.length)return null
    const last=data.research.reduce((a,b)=>Date.parse(a.savedAt)>Date.parse(b.savedAt)?a:b)
    return card(last.name,zh?'上次保存的研究方案，尚未复算。':'Last saved study. No recalculation yet.',last.route)
  }
  const {history,check,notice}=selected
  const prior=latestConfirmed(history).run
  const title=prior.country+' · '+prior.start+'–'+prior.end+' · '+(zh?'经济增长，就业机会也增加了吗？':'When output grows, do jobs follow?')
  const href=factorReviewHref(history)
  if(!check)return card(title,zh?'核对失败，已保留原研究。':'Recheck failed. Original study retained.',href)
  const available=(zh?'最新完整年':'Latest complete year')+' '+(check.available??'—')
  if(!notice||read(notice.key)&&!showRead){
    if(!home)return <p className="deskMeta">{zh?'暂无未读的多因素研究变化。':'No unread changes in factor studies.'} {available}</p>
    return card(title,(notice?(zh?'已读':'Read'):(zh?'没有新观测或修订':'No new observations or revisions'))+' · '+available,href)
  }
  if(notice.before!==undefined)return card(title,changeText(notice,zh),href,notice.key)
  const n=(check.extension??check.current).rows.length
  const sample=(zh?'共同样本（年）':'Common years')+' '+prior.rows.length+' → '+n
  return card(title,sample+' · '+available,href,notice.key)
}
