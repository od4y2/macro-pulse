import test from 'node:test'
import assert from 'node:assert/strict'
import {initial,saveCopy,loadCopy,copies} from '../src/research/localCopies.ts'

test('named copies preserve earlier versions and validate legacy and damaged mappings',()=>{
  const mock={getItem(k){return this[k]??null},setItem(k,v){this[k]=v}}
  Object.defineProperty(globalThis,'localStorage',{value:mock,configurable:true})
  try{
    const result={version:2}
    const first=saveCopy(initial,result,'Example')
    const second=saveCopy({...initial,lag:2},result,'Example')
    assert.equal(copies().length,2)
    assert.equal(loadCopy(first).p.lag,0)
    assert.equal(loadCopy(second).p.lag,2)
    mock[first]=JSON.stringify({p:{...initial,columns:undefined},result})
    assert.ok(loadCopy(first).legacy)
    mock[second]=JSON.stringify({p:{...initial,columns:[false]},result})
    assert.throws(()=>loadCopy(second))
    assert.equal(copies().length,2)
  }finally{delete globalThis.localStorage}
})
