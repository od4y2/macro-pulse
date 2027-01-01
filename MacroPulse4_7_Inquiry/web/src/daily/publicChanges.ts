import type { Snapshot } from '../shared/model.ts'
import type { Rate } from '../shared/evidence.ts'
import type { RateEvidence } from '../research/annualGap.ts'
import { compareRates, publicRate } from '../research/rateUpdates.ts'
import { snapshotCatalog } from '../app/snapshotCatalog.ts'

const metrics = ['unemployment_rate', 'gdp_real_growth', 'cpi_inflation'] as const satisfies readonly Rate[]
const countries = ['CHN', 'USA']
type Update = ReturnType<typeof compareRates>
type Reading = { fact: RateEvidence, prior: RateEvidence | null, update: Update | null }
export type AnnualBaseline={batch_id:string,status:'missing'|'verified'|'unverified',previous:unknown}

export function verifiedPrevious(snapshot?:Snapshot,data?:AnnualBaseline|null){
  if(!snapshot||snapshot.cached||data?.batch_id!==snapshot.batch_id||data.status!=='verified')return null
  const prior=snapshotCatalog(data.previous)
  return prior&&!prior.cached&&prior.batch_id!==snapshot.batch_id&&Date.parse(prior.retrieved)<Date.parse(snapshot.retrieved)?prior:null
}

export function readPublicChanges(snapshot?: Snapshot, previous?: Snapshot | null) {
  if (!snapshot) return { state: 'unavailable', readings: [], incomplete: false } as const

  const baseline = previous && !snapshot.cached && !previous.cached && previous.batch_id !== snapshot.batch_id
    ? previous : null
  const latest: Reading[] = []
  const changes: Reading[] = []
  let incomplete = false
  let compared = false
  let waiting = false
  for (const metric of metrics) {
    const fact = publicRate(snapshot, metric, countries)
    if (!fact) {
      incomplete = true
      continue
    }
    latest.push({ fact, prior: null, update: null })
    if (!baseline) continue
    const prior = publicRate(baseline, metric, countries, snapshot.retrieved)
    if (!prior) {
      incomplete = true
      continue
    }
    const update = compareRates(prior, fact, true, true)
    if(fact.excluded.some(r=>r.missing.length===1)){
      incomplete=true
      waiting=true
    }
    if(prior.excluded.some(r=>r.missing.length===1&&fact.missing.includes(r.year)))incomplete=true
    const gap=update.added.findIndex((year,i)=>+year!==+prior.latest.year+i+1)
    if(gap>=0){
      incomplete=true
      update.added=update.added.slice(0,gap)
    }
    switch (update.kind) {
      case 'new':
      case 'revised':
      case 'both':
        changes.push({ fact, prior, update })
        compared = true
        break
      case 'unchanged':
        compared = true
        break
      case 'waiting':
      case 'gap':
        compared = true
        incomplete = true
        break
      case 'lost':
      case 'incompatible':
        incomplete = true
        break
    }
  }
  const state = changes.length ? 'changes' : !latest.length ? 'unavailable'
    : !baseline ? 'latest' : waiting ? 'waiting' : incomplete||!compared ? 'incomplete' : 'quiet'
  return { state, readings: changes.length ? changes : state === 'latest' ? latest : [], incomplete } as const
}
