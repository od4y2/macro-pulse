import './siteInfo.css'
import { useEffect, useState } from 'react'
import { useLanguage } from '../shared/Language.tsx'
import { type Snapshot } from '../shared/model.ts'
import { currentEdition, type UpdateStatus } from './useEditionUpdate.ts'

function CollectionStatus(){
  const {zh}=useLanguage()
  const [updates,set]=useState<UpdateStatus>()
  useEffect(()=>{
    const controller=new AbortController()
    currentEdition(controller.signal).then(data=>set(data?.updates))
    return ()=>controller.abort()
  },[])
  if(!updates)return null
  const {last_check,checked,total,pending,state}=updates
  return <p role="status">
    {zh?'主库每天北京时间 08:00 开始采集，失败的序列每小时重试。':'Collection starts at 08:00 Beijing time each day. Failed series retry hourly.'}
    {state==='running'?(zh?' 正在核对数据。':' Checking data.'):last_check&&<>
      {' '}{zh?'最近核对':'Last check'} {new Date(last_check).toISOString().slice(0,16).replace('T',' ')} UTC · {checked}/{total} {zh?'条序列通过':'series verified'}.
    </>}
    {(state==='failed'||!!pending)&&(zh?' 未通过的序列保留上一版数值。':' Unverified series retain their prior values.')}
  </p>
}

export function SiteInfo({snapshot}:{snapshot:Snapshot}){
  const {zh}=useLanguage()
  const [open,toggle]=useState(false)
  return <details className="mpTerms" onToggle={e=>toggle(e.currentTarget.open)}>
    <summary>{zh?'数据来源与隐私':'Sources and privacy'} · {snapshot.retrieved.slice(0,10)} UTC</summary>
    {open&&<CollectionStatus/>}
    <p>{zh?'本站按批次发布公开数据，版本日期为采集日（UTC）。各指标的统计期和修订版本见图表原值。简报和日报均保留原日期。仅供研究，不构成投资建议。':'The edition date is the UTC collection date. See each series for observation periods and revisions. Briefs and Daily retain their original dates. For research only.'}</p>
    <p>{zh?'收藏、笔记和判断保存在当前浏览器。确认复算、重开 CSV 或核验报告会将选定的计算列或研究 ZIP 发送给本站服务器，仅在内存中处理。不会将这些内容交给 AI。本站托管平台可能保留连接和请求日志。':'Notes and saved studies stay in this browser. Recalculating, reopening CSV studies and verifying reports send selected columns or research ZIPs to the server for in-memory processing. These inputs never go to AI. Hosting may retain connection and request logs.'}</p>
    <p>{zh?'使用免费 AI 时，仅将选定的公开资料发给百炼北京区。解读按版本共享，需自行核对。':'Free AI actions send only selected public data to Model Studio in Beijing. Results are shared by edition. Verify interpretations against the sources.'}</p>
    <p>World Bank · WDI / Global Findex · <a href="https://data.bis.org/help/legal" rel="noreferrer" target="_blank">BIS</a> · {zh?'本译文并非国际清算银行官方翻译。':'This is not an official BIS translation.'}</p>
    <p>This product uses the FRED® API but is not endorsed or certified by the Federal Reserve Bank of St. Louis. {zh?'使用本站即同意遵守':'By using this site you agree to the'} <a href="https://fred.stlouisfed.org/docs/api/terms_of_use.html" rel="noreferrer" target="_blank">FRED® API Terms of Use</a>.</p>
  </details>
}
