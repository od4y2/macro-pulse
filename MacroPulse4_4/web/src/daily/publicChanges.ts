import type { Snapshot } from '../shared/model.ts'
import type { Rate } from '../shared/evidence.ts'
import type { RateEvidence } from '../research/annualGap.ts'
import { compareRates, publicRate } from '../research/rateUpdates.ts'

const metrics = ['unemployment_rate', 'gdp_real_growth', 'cpi_inflation'] as const satisfies readonly Rate[]
const countries = ['CHN', 'USA']
type Update = ReturnType<typeof compareRates>
type Reading = { fact: RateEvidence, prior: RateEvidence | null, update: Update | null }

export function readPublicChanges(snapshot?: Snapshot, previous?: Snapshot | null) {
  if (!snapshot) return { state: 'unavailable', readings: [], incomplete: false } as const

  const baseline = previous && !snapshot.cached && !previous.cached && previous.batch_id !== snapshot.batch_id
    ? previous : null
  const latest: Reading[] = []
  const changes: Reading[] = []
  let incomplete = false
  let compared = false
  for (const metric of metrics) {
    const fact = publicRate(snapshot, metric, countries)
    if (!fact) {
      incomplete = true
      continue
    }
    latest.push({ fact, prior: null, update: null })
    if (!baseline) continue
    const prior = publicRate(baseline, metric, countries)
    if (!prior) {
      incomplete = true
      continue
    }
    const update = compareRates(prior, fact, true, true)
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
  const state = changes.length ? 'changes' : compared ? incomplete ? 'incomplete' : 'quiet'
    : latest.length ? 'latest' : 'unavailable'
  return { state, readings: changes.length ? changes : state === 'latest' ? latest : [], incomplete } as const
}
