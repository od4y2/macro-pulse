import test from 'node:test'
import assert from 'node:assert/strict'
import {pack,applyStyles} from '../src/build/staticPack.js'

test('lossless style transfer for repeated, mixed-language and broad UTF-8 alphabets',()=>{
  const previous=globalThis.document
  try{
    for(const css of ['','a','x'.repeat(66000),'aaab'.repeat(100),'@media print{.例:after{content:"中\\A / 🍊"}}',
        '\uFEFF'+Array.from({length:12288},(_,i)=>String.fromCodePoint((i*373)%55000)).join('')]){
      const [data,length,index]=pack(css)
      assert.match(data,/^[a-zA-Z0-9+/]*={0,2}$/)
      let applied=false
      const sheet={dataset:{sheet:[length,index,data].join(':')},removeAttribute(name){
        assert.equal(name,'data-sheet');applied=true
      }}
      globalThis.document={querySelector:s=>s==='style[data-sheet]'&&!applied?sheet:null}
      applyStyles()
      assert.equal(sheet.textContent,css)
      assert.equal(applied,true)
      applyStyles()
    }
  }finally{if(previous===undefined)delete globalThis.document;else globalThis.document=previous}
})
