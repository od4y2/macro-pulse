import assert from 'node:assert/strict'
import test from 'node:test'
import {parseAst} from 'vite'
import {packedText} from '../packedText.mjs'
import {applyStyles,pack} from '../src/build/staticPack.js'

// Exercise the final-chunk hook, the actual HTML data formats and the startup
// decoder together. Only our fixture modules run, entirely in memory.
function build(t){
  const {plugin,text}=packedText()
  plugin.buildStart()
  function render(code){
    return plugin.renderChunk.handler.call({parse:parseAst},code)?.code
  }
  function install(){
    for(const key of ['document','mpWords']){
      const before=Object.getOwnPropertyDescriptor(globalThis,key)
      t.after(()=>{
        if(before)Object.defineProperty(globalThis,key,before)
        else delete globalThis[key]
      })
    }
    const [bits,n,start]=pack('body{color:teal}')
    const sheet={
      dataset:{sheet:[n,start,bits].join(':'),words:pack(text()).join(':')},
      removeAttribute(name){delete this.dataset[name.slice(5)]},
    }
    globalThis.document={querySelector:s=>s==='style[data-sheet]'&&sheet.dataset.sheet?sheet:null}
    applyStyles()
    assert.equal(sheet.textContent,'body{color:teal}')
    assert.deepEqual(sheet.dataset,{})
    const words=globalThis.mpWords
    assert.ok(Object.isFrozen(words))
    assert.deepEqual(words,text().split('\0'))
    applyStyles()
    assert.equal(globalThis.mpWords,words)
    return words
  }
  return {render,install,text,reset:()=>plugin.buildStart()}
}
const load=code=>import('data:text/javascript;base64,'+Buffer.from(code).toString('base64'))

test('startup restores exact Unicode, escapes and long strings without running lazy branches',async t=>{
  const {render,install}=build(t)
  const label='\uFEFF就业 "GDP" \\ 4.5%\n\t中文𠀀🙂\u2028价格'+'资料'.repeat(12000)
  const code=render('export function read(show,next){return show?['+
    JSON.stringify(label)+',"原样~保留",next("下一期")]:null}')
  assert.ok(code&&!code.includes('原样~保留'))
  const words=install()
  assert.equal(words[0],label)
  const {read}=await load(code)
  let calls=0
  const next=value=>{calls++;return value+' 2025'}
  assert.equal(read(false,next),null)
  assert.equal(calls,0)
  assert.deepEqual(read(true,next),[label,'原样~保留','下一期 2025'])
  assert.equal(calls,1)
})

test('entry and on-demand chunks share offsets, preserve both translations and reset on rebuild',async t=>{
  const {render,install,text,reset}=build(t)
  const entry=render('export function pick(next){return next()?"总量":"Total"}')
  const extra=render('export const title="来源",label=x=>x?"总量":"Total",other=x=>x?"总量":"Volume"')
  const words=install()
  assert.deepEqual(words,['总量','Total','来源','总量','Volume'])
  const {pick}=await load(entry)
  let calls=0
  assert.equal(pick(()=>++calls),'总量')
  assert.equal(pick(()=>++calls===1),'Total')
  assert.equal(calls,2)
  const lazy=await load(extra)
  assert.deepEqual([lazy.title,lazy.label(false),lazy.other(false),lazy.other(true)],['来源','Total','Volume','总量'])
  reset()
  assert.equal(text(),'')
  render('export const title="新版"')
  assert.equal(text(),'新版')
})

test('only literal values move, leaving keys, order, delimiters and lone surrogates intact',async t=>{
  const {render,install}=build(t)
  const rows={涨幅:'annual increase',收缩:'年降幅',期数:2,分隔:'甲\0乙',残片:'字\ud800'}
  const code=render('export const rows='+JSON.stringify(rows))
  const dict=parseAst(code).body.at(-1).declaration.declarations[0].init
  assert.ok(dict.properties.every(p=>!p.computed))
  assert.deepEqual(install(),['annual increase','年降幅'])
  assert.deepEqual(Object.entries((await load(code)).rows),Object.entries(rows))
})

test('module paths, directives, patterns and template text stay literal, helper bindings cannot collide',t=>{
  const {render,text}=build(t)
  const source=['"中文指令";','import x from "./模块.js";','export const view=()=>import("./视图.js");',
    'export const format=n=>`第${n}年`;', 'export const valid=/年份/.test(x)'].join('\n')
  assert.equal(render(source),undefined)
  assert.equal(text(),'')
  for(const name of ['$Q','$W'])assert.throws(()=>render('const '+name+'="冲突"'),/binding collision/)
})

test('deferred views keep their complete native strings out of the shell dictionary',async()=>{
  const {plugin,text}=packedText()
  plugin.buildStart()
  const code='export const read=zh=>zh?"季度与年度 · 基期":"Quarterly and annual · base year"'
  for(const name of ['Daily','DailyBrief','Desk','Personal','ReferencePlan','FactorStudy','journal','views']){
    assert.equal(plugin.renderChunk.handler.call({parse:parseAst},code,{name}),undefined)
  }
  assert.equal(text(),'')
  assert.match(plugin.renderChunk.handler.call({parse:parseAst},code,{name:'Story'}).code,/\$Q\(/)
  assert.deepEqual(text().split('\0'),['季度与年度 · 基期','Quarterly and annual · base year'])
})
