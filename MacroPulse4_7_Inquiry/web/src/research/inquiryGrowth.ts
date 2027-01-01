import { growthPlot, type TopicRow } from '../home/topicModel.ts'

// A valid level can lack the previous observation required for its change.
// Match on year before comparing definitions. Keep full series for the lab.
export function growthBasis([change,level]:TopicRow[][],iso:string){
  const complete=(row:TopicRow)=>row.a!=null&&row.b!=null
  const changes=new Set(change.filter(complete).map(r=>r.year))
  const levels=level.filter(complete)
  const only=levels.filter(r=>!changes.has(r.year)).map(r=>r.year)
  const years=new Set(levels.filter(r=>changes.has(r.year)).map(r=>r.year))
  const common=[change,level].map(rows=>growthPlot(rows.filter(r=>years.has(r.year)),iso))
  const excluded=level.filter(r=>!years.has(r.year)).map(r=>r.year)
  return {common,excluded,only}
}
