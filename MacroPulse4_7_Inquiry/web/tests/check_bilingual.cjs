// The query language is independent of the interface. Compare actual annual results.
const {chromium}=require('playwright-core')
const assert=require('node:assert/strict')
const {origin}=require('./continuity.cjs')
async function run(browser,locale,viaSearch,question){
  const page=await browser.newPage({locale:locale==='en'?'en-US':'zh-CN',serviceWorkers:'block',
    viewport:viaSearch?{width:1280,height:820}:{width:390,height:844},
    isMobile:!viaSearch,hasTouch:!viaSearch,reducedMotion:'reduce'})
  const at=s=>page.locator(s),errors=[],queries=[]
  page.setDefaultTimeout(10000)
  page.on('pageerror',err=>errors.push(err.message))
  await page.addInitScript(lang=>localStorage.setItem('macropulse.locale.v1',lang),locale)
  await page.route('**/*',route=>{
    const request=route.request(),url=new URL(request.url())
    if(url.origin!==origin||request.method()!=='GET'||decodeURIComponent(url.href.replaceAll('+',' ')).includes(question)){
      errors.push(url.pathname);return route.abort()
    }
    if(url.pathname==='/api/comparison')queries.push(url.pathname)
    return route.continue()
  })
  try{
    await page.goto(origin+(viaSearch?'/?page=country&country=JPN':'/?page=research&country=JPN'))
    if(viaSearch){
      await at('button.search').click()
      await at('dialog.search input').fill(question)
      await at('dialog.search .cmdPlan .runPlan').waitFor()
      await at('[data-search=ask]').click()
    }else{
      const input=at('.studyHome .guideAsk input')
      await input.fill(question)
      for(const lang of locale==='zh'?['en','zh-CN']:['zh-CN','en']){
        await at('button[lang="'+lang+'"]').click()
        assert.equal(await input.inputValue(),question)
      }
      await input.press('Enter')
    }
    const next=at('.economyOffer a')
    await next.waitFor()
    assert.equal(await at('.guideAsk input').inputValue(),question)
    const params=new URL(await next.getAttribute('href'),origin).searchParams
    assert.deepEqual(['country','peer','metric','cmp_from','cmp_through'].map(k=>params.get(k)),
      ['CHN','USA','gdp_real_growth','2019','2023'])
    assert.deepEqual(queries,[])
    await at('.economyOffer .labActions .labPrimary').click()
    await at('.economyResult .economyAnswer > details > summary').click()
    const rows=await at('.economyAnswer > details tbody tr').evaluateAll(rows=>rows.map(row=>row.innerText.match(/[-−+]?\d+(?:\.\d+)?/g)))
    assert.equal(rows.length,5)
    assert.deepEqual(rows.map(row=>row[0]),['2019','2020','2021','2022','2023'])
    assert.ok(rows.every(row=>row?.length>=4))
    assert.deepEqual(queries,['/api/comparison'])
    assert.ok(!await page.evaluate(q=>JSON.stringify([location.href,history.state,sessionStorage,localStorage]).includes(q),question))
    assert.deepEqual(errors,[])
    console.log(locale,viaSearch?'search':'lab','confirmed',rows.length,'years')
    return rows
  }finally{await page.close()}
}
;(async()=>{
  const browser=await chromium.launch({channel:'chrome',args:['--disable-background-networking']})
  try{
    const en=await run(browser,'zh',false,'Compare GDP growth in China and the US from 2019 to 2023')
    const zh=await run(browser,'en',true,'2019至2023年中国和美国GDP增速对比')
    assert.deepEqual(en,zh)
    console.log('Cross-language results match')
  }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
