// Follow-up checks on a local frozen candidate. Each journey gets an empty profile.
const assert=require('node:assert/strict')
const {chromium}=require('playwright-core')
const port=Number(process.argv[2])
assert.ok(Number.isInteger(port)&&port>1024&&port<=65535)
const origin='http://127.0.0.1:'+port
const chart='?page=overview&country=CHN&metric=unemployment_rate&range=All'
async function verify(browser,name){
  const mobile=name==='fallback'
  const ctx=await browser.newContext({locale:'zh-CN',serviceWorkers:'block',reducedMotion:'reduce',
    viewport:mobile?{width:390,height:844}:{width:1440,height:900},isMobile:mobile,hasTouch:mobile})
  const p=await ctx.newPage(),errors=[],paths=[]
  p.setDefaultTimeout(6500)
  let batch
  p.on('pageerror',e=>errors.push(e.message))
  p.on('response',r=>{
    const url=new URL(r.url())
    if(url.pathname==='/api/overview')batch=r.headers()['x-macropulse-batch']
  })
  await ctx.route('**/*',route=>{
    const req=route.request(),url=new URL(req.url())
    if(url.origin!==origin||req.method()!=='GET'){errors.push(url.pathname);return route.abort()}
    if(url.pathname==='/api/labor'){
      paths.push(url.search)
      if(name==='fallback'&&url.searchParams.has('share'))return route.fulfill({status:503,json:{}})
    }
    return route.continue()
  })
  const at=s=>p.locator(s).first()
  const go=async(q,s)=>{
    await p.goto(origin+'/'+q)
    await at(s).waitFor()
  }
  const href=async s=>new URLSearchParams(await at(s).getAttribute('href'))
  const input='dialog.search input'
  const plan='.cmdPlan a[href*="plan=shares"]'
  const ask=async text=>{
    await at(input).fill(text)
    await p.waitForFunction(([s,k])=>document.querySelector(s)?.href.includes(k),[plan,text.includes('TLF')?'share=p':'share=e'])
    return href(plan)
  }
  try{
    if(name==='follow'){
      await go('?story=jobs&country=JPN','.storyWindow strong')
      const y=await at('.laborFigureRange').inputValue()
      await go('','.storyWindow strong')
      assert.deepEqual(paths,['?country=JPN&year=latest','?country=JPN&year=latest'])
      assert.equal(await at('.storyCountry select').inputValue(),'JPN')
      await p.keyboard.press('Control+k')
      assert.equal((await ask('SL.EMP.TOTL.SP.ZS')).get('country'),'JPN')
      await p.keyboard.press('Escape')
      await at(input).waitFor({state:'hidden'})
      await at('aside [data-view=research]').click()
      const quick=await href('.quickJobs')
      assert.equal(quick.get('country'),'JPN')
      assert.equal(quick.get('laborYear'),y)
      await at('aside [data-view=story]').click()
      await at('.storyWindow strong').waitFor()
      assert.equal(new URL(p.url()).search,'?story=jobs&country=JPN')
      await at('.laborFigureRange').press('ArrowLeft')
      await at('.storyAction[href*="laborYear='+ (+y-1)+'"]').waitFor()
      await at('.storyCountry select').selectOption('USA')
      await at('.storyAction[href*="country=USA"]').waitFor()
      const before=paths.length
      await go('','.storyWindow a')
      assert.deepEqual(paths.slice(before),['?country=USA&year='+(+y-1)])
      await at('.storyWindow a').click()
      await at('.storyWindow strong').waitFor()
      await go('','.storyWindow strong')
      assert.equal(paths.at(-1),'?country=USA&year=latest')
    }else if(name==='preferences'){
      await go('?story=jobs&country=JPN&year=2022','.storyProof')
      assert.ok(batch)
      await p.evaluate(data=>localStorage.setItem('mp4.continue',JSON.stringify(data)),{batch,auto:true,href:chart})
      await at('.startPref input').check()
      await go('','.studyHome')
      assert.equal(paths.length,1)
      await at('.startPref input').uncheck()
      await go('','.metricAll')
      assert.equal(new URL(p.url()).search,chart)
      await go('?story=jobs&country=CHN&year=2023','.storyProof')
      assert.equal(paths.at(-1),'?country=CHN&year=2023')
    }else if(name==='codes'){
      await go(chart+'&opt_interval=2023-01-01,2024-01-01','.metricAll')
      await p.keyboard.press('Control+k')
      const ratio=await ask('SL.EMP.TOTL.SP.ZS')
      assert.deepEqual(['country','from','through'].map(k=>ratio.get(k)),['CHN','2023','2024'])
      await at(plan).click()
      await at('.shareTable').waitFor()
      assert.match(await at('.laborShares h2').innerText(),/61\.931%/)
      assert.equal(await p.locator('.shareTable tbody tr').count(),2)
      assert.equal(await at('.guideAsk input').inputValue(),'SL.EMP.TOTL.SP.ZS')
      await p.goBack()
      await at('.metricAll').waitFor()
      await p.keyboard.press('Control+k')
      const participation=await ask('CHN 2024 SL.TLF.CACT.ZS')
      assert.deepEqual(['from','through'].map(k=>participation.get(k)),['2024','2024'])
      await at(plan).click()
      await at('.shareTable').waitFor()
      assert.match(await at('.laborShares h2').innerText(),/64\.91%/)
      assert.equal(await p.locator('.shareTable tbody tr').count(),1)
      assert.ok(!p.url().includes('SL.TLF'))
    }else if(name==='fallback'){
      await go('?page=research&guide=1&country=CHN&plan=shares&share=check&from=2023&through=2024','.laborShares [role=alert]')
      assert.equal(await p.locator('.shareFocus,.shareTable').count(),0)
      assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1))
      await at('.laborShares a[href*="story=jobs"]').tap()
      await at('.storyProof').waitFor()
      assert.equal(paths.at(-1),'?country=CHN&year=2024')
      await p.goBack()
      await at('.laborShares a[href*="metric=unemployment_rate"]').tap()
      await at('.metricAll').waitFor()
      assert.equal(new URL(p.url()).searchParams.get('country'),'CHN')
    }else throw Error('Unknown case')
    assert.deepEqual(errors,[])
    console.log(JSON.stringify({name,batch:batch.slice(0,12),paths}))
  }catch(e){
    console.log('failed',name,p.url(),paths,errors,(await at('body').innerText()).slice(0,380))
    throw e
  }finally{await ctx.close()}
}
;(async()=>{
  const browser=await chromium.launch({channel:'chrome',headless:true})
  try{
    for(const name of process.argv.slice(3)){
      try{await verify(browser,name)}catch(e){console.error(e);process.exitCode=1}
    }
  }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
