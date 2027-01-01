import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import test from 'node:test'
import {runInNewContext} from 'node:vm'
import {lastStoryHref,rememberStory,studyInput} from '../src/home/storyRoute.ts'
import {explore} from '../src/explore/exploration.ts'

const source=readFileSync(new URL('../src/initialOverview.js',import.meta.url),'utf8')
const countries=['CHN','JPN','USA'].map(iso=>({iso,cards:[]}))
const key='macropulse.lastStory.v1'
const current=search=>studyInput(new URLSearchParams(search),countries).path

function tab(t){
  const values=new Map()
  globalThis.sessionStorage={getItem:k=>values.get(k)??null,setItem:(k,v)=>values.set(k,v)}
  t.after(()=>delete globalThis.sessionStorage)
  return values
}
async function hint(search='',preference=''){
  const paths=[]
  runInNewContext(source,{window:{},performance,URLSearchParams,AbortController,sessionStorage,
    setTimeout:()=>0,clearTimeout:()=>{},location:{search,hash:'',hostname:'127.0.0.1'},
    localStorage:{getItem:k=>k===preference?'research':null},
    fetch:async url=>{
      if(url.startsWith('/api/labor?'))paths.push(url)
      return Response.json({},{headers:{'X-MacroPulse-Batch':'d'.repeat(64)}})
    }})
  await new Promise(setImmediate)
  return paths
}

test('return mode keeps the verified lab year distinct from a following home',async t=>{
  tab(t)
  const following=rememberStory('JPN',2025,true)
  assert.equal(following,'?story=jobs&country=JPN')
  assert.equal(lastStoryHref(countries),following)
  assert.equal(lastStoryHref(countries,true),'?story=jobs&country=JPN&year=2025')
  assert.equal(explore('',countries).filter.country,'JPN')
  assert.equal(current(''),'/api/labor?country=JPN&year=latest')
  assert.deepEqual(await hint(),[current('')])
  rememberStory('JPN',2022)
  assert.equal(current(''),'/api/labor?country=JPN&year=2022')
  assert.deepEqual(await hint(),[current('')])
  for(const search of ['?story=jobs','?story=jobs&country=USA&year=2020']){
    assert.ok(current(search).includes(search.includes('USA')?'USA&year=2020':'CHN&year=latest'))
    assert.deepEqual(await hint(search),[current(search)])
  }
  for(const pref of ['macropulse.start.v3','mp4.continue'])assert.deepEqual(await hint('',pref),[])
})

test('malformed or inaccessible tab data never enters a public path',async t=>{
  const values=tab(t)
  for(const raw of ['?story=jobs&country=JPN&year=2023&follow=1&note=private',
    '?story=jobs&country=JPN&year=2023&follow=0','?story=jobs&country=XXX&year=2023&follow=1']){
    values.set(key,raw)
    assert.equal(current(''),'/api/labor?country=CHN&year=latest')
    assert.deepEqual(await hint(),[current('')])
  }
  values.set(key,'?story=jobs&country=JPN&year=2026')
  assert.deepEqual(await hint(),[])
  sessionStorage.getItem=()=>{throw Error('blocked')}
  assert.equal(current(''),'/api/labor?country=CHN&year=latest')
  assert.deepEqual(await hint(),[current('')])
})

test('the pinned comparison window stays with this tab, never in public requests',async t=>{
  tab(t)
  const field='&jobEnd=2025&jobFollow=1'
  const stored=rememberStory('CHN',2023,false,field)
  assert.equal(lastStoryHref(countries),stored)
  const input=q=>studyInput(new URLSearchParams(q),countries)
  assert.equal(input('').anchor,2025)
  assert.equal(input('').resume,true)
  assert.deepEqual(await hint(),['/api/labor?country=CHN&year=2023'])
  for(const a of ['2023','2022','2033','no','2024&jobEnd=2025']){
    const query='?story=jobs&country=JPN&year=2023&jobEnd='+a
    assert.equal(input(query).anchor,0)
    assert.equal(input(query).path,'/api/labor?country=JPN&year=2023')
    // Duplicate keys suppress the optional prefetch. No unknown value should
    // ever be forwarded on the actual, canonical read.
    assert.deepEqual(await hint(query),a.includes('&')?[]:[input(query).path])
  }
})
