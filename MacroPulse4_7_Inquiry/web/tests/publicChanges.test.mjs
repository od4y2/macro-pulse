import test from 'node:test'
import assert from 'node:assert/strict'
import { readPublicChanges, verifiedPrevious } from '../src/daily/publicChanges.ts'
import { comparisonHref } from '../src/research/okun.ts'
import { annualRates } from '../src/shared/evidence.ts'

const headline = ['unemployment_rate', 'gdp_real_growth', 'cpi_inflation']
function snapshot(batch_id, update = {}) {
  const economies = ['CHN', 'USA'].map((iso, index) => ({
    iso, name:iso,
    cards: headline.map(indicator_id => {
      const [code, unit] = annualRates[indicator_id]
      const series = update[indicator_id]?.[iso] ?? { 2024: 3 + index, 2025: 4 + index }
      const source = { system: 'world_bank', code }
      const points = Object.entries(series).map(([year, value]) => ({
        period: year + '-01-01', value, provider: source.system, code, vintage: '2026-01-01',
        evidence_label: 'observed', quality_grade: 'A', missing_reason: null,
      }))
      return { indicator_id, title:indicator_id, latest: points.length ? { ...points.at(-1), source, unit, frequency: 'annual' } : null,
        points, change: null, freshness: '', change_reason: null, unavailable_reason: null }
    }),
  }))
  return { batch_id, economies, retrieved: batch_id==='before'?'2026-12-23T00:00:00Z':'2027-01-02T00:00:00Z', revision: null, cached: false, warning: '', schema: 2 }
}

test('public observations include only updated metrics and link back to the same comparison', () => {
  const before = snapshot('before')
  const after = snapshot('after', {
    unemployment_rate: { CHN: { 2024: 3, 2025: 4.1255 } },
    gdp_real_growth: { CHN: { 2024: 3, 2025: 4, 2026: 2 }, USA: { 2024: 4, 2025: 5, 2026: 3 } },
  })
  const update = readPublicChanges(after, before)
  assert.equal(update.state, 'changes')
  assert.deepEqual(update.readings.map(({ fact, update }) => [fact.metric, update.kind]), [
    ['unemployment_rate', 'revised'], ['gdp_real_growth', 'new'],
  ])
  const [{ fact, prior }] = update.readings
  assert.deepEqual([fact.stamp.batch, prior.stamp.batch, fact.latest.a], ['after', 'before', 4.1255])
  assert.equal(fact.source, 'World Bank SL.UEM.TOTL.ZS')
  assert.deepEqual(Object.fromEntries(new URLSearchParams(comparisonHref(fact))), {
    page: 'comparison', country: 'CHN', peer: 'USA', metric: 'unemployment_rate', cmp_from:'2017',cmp_through:'2026',
    mp_v:'1',mp_goal:'distance',mp_time:'calendar',
  })
})

test('only the pinned published predecessor is accepted, even on first visit', () => {
  const before = snapshot('before')
  const after = snapshot('after')
  const answer={batch_id:'after',status:'verified',previous:before}
  const prior=verifiedPrevious(after,answer)
  assert.deepEqual(prior,before)
  for(const invalid of [{batch_id:'other'},{status:'missing'},{status:'unverified'},{previous:after},
    {previous:{...before,cached:true}},{previous:{...before,retrieved:after.retrieved}},{previous:{...before,economies:[]}}]){
    assert.equal(verifiedPrevious(after,{...answer,...invalid}),null)
  }
  assert.deepEqual(readPublicChanges(after, prior), { state: 'quiet', readings: [], incomplete: false })
})

test('a single or retained batch exposes dated facts without claiming updates', () => {
  const current = snapshot('current')
  const first = readPublicChanges(current, snapshot('current'))
  const retained = readPublicChanges({ ...current, cached: true }, snapshot('before'))
  for (const result of [first, retained]) {
    assert.equal(result.state, 'latest')
    assert.deepEqual(result.readings.map(({ fact, update }) => [fact.metric, fact.latest.year, update]),
      headline.map(metric => [metric, '2025', null]))
  }
  assert.equal(readPublicChanges(undefined, current).state, 'unavailable')
})

test('uneven releases and unavailable sources do not create public headlines or read private judgments', () => {
  const before = snapshot('before')
  const after = snapshot('after', {
    unemployment_rate: { CHN: { 2024: 3, 2025: 4, 2026: 2 } },
    gdp_real_growth: { USA: {} },
  })
  Object.defineProperty(after, 'judgments', { get() { throw new Error('Private data read') } })
  assert.deepEqual(readPublicChanges(after, before), { state: 'waiting', readings: [], incomplete: true })
  const noSources = { ...before, economies: [] }
  assert.equal(readPublicChanges(noSources, before).state, 'unavailable')
})

test('an incomplete series, a skipped year or a year outside the fixed calendar is not a new shared observation',()=>{
  const before=snapshot('before')
  const partial=snapshot('after',{gdp_real_growth:{USA:{}}})
  assert.equal(readPublicChanges(partial,before).state,'incomplete')
  const gap={2024:3,2025:4,2027:3}
  const later={...snapshot('after',{unemployment_rate:{CHN:gap,USA:{2024:4,2025:5,2027:2}}}),retrieved:'2028-01-01T00:00:00Z'}
  assert.deepEqual(readPublicChanges(later,before),{state:'incomplete',readings:[],incomplete:true})
  const outside=snapshot('after',{unemployment_rate:{CHN:{2016:9,...gap},USA:{2024:4,2025:5,2027:2}}})
  assert.equal(readPublicChanges(outside,before).state,'quiet')
  const first=readPublicChanges(outside).readings[0].fact
  assert.equal(first.rows.length+first.missing.length,10)
  assert.deepEqual([first.first,first.lastYear,first.latest.year],['2017','2026','2025'])
})

test('a one-sided historical backfill or withdrawal cannot become verified quiet',()=>{
  const before=snapshot('before')
  const after=snapshot('after',{unemployment_rate:{CHN:{2023:9,2024:3,2025:4}}})
  assert.deepEqual(readPublicChanges(after,before),{state:'waiting',readings:[],incomplete:true})
  const [{fact}]=readPublicChanges(after).readings
  assert.deepEqual(fact.excluded.filter(x=>x.missing.length===1),[{year:'2023',missing:['USA']}])
  const prior={...after,batch_id:'prior',retrieved:before.retrieved}
  assert.equal(readPublicChanges(snapshot('after'),prior).state,'incomplete')
  after.economies[0].cards[1].points[0].value+=1
  const mixed=readPublicChanges(after,before)
  assert.equal(mixed.state,'changes')
  assert.equal(mixed.incomplete,true)
})
