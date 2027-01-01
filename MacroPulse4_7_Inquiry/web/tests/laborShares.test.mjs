import test from 'node:test'
import assert from 'node:assert/strict'
import {shareChoices,shareLink} from '../src/explore/laborShares.ts'
import {guideRoute} from '../src/research/guideRoute.ts'

test('supplemental measures stay separate from primary chart choices and restore exact public years',()=>{
  for(const q of ['劳动力参与率','劳动参与率','Labor force participation','SL.TLF.CACT.ZS'])assert.deepEqual(shareChoices(q),['p'])
  for(const q of ['就业人口比率','employment-to-population','SL.EMP.TOTL.SP.ZS'])assert.deepEqual(shareChoices(q),['e'])
  for(const q of ['青年劳动参与率','失业率','employment rate'])assert.deepEqual(shareChoices(q),[])
  const period={from:'2023',through:'2024'}
  const href=shareLink('check','CHN',period)
  const read=q=>guideRoute(new URLSearchParams(q),['CHN'])
  assert.deepEqual(read(href).plan,{topic:'shares',share:'check',country:'CHN',period})
  for(const bad of ['&share=p','&private=question','&year=2024','&from=2020'])assert.equal(read(href+bad).status,'invalid')
})

test('identity checks are distinct from the published percentage and require the same age group, edition and batch',async()=>{
  const {matchesShares,shareResidual}=await import('../src/explore/laborShares.ts')
  const plan={topic:'shares',country:'CHN',period:{from:'2023',through:'2024'},share:'check'}
  const sample={share:'check',method:'ilo-share-v1',country:'CHN',definition:'annual-%-ILOEST-15+-labor-force-vs-population',
    batch_id:'fixture',source:'2026-12-16',collected:'2026-12-20',retrieved:'2026-12-22',revision:null,
    rows:[{year:2023,u:4.67,p:65.83,e:62.756},
      {year:2024,u:4.59,p:64.91,e:61.931,decline:true,exception:true,issue:null,vintage:'2026-09-10',version:'test'}],
    codes:{u:'SL.UEM.TOTL.ZS',p:'SL.TLF.CACT.ZS',e:'SL.EMP.TOTL.SP.ZS'}}
  assert.deepEqual(sample.rows.map(shareResidual),[{implied:62.755739,residual:.000261},{implied:61.930631,residual:.000369}])
  assert.equal(matchesShares(sample,plan,'fixture'),true)
  for(const change of [s=>s.definition='15-24',s=>s.codes.p='wrong',s=>s.batch_id='wrong',s=>s.country='GBR',
    s=>s.rows.reverse(),s=>s.rows.pop(),s=>s.rows[1].exception=false,s=>delete s.rows[1].version,
    s=>s.collected='2020-12-15',s=>s.rows[1].e=61,s=>s.rows[0].p=null,s=>s.rows[0].exception=true]){
    const copy=structuredClone(sample)
    change(copy)
    assert.equal(matchesShares(copy,plan,'fixture'),false,String(change))
  }
  sample.rows[1]={year:2024,u:4.59,issue:'missing'}
  assert.equal(matchesShares(sample,plan,'fixture'),true)
  assert.equal(shareResidual(sample.rows[1]),undefined)
  assert.deepEqual(shareChoices('就业人口比重'),['e'])
  assert.deepEqual(shareChoices('employment‑to‑population ratio'),['e'])
})
