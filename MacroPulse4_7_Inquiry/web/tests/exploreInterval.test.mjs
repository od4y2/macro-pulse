import test from 'node:test'
import assert from 'node:assert/strict'
import {exploreInterval,intervalPeers,periodMoves,intervalRank} from '../src/explore/exploreInterval.ts'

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
  assert.deepEqual(s.moves,{up:0,down:0,flat:1,run:0})
  assert.deepEqual(intervalRank(s.points,s.points[2]),{position:1,tied:true})
  assert.equal(intervalRank(s.points,data.points[0]),null)
  assert.equal(s.stats.gaps,1)
  assert.deepEqual(s.points,data.points.slice(1,5))
  assert.equal(data.latest.value,7)
})

test('runs respect changes of direction, missing periods and exact decimal changes',()=>{
  const m=measure([4.65,4.56,4.48,null,4.45,4.55,4.615])
  const s=exploreInterval(m,'All',new URLSearchParams())
  assert.equal(s.delta,-.035)
  assert.deepEqual(s.moves,{up:2,down:2,flat:0,run:2})
  m.points.at(-1).value=4.55
  assert.equal(exploreInterval(m,'All',new URLSearchParams()).moves.run,0)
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

test('change shortcuts use only consecutive, comparable observations inside the full window',()=>{
  const c=measure([10,2,5,null,9,4,4])
  assert.deepEqual(periodMoves(c,'5Y').map(({from,to,delta})=>[from.slice(0,4),to.slice(0,4),delta]),[
    ['2017','2018',3],['2020','2021',-5],['2021','2022',0],
  ])
  c.points.splice(3,1)
  assert.deepEqual(periodMoves(c,'All').map(m=>m.delta),[-8,3,-5,0])
  c.points[1].code='B'
  assert.deepEqual(periodMoves(c,'All'),[])
  assert.deepEqual(periodMoves(measure([2,null,4,null,6]),'All'),[])
})

test('quarterly movements distinguish a skipped release from an adjacent small change',()=>{
  const c=measure([1.1,1.105,6.2,6.2])
  c.points.forEach((p,i)=>p.period=['2019-10-01','2020-01-01','2020-07-01','2020-10-01'][i])
  Object.assign(c.latest,{frequency:'quarterly',period:c.points.at(-1).period})
  assert.deepEqual(periodMoves(c,'All').map(m=>m.delta),[0.005,0])
})
