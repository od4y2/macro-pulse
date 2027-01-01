import test from 'node:test'
import assert from 'node:assert/strict'
import {parseQuestion} from '../src/research/studyPlan.ts'
import {referenceReport,changeSincePrior} from '../src/research/researchReference.ts'

const parse=q=>parseQuestion(q,2026)
const report=q=>{
  const plan=parse(q)
  assert.equal(plan.topic,'reference',q)
  return referenceReport(plan)
}

test('recognize government receipts in everyday language without a metric name',()=>{
  for(const text of ['日本现在税收下降了吗','日本近来政府少收钱了吗？','日本的国库收到的钱是不是变少了',
    '日本政府现在收的钱比去年少了吗','日本国家从居民和公司收上来的钱是不是少了']){
    assert.deepEqual(parse(text),{topic:'reference',country:'JPN',subject:'revenue',window:'latest'},text)
  }
  assert.equal(parse('政府最近收到的税款多吗').country,'')
  assert.equal(parse('中国和日本谁收的税多').error,'country')
  assert.equal(parse('日本税收和失业率有关吗').error,'combined')
  assert.equal(parse('日本明年的税收会增加吗').error,'scope')
})

test('tax rates, payments, share of GDP, tax-specific and total receipts are distinct',()=>{
  for(const [prompt,subject] of [
    ['税变低了吗','taxQuestion'],['老百姓要交的税变少了吗','burden'],['每月上交给国家的钱少了吗','burden'],
    ['政府有没有减税','taxRate'],['消费税下降了吗','taxRate'],['个税起征点有调整吗','taxRate'],
    ['税收收入占GDP的比重下降了吗','taxShare'],['关税收入减少了吗','otherTax'],
    ['消费税收入增加了没有','consumptionTax'],['企业所得税收入呢','corporateTax'],['个税收入呢','incomeTax'],
  ])assert.equal(parse('日本'+prompt).subject,subject,prompt)
  for(const prompt of ['普通人交税少了吗','今年政府减税了吗','税收占经济总量的比重','税少了没','地方政府税收']){
    assert.ok(!report('日本'+prompt)?.rows.length,prompt)
  }
  assert.equal(report('美国消费税收入'),undefined)
})

test('Japan compares each period to its own prior period using actual MOF receipts',()=>{
  const data=report('日本现在税收下降了吗')
  assert.equal(data.unit,'millionYen')
  assert.equal(data.source,'MOF')
  assert.match(data.url,/\/202610\.pdf$/)
  assert.deepEqual(data.rows,[
    {kind:'cumulative',year:2026,value:29454339,prior:26428113},
    {kind:'month',year:2026,value:5620000,prior:5240820},
  ])
  assert.deepEqual(data.rows.map(row=>changeSincePrior(row,data.unit).value.toFixed(1)),['11.5','7.2'])
  assert.deepEqual(report('日本今年税收跟去年同期相比').rows,data.rows)
  assert.deepEqual(report('日本2026年税收下降了吗').rows,data.rows)
  assert.deepEqual(report('日本2026年4月至10月税收同比').rows,[data.rows[0]])
  assert.deepEqual(report('日本2026年10月税收').rows,[data.rows[1]])
  assert.deepEqual(report('日本去年政府税收').rows,[{kind:'annual',year:2025,value:84222606,prior:75232068}])
  assert.deepEqual(report('日本2023年到2024年税收').rows.map(r=>r.year),[2024,2023])
  for(const text of ['日本2025年10月税收','日本2026年9月税收','日本2026年全年税收','日本税收环比下降了吗',
    '日本上个月税收','日本2020年税收','美国10月税收','中国今年税收'])assert.equal(report(text).rows.length,0,text)
  assert.equal(parse('日本13月税收').error,'period')
})

test('annual extracts preserve country-specific dates, gaps, units and source',()=>{
  const india=report('印度现在税收如何')
  assert.equal(india.source,'GC.TAX.TOTL.CN')
  assert.equal(india.rows[0].year,2022)
  assert.equal(changeSincePrior(india.rows[0],india.unit),null)
  const share=report('美国税收占GDP比重如何')
  assert.equal(share.source,'GC.TAX.TOTL.GD.ZS')
  assert.equal(changeSincePrior(share.rows[0],share.unit).unit,'pp')
  assert.equal(report('中国2024年政府税收').rows[0].year,2024)
  assert.equal(report('日本最近生的孩子多不多').unit,'perThousand')
  assert.equal(report('日本每个女性平均生几个孩子').unit,'children')
  assert.equal(report('日本现在全国一共有多少人').unit,'people')
})

test('keep unavailable subjects and dates, without unrelated clarifications',()=>{
  for(const [q,subject] of [['房子便宜了吗','homes'],['每月交给房东的钱多了吗','rents'],['财政收入','fiscal'],['政府的钱多了吗','fiscal'],['工资涨了吗','wages']]){
    assert.deepEqual(parse('日本2020年后'+q),{error:'coverage',missing:{country:'JPN',subject,period:{from:'2021'}}},q)
  }
  assert.equal(parse('日本现在还适合去旅游吗').clarify,undefined)
})

test('Chinese volume estimates do not fill WDI or extend into the forecast',()=>{
  const request={topic:'reference',country:'CHN',subject:'exports',window:'annual'}
  const x=referenceReport(request),m=referenceReport({...request,subject:'imports'})
  assert.equal(x.source,'IMF · WEO · TX_RPCH')
  assert.equal(m.source,'IMF · WEO · TM_RPCH')
  assert.equal(x.rows.length,28)
  assert.deepEqual([x.rows.at(-1).year,x.rows[0].year],[1998,2025])
  assert.equal((x.rows[0].value-m.rows[0].value).toFixed(2),'7.64')
  assert.equal(referenceReport({...request,period:{from:'2026'}}).rows.length,0)
  assert.equal(referenceReport({...request,country:'USA'}).source,'NE.EXP.GNFS.KD.ZG')
})

test('only adjacent archived years enter current calculations',()=>{
  const q={country:'CHN',subject:'population',window:'annual',period:{from:'2010',through:'2010'}}
  const data=referenceReport(q,{'SP.POP.TOTL':{'2009':123,'2010':123}})
  assert.equal(data.rows[0].prior,123)
  assert.notEqual(data.rows[0].value,123)
  assert.equal(referenceReport(q,{'SP.POP.TOTL':{'2008':1}}).rows[0].prior,undefined)
})
