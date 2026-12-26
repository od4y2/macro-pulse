import test from 'node:test'
import assert from 'node:assert/strict'
import {curveRows,curveReplay,reviewCurve,reviewVerdict} from '../src/workspace/curveReplay.ts'

// Published paired observations. Edition metadata and fingerprints are test doubles.
const url='https://home.treasury.gov/resource-center/data-chart-center/interest-rates/pages/xml?data=daily_treasury_yield_curve&field_tdr_date_value=2026'
const values=[[11,4.74,4.88,14],[14,4.72,4.86,14],[15,4.67,4.84,17],[16,4.71,4.90,19],[17,4.81,4.99,18],[18,4.81,4.98,17]]
const fixture=()=>({
  edition:'2026-12-20-080010-abcdef',cutoff:'2026-12-20T08:00:10+08:00',failed:false,
  sources:[{key:'ust',status:'正常',count:6}],
  entries:values.map(([d,two,ten,spread])=>{
    const day='2026-12-'+d
    return {day,id:'ust:'+day,period:day,first:'2026-12-19 12:27',source:'ust',metric:'ust',
      urls:[url],version:String(d).repeat(32),values:{two,ten,spread},stale:false}
  }),
})
const replay=(d,end='2026-12-18',widen=true)=>curveReplay(d,'2026-12-11',end,widen)
test('US Treasury basis point decomposition checks both endpoints and the stated direction',()=>{
  const d=fixture()
  const r=replay(d)
  assert.deepEqual([r.long,r.short,r.shift,r.verdict],[10,-7,3,'support'])
  assert.equal(replay(d,'2026-12-18',false).verdict,'weaken')
  assert.equal(replay(d,'2026-12-14').verdict,'unchanged')
  assert.equal(replay(d,'2026-12-11'),null)
  for(const change of [
    d=>d.failed=true,d=>d.entries[0].values.ten=null,d=>d.entries[0].values.spread=1,
    d=>d.entries[1]=d.entries[2],d=>d.entries[1].version='bad',d=>d.entries[0].period='2026-12-14',
    d=>d.entries[0].first='2026-12-21 08:00',d=>d.entries[0].stale=true,d=>d.sources[0].status='失败',
  ]){
    const x=fixture()
    change(x)
    assert.deepEqual(curveRows(x),[])
    assert.equal(replay(x),null)
  }
})

test('next paired date only, no repeated news, revisions stay separate',()=>{
  const d=fixture()
  const packet=replay(d,'2026-12-14').packet
  const old=structuredClone(packet)
  const event=reviewCurve(packet,d)
  assert.equal(reviewVerdict(event),'support')
  assert.match(event.evidence[1],/2026-12-15/)
  assert.equal(reviewVerdict(reviewCurve(replay(d,'2026-12-17').packet,d)),'weaken')
  assert.equal(reviewVerdict(reviewCurve(replay(d).packet,d)),'unchanged')
  d.edition='2026-12-21-080010-abcdef'
  d.cutoff='2026-12-21T08:00:10+08:00'
  assert.equal(reviewCurve(packet,d).id,event.id)
  d.entries[1].version='0'.repeat(64)
  assert.equal(reviewVerdict(reviewCurve(packet,d)),'incomparable')
  assert.deepEqual(packet,old)
  assert.equal(reviewVerdict({status:'ready',id:'sofr',direction:'mixed'}),'incomparable')
})

test('the original private judgment survives an archived review and backup',async()=>{
  const store=new Map()
  globalThis.localStorage={getItem:k=>store.get(k)??null,setItem:(k,v)=>store.set(k,v)}
  const a=await import('../src/workspace/journal.ts?curve')
  const d=fixture()
  const packet=replay(d,'2026-12-17').packet
  const note={text:'Private view',reason:'Private reason',condition:'Next check',deadline:'',
    topic:'Curve',stance:'custom',binding:'manual',status:'confirmed',exposure:'interpreted',firstSeen:null}
  const saved=await a.saveVersion({packet,note})
  assert.ok(saved)
  for(let i=0;i<2;i++)assert.ok(await a.recordEvent(saved.id,saved.version.id,reviewCurve(packet,d)))
  const [entry]=JSON.parse(a.exportJournal(true,true)).entries
  assert.deepEqual(entry.versions[0].note,note)
  assert.equal(entry.events.length,1)
  assert.equal(entry.events[0].direction,'weaken')
  assert.doesNotMatch(JSON.stringify(packet),/Private/)
})
