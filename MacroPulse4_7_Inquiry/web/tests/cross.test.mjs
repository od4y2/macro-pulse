import assert from 'node:assert/strict'
import {test} from 'node:test'
import {readFileSync} from 'node:fs'
import {cross,crossHref,crossInput,nearestCross,replayCross} from '../src/home/cross.ts'

const sample=(iso,[a,b,c,d])=>({iso,cards:[[a,b],[c,d]].map(([x,y],i)=>{
  const code=['SL.UEM.TOTL.ZS','SL.UEM.1524.ZS'][i]
  const points=[x,y].map((value,j)=>({period:(2014+j)+'-01-01',value,vintage:'2016-08-01',provider:'world_bank',code,evidence_label:'real'}))
  return {indicator_id:i?'youth_unemployment_rate':'unemployment_rate',points,
    latest:{...points[1],source:{system:'world_bank',code},frequency:'annual',unit:'percent'}}
})})
const batch={batch_id:'f'.repeat(64),revision:null,retrieved:'2017-01-01'}
const snapshot=(...economies)=>({...batch,economies})
const withData=s=>cross(s,'AAA',2015,'pair')
if(process.env.MP_CROSS_FIXTURE){
  const s=JSON.parse(readFileSync(process.env.MP_CROSS_FIXTURE))
  test('pinned sample: pair and gap memberships, reference order, nearest comparable year',()=>{
    for(const [year,pair,gap] of [[2023,'CHN','CHN DEU GBR'],[2025,'CHN DEU GBR IND USA','CHN IND JPN KOR USA']]){
      for(const [mode,expected] of [['pair',pair],['gap',gap]]){
        const data=cross(s,'CHN',year,mode)
        assert.equal(data.n,10)
        assert.equal(data.hits.join(' '),expected)
        assert(data.rows.every((r,i)=>r.match===(i<data.hits.length)))
      }
    }
    assert.deepEqual(cross(s,'DEU',2023,'pair').hits,['DEU','BRA','IND','JPN','KOR','MEX','USA','ZAF'])
    assert.equal(nearestCross(s,'CHN',1991),1992)
    const list=s.economies.map(e=>e.iso)
    assert.equal(cross({...s,economies:s.economies.filter(e=>e.iso!=='CHN')},'CHN',2023,'pair',list).hits,null)
  })
}
test('nine ordered direction pairs versus three signed changes, crossing and tiny inputs',()=>{
  const moves=[-1,0,1], combos=moves.flatMap(du=>moves.map(dy=>[du,dy]))
  const s=snapshot(...combos.map(([u,y],i)=>sample('AA'+String.fromCharCode(65+i),[4,4+u,10,10+y])))
  for(const [i,e] of s.economies.entries()){
    assert.deepEqual(cross(s,e.iso,2015,'pair').hits,[e.iso])
    const out=cross(s,e.iso,2015,'gap')
    for(const row of out.rows){
      const [u,y]=combos[row.iso.charCodeAt(2)-65]
      assert.equal(row.dg,row.dy-row.du)
      assert.equal(row.match,Math.sign(y-u)===Math.sign(combos[i][1]-combos[i][0]))
    }
  }
  for(const [values,dg] of [[[4,5,5,4],-2],[[4,4,10,10.0001],.0001],[[4,4.2,5.1,5.3],0],
    [[.0000001,.0000002,4,4.0000001],0],[[1.1,1.2,1.2,1.3000000000000003],3e-16]]){
    assert.equal(withData(snapshot(sample('AAA',values))).rows[0].dg,dg)
  }
})
test('isolate bad cells, duplicate records, mixed definitions, missing references and lists',()=>{
  const one=sample('AAA',[4,4,5,5]),two=sample('BBB',[2,2,7,7])
  assert.equal(withData(snapshot(one)).n,1)
  for(const s of [snapshot(),snapshot(one,one),{...snapshot(one),batch_id:''},{...snapshot(one),retrieved:''}])assert.equal(withData(s),null)
  for(const [change,issue] of [
    [c=>c.points.push(c.points[0]),'conflict'],[c=>c.points.shift(),'missing'],
    [c=>c.latest.frequency='monthly','source'],[c=>c.latest.unit='fraction','source'],
    [c=>c.points[0].code='other','source'],[c=>c.points[0].provider='other','source'],
    [c=>c.points[0].value=Infinity,'source'],[c=>c.points[0].value=-.01,'source'],
    [c=>c.points[0].value=100.1,'source'],[c=>c.points[0].evidence_label='synthetic','source'],
    [c=>c.points[0].country_iso3='BBB','source'],[c=>c.points[0].frequency='monthly','source'],
    [c=>c.points[0].batch_id='wrong','batch'],[c=>c.points[0].vintage='2016-07-01','vintage'],
    [c=>c.points[0].vintage='','vintage'],[c=>c.points[0].vintage='2016-02-31','vintage'],
    [c=>c.points[0].version='conflict','vintage'],[c=>c.points[1].value=9,'conflict']
  ]){
    const s=structuredClone(snapshot(one,two));change(s.economies[0].cards[1])
    const x=withData(s)
    assert.equal(x.n,1)
    assert.equal(x.hits,null)
    assert(x.rows[0].cells.some(c=>c.issue===issue),issue)
    assert(x.rows.every(r=>r.match===null))
    assert.deepEqual(cross(s,'BBB',2015,'gap').hits,['BBB'])
  }
  const missing=sample('AAA',[null,null,null,null])
  const z=withData(snapshot(missing))
  assert.equal(z.n,0)
  assert.equal(z.hits,null)
  assert(z.rows[0].cells.every(c=>c.issue==='missing'))
  const out=withData(snapshot(one,two))
  out.rows[0].dy=2
  assert.equal(replayCross(out.rows,'AAA',2015,'pair').rows[0].dy,0)
})
test('public link canonicalizes only compatible lens and whitelisted values',()=>{
  const s=snapshot(sample('AAA',[1,2,3,4]))
  const url=crossHref('AAA',2015,'gap','AAA','&jobEnd=2017&jobFollow=1&private=abc',s.batch_id)
  const check=u=>crossInput(s,new URLSearchParams(u))
  assert.deepEqual(check(url),{country:'AAA',year:2015,mode:'gap',target:'AAA',lens:'&jobEnd=2017&jobFollow=1',pin:s.batch_id})
  for(const bad of [url+'&year=2015',url+'&match=gap',url.replace('AAA&xb','ZZZ&xb'),url.replace('2017','2025'),
    url.replace('gap','both'),url.replace('xv=1','xv=0'),url+'&private=abc',url.replace('jobFollow=1','jobFollow=0')])assert.equal(check(bad),null)
})
