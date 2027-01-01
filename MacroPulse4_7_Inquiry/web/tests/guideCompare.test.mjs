import test from 'node:test'
import assert from 'node:assert/strict'
import {parseQuestion,comparisonOffer,comparableYears} from '../src/research/studyPlan.ts'

const ask=q=>parseQuestion(q,2026)

test('two economies are ordered by the request, not by the catalog',()=>{
  const sample=ask('中国和日本过去十年的通胀率哪个更高？')
  assert.deepEqual(sample,{topic:'economies',intent:'mean',timeMode:'calendar',country:'CHN',peer:'JPN',metric:'cpi_inflation',period:{from:'2016',through:'2025'}})
  assert.deepEqual(ask('日本与中国近五年 CPI 涨幅对比'),{
    ...sample,country:'JPN',peer:'CHN',period:{from:'2021',through:'2025'},
  })
  for(const [q,country,peer,metric] of [
    ['请比较美国和德国的青年失业率','USA','DEU','youth_unemployment_rate'],
    ['对比 JPN 和 CHN 失业率','JPN','CHN','unemployment_rate'],
    ['美国和中国的实际 GDP 增速谁更快？','USA','CHN','gdp_real_growth'],
    ['中国上网率和日本上网率哪个高？','CHN','JPN','internet_users_pct'],
    ['比较日本、韩国的账户拥有率','JPN','KOR','account_ownership_pct'],
  ])assert.deepEqual(ask(q),{topic:'economies',country,peer,metric,intent:'mean'},q)
})

test('explicit years survive confirmation without a rolling range, old undated links use All',()=>{
  const offer=q=>comparisonOffer(ask(q),2026)
  for(const [q,from,through] of [
    ['中国和日本过去十年的通胀率哪个更高？','2016','2025'],
    ['中国与日本近五年通胀','2021','2025'],
    ['中国与日本2000年至2004年通胀','2000','2004'],
    ['中国与日本去年通胀','2025','2025'],
    ['中国和日本2020年后通胀','2021','2026'],
    ['中国和日本通胀'],
  ]){
    const link=offer(q)
    assert.equal(link.range,'All')
    assert.deepEqual(Object.fromEntries(new URLSearchParams(link.href)),{
      page:'comparison',country:'CHN',peer:'JPN',metric:'cpi_inflation',
      mp_v:'1',mp_goal:from&&from===through?'last':'mean',...(/近五年|过去十年/.test(q)?{mp_time:'calendar'}:{}),
      ...(from?{cmp_from:from,cmp_through:through}:{range:'All'}),
    })
  }
})

test('mixed concepts and unsupported comparisons do not silently become data links',()=>{
  for(const q of [
    '中国和美国近十年通胀与失业率哪个更高','中国和美国青年和总体失业率','中国美国和日本通胀',
    '中国和日本核心通胀率','中国和日本的利率哪个更高','中国和日本政策利率与物价',
    '美国和日本谁的 GDP 更高','日本和美国人均 GDP 增速','中国和日本的物价水平哪个更高',
    '中国和日本税收','中国和日本通胀和工资','中国和日本及澳大利亚的 CPI',
    '美国中国瑞典通胀率','中国和日本失业率如何影响通胀','预测中国和日本CPI','日本和美国月度CPI',
    '日本和美国 CPI 哪个更高，能判断政策效果吗','中国和日本 GDP 增速和通胀率哪个好',
  ])assert.ok(ask(q).error,q)
  assert.equal(ask('中国和日本 2030 年失业率哪个高').error,'future')
  assert.equal(ask('中国和日本 2025 年至 2020 年 CPI').error,'period')
})

test('shared coverage uses each rolling cutoff, preserves gaps and distinguishes unloaded series',()=>{
  const card=(end,gap)=>({
    latest:{frequency:'annual',period:end+'-01-01'},
    points:Array.from({length:15},(_,i)=>({period:(end-i)+'-01-01',value:end-i===gap?null:0})),
  })
  const period={from:'2015',through:'2025'}
  const cards=[card(2025,2021),card(2023,2022)]
  assert.deepEqual(comparableYears(cards,'5Y',period),['2020','2023'])
  assert.deepEqual(comparableYears(cards,'10Y',{from:'2021',through:'2022'}),[])
  assert.equal(comparableYears([cards[0],{...cards[1],points:[]}],'10Y',period),undefined)
  cards[1].points[0].period='2023-12-01'
  assert.deepEqual(comparableYears(cards,'5Y',period),['2020'])
})

test('the confirmed comparison freezes the batch year and keeps the order of subtraction',()=>{
  for(const [q,country,peer,metric,start,end] of [
    ['中国和日本2023年的失业率差距','CHN','JPN','unemployment_rate',2023,2023],
    ['中美近十年通胀对比','CHN','USA','cpi_inflation',2016,2025],
    ['日本和德国 2015 到 2022 年的通胀差多少','JPN','DEU','cpi_inflation',2015,2022],
    ['中国和日本过去10年的CPI涨幅','CHN','JPN','cpi_inflation',2016,2025],
    ['日中2022年失业率','JPN','CHN','unemployment_rate',2022,2022],
    ['Japan 和 Germany 2023 年 CPI','JPN','DEU','cpi_inflation',2023,2023],
  ]){
    const plan=ask(q)
    const fixed=comparisonOffer(plan,2027)
    assert.deepEqual(Object.fromEntries(new URLSearchParams(fixed.href)),{
      page:'comparison',country,peer,metric,cmp_from:String(start),cmp_through:String(end),
      mp_v:'1',mp_goal:start===end?'last':q.includes('差多少')?'distance':'mean',...(/近十年|过去10年/.test(q)?{mp_time:'calendar'}:{}),
    },q)
  }
  assert.deepEqual(parseQuestion('中国和日本过去10年的CPI涨幅',2027).period,{from:'2017',through:'2026'})
})

test('English annual comparisons preserve country order, exact labels and qualifiers',()=>{
  for(const [q,country,peer,metric] of [
    ['What was the 2023 CPI gap between Japan and Germany?','JPN','DEU','cpi_inflation'],
    ['Compare JP vs. DE CPI inflation in 2023','JPN','DEU','cpi_inflation'],
    ['Unemployment in Germany and Japan 2023','DEU','JPN','unemployment_rate'],
    ['Youth unemployment rates in the U.S. and South Korea in 2023','USA','KOR','youth_unemployment_rate'],
    ['Real GDP growth gap between India and the United Kingdom in 2023','IND','GBR','gdp_real_growth'],
    ['Internet users in South Africa and Brazil in 2023','ZAF','BRA','internet_users_pct'],
    ['Account ownership in Mexico vs China 2023','MEX','CHN','account_ownership_pct'],
    ['2023 tertiary enrollment for GBR and JPN','GBR','JPN','tertiary_enrollment'],
    ['Compare health expenditure (% of GDP) in China and Korea 2023','CHN','KOR','health_expenditure_pct_gdp'],
  ])assert.deepEqual(ask(q),{topic:'economies',country,peer,metric,intent:'last',period:{from:'2023',through:'2023'}},q)
  assert.deepEqual(ask('Japan vs Germany CPI from 2019 to 2023').period,{from:'2019',through:'2023'})
  for(const term of ['core CPI','monthly inflation','nominal GDP growth','unemployment and inflation','internet users and salaries']){
    assert.ok(ask('Compare '+term+' in Japan and Germany in 2023').error,term)
  }
})
