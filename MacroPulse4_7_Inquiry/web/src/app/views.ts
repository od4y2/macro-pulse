import { loadView } from './Deferred.tsx'
import { dashboardEdition } from './workspaceRoutes.ts'

// The reader owns an independent view. Keep its CSS order and its persistent
// portal even if the overview takes longer to arrive than the edition.
const lab=()=>import('../research/views.ts')
export const CrossStudy=loadView(()=>import('../home/CrossStudy.tsx').then(m=>m.default),'list')
export const Story=loadView(()=>import('../home/Story.tsx').then(m=>m.Story),'spread')
export const Review=loadView(()=>import('../research/Review.tsx').then(m=>m.Review),'article')
export const EvidenceStudy=loadView(()=>import('../research/EvidenceStudy.tsx').then(m=>m.EvidenceStudy),'article')
export const Daily=loadView(()=>import('../daily/Daily.tsx').then(m=>m.Daily),'article')
export const Journal=loadView(()=>import('../workspace/JournalView.tsx').then(m=>m.Journal),'list')
export const Country=loadView(()=>import('../comparison/Compare.tsx').then(m=>m.Country),'chart')
export const Comparison=loadView(()=>import('../comparison/Compare.tsx').then(m=>m.Comparison),'chart')
export const Research=loadView(()=>lab().then(m=>m.Research),'study')
export const Provenance=loadView(()=>lab().then(m=>m.Provenance),'list')
export const Briefing=loadView(()=>import('../briefing/DailyBrief.tsx').then(m=>m.Briefing),'article')
export const CaseLibrary=loadView(()=>lab().then(m=>m.CaseLibrary),'list')
export const StudyHome=loadView(()=>lab().then(m=>m.StudyHome),'silent')
export const StudyExamples=loadView(()=>lab().then(m=>m.StudyExamples),'index')
export const StudyGuide=loadView(()=>lab().then(m=>m.StudyGuide),'study')
export const Desk=loadView(()=>import('../workspace/Desk.tsx').then(m=>m.Desk),'list')

// Load only the requested page's code alongside the catalogue. The view
// still validates the batch before reading data and owns error recovery.
const initial=new URLSearchParams(location.search)
const firstPage=initial.get('page')
if(firstPage==='comparison')void Comparison.preload().catch(()=>{})
else if(firstPage==='country')void Country.preload().catch(()=>{})
else if(dashboardEdition()!==null)void Daily.preload().catch(()=>{})
else if(firstPage==='research'&&initial.get('guide')==='1')void StudyGuide.preload().catch(()=>{})
else if(firstPage==='research'&&!initial.has('journal')&&!initial.has('review')&&!initial.has('record'))
  void StudyHome.preload().catch(()=>{})
else if(new URLSearchParams(location.search).has('match'))void CrossStudy.preload().catch(()=>{})
else if(!location.search||new URLSearchParams(location.search).has('story'))
  void Story.preload().catch(()=>{})
