// Loopback and throwaway profiles only. Use the frozen candidate and no models.
const assert=require('node:assert/strict')
const {chromium}=require('playwright-core')
const {resolve}=require('node:path')
const port=Number(process.argv[2]),output=process.argv[3]
assert.ok(port>0&&port<65536&&Number.isInteger(port))
const origin='http://127.0.0.1:'+port
async function check(browser,width){
  const touch=width!==1440
  const ctx=await browser.newContext({viewport:{width,height:width===320?680:touch?844:900},isMobile:touch,
    hasTouch:touch,serviceWorkers:'block',reducedMotion:'reduce',colorScheme:width===390?'light':'dark'})
  try{
    const errors=[],requests=[]
    await ctx.route('**/*',r=>{
      const url=new URL(r.request().url())
      if(url.origin!==origin||r.request().method()!=='GET'){errors.push(url.pathname);return r.abort()}
      if(url.pathname==='/api/labor')requests.push(url.search)
      return r.continue()
    })
    await ctx.addInitScript(()=>Object.defineProperty(navigator,'clipboard',{value:{writeText:async s=>{window.copied=s}}}))
    const p=await ctx.newPage()
    p.on('response',r=>{const asset=new URL(r.url()).pathname;if(/^\/assets\/index-.*\.js$/.test(asset))console.log('bundle',asset)})
    p.on('pageerror',e=>errors.push(e.message))
    p.on('console',e=>{if(e.type()==='error')console.log('error',e.text().slice(0,900))})
    p.on('requestfailed',r=>{if(r.failure().errorText!=='net::ERR_ABORTED')console.log('failed',r.url())})
    p.setDefaultTimeout(8500)
    const at=s=>p.locator(s).first()
    const click=s=>touch?at(s).tap():at(s).click()
    const fits=async()=>assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),'horizontal overflow at '+width)
    try{
      if(process.argv[5]==='boundaries'){
        for(const [from,end,hint] of [[2022,2023,'未见反例'],[2024,2025,'失业率没有下降'],[2024,2024,'证据不足']]){
          await p.goto(origin+'/?page=research&guide=1&country=CHN&plan=shares&share=check&from='+from+'&through='+end)
          await at('.laborShares').waitFor()
          const lines=await at('.laborShares').innerText()
          assert.ok(lines.includes(hint),lines)
          assert.equal(await p.locator('.shareTable tbody tr').count(),end-from+1)
          assert.equal(await at('.guideAsk input').inputValue(),'')
          await fits()
          console.log('case',from,end,hint)
        }
        assert.deepEqual(errors,[])
        return
      }
      if(process.argv[5]==='lookup'&&!touch){
        await p.goto(origin)
        await click('.languageSwitch [lang=en]')
      }
      if(process.argv[5]!=='lookup'){
        const ready=p.waitForResponse(r=>new URL(r.url()).searchParams.get('year')==='latest')
        await p.goto(origin)
        const sample=await (await ready).json()
        assert.equal(sample.year,sample.latest_year)
        await at('.storyProof').waitFor()
        assert.deepEqual(requests,['?country=CHN&year=latest'])
        if(width!==390)await click('.languageSwitch [lang=en]')
        await fits()
        assert.equal(await p.locator('.storyAnswer .deltaPair').count(),2)
        const position=await at('.storyProof').boundingBox()
        assert.ok(position.y+position.height<await p.evaluate(()=>document.querySelector('.phoneBar')?.getBoundingClientRect().top||innerHeight))
        assert.match(await at('.storyDate').innerText(),new RegExp(sample.year-1+'–'+sample.year))
        if(output)await p.screenshot({path:resolve(output,'home-'+width+'.png')})
        console.log('landing',width,sample.batch_id.slice(0,12),sample.year,sample.changes)
        if(width===320){assert.deepEqual(errors,[]);return}
        if(touch){
          await click('.storyMeta button')
          await p.waitForFunction(y=>window.copied?.endsWith('country=CHN&year='+y),sample.year)
          await click('.storyTypes a[href*="year=2023"]')
          await p.waitForFunction(()=>document.querySelector('.storyAnswer')?.innerText.includes('0.310'))
          assert.match(await at('.storyAnswer').innerText(),/−0.310[\s\S]*\+0.889/)
          await click('.storyProof')
          await at('#story-evidence').waitFor()
          assert.equal(await p.locator('#story-evidence tbody td').count(),4)
          await click('.storyWindow a')
          await at('.storyWindow strong').waitFor()
          await at('.storyCountry select').selectOption('JPN')
          await p.waitForFunction(()=>document.querySelector('.storyDate')?.textContent.includes('日本')&&document.querySelector('.storyProof'))
          assert.ok(requests.at(-1).includes('JPN&year=latest'))
        }
      }
      if(touch){
        await p.goto(origin+'/?page=overview&country=CHN&metric=unemployment_rate&range=All&opt_interval=2023-01-01,2024-01-01')
        await click('.metricAll')
        await at('.metricFinder input').fill('劳动力参与率')
        await click('[data-share=p]')
        await at('.laborShares').waitFor()
        assert.match(await at('.laborShares h2').innerText(),/64.91%/)
        await click('.laborShares a[href*="share=check"]')
        await at('.shareFocus').waitFor()
        if(output)await p.screenshot({path:resolve(output,'home-share-'+width+'.png')})
        assert.match(await at('.shareFocus').innerText(),/2023–2024[\s\S]*4.67% → 4.59%[\s\S]*65.83% → 64.91%[\s\S]*62.756% → 61.931%/)
        await fits()
        await p.goBack()
        await at('.laborShares h2').waitFor()
        await p.goBack()
        await at('.metricAll').waitFor()
        assert.equal(new URL(p.url()).searchParams.get('opt_interval'),'2023-01-01,2024-01-01')
      }else{
        const q='What was the labor force participation rate in China in 2024?'
        await p.keyboard.press('Control+k')
        await at('dialog.search input').fill(q)
        await click('.cmdPlan a[href*="share=p"]')
        await at('.laborShares').waitFor()
        if(output)await p.screenshot({path:resolve(output,'home-share-'+width+'.png')})
        assert.equal(await at('.guideAsk input').inputValue(),q)
        assert.match(await at('.laborShares h2').innerText(),/64.91%/)
        assert.equal(await p.locator('.shareTable tbody tr').count(),1)
        assert.ok(!decodeURIComponent(p.url()).includes(q))
        assert.equal(await p.locator('.laborShares a[href*="SL.TLF.CACT.ZS"]').count(),1)
        await fits()
      }
      console.log('home45',width,requests)
      assert.deepEqual(errors,[])
    }catch(e){
      console.log('diagnostic',p.url(),errors,requests,(await p.locator('body').innerText()).slice(0,550))
      throw e
    }
  }finally{await ctx.close()}
}
;(async()=>{
  const browser=await chromium.launch({channel:'chrome',headless:true})
  try{for(const width of process.argv[4]?process.argv[4].split(',').map(Number):[390,1440,320])await check(browser,width)}finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
