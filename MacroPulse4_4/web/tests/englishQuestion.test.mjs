import test from 'node:test'
import assert from 'node:assert/strict'
import {parseQuestion} from '../src/research/studyPlan.ts'
import {metrics} from '../src/shared/model.ts'
const ask=q=>parseQuestion(q,2026)
test('English and Chinese questions create the same reviewable plans',()=>{
  for(const [en,zh] of [
    ['What was the US unemployment rate in 2023?', '美国2023年失业率是多少？'],
    ['Which had higher inflation over the past ten years, China or Japan?', '中国和日本过去十年通胀率谁高？'],
    ['How did the US economy recover after 2020?', '美国在2020年后经济恢复得怎么样？'],
    ['How is the US economy doing?', '美国经济怎么样？'],
    ['How has employment changed in Japan?', '日本就业形势如何？'],
    ['Compare GDP growth in China and the US from 2019 to 2023', '中国和美国2019至2023年GDP增速对比'],
    ['Is it easier to find work in the US? Are prices still rising fast?', '美国工作好找了吗，东西还涨得快吗？'],
    ['How did headline and youth unemployment change?', '总体与青年失业率如何变化？'],
    ['How are US unemployment and inflation related?', '美国失业率与通胀是什么关系？'],
    ['How does unemployment change when US growth slows?', '美国增长放缓时失业率如何变化？'],
    ['Do US interest rates and inflation move together?', '美国利率与通胀是否同向？'],
    ['Are internet use and account ownership related across economies?', '不同国家的上网率和账户拥有率有关吗？'],
    ['Can you show me Japanese inflation since 2020?', '日本2020年以来通胀率'],
    ['How fast did China’s economy grow over the last five years?', '中国过去五年GDP增速'],
    ['Compare China and the U.K. CPI between 2010 and 2018', '中国和英国2010至2018年CPI对比'],
    ['Is youth unemployment related to inflation in South Korea?', '韩国青年失业率和通胀的关系'],
    ['What was the population of India last year?', '印度去年总人口'],
    ['Japanese government tax revenue in 2021', '日本2021年政府税收收入'],
    ['中国和 Japan 过去五年 inflation?', '中国和日本过去五年通胀率'],
    ['US unemployment 和通胀有什么关系？', '美国失业率与通胀是什么关系？'],
  ]){
    assert.ok('topic' in ask(zh),zh)
    assert.deepEqual(ask(en),ask(zh),en)
  }
})
test('English time references distinguish the start of the pandemic from the years after it',()=>{
  assert.deepEqual(ask('What happened to inflation in China after COVID-19?'),ask('中国疫情后通胀率'))
  assert.deepEqual(ask('US unemployment since the pandemic'),ask('美国疫情以来失业率'))
  assert.deepEqual(ask('Which grew faster, the US or China, from 2019 to 2023?'),ask('美国和中国2019至2023年GDP增速对比'))
})
test('annual data lookup and policy rate accept the supported English labels',()=>{
  for(const [metric,{label}] of Object.entries(metrics)){
    if(['policy_rate_international','gdp_real_level_usa'].includes(metric))continue
    assert.deepEqual(ask('What was the '+label+' in the United States in 2020?'),{
      country:'USA',topic:'indicators',period:{from:'2020',through:'2020'},metrics:[metric],broad:false,
    },label)
  }
})
test('English questions retain ambiguous, unsupported and missing conditions',()=>{
  assert.equal(ask('How has inflation changed since 2015?').country,'')
  for(const [q,error] of [
    ['Will inflation rise in Germany next year?', 'scope'],
    ['Does inflation cause unemployment?', 'scope'],
    ['Core inflation in Brazil', 'unsupported'],
    ['Quarterly real GDP growth in South Africa','unsupported'],
    ['Nominal GDP growth in the UK','coverage'],
    ['Employment rate in South Korea','denominator'],
    ['US labor force participation','denominator'],
    ['Compare inflation in France and Japan', 'country'],
    ['How did inflation change from 2024 to 2019 in China?', 'period'],
    ['US inflation in 2015 and 2022', 'period'],
    ['Compare US and Mexican unemployment in 2030', 'future'],
    ['Compare prices and wages in Japan and China', 'country'],
    ['What was the policy rate in Japan?', 'rate'],
    ['Food inflation in China', 'unsupported'],
  ])assert.equal(ask(q).error,error,q)
})
