import test from 'node:test'
import assert from 'node:assert/strict'
import { rememberPublicBatch } from '../src/shared/publicHistory.ts'
import { readPublicChanges } from '../src/daily/publicChanges.ts'
import { comparisonHref } from '../src/research/okun.ts'
import { annualRates } from '../src/shared/evidence.ts'

const headline = ['unemployment_rate', 'gdp_real_growth', 'cpi_inflation']
function snapshot(batch_id, update = {}) {
  const economies = ['CHN', 'USA'].map((iso, index) => ({
    iso,
    cards: headline.map(indicator_id => {
      const [code, unit] = annualRates[indicator_id]
      const series = update[indicator_id]?.[iso] ?? { 2024: 3 + index, 2025: 4 + index }
      const source = { system: 'world_bank', code }
      const points = Object.entries(series).map(([year, value]) => ({
        period: year + '-01-01', value, provider: source.system, code, vintage: '2026-01-01',
        evidence_label: 'observed', quality_grade: 'A', missing_reason: null,
      }))
      return { indicator_id, latest: points.length ? { ...points.at(-1), source, unit, frequency: 'annual' } : null,
        points, change: null, freshness: '', change_reason: null, unavailable_reason: null }
    }),
  }))
  return { batch_id, economies, retrieved: '2026-12-23T00:00:00Z', revision: null, cached: false, warning: '', schema: 2 }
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
    page: 'comparison', country: 'CHN', peer: 'USA', metric: 'unemployment_rate', range: '10Y',
  })
})

test('public history uses the previous distinct usable batch and identical observations stay quiet', () => {
  const before = snapshot('before')
  const after = snapshot('after')
  const first = rememberPublicBatch({ current: null, previous: null }, before)
  const history = rememberPublicBatch(first, after)
  assert.equal(history.previous, before)
  assert.equal(rememberPublicBatch(history, snapshot('after')), history)
  assert.equal(rememberPublicBatch(history, { ...before, cached: true }), history)
  assert.deepEqual(readPublicChanges(after, history.previous), { state: 'quiet', readings: [], incomplete: false })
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
  assert.deepEqual(readPublicChanges(after, before), { state: 'incomplete', readings: [], incomplete: true })
  const noSources = { ...before, economies: [] }
  assert.equal(readPublicChanges(noSources, before).state, 'unavailable')
})
