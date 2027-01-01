import assert from 'node:assert/strict'
import test from 'node:test'
import {parseAst} from 'rollup/parseAst'
import {packedText} from '../packedText.mjs'
import {pack,applyStyles} from '../src/build/staticPack.js'

test('Translation tables, lookups, conditional aliases and string data round trip',()=>{
  const b=packedText()
  const render=src=>b.plugin.renderChunk.handler.call({parse:parseAst},src)?.code
  const data={'long english lookup key':'词条'.repeat(100),next:['literal 词条', 'quoted "code" and </style>'],nested:{'高':'high'}}
  const out=render('export const x='+JSON.stringify(data)+';export function f(x){return x?"高":"low"}')
  assert.match(out,/\$D\(0\)/)
  const [bits,n,start]=pack('a{}')
  const sheet={dataset:{sheet:[n,start,bits].join(':'),words:pack(b.text()).join(':')},removeAttribute(){}}
  globalThis.document={querySelector:()=>sheet}
  applyStyles()
  assert.deepEqual(JSON.parse(globalThis.mpWords[0]),data)
  assert.deepEqual(globalThis.mpWords.slice(1),['高','low'])
  for(const source of ['{__proto__:null,k:"压缩"}','{get k(){return "保留"}}','{[x]:"键名"}','[,"缺位"]','{k:/正则/}']){
    const result=render('const a=['+source+',"长".repeat(2),"中文"];')
    assert.doesNotMatch(result,/\$D\(/)
  }
  assert.throws(()=>render('const $D="保留"'))
})
test('Styles can arrive before the independent dictionary without missing the second mutation',()=>{
  const [b,n,start]=pack('html{}')
  let loaded=false
  const sheet={dataset:{sheet:[n,start,b].join(':')},removeAttribute(){loaded=true}}
  let words
  globalThis.document={querySelector:key=>key.startsWith('style')?(loaded?null:sheet):words}
  assert.equal(applyStyles(),undefined)
  assert.equal(sheet.textContent,'html{}')
  words={dataset:{words:pack('早到的样式\0Welcome').join(':')},removeAttribute(){words=null}}
  assert.equal(applyStyles(),true)
  assert.deepEqual(globalThis.mpWords,['早到的样式','Welcome'])
})
