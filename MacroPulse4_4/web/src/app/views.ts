import { loadView } from './Deferred.tsx'
import { dashboardEdition } from './workspaceRoutes.ts'

// The reader owns an independent view. Keep its CSS order and its persistent
// portal even if the overview takes longer to arrive than the edition.
const lab=()=>import('../research/views.ts')
export const Story=loadView(()=>import('../home/Story.tsx').then(m=>m.Story))
export const Review=loadView(()=>import('../research/Review.tsx').then(m=>m.Review))
export const EvidenceStudy=loadView(()=>import('../research/EvidenceStudy.tsx').then(m=>m.EvidenceStudy))
export const Daily=loadView(()=>import('../daily/Daily.tsx').then(m=>m.Daily))
export const Journal=loadView(()=>import('../workspace/JournalView.tsx').then(m=>m.Journal))
export const Country=loadView(()=>import('../comparison/Compare.tsx').then(m=>m.Country))
export const Comparison=loadView(()=>import('../comparison/Compare.tsx').then(m=>m.Comparison))
export const Research=loadView(()=>lab().then(m=>m.Research))
export const Provenance=loadView(()=>lab().then(m=>m.Provenance))
export const Briefing=loadView(()=>import('../briefing/DailyBrief.tsx').then(m=>m.Briefing))
export const CaseLibrary=loadView(()=>lab().then(m=>m.CaseLibrary))
export const StudyHome=loadView(()=>lab().then(m=>m.StudyHome))
export const StudyExamples=loadView(()=>lab().then(m=>m.StudyExamples))
export const StudyGuide=loadView(()=>lab().then(m=>m.StudyGuide))
export const Desk=loadView(()=>import('../workspace/Desk.tsx').then(m=>m.Desk))

// Load only the requested page's code alongside the catalogue. The view
// still validates the batch before reading data and owns error recovery.
const firstPage=new URLSearchParams(location.search).get('page')
if(firstPage==='comparison')void Comparison.preload().catch(()=>{})
else if(firstPage==='country')void Country.preload().catch(()=>{})
else if(dashboardEdition()!==null)void Daily.preload().catch(()=>{})
else if(firstPage==='research'&&new URLSearchParams(location.search).get('guide')==='1')
  void StudyGuide.preload().catch(()=>{})
else if(!location.search||new URLSearchParams(location.search).has('story'))
  void Story.preload().catch(()=>{})
