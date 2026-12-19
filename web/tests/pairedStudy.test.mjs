import test from 'node:test'
import assert from 'node:assert/strict'
import {parseQuestion,comparisonPlan,comparisonHref,comparisonRoute,studyHref} from '../src/studyPlan.ts'

const parse=text=>parseQuestion(text,2026)
const japan={topic:'comparison',country:'JPN',x:'cpi_inflation',y:'youth_unemployment_rate'}

test('reopen a comparison as a validated draft with the same bounds and method',()=>{
  const restored=url=>comparisonRoute(new URLSearchParams(url),['USA','JPN'])
  const draft={...japan,period:{from:'2001',through:'2019'},changes:true}
  const url=comparisonHref(draft.country,comparisonPlan(draft))
  assert.deepEqual(restored(url),draft)
  assert.deepEqual(restored('?page=research&guide=1&country=JPN&pair=cpi_inflation,youth_unemployment_rate'),japan)
  for(const link of [url+'&country=USA',url+'&pairChanges=1',url.replace('2019','1999'),url.replace(japan.y,japan.x),
    url.replace('JPN','XYZ'),url.replace(japan.x,'constructor'),url.replace(japan.x,'not_an_indicator')]){
    assert.equal(restored(link),null)
  }
})

test('a relationship preserves both clauses, including the age group and word order',()=>{
  for(const text of [
    '日本商品价格上升速度和青年失业率的关系',
    '日本商品价格增长速度与青年失业率之间有什么联系？',
    '日本的物价涨得越快，年轻人就越难找工作吗？',
    '日本东西越来越贵的时候，年轻人找工作会更难吗',
    '日本物价和 15–24 岁失业率同期对比',
    '日本 CPI 与应届毕业生就业有关系吗？',
    '日本商品涨幅和青年失业率',
    '日本通货膨胀与青年失业率的关系',
  ])assert.deepEqual(parse(text),japan,text)
  assert.deepEqual(parse('日本青年失业率和商品价格上涨速度之间有什么关系？'),{...japan,x:japan.y,y:japan.x})
  assert.deepEqual(parse('美国青年失业率与通胀'),{...japan,country:'USA',x:japan.y,y:japan.x})
  assert.deepEqual(parse('年轻人找工作难和东西越来越贵有关吗'),{...japan,country:'',x:japan.y,y:japan.x})
})

test('other pairs and incomplete comparisons do not default to headline unemployment',()=>{
  assert.deepEqual(parse('德国经济增速与青年失业率的关系'),{...japan,country:'DEU',x:'gdp_real_growth'})
  assert.deepEqual(parse('日本上网率和青年失业率相关吗'),{...japan,x:'internet_users_pct'})
  assert.deepEqual(parse('日本青年失业率跟什么有关'),{...japan,x:japan.y,y:''})
  assert.deepEqual(parse('日本商品价格上升速度').metrics,['cpi_inflation'])
  assert.deepEqual(parse('日本青年失业率').metrics,['youth_unemployment_rate'])
  assert.equal(parse('日本总体失业率和通胀的关系').topic,'phillips')
  for(const text of ['日本核心通胀与青年失业率','日本出厂价格和青年失业率的关系','日本大宗商品价格上升速度和青年失业率的关系',
    '日本只看商品不含服务的物价涨幅和青年失业率的关系','日本房价上涨和青年失业率的关系',
    '日本物价上涨导致青年失业了吗','美国与日本的青年失业率和物价','日本月度通胀和青年失业率的关系'])assert.ok(parse(text).error,text)
})

test('same-year plans preserve inclusive bounds and do not transform a rate twice',()=>{
  for(const [wording,bounds] of [
    ['1998年到2019年',{start:'1998-01-01',end:'2019-12-31'}],
    ['2020 年后',{start:'2021-01-01'}],['自2020年以来',{start:'2020-01-01'}],
    ['最近十年',{start:'2017-01-01'}],['',{}],
  ]){
    const q='日本'+wording+'商品价格上升速度和青年失业率的关系'
    const parsed=parse(q)
    assert.equal(parsed.topic,'comparison',q)
    const plan=comparisonPlan(parsed)
    assert.deepEqual(plan,{mode:'time_series',x:japan.x,y:japan.y,tx:'level',ty:'level',lag:'0',annual:'',...bounds})
    const restored=new URLSearchParams(studyHref(parsed.country,plan))
    assert.equal(restored.get('country'),'JPN')
    assert.deepEqual(JSON.parse(restored.get('opt_study')),plan)
    assert.equal(restored.has('range'),false)
    assert.equal(decodeURIComponent(restored.toString()).includes('青年'),false)
  }
})
