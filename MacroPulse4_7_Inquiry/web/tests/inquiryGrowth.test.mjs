import test from 'node:test'
import assert from 'node:assert/strict'
import {topicSeries} from '../src/home/topicModel.ts'
import {growthBasis} from '../src/research/inquiryGrowth.ts'
import {card} from './topicFixtures.mjs'

test('Only shared years enter the two correlations, retaining exclusions and standalone levels',()=>{
  const country={iso:'ZZZ',cards:[
    card('gdp_real_growth',[[2016,9],[2017,1],[2018,2],[2019,6],[2020,0],[2021,3]]),
    card('unemployment_rate',[[2016,3],[2017,4],[2018,6],[2020,6],[2021,9]])
  ]}
  const both=[false,true].map(mode=>topicSeries(country,'growth',2021,2016,mode))
  const {common,excluded,only}=growthBasis(both,country.iso)
  assert.deepEqual(excluded,[2016,2019,2020])
  assert.deepEqual(only,[2016,2020])
  for(const {points} of common)assert.deepEqual(points.map(p=>p.x_period),['2017','2018','2021'])
  assert.ok(Math.abs(common[0].r-1)<1e-12)
  assert.ok(Math.abs(common[1].r-5/Math.sqrt(76/3))<1e-12)
  assert.equal(both[1].filter(r=>r.b!=null).length,5)
  const short=growthBasis(both.map(rows=>rows.slice(0,-1)),country.iso).common
  assert.ok(short.every(s=>s.points.length===2&&s.r===undefined))
})
