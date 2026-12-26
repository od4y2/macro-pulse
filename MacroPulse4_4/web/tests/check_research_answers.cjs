// Two research journeys on the frozen 19639df5a6c3 batch. Optional case names
// let a failed interaction resume independently of the other viewport.
const {chromium}=require('playwright-core')
const assert=require('node:assert/strict')
const {origin}=require('./continuity.cjs')
const out=process.env.MP4_OUTPUT

async function check(browser,part,width){
  const mobile=width<500,theme=mobile?'light':'dark'
  const ctx=await browser.newContext({viewport:{width,height:mobile?844:777},isMobile:mobile,hasTouch:mobile,
    locale:'zh-CN',colorScheme:theme,reducedMotion:'reduce',serviceWorkers:'block'})
  const errors=[],queries=[]
  await ctx.addInitScript(mode=>{
    localStorage.setItem('macropulse.theme.v1',mode)
    Object.defineProperty(navigator,'clipboard',{value:{writeText:async s=>{window.link=s}}})
  },theme)
  await ctx.route('**/*',r=>{
    const url=new URL(r.request().url())
    if(url.origin!==origin||r.request().method()!=='GET'){
      errors.push('Unexpected '+url.pathname)
      return r.abort()
    }
    if(['/api/comparison','/api/research'].includes(url.pathname))queries.push(url)
    return r.continue()
  })
  const p=await ctx.newPage()
  p.setDefaultTimeout(9500)
  p.on('pageerror',e=>errors.push(e.message))
  const at=s=>p.locator(s)
  const hit=s=>mobile?at(s).tap():at(s).press('Enter')
  const lang=name=>p.getByRole('button',{name,exact:true}).click()
  const capture=async (selector,suffix='')=>{
    await p.evaluate(()=>document.fonts.ready)
    assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),'page overflow')
    const panel=at(selector)
    assert.ok(await panel.evaluate(el=>el.scrollWidth<=el.clientWidth+1),'panel overflow')
    if(suffix)await panel.evaluate(el=>el.scrollIntoView({block:'start'}))
    const heading=panel.locator(part==='gap'?'h3':'h4').first()
    const box=await heading.boundingBox()
    assert.ok(box&&box.y>=0&&box.y+box.height<=p.viewportSize().height,'answer heading in viewport')
    assert.ok(await heading.evaluate(el=>{
      const r=el.getBoundingClientRect()
      return el.contains(document.elementFromPoint(r.x+r.width/2,r.y+5))
    }),'answer heading unobstructed')
    if(out)await p.screenshot({path:out+'/'+part+'-'+width+suffix+'.png',animations:'disabled'})
  }
  try{
    if(part==='gap'){
      const text='中国和日本过去十年通胀率谁高？'
      await p.goto(origin+'/?page=research&guide=1&country=CHN')
      const ask=at('.guideAsk input')
      await ask.fill(text)
      await hit('.guideAsk button')
      const run='.economyOffer .labActions .labPrimary'
      await at(run).waitFor()
      assert.equal(queries.length,0)
      await hit(run)
      const panel=at('.economyResult .economyAnswer')
      await panel.waitFor()
      assert.equal(new URL(p.url()).searchParams.get('page'),'research')
      assert.equal(queries.length,1)
      assert.equal(await ask.inputValue(),text)
      assert.equal(await at('.economyResult').evaluate(e=>e===document.activeElement),true)
      const answer=await panel.innerText()
      for(const n of ['中国高出 0.12','1.45%','1.32%','2022–2025','日本连续 4 年','去掉起始年 2016','日本高出 0.10','World Bank FP.CPI.TOTL.ZG'])assert.ok(answer.includes(n),answer)
      const split=at('.gapControls select')
      assert.equal(await split.inputValue(),'2022')
      await capture('.economyResult')
      await split.selectOption('2021')
      assert.match(await at('.gapSegments').innerText(),/2016–2020[\s\S]+1\.84[\s\S]+2021–2025[\s\S]+1\.60/)
      await hit('.economyAnswer > details > summary')
      assert.equal(await at('.economyAnswer tbody tr').count(),10)
      await hit('.sourceTools .secondary')
      const link=await p.evaluate(()=>window.link)
      assert.equal(new URL(link).searchParams.get('split'),'2021')
      assert.ok(!await p.evaluate(q=>JSON.stringify([location.href,history.state,localStorage,sessionStorage]).includes(q),text))
      assert.ok(!queries.some(q=>decodeURIComponent(q.href).includes(text)))
      if(mobile){
        await lang('English')
        await panel.getByText(/On average, China was higher by/).waitFor()
        await capture('.economyResult','-en')
        await p.goto(link)
        await split.waitFor()
        assert.equal(await ask.inputValue(),'')
        assert.equal(await split.inputValue(),'2021')
        await hit('.economyAnswer .viewNotes')
        await at('.economyAnswer .noteThesis').first().waitFor()
        assert.match(await at('.economyAnswer .notebook').innerText(),/n = 10/)
      }else{
        assert.equal(queries.length,1)
        await hit('.economyOffer a')
        await at('.cmp-chart').waitFor()
        assert.match(await at('.cmp .economyAnswer').innerText(),/中国高出 0\.12/)
        assert.match(await at('.cmp .cmp-gap').innerText(),/日本高出\s*3\.11/)
        await hit('.returnFromComparison')
        await split.waitFor()
        assert.equal(await split.inputValue(),'2021')
        assert.equal(await ask.inputValue(),text)
        await at('.economyOffer a:focus').waitFor()
        await ask.fill('美国失业率')
        assert.equal(await panel.count(),0)
        assert.equal(new URL(p.url()).searchParams.has('plan'),false)
      }
    }else{
      const href='/?page=research&guide=1&country=USA&pair=unemployment_rate%2Chealth_expenditure_pct_gdp&pairFrom=2015&pairTo=2025'
      await p.goto(origin+href)
      await hit('.pairPlan > form .labPrimary')
      const panel=at('.pairSupplement .pairedInsights')
      await panel.waitFor()
      await hit('.findInsight')
      await at('.pairSupplement:focus').waitFor()
      assert.match(await at('.pairSupplement h4').innerText(),/8 次年度变化.*只在 2020 年同时上升/)
      assert.match(await at('.pairReading').innerText(),/2020 年对结果影响最大[\s\S]*2025 年[\s\S]*2023 年/)
      const text=await panel.innerText()
      for(const n of ['0.888','0.451','0.883','0.968','0.350','0.071','同升 1 次','同降 4 次','反向 3 次','2015–2016','2019–2020','16.54%','18.52%','假设测算'])assert.ok(text.includes(n),text)
      const rate=(100*(1-16.54486084/18.51597404)).toFixed(2)
      assert.ok(text.includes(rate+'%'),text)
      await capture('.pairSupplement')
      await hit('.pairMoves summary')
      assert.equal(await at('.pairMoves .insightRate').count(),8)
      await hit('.pairSupplement [data-check=marked]')
      assert.equal(await at('.pairMoves .insightRate').count(),6)
      assert.doesNotMatch(await at('.pairInterpretation').innerText(),/2020|2019–2021|0\.350/)
      assert.match(await at('.pairInterpretation').innerText(),/0\.071/)
      assert.equal(await at('.yearInfluence').count(),0)
      await hit('.pairSupplement [data-check=all]')
      if(mobile){
        await lang('English')
        await at('.pairShare').filter({hasText:'nominal GDP'}).waitFor()
        await capture('.pairSupplement','-en')
      }else{
        await hit('.pairExplore [role=group] button:last-child')
        await at('.pairPrevious').waitFor()
        assert.equal(await at('.pairMoves').count(),0)
        assert.doesNotMatch(await at('.pairShare').innerText(),/假设测算/)
      }
      assert.equal(queries.length,mobile?1:2)
    }
    assert.deepEqual(errors,[])
    console.log('PASS',part,width,theme,'queries',queries.length)
  }catch(error){
    console.error('FAIL',part,width,p.url(),errors,(await p.locator('main').innerText().catch(()=>'' )).slice(-1200))
    throw error
  }finally{await ctx.close()}
}

;(async()=>{
  const cases=process.argv.slice(3)
  const browser=await chromium.launch({channel:'chrome',args:['--disable-background-networking']})
  console.log(browser.version())
  try{
    for(const name of (cases.length?cases:['gap-1470','pair-1470','gap-390','pair-390'])){
      const [part,width]=name.split('-')
      try{await check(browser,part,Number(width))}catch(e){console.error(e);process.exitCode=1}
    }
  }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
