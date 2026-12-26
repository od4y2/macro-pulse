import assert from 'node:assert/strict'
import test from 'node:test'
import { selectionRoute } from '../src/app/selectionRoute.ts'
import { comparisonLink } from '../src/explore/exploration.ts'
import { emptyBasis } from '../src/comparison/comparisonModel.ts'

const economies=[{iso:'CHN'},{iso:'USA'}]
const filter={country:'CHN',metric:'unemployment_rate',range:'10Y'}
const base={filter,economies,page:'overview',daily:false,independent:false,source:{}}
function select(origin,patch={},target=origin.page){
  const {query}=selectionRoute(origin,patch,target)
  return new URLSearchParams(query)
}

test('reselecting a metric cannot turn conflicting chart dates or bases into a shareable choice',()=>{
  const params=new URLSearchParams({...filter,peer:'USA',opt_interval:'invalid'})
  params.append('opt_interval','2020-01-01,2022-01-01')
  const origin={...base,params}
  const same=select(origin,{metric:filter.metric})
  assert.deepEqual(same.getAll('opt_interval'),params.getAll('opt_interval'))
  assert.equal(select(origin,{range:'5Y'}).has('opt_interval'),false)
  const comparison={...base,page:'comparison',params:new URLSearchParams({...filter,page:'comparison',peer:'USA',opt_basis:'bad'})}
  comparison.params.append('opt_basis',JSON.stringify(emptyBasis))
  const ambiguous=select(comparison,{metric:filter.metric})
  assert.equal(comparisonLink(ambiguous,filter,economies),null)
  assert.equal(select(comparison,{metric:'cpi_inflation'}).has('opt_basis'),false)
})

test('an explicit interval supersedes a previous comparison without inventing annual endpoints',()=>{
  const params=new URLSearchParams({...filter,peer:'USA',return_cmp_from:'2010',return_cmp_through:'2015'})
  const dates=['2019-01-01','2023-01-01']
  const annual=select({...base,params,interval:{dates,annual:true}}, {}, 'comparison')
  assert.deepEqual(Object.fromEntries(annual),{country:'CHN',metric:filter.metric,page:'comparison',peer:'USA',
    cmp_from:'2019',cmp_through:'2023'})
  const monthly=select({...base,params,interval:{dates,annual:false}}, {}, 'comparison')
  assert.deepEqual(Object.fromEntries(monthly),{...filter,page:'comparison',peer:'USA'})
  assert.equal(select({...base,params},{},'comparison').get('cmp_from'),'2010')
})

test('daily provenance survives a range edit but stops at a new metric or destination',()=>{
  const source={edition:'2025-01-01-120000-abcdef',record:'bls:jobs:2024-12'}
  const params=new URLSearchParams({...source,...filter,job_year:'2023',note:'discard'})
  const origin={...base,params,source}
  assert.deepEqual(Object.fromEntries(select(origin,{range:'5Y'})),{...source,...filter,range:'5Y',job_year:'2023'})
  assert.equal(select(origin,{metric:'cpi_inflation'}).has('record'),false)
  assert.equal(select(origin,{},'country').has('record'),false)
  assert.equal(select({...origin,daily:true},{country:'USA'},'provenance').get('record'),source.record)
})
