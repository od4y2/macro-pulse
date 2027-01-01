import test from 'node:test'
import assert from 'node:assert/strict'
import { readOkun, questionHref, okunQuery } from '../src/research/okun.ts'
const e={primary:{from:'2015',through:'2025'},order:['CHN','USA'],metric:'unemployment_rate',window:'10Y'}
test('primary member and original rolling return path survive an explicit raw window',()=>{
  const p=new URLSearchParams(questionHref(e))
  const read=()=>readOkun(p,e.order)
  const {plan,run,back}=read()
  assert.equal(run,false)
  assert.deepEqual(plan,{country:'CHN',start:'2015',end:'2025'})
  assert.equal(new URLSearchParams(back).get('range'),'10Y')
  assert.equal(okunQuery(plan,true),'/api/research?country=CHN&okun=run&start=2015&end=2025')
  for(const bad of ['?page=comparison&note=bad','https://example.test','?page=comparison&country=CHN&peer=USA&metric=gdp_real_growth&range=All&note=bad']){
    p.set('back',bad)
    assert.equal(read(),null)
  }
  p.delete('back')
  p.append('country','CHN')
  assert.equal(read(),null)
  assert.equal(questionHref({...e,metric:'youth_unemployment_rate'}),null)
})
