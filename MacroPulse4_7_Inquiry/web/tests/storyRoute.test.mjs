import assert from 'node:assert/strict'
import test from 'node:test'
import {jobTrendHref,jobYear,lastStoryHref,rememberStory,markRead,readBefore,readTime,storyHref,verifyHref} from '../src/home/storyRoute.ts'
import {laborHref,laborRoute} from '../src/research/studyPlan.ts'
import {directionSummary,gapSummary,headlinePrompt,rateChange} from '../src/home/jobsSummary.ts'

test('jobs answers preserve the legacy prompt and both readings of zero',()=>{
  assert.equal(headlinePrompt(undefined,true),'总体失业率如何变化，')
  assert.equal(headlinePrompt(0,false),'Unemployment held steady.')
  assert.equal(headlinePrompt(-0.001,true),'总体失业率下降，')
  assert.equal(directionSummary('opposite',false),'These years show opposite moves.')
  assert.equal(directionSummary('flat',true),'看这两年，至少一组保持不变。')
  assert.deepEqual(rateChange(0,false,false),{direction:'unchanged',text:'was unchanged'})
  assert.deepEqual(rateChange(0,false,true),{direction:'unchanged',text:'held steady'})
  assert.deepEqual(rateChange(-0.0001,true,true),{direction:'down',text:'下降 0.0001 个百分点'})
  assert.deepEqual(rateChange(0.01,false,false),{direction:'up',text:'rose 0.010 pp'})
})

test('jobs gap wording respects both endpoints and the precision of small changes',()=>{
  const gap=(gaps,amount,zh)=>gapSummary({gaps,changes:{gap:amount}},zh)
  assert.equal(gap([0,0.01],0.01,false),'Youth–overall unemployment gap widened by 0.010 pp.')
  assert.equal(gap([0.002,0],-0.002,true),'青年减总体的失业率差值缩小 0.002 个百分点。')
  assert.equal(gap([-1,-0.5],0.5,true),'青年减总体的失业率差值上升 0.500 个百分点。')
  assert.equal(gap([0,-0.0002],-0.0002,false),'Youth-minus-overall unemployment difference fell by 0.0002 pp.')
  assert.equal(gap([-1,-1],0,false),'Youth-minus-overall unemployment difference held steady.')
})

function withStorage(storage,run){
  const original=Object.getOwnPropertyDescriptor(globalThis,'localStorage')
  Object.defineProperty(globalThis,'localStorage',{value:storage,configurable:true})
  try{run()}finally{
    if(original)Object.defineProperty(globalThis,'localStorage',original)
    else delete globalThis.localStorage
  }
}

function memory(){
  const entries=new Map()
  return {
    getItem:key=>entries.get(key)??null,
    setItem:(key,value)=>entries.set(key,value),
    removeItem:key=>entries.delete(key),
    entries,
  }
}

test('story and verification links contain only public parameters',()=>{
  assert.equal(storyHref('CHN',2023),'?story=jobs&country=CHN&year=2023')
  assert.equal(verifyHref('JPN',2022),laborHref('JPN','2022',true)+'&fromStory=jobs')
  const route=new URLSearchParams(verifyHref('JPN',2022))
  assert.deepEqual(laborRoute(route,['CHN','JPN']),{country:'JPN',year:'2022',invalid:false,confirmed:true})
  assert.equal(storyHref('CHN&private=secret',9999),'?story=jobs&country=&year=')
  assert.equal(verifyHref('bad route',Number.NaN),laborHref('','',true)+'&fromStory=jobs')
})

test('only a single explicit headline study attaches the original years to its own trend',()=>{
  const route=jobTrendHref('CHN',2023,2025)
  const read=s=>jobYear(new URLSearchParams(s),'CHN')
  assert.equal(read(route),2023)
  assert.equal(read(route.replace('page=overview&','')),2023)
  assert.equal(new URLSearchParams(route).get('range'),'10Y')
  assert.equal(new URLSearchParams(jobTrendHref('USA',2007,2025)).get('range'),'All')
  for(const bad of [route+'&job_year=2024',route.replace('CHN','USA'),route.replace('2023','2201'),
    route.replace('overview','country'),route.replace('unemployment_rate','gdp_real_growth'),
    '?job_year=2023',storyHref('CHN',2023)])assert.equal(read(bad),undefined)
})

