import test from 'node:test'
import assert from 'node:assert/strict'
import {initialMetric, explore,counterpart,rememberFilter,rememberPeer,rememberGroup,carryComparison,writeComparison} from '../src/explore/exploration.ts'
const group=['USA','JPN','CHN','BRA'].map(iso=>({iso}))
test('an explicit story opens its own economy, not the GDP example or a previous request',()=>{
  const map=new Map()
  globalThis.sessionStorage={getItem:k=>map.get(k),setItem:(k,v)=>map.set(k,v)}
  rememberFilter({country:'USA',metric:'cpi_inflation',range:'5Y'})
  assert.deepEqual(explore('?story=jobs&country=JPN&year=2010',group).filter,{country:'JPN',metric:'unemployment_rate',range:'5Y'})
  assert.equal(explore('?page=country&country=BRA',group).filter.metric,'cpi_inflation')
  assert.deepEqual(explore('?country=USA&country=CHN&metric=invalid',group).invalid,['country','metric'])
  rememberPeer('JPN','BRA')
  assert.equal(counterpart(new URLSearchParams(),'JPN',group).peer,'BRA')
  assert.equal(counterpart(new URLSearchParams({opt_peer:'"CHN"'}),'JPN',group).peer,'CHN')
  assert.equal(counterpart(new URLSearchParams({peer:'JPN'}),'JPN',group).invalid,true)
  assert.notEqual(counterpart(new URLSearchParams({peer:'BRA'}),'BRA',group).peer,'BRA')
})

test('Explore starts at the first shortcut and keeps the economy, window and explicit links',()=>{
  const data=new Map()
  globalThis.sessionStorage={getItem:k=>data.get(k),setItem:(k,v)=>data.set(k,v)}
  rememberFilter({country:'JPN',metric:'youth_unemployment_rate',range:'5Y'})
  assert.deepEqual(explore('?page=overview',group).filter,{country:'JPN',metric:'gdp_real_growth',range:'5Y'})
  assert.equal(explore('?country=BRA',group).filter.metric,'gdp_real_growth')
  assert.equal(explore('?page=country',group).filter.metric,'youth_unemployment_rate')
  assert.equal(explore('?page=overview&metric=cpi_inflation',group).filter.metric,'cpi_inflation')
  for(const search of ['?page=overview','?page=country','?country=BRA','?metric=cpi_inflation','?metric=nope','?metric=neet_rate&metric=cpi_inflation']){
    assert.equal(initialMetric(search),explore(search,group).filter.metric)
  }
  assert.equal(initialMetric(''),'gdp_real_growth')
})

test('the leftmost available shortcut leads, but specific links keep a missing series',()=>{
  const cards=[{indicator_id:'unemployment_rate',latest:{}},{indicator_id:'gdp_real_growth',latest:null},{indicator_id:'cpi_inflation',latest:{}}]
  const partial=[{iso:'JPN',cards}]
  assert.equal(explore('?page=overview',partial).filter.metric,'cpi_inflation')
  assert.equal(explore('?metric=gdp_real_growth',partial).filter.metric,'gdp_real_growth')
})

const countries=[...group,{iso:'DEU'},{iso:'ZAF'}]
const resolve=(query,country='JPN')=>counterpart(new URLSearchParams(query),country,countries)
function go(query,page,next='JPN',peer){
  const result=new URLSearchParams({country:next,metric:'cpi_inflation',range:'5Y'})
  if(page!=='overview')result.set('page',page)
  carryComparison(result,new URLSearchParams(query),'JPN',countries,peer)
  return result
}

test('comparison groups survive country and overview round trips, including no selection and hidden focus',()=>{
  globalThis.sessionStorage={getItem(){throw Error('disabled')},setItem(){throw Error('disabled')}}
  assert.equal(resolve('').group,undefined)
  const start=go('page=country&opt_peer=%22DEU%22','comparison')
  assert.equal(start.get('peer'),'DEU')
  assert.equal(resolve(go(start,'country')).peer,'DEU')
  for(const selection of [['JPN','DEU'],['JPN','ZAF'],['JPN','DEU','ZAF'],['JPN'],[],['ZAF'],['ZAF','JPN'],['ZAF','BRA']]){
    const choice=new URLSearchParams(start)
    writeComparison(choice,'JPN',selection)
    rememberGroup('JPN',selection)
    for(const page of ['country','overview']){
      const middle=go(choice,page)
      const end=go(middle,'comparison')
      for(const route of [choice,middle,end]){
        assert.deepEqual(resolve(route).group,selection)
        assert.equal(resolve(route).invalid,false)
        assert.equal(['peer','opt_peer','opt_group'].filter(k=>route.has(k)).length,1)
      }
    }
  }
})

test('latest explicit choice wins over stale two-country fields and per-country memory',()=>{
  const map=new Map([['macropulse.peer.v1.JPN','BRA']])
  globalThis.sessionStorage={getItem:k=>map.get(k),setItem:(k,v)=>map.set(k,v)}
  assert.deepEqual(resolve('').group,['JPN','BRA'])
  rememberGroup('JPN',['JPN','DEU','ZAF'])
  rememberPeer('USA','BRA')
  const stale='page=comparison&peer=DEU&opt_group=["JPN","ZAF"]'
  assert.equal(resolve(stale).peer,'ZAF')
  const country=go(stale,'country')
  assert.equal(country.get('opt_peer'),'"ZAF"')
  assert.equal(country.has('peer'),false)
  assert.equal(resolve(go(country,'comparison')).peer,'ZAF')
  assert.deepEqual(resolve('').group,['JPN','DEU','ZAF'])
  assert.deepEqual(resolve(go(stale,'comparison','USA'),'USA').group,['USA','BRA'])
  assert.equal(resolve(go(stale,'country','CHN'),'CHN').group,undefined)
  const explicit=go('page=country&opt_group=["JPN","DEU","ZAF"]','comparison','JPN','BRA')
  assert.equal(explicit.get('peer'),'BRA')
  assert.deepEqual(resolve('').group,['JPN','BRA'])
  rememberGroup('JPN',[])
  assert.deepEqual(resolve('').group,[])
  assert.deepEqual(resolve('peer=DEU').group,['JPN','DEU'])
  assert.deepEqual(resolve('').group,[])
})

test('broken links never supply a different comparison or fall through to memory',()=>{
  const map=new Map()
  globalThis.sessionStorage={getItem:k=>map.get(k),setItem:(k,v)=>map.set(k,v)}
  rememberPeer('JPN','DEU')
  for(const query of [
    'peer=JPN','opt_peer="JPN"','peer=DEU&peer=ZAF','peer=','opt_peer=null',
    'opt_peer="DEU"&opt_peer="DEU"','peer=BRA&opt_peer="DEU"','opt_group=',
    'opt_group=["XXX"]','opt_group=["JPN","JPN"]','opt_group=42','opt_group="USA"',
    'opt_group=[null]','opt_group={}&peer=DEU','opt_group=[]&opt_group=["JPN"]',
  ]){
    assert.equal(resolve(query).invalid,true,query)
    assert.equal(resolve(query).peer,'',query)
    assert.equal(resolve(go(query,'comparison')).invalid,true,query)
  }
  assert.equal(resolve('').peer,'DEU')
})
