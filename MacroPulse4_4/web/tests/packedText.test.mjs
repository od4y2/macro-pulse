import assert from 'node:assert/strict'
import {resolve} from 'node:path'
import {test} from 'node:test'
import {fileURLToPath} from 'node:url'
import {parseAst} from 'vite'
import {packedText} from '../packedText.mjs'

const root=fileURLToPath(new URL('../',import.meta.url))
const plugin=packedText()
plugin.configResolved({root})
plugin.buildStart.call({addWatchFile(){}})
const transform=(code,file='fixture.tsx')=>
  plugin.transform.call({parse:parseAst},code,resolve(root,'src',file))?.code

// Link the two generated ES modules in memory, with no dev server or disk output.
const url=code=>'data:text/javascript;base64,'+Buffer.from(code).toString('base64')
const decoder=url(plugin.load(plugin.resolveId('virtual:mp-text')))
async function load(code){
  const [first]=parseAst(code).body
  assert.equal(first.source.value,'virtual:mp-text')
  const {start,end}=first.source
  return import(url(code.slice(0,start)+JSON.stringify(decoder)+code.slice(end)))
}

test('packed labels preserve escapes, unmatched glyphs and lazy branch evaluation',async()=>{
  const label='就业 "GDP" \\ 4.5%\n\t中文𠀀🙂\u2028价格'
  const source=`export function read(show,next){
    return show ? [${JSON.stringify(label)}, "原样~保留", next("下一期")] : null
  }`
  const code=transform(source)
  assert.ok(code.includes('"原样~保留"'))
  const {read}=await load(code)
  let calls=0
  const next=value=>{calls++;return value+' 2025'}
  assert.equal(read(false,next),null)
  assert.equal(calls,0)
  assert.deepEqual(read(true,next),[label,'原样~保留','下一期 2025'])
  assert.equal(calls,1)
})

test('only archive string pairs may pack Chinese keys and lookup order is unchanged',async()=>{
  const source='export const rows={"涨幅":"rise","收缩":"fall","期数":2}'
  const code=transform(source,'shared/archiveEnglish.ts')
  const dict=parseAst(code).body.at(-1).declaration.declarations[0].init
  assert.deepEqual(dict.properties.map(p=>p.computed),[true,true,false])
  assert.deepEqual(Object.entries((await load(code)).rows),[['涨幅','rise'],['收缩','fall'],['期数',2]])
  assert.equal(transform(source),undefined)
})

test('module paths, directives, patterns and template content stay out of the codec',()=>{
  const source=['"中文指令";','import x from "./模块.js";','export const view=()=>import("./视图.js");',
    'export const format=n=>`第${n}年`;','export const valid=/年份/.test(x)'].join('\n')
  assert.equal(transform(source),undefined)
  assert.throws(()=>transform('const __mpText="冲突"'),/Conflicting literal decoder alias/)
})