test('exposure is local to the exact exercise and keeps its first display time',()=>{
  const storage=memory()
  withStorage(storage,()=>{
    assert.equal(readBefore('CHN',2023),false)
    assert.equal(storage.entries.size,0)
    const shown=markRead('CHN',2023)
    assert.ok(Number.isFinite(Date.parse(shown)))
    assert.equal(markRead('chn',2023),shown)
    assert.equal(readTime('CHN',2023),shown)
    assert.equal(readBefore('CHN',2023),true)
    assert.equal(readBefore('CHN',2024),false)
    assert.equal(readBefore('USA',2023),false)
    assert.deepEqual([...storage.entries],[['macropulse.seen.v1.CHN.2022–2023',shown]])
  })
  withStorage(memory(),()=>assert.equal(readBefore('CHN',2023),false))
})

test('older labor exposure keys carry forward and malformed keys stay conservative',()=>{
  const storage=memory()
  storage.setItem('macropulse.seen.v1.CHN.2022–2023','2026-12-01T00:00:00.000Z')
  storage.setItem('macropulse.seen.v1.USA.2022–2023','corrupt')
  withStorage(storage,()=>{
    assert.equal(readTime('CHN',2023),'2026-12-01T00:00:00.000Z')
    assert.equal(markRead('CHN',2023),'2026-12-01T00:00:00.000Z')
    assert.equal(readTime('USA',2023),undefined)
    assert.equal(readBefore('USA',2023),true)
  })
})

test('unwritable storage cannot confirm a first judgment',()=>{
  const blocked=memory()
  blocked.setItem=()=>{throw Error('unwritable')}
  withStorage(blocked,()=>{
    assert.equal(readTime('CHN',2023),undefined)
    assert.equal(readBefore('CHN',2023),true)
    markRead('CHN',2023)
    assert.ok(Number.isFinite(Date.parse(readTime('CHN',2023))))
    assert.equal(blocked.entries.size,0)
  })
  const silent=memory()
  silent.setItem=()=>{}
  withStorage(silent,()=>assert.equal(readBefore('CHN',2023),true))
})

test('the home link accepts only a canonical, supported in-tab study selection',()=>{
  const before=Object.getOwnPropertyDescriptor(globalThis,'sessionStorage')
  const storage=memory()
  Object.defineProperty(globalThis,'sessionStorage',{configurable:true,value:storage})
  try{
    assert.equal(lastStoryHref(),'?story=jobs')
    const href=rememberStory('JPN',2021)
    assert.equal(lastStoryHref([{iso:'JPN'}]),href)
    assert.equal(lastStoryHref([{iso:'CHN'}]),'?story=jobs')
    const [key]=storage.entries.keys()
    for(const invalid of ['//example.org',href+'&note=private',href+'&year=2022',storyHref('JPN',2026)]){
      storage.setItem(key,invalid)
      assert.equal(lastStoryHref(),'?story=jobs')
    }
    const cards=['unemployment_rate','youth_unemployment_rate'].map(indicator_id=>({indicator_id,latest:{period:'2026-01-01'}}))
    assert.equal(lastStoryHref([{iso:'JPN',cards}]),storyHref('JPN',2026))
    assert.equal(lastStoryHref([{iso:'JPN',cards:cards.slice(0,1)}]),'?story=jobs')
    Object.defineProperty(globalThis,'sessionStorage',{configurable:true,get(){throw new Error('blocked')}})
    assert.equal(rememberStory('JPN',2021),href)
    assert.equal(lastStoryHref(),'?story=jobs')
  }finally{
    if(before)Object.defineProperty(globalThis,'sessionStorage',before)
    else delete globalThis.sessionStorage
  }
})
