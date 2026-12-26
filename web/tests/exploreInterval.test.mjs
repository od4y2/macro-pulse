import test from 'node:test'
import assert from 'node:assert/strict'
import {exploreInterval,intervalPeers} from '../src/exploreInterval.ts'

function measure(values){
  const points=values.map((value,i)=>({period:(2016+i)+'-01-01',value,provider:'test',code:'A'}))
  return {indicator_id:'unemployment_rate',points,
    latest:{...points.at(-1),unit:'percent',frequency:'annual',source:{system:'test',code:'A'}}}
}
const data=measure([3,1,null,4,4,6,7])
const period='2017-01-01,2020-01-01'
const dates=new URLSearchParams({opt_interval:period})

test('interval uses the selected endpoints, raw observations and ties, without filling missing dates',()=>{
  const s=exploreInterval(data,'All',dates)
  assert.ok(s.custom)
  assert.equal(s.end.value,4)
  assert.equal(s.delta,3)
  assert.equal(s.position,1)
  assert.ok(s.tied)
  assert.equal(s.stats.count,3)
  assert.equal(s.stats.mean,3)
  assert.equal(s.stats.gaps,1)
  assert.deepEqual(s.points,data.points.slice(1,5))
  assert.equal(data.latest.value,7)
})

test('unavailable dates, reversed, repeated and malformed selections fall back to the visible range',()=>{
  for(const invalid of ['2018-01-01,2020-01-01','2016-01-01,2020-01-01','2020-01-01,2017-01-01',
      '2020-01-01,2020-01-01',period+',more',period+'&opt_interval='+period]){
    const s=exploreInterval(data,'5Y',new URLSearchParams('opt_interval='+invalid))
    assert.equal(s.invalid,true)
    assert.equal(s.custom,false)
    assert.equal(s.start.period,'2017-01-01')
    assert.equal(s.end.value,7)
  }
  assert.equal(exploreInterval(data,'5Y',new URLSearchParams()).invalid,false)
})

test('inconsistent series, duplicate observations or one valid date are not a usable interval',()=>{
  const mixed=measure([1,2])
  mixed.points[0].code='B'
  assert.equal(exploreInterval(mixed,'All',new URLSearchParams()).reason,'basis')
  const duplicate=measure([1,2])
  duplicate.points.unshift(duplicate.points[0])
  assert.equal(exploreInterval(duplicate,'All',new URLSearchParams()).reason,'basis')
  assert.equal(exploreInterval(measure([null,2]),'All',new URLSearchParams()).reason,'sample')
})

test('ending levels need a matching end, changes require both comparable observations',()=>{
  const peer=(iso,card)=>({iso,cards:[card]})
  const other=measure([2,8,5,1,1,0])
  const mixed=measure([1,2,3,4,5])
  mixed.points[1].provider='other'
  const countries=[peer('A',data),peer('B',other),peer('C',measure([2,null,6,6,6])),
    peer('D',measure([3,3,6,2,null,7])),peer('E',mixed)]
  const s=exploreInterval(data,'All',dates)
  const levels=intervalPeers(countries,data,s,false)
  assert.deepEqual(levels.map(r=>[r.economy.iso,r.value,r.delta]),[['A',4,3],['B',1,-7],['C',6,null],['E',5,null]])
  assert.deepEqual(levels[0].card.points,s.points)
  assert.deepEqual(intervalPeers(countries,data,s,true).map(r=>r.value),[3,-7])
  assert.deepEqual(intervalPeers(countries,{...data,latest:{...data.latest,unit:'constant_local_currency'}},s,false),[])
})
