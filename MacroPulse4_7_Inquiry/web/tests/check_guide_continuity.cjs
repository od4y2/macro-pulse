// L01–L06. Verify applied choices, series and observation rows across three return paths.
const assert=require('node:assert/strict')
const {origin,run,shell,copied}=require('./continuity.cjs')
const cases=[
  {id:'L01',origin:'JPN',question:'美国2020年至2023年失业率是多少？',
    plan:()=>({country:'USA',plan:'indicators',measures:'unemployment_rate',from:2020,through:2023})},
  {id:'L02',origin:'JPN',question:'中国过去五年的通胀率是多少？',
    plan:year=>({country:'CHN',plan:'indicators',measures:'cpi_inflation',from:year-5,through:year-1})},
  {id:'L03',origin:'JPN',question:'日本近五年物价涨得快吗？',
    plan:year=>({country:'JPN',plan:'indicators',measures:'cpi_inflation',from:year-4,through:year})},
  {id:'L04',origin:'JPN',question:'美国2020年后工作好找了吗，东西还涨得快吗？',removePrices:true,
    plan:()=>({country:'USA',plan:'indicators',measures:'unemployment_rate',from:2021})},
  {id:'L05',origin:'JPN',question:'美国在2020年后经济恢复的好吗?',
    plan:()=>({country:'USA',plan:'recovery',base:2019,from:2021,growth:1,prices:1})},
  {id:'L06',origin:'USA',question:'日本现在税收下降了吗',
    plan:()=>({country:'JPN',plan:'reference',subject:'revenue',window:'latest'})},
].map(test=>({...test,paths:['reload','copyToFreshProfile',
  test.plan(2026).plan==='indicators'?'allYearsThenBack':'overviewThenBack']}))
const confirmLabel={indicators:'确认并查看数据',recovery:'确认并对照',reference:'确认并查看同比变化'}

function assertRoute(link,expected){
  const params=new URL(link).searchParams
  const applied={page:'research',guide:1,...expected}
  assert.deepEqual([...params.keys()].sort(),Object.keys(applied).sort(),'Only applied settings in link')
  for(const [key,value] of Object.entries(applied))assert.equal(params.get(key),String(value),key)
}

async function observations(page,requests,expected){
  const {plan,country,measures,base,from,through}=expected
  const at=s=>page.locator(s)
  await at('.studyGuide').waitFor()
  const inputs=at('.studyGuide .labInputs')
  const selected=await inputs.locator('select').evaluateAll(nodes=>nodes.map(el=>el.value))
  assert.equal(selected[0],country,'The guide must retain the applied country')
  await at('.guideResult').waitFor()
  const profiles=requests.filter(url=>url.pathname==='/api/country')
  if(plan==='reference'){
    assert.deepEqual(selected,[country,expected.subject,expected.window])
    assert.equal(profiles.length,0,'Reference archive should not load a country series')
    const periods=await at('.referenceRow strong:first-child').allTextContents()
    assert.equal(periods.length,4)
    assert.match(periods[0],/年 4–\d+ 月/)
    assert.match(periods[2],/年 \d+ 月/)
    const link=await at('.referenceSource a').getAttribute('href')
    assert.match(link,/^https:\/\/www\.mof\.go\.jp\//)
    return [link,...await at('.referenceRow,.referenceResult details p,.referenceSource').allTextContents()]
  }
  assert.equal(profiles.length,1,'Expected one country query for the result')
  const q=profiles[0].searchParams
  assert.equal(q.get('country'),country)
  assert.equal(q.get('range'),'All')
  const years=await inputs.locator('input[type=number]').evaluateAll(nodes=>nodes.map(el=>el.value))
  const checkboxes=await at('.studyGuide form input[type=checkbox]').evaluateAll(nodes=>nodes.map(el=>el.checked))
  if(plan==='recovery'){
    assert.deepEqual(years,[String(base),String(from),''])
    assert.deepEqual(checkboxes,[!!expected.growth,!!expected.prices])
    assert.equal(q.get('indicators'),'gdp_real_level,unemployment_rate,gdp_real_growth,cpi_inflation')
    const labels=await at('.recoveryResult tbody th').allTextContents()
    assert.ok(labels[0].startsWith(String(base)))
    assert.equal(labels[1],String(from))
    return at('.recoveryResult tr,.recoveryResult .guideInputs>div').allTextContents()
  }
  assert.deepEqual(years,[String(from),String(through??'')])
  assert.equal(checkboxes.filter(Boolean).length,1)
  assert.equal(q.get('indicators'),measures)
  const trends=await at('.indicatorValues a').evaluateAll(nodes=>nodes.map(n=>n.href))
  assert.equal(trends.length,1)
  const params=new URL(trends[0]).searchParams
  assert.equal(params.get('country'),country)
  assert.equal(params.get('metric'),measures)
  const periods=await at('.indicatorValues tbody th').allTextContents()
  assert.ok(periods.length>0&&periods.every(y=>+y>=from&&(!through||+y<=through)))
  if(from===2020&&through===2023)assert.deepEqual(periods,['2023','2022','2021','2020'])
  return at('.indicatorValues strong,.indicatorValues small,.indicatorValues tbody tr').allTextContents()
}

async function check({test,path,page,requests,fresh}){
  await page.goto(origin+'/?page=research&country='+test.origin)
  const field=page.locator('.studyHome input')
  await field.waitFor()
  const year=Number((await page.locator('.batchSummary time').getAttribute('datetime')).slice(0,4))
  const expected=test.plan(year)
  await field.fill(test.question)
  await field.press('Enter')
  const confirm=page.getByRole('button',{name:confirmLabel[expected.plan],exact:true})
  await confirm.waitFor()
  if(test.removePrices){
    const choices=page.locator('.indicatorChoice input')
    assert.equal(await choices.count(),2)
    await choices.last().uncheck()
  }
  await confirm.click()
  await page.locator('.guideResult').waitFor()
  const initial=await observations(page,requests,expected)
  assert.ok(initial.length)
  const current=page.url()
  const link=await copied(page)
  async function verify(target,network){
    const reopened=await observations(target,network,expected)
    assert.deepEqual(reopened,initial,'Observation rows or evidence changed')
    for(const address of [current,link,target.url()])assertRoute(address,expected)
    assert.equal(await target.locator('.guideAsk input').inputValue(),'')
    assert.equal(await target.locator('.sourceTools a').first().getAttribute('href'),'?page=research&country='+expected.country)
  }
  if(path==='copyToFreshProfile'){
    await fresh(async(other,network)=>{
      await other.goto(link)
      await verify(other,network)
    })
  }else{
    requests.length=0
    if(path==='reload')await page.reload()
    else{
      if(path==='allYearsThenBack')await page.locator('.indicatorValues a').click()
      else await shell(page,'overview')
      await page.locator('.lead .plot').waitFor()
      const params=new URL(page.url()).searchParams
      assert.equal(params.get('country'),expected.country)
      if(path==='allYearsThenBack'){
        assert.equal(params.get('metric'),expected.measures)
        assert.equal(params.get('range'),'All')
      }
      await page.goBack()
    }
    await verify(page,requests)
  }
}

run(cases,check).catch(e=>{console.error(e);process.exitCode=1})
