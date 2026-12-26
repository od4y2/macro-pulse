import { useLanguage, LanguageSwitch, LanguageProvider } from '../shared/Language.tsx'
import { ThemeProvider } from '../shared/ThemeSwitch.tsx'
import { useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { House, FolderHeart } from 'lucide-react'
import { Dialog } from './Panels.tsx'
import type { ReaderActions } from '../daily/Daily.tsx'
import { DailyFrame, DailySlot } from '../daily/DailyFrame.tsx'
import '../research/research.css'
import '../research/evidence.css'
import { reviewRoute, evidenceHref, hasSource, sourceFields } from '../research/sourceRoute.tsx'
import { BatchRecovery } from '../shared/api.ts'
import { lastStoryHref } from '../home/storyRoute.ts'
import { Deferred } from './Deferred.tsx'
import { Dashboard } from './Dashboard.tsx'
import { useSnapshot } from './useSnapshot.ts'
import { currentMetric, view, dashboardEdition, localLink } from './workspaceRoutes.ts'
import { Review, EvidenceStudy, Daily, Journal, Desk } from './views.ts'

export function App(props:{logo?:ReactNode}) {
  return <ThemeProvider><LanguageProvider><Workspace {...props}/></LanguageProvider></ThemeProvider>
}

function Workspace({logo = <><img className="mark" src="/pulse.svg" alt=""/>MacroPulse</>}: {logo?:ReactNode}) {
  const {tr,zh}=useLanguage()
  const [personal,open]=useState(false)
  const {snapshot,previousSnapshot,error,loading,slow,recover,load}=useSnapshot()
  function frame(content:ReactNode){
    return <BatchRecovery value={recover}>{slow?<DailyFrame onClick={snapshot?localLink:undefined}>{content}</DailyFrame>:content}</BatchRecovery>
  }
  if(snapshot)return frame(<Dashboard snapshot={snapshot} previousSnapshot={previousSnapshot} logo={logo} load={load} loading={loading} error={error}/>)
  const edition=dashboardEdition()
  const params=new URLSearchParams(location.search)
  const archive=view()==='research'&&hasSource(params)
  const journal=view()==='research'&&params.get('journal')==='1'
  const audit=view()==='research'&&params.get('review')==='1'
  const desk=<><button className="secondary" onClick={()=>open(true)}><FolderHeart size={15}/>{zh?'我的工作台':'My workspace'}</button>
    {personal&&<Dialog kind="desk" title={zh?'我的工作台':'My workspace'} close={()=>open(false)}><Deferred view="desk"><Desk close={()=>open(false)}/></Deferred></Dialog>}</>
  if((edition!==null&&slow)||((archive||audit||journal)&&error))return frame(<div className="canvas">
    <div className="sourceTools"><LanguageSwitch/>{desk}<a href={lastStoryHref()}><House size={15}/>{zh?'首页':'Home'}</a><a href="?page=overview">{tr("返回概览")}</a></div>
    {error&&<p role="status" className="notice">{tr(error)} <button onClick={()=>load(currentMetric(),true)}>{tr('Retry')}</button></p>}
    {edition!==null?<OfflineDaily edition={edition} openDesk={()=>open(true)}/>:<Deferred view={archive?'source':journal?'journal':'review'}>{archive?<EvidenceStudy/>:journal?<Journal/>:<Review/>}</Deferred>}
  </div>)
  return <div className="empty" role="status"><LanguageSwitch/>
    <img src="/pulse.svg" width="48" alt="MacroPulse"/>
    <h2>{tr(error || 'Loading observations…')}</h2>
    {error && <><p>{zh?'请检查网络连接后重试。':'Check your connection and try again.'}</p>
      <button className="secondary" onClick={()=>load(currentMetric(),true)}>{tr("Retry")}</button></>}
    {error&&<>{desk}<a href={reviewRoute}>{zh?'复核研究包':'Verify research ZIPs'}</a></>}
    <a href="?daily=1">{tr("每日宏观观察")}</a>
  </div>
}

function OfflineDaily({edition,openDesk}:{edition:string,openDesk:()=>void}){
  const actions=useRef<ReaderActions>(null)
  return <DailySlot><Deferred view="daily"><Daily key={edition+':0'} edition={edition} actions={actions} economies={[]} openDesk={openDesk}
    onResearch={(ref,id)=>location.assign(evidenceHref(ref,id))}
    choose={id=>location.assign('?daily=1&edition='+encodeURIComponent(id))}
    visit={(iso,metric,to='overview')=>location.assign('?'+new URLSearchParams({country:iso,metric:metric??currentMetric(),page:to,...sourceFields(new URLSearchParams(location.search))}))}/></Deferred></DailySlot>
}
