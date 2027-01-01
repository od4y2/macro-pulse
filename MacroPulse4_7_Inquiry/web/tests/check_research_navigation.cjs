// Usage: MP4_OUTPUT=... node tests/check_research_navigation.cjs PORT [case ...]
const {chromium}=require('playwright-core')
const assert=require('node:assert/strict')
const {origin}=require('./continuity.cjs')
const out=process.env.MP4_OUTPUT
const cases={rail:[1470,'zh'],narrow:[1101,'en'],phone:[320,'en'],command:[390,'zh'],
  gap:[1366,'zh'],single:[390,'zh'],rolling:[1280,'en'],pair:[1440,'zh']}
async function check(browser,name){
  const [width,lang]=cases[name],mobile=width<600
  const ctx=await browser.newContext({viewport:{width,height:mobile?844:900},isMobile:mobile,hasTouch:mobile,
    locale:lang==='zh'?'zh-CN':'en-US',serviceWorkers:'block',colorScheme:name==='rail'||name==='phone'?'dark':'light',reducedMotion:'reduce'})
  const p=await ctx.newPage(),errors=[],calls=[]
  p.setDefaultTimeout(10500)
  await ctx.addInitScript(lang=>localStorage.setItem('macropulse.locale.v1',lang),lang)
  p.on('pageerror',e=>errors.push(e.message))
  await ctx.route('**/*',r=>{
    const req=r.request(),u=new URL(req.url())
    if(req.method()!=='GET'||u.origin!==origin){errors.push(u.pathname);return r.abort()}
    if(u.pathname==='/api/comparison')calls.push(u)
    return r.continue()
  })
  const at=s=>p.locator(s)
  const hit=s=>mobile?at(s).tap():at(s).click()
  const shot=async suffix=>{
    await p.evaluate(()=>document.fonts.ready)
    if(out)await p.screenshot({path:out+'/'+name+suffix+'.png',animations:'disabled'})
  }
  const go=path=>p.goto(origin+'/?'+path)
  const study='page=research&guide=1&country=CHN'
  const plan=study+'&plan=economies&peer=JPN&measure='
  try{
    if(['rail','narrow','phone'].includes(name)){
      await go('page=research&country=CHN')
      await at('.studyHome').waitFor()
      if(mobile)await hit('.heading .icon.mobile')
      const area=mobile?'dialog.nav':'#workspace-sidebar'
      const nav=at(area+' nav')
      await nav.waitFor()
      await shot('')
      assert.equal(await at('.navNumber,.serial').count(),0)
      const items=nav.locator('button[data-view],button[data-shortcut]')
      const data=await items.evaluateAll(els=>els.map(el=>{
        const r=document.createRange()
        r.selectNodeContents(el.lastChild)
        return [el.innerText.trim(),el.clientWidth-el.scrollWidth,r.getClientRects().length,
          getComputedStyle(el,'::before').content,getComputedStyle(el,'::after').content]
      }))
      assert.equal(data.length,10)
      for(const [label,spare,lines,before,after] of data){
        assert.ok(label&&!/\d/.test(label+before+after)&&spare>=-1,JSON.stringify(data))
        assert.equal(lines,1,label+' wraps')
      }
      assert.equal(await nav.locator('[aria-current=page]').count(),1)
      assert.ok(await nav.evaluate(el=>el.scrollWidth<=el.clientWidth+1))
      if(!mobile){
        assert.ok(await nav.locator('.between h4').evaluate(el=>el.clientHeight<22),'watchlist heading wraps')
        const box=await at(area).boundingBox()
        assert.equal(box.width,192)
        assert.equal((await at('main').boundingBox()).x,box.width)
        await hit('.railToggle')
        await at(area).waitFor({state:'hidden'})
        await hit('.railToggle')
        await nav.waitFor()
      }
      await hit(area+' [data-shortcut=comparison]')
      await at('.cmp').waitFor()
      if(mobile)assert.equal(await at('dialog.nav').count(),0)
      else assert.equal(await at(area+' [data-shortcut=comparison]').getAttribute('aria-current'),'page')
    }else if(name==='command'){
      await go('page=research&country=USA')
      await at('.studyHome').waitFor()
      await hit('header .search')
      const input=at('dialog.search input').first()
      await input.fill('美国和日本过去十年数字支付使用率谁更高？')
      const cmd=at('dialog .cmdPlan')
      await cmd.waitFor()
      await cmd.locator('select').first().selectOption('CHN')
      await cmd.locator('input').first().fill('2014')
      await shot('-plan')
      assert.equal(calls.length,0)
      await input.press('Enter')
      await cmd.locator('a:focus').waitFor()
      assert.match(await cmd.locator('a:focus').getAttribute('href'),/page=research.*country=CHN.*peer=JPN.*digital_payments.*from=2014/)
      await p.keyboard.press('Enter')
      await at('.economyResult .gapSegments').waitFor()
      assert.equal(await at('dialog').count(),0)
      assert.equal(calls.length,1)
      await shot('')
    }else if(name==='gap'){
      await go(plan+'neet_rate&from=2014&through=2024')
      await at('.economyResult [role=status]').waitFor()
      await hit('.economyAnswer a.secondary')
      await at('.economyAnswer details summary').waitFor()
      assert.match(await at('.economyResult').innerText(),/没有共同观测年/)
      await hit('.economyAnswer details summary')
      await at('.economyAnswer .cmdPlan select').nth(2).selectOption('mobile_subscriptions_per100')
      await shot('-retry')
      await hit('.economyAnswer .cmdPlan a')
      await at('.gapSegments').waitFor()
      assert.match(await at('.economyAnswer h3').innerText(),/个\/百人/)
      assert.doesNotMatch(await at('.economyAnswer').innerText(),/%|百分点/)
      await shot('')
    }else if(name==='single'){
      await go(study)
      await at('.guideAsk input').fill('中国和美国 2000 年青年 NEET 比例差多少？')
      await hit('.guideAsk button')
      await hit('.economyOffer button.labPrimary')
      await at('.economyAnswer h3').waitFor()
      assert.match(await at('.economyAnswer h3').innerText(),/^2000 年/)
      assert.equal(await at('.gapSegments').count(),0)
      await hit('.economyAnswer a.secondary')
      await at('.economyAnswer .cmdPlan').waitFor({state:'attached'})
      await p.getByText('改选经济体或指标',{exact:true}).click()
      await at('.economyAnswer .cmdPlan select').first().selectOption('DEU')
      await hit('.economyAnswer .cmdPlan a')
      await at('.gapSegments').waitFor()
      assert.match(await at('.economyOffer h2').innerText(),/德国.*美国/)
      assert.doesNotMatch(await at('.economyAnswer').innerText(),/缺少共同观测/)
      await shot('')
    }else if(name==='rolling'){
      await go('page=comparison&country=USA&peer=DEU&metric=health_expenditure_pct_gdp&range=10Y')
      await at('.cmp .economyAnswer h3').waitFor()
      const first=await at('.cmp .economyAnswer h3').innerText()
      const text=await at('.cmp .economyAnswer .insightStamp').innerText()
      await hit('.cmp .economyAnswer a')
      await at('.economyResult .gapSegments').waitFor()
      assert.equal(await at('.economyAnswer h3').innerText(),first)
      assert.equal(await at('.economyAnswer .insightStamp').innerText(),text)
      await shot('')
    }else if(name==='pair'){
      await go('page=research&guide=1&country=USA&pair=unemployment_rate%2Chealth_expenditure_pct_gdp&pairFrom=2015&pairTo=2025')
      await hit('.pairPlan > form .labPrimary')
      const headline=await at('.pairSupplement h4').innerText()
      await hit('.pairContinue a')
      await at('.labFit .pairedInsights').waitFor()
      assert.match(headline,/只在 2020 年同时上升/)
      assert.equal(await at('.labFit .pairedInsights h4').innerText(),headline)
      assert.match(await at('.labFit .pairInterpretation').innerText(),/0\.071[\s\S]*同升 1 次[\s\S]*10\.65%/)
      await shot('')
    }
    assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),'overflow')
    assert.deepEqual(errors,[])
    console.log('PASS',name,width,lang)
  }catch(err){
    await shot('-failed')
    console.error('FAIL',name,p.url(),errors,err.message.slice(0,420),err.stack.split('\n').filter(t=>t.includes('at check')).join(' '))
    process.exitCode=1
  }finally{await ctx.close()}
}
;(async()=>{
  const browser=await chromium.launch({channel:'chrome',args:['--disable-background-networking']})
  const names=process.argv.slice(3)
  console.log(browser.version())
  try{for(const n of names.length?names:Object.keys(cases))await check(browser,n)}finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
