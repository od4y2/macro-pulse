// Local-only browser check. No query text may be transmitted, even to the API.
const {chromium}=require('playwright-core')
const assert=require('node:assert/strict')
const origin='http://127.0.0.1:'+Number(process.argv[2]??5188)

async function journey(browser){
  const context=await browser.newContext({viewport:{width:1440,height:950}})
  const page=await context.newPage()
  const errors=[],requests=[]
  page.setDefaultTimeout(8000)
  page.on('pageerror',e=>errors.push(e.message))
  await context.route('**/*',route=>{
    const req=route.request(),url=new URL(req.url())
    if(url.origin!==origin || req.method()!=='GET'){
      errors.push('Unexpected request to '+url.origin)
      return route.abort()
    }
    requests.push(decodeURIComponent(url.search))
    return route.continue()
  })
  const at=s=>page.locator(s)
  const button=name=>page.getByRole('button',{name,exact:true})
  const input=at('.guideAsk input')
  const plan=at('.referencePlan')
  const result=at('.referenceResult')
  const selects=plan.locator('select')
  async function ask(text){
    await input.fill(text)
    await button('生成方案').click()
    assert.equal(await result.count(),0)
    assert.equal(await button('生活压力大不大').count(),0)
  }
  async function checkLayout(label){
    for(const width of [1440,768,390,320]){
      await page.setViewportSize({width,height:950})
      await page.evaluate(()=>new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(()=>done()))))
      const clipped=await page.evaluate(()=>[document.documentElement,...document.querySelectorAll(
        '.studyGuide section,.referenceRow,.referenceSource,.referencePlan button,.referencePlan a'
      )].filter(e=>e.clientWidth>0&&e.scrollWidth>e.clientWidth+2).map(e=>e.className||e.tagName))
      assert.deepEqual(clipped,[],label+' '+width)
      if(process.argv[3] && (width===1440 || width===390)){
        await at('.studyGuide').screenshot({path:process.argv[3]+'/'+label+'-'+width+'.png'})
      }
    }
    await page.setViewportSize({width:1440,height:950})
  }
  await page.goto(origin+'/?page=research&guide=1&country=USA')
  await ask('日本现在税收下降了吗')
  assert.equal(await selects.first().inputValue(),'JPN')
  assert.equal(await selects.nth(1).inputValue(),'revenue')
  assert.match(await plan.innerText(),/日本 · 政府税收收入/)
  assert.equal(await at('.guideIssues').count(),0)
  assert.doesNotMatch(await plan.innerText(),/11\.5%|7\.2%/)
  await checkLayout('plan')
  await button('确认并查看同比变化').click()
  assert.match(await result.innerText(),/2026 年 4–10 月[\s\S]*增加 11\.5%[\s\S]*2026 年 10 月[\s\S]*增加 7\.2%/)
  assert.match(await plan.locator('.referenceSource a').getAttribute('href'),/mof\.go\.jp.*202610\.pdf/)
  await checkLayout('result')
  await result.locator('summary').click()
  assert.match(await result.innerText(),/29,454,339/)
  await button('English').click()
  await at('.themeSwitch').click()
  assert.match(await result.innerText(),/Up 11\.5%/)
  await checkLayout('dark')
  await button('中文').click()
  await at('.themeSwitch').click()
  await selects.nth(2).selectOption('annual')
  assert.equal(await result.count(),0)
  await button('确认并查看同比变化').click()
  assert.match(await result.innerText(),/2025 财年/)
  assert.doesNotMatch(await result.innerText(),/2026/)
  await selects.nth(1).selectOption('burden')
  assert.equal(await result.count(),0)
  assert.match(await plan.innerText(),/个人税负数据/)
  assert.equal(await plan.locator('button').count(),0)
  await ask('日本税变少了吗')
  assert.match(await plan.innerText(),/请选择税收口径/)
  await selects.nth(1).selectOption('revenue')
  await button('确认并查看同比变化').click()
  await selects.first().selectOption('USA')
  assert.equal(await result.count(),0)
  assert.match(await plan.innerText(),/2024/)
  await button('确认并查看同比变化').click()
  assert.doesNotMatch(await result.innerText(),/日元/)
  await checkLayout('annual')
  await ask('日本现在税收占GDP多少')
  assert.match(await plan.innerText(),/无法判断升降/)
  await ask('日本2026年9月政府税收')
  assert.match(await plan.innerText(),/9 月[\s\S]*无法判断升降/)
  await ask('日本房子便宜了吗')
  assert.match(await at('.studyGuide [role=status]').innerText(),/日本 · 住房价格/)
  await ask('日本最近生的孩子多不多')
  assert.match(await plan.innerText(),/出生率/)
  await button('确认并查看同比变化').click()
  assert.match(await result.innerText(),/‰/)
  await ask('美国在2020年后经济恢复的好吗?')
  await button('确认并对照').waitFor()
  assert.equal(await plan.count(),0)
  assert.equal(requests.some(q=>/[\u4e00-\u9fff]/.test(q)),false)
  assert.deepEqual(errors,[])
  console.log('Verified tax plans, comparisons, re-selection, coverage, recovery and privacy at',origin)
  await context.close()
}

;(async()=>{
  const browser=await chromium.launch({channel:'chrome',headless:true,args:['--disable-background-networking']})
  try{await journey(browser)}finally{await browser.close()}
})().catch(error=>{console.error(error);process.exitCode=1})
