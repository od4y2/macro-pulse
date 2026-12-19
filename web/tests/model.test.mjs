import test from 'node:test'
import assert from 'node:assert/strict'
import { closest, encodeCsv, monthOf, peers, readFilter, resolve, scale, segments, series } from '../src/model.ts'

const point = (year,value,month='01') => ({period:year+'-'+month+'-01',value})
const points = [point(2015,-1),point(2019,4),point(2020,null),point(2021,1),point(2022,3),point(2024,2),point(2025,null)]
const latest = {...points[5],frequency:'annual',unit:'percent'}
const gdp = {indicator_id:'gdp_real_growth',latest,points}
const policy = {indicator_id:'policy_rate',latest:{...latest,frequency:'monthly'},points}
const usa = {iso:'USA',cards:[gdp,policy]}
const bra = {iso:'BRA',cards:[gdp,{...policy,latest:null}]}
const economies = [bra,usa]
test('URL round-trip preserves the requested metric through a fallback',()=>{
  const filter = readFilter('?country=BRA&metric=policy_rate&range=5Y',economies)
  assert.deepEqual(readFilter(new URLSearchParams(filter).toString(),economies),filter)
  assert.equal(resolve(economies,filter).fallback,true)
  assert.equal(resolve(economies,filter).card,gdp)
  assert.equal(resolve(economies,{...filter,country:'USA'}).card,policy)
})
test('bad parameters recover to a real economy and known indicator',()=>{
  assert.deepEqual(readFilter('?country=X&metric=constructor&range=0Y',economies),{country:'USA',metric:'gdp_real_growth',range:'10Y'})
})
test('time windows use the last observed period and keep missing rows',()=>{
  assert.deepEqual(series(gdp,'5Y'),points.slice(1))
  assert.deepEqual(series(gdp,'10Y'),points)
  assert.deepEqual(series(gdp,'All'),points)
})
test('observed zero, isolated dots, gaps and skipped rows remain distinct',()=>{
  assert.deepEqual(segments(points,'annual').map(group=>group.length),[1,1,2,1])
  const monthly = [point(2024,0,'12'),point(2025,3),point(2025,4,'03')]
  assert.deepEqual(segments(monthly,'monthly').map(g=>g.length),[2,1])
  assert.deepEqual(segments([],'monthly'),[])
})
test('chart scales keep negative, flat and single observations in bounds',()=>{
  for(const data of [points,[point(2022,-4)],[point(2022,0)],[point(2022,1),point(2023,1)],[]]){
    const {min,max,ticks} = scale(data)
    assert.ok(max>min && ticks.length>=2)
    for(const p of data) if(p.value!=null) assert.ok(min<=p.value && max>=p.value)
  }
  assert.equal(closest(points,monthOf(points[2])+.3),2)
})
test('cross section rejects mixed periods, units, missing values and frequencies',()=>{
  const altered = patch => ({...bra,cards:[{...gdp,...patch}]})
  const others = [altered({latest:{...latest,frequency:'monthly'}}),altered({latest:{...latest,unit:'fraction'}}),
    altered({points:[point(2024,null)]}),altered({points:[point(2025,12)]})]
  assert.deepEqual(peers([...economies,...others],gdp).map(r=>r.economy.iso),['BRA','USA'])
})
test('CSV includes raw negative values, nulls, identity, and protects formula-like metadata',()=>{
  const csv = encodeCsv({retrieved:'today',revision:null},'USA',{...gdp,points:[{...points[0],code:'=now()'},points.at(-1)]},'All')
  assert.match(csv,/"USA","gdp_real_growth","2015-01-01","-1"/)
  assert.match(csv,/"2025-01-01",""/)
  assert.match(csv,/"'=now\(\)"/)
  assert.match(csv,/"unpinned"/)
})
