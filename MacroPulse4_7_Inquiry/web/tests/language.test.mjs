import {test} from 'node:test'
import assert from 'node:assert/strict'
import {translate,bilingual} from '../src/shared/messages.ts'
import {filterEntries} from '../src/daily/dailyModel.ts'

test('workspace and reader share translations in both directions',()=>{
  for(const [en,zh] of [
    ['Overview','概览'],['Daily Macro Brief','每日宏观观察'],['Watchlist','关注列表'],
    ['United States','美国'],['Japan','日本'],['All records','全部资料'],
    ['Sources & coverage','来源与覆盖'],['10Y','10年']
  ]) {
    assert.equal(translate.zh(en),zh)
    assert.equal(translate.en(zh),en)
  }
  assert.equal(translate.zh('Sep 2026'),'2026年9月')
  assert.equal(translate.en('2028 年'),'2028')
  assert.equal(translate.en('尚未翻译的原文'),'尚未翻译的原文')
  assert.equal(translate.en('最近资料 2031-03-07'),'Latest release · 2031-03-07')
  assert.equal(translate.en('-0.032 基点'),'-0.032 bp')
  assert.equal(translate.zh(null),null)
  assert.equal(translate.zh(0),0)
})
test('search recognizes both languages without changing filter values',()=>{
  const entry={region:'日本',title:'日本银行货币政策决定',metrics:[]}
  for(const text of ['Bank of Japan','日本银行']){
    assert.deepEqual(filterEntries([entry],text,{region:'日本'},bilingual),[entry])
    assert.deepEqual(filterEntries([entry],text,{region:'美国'},bilingual),[])
  }
  assert.equal(entry.region,'日本')
})
