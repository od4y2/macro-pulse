// B03 and B08. Disposable profiles, a local snapshot and a stub clipboard.
const assert=require('node:assert/strict')
const {chromium}=require('playwright-core')
const {origin}=require('./continuity.cjs')
const queries=['中国失业率','中国最新失业率','中日通胀','中国和日本的通胀率谁更高']
const handoff='中国和日本过去十年的通胀率哪个更高？'
const unsupported='中国和日本核心通胀率'
const missing='中国和冰岛的通胀率谁更高'
const privateTexts=[...queries,handoff,unsupported,missing]
const leaked=value=>privateTexts.some(q=>value.includes(q))
async function check(browser,width){
  const mobile=width===390
  const ctx=await browser.newContext({viewport:{width,height:mobile?844:900},isMobile:mobile,
    hasTouch:mobile,serviceWorkers:'block',locale:'zh-CN',reducedMotion:'reduce'})
  try{
    const errors=[],studies=[]
    await ctx.route('**/*',route=>{
      const req=route.request(),url=new URL(req.url())
      if(req.method()!=='GET'||url.origin!==origin||leaked(decodeURIComponent(url.href))){
        errors.push('Unexpected request '+url.pathname)
        return route.abort()
      }
      if(/^\/api\/(comparison|country|research|guide|labor)/.test(url.pathname))studies.push(url.pathname)
      return route.continue()
    })
    await ctx.addInitScript(()=>Object.defineProperty(navigator,'clipboard',{value:{writeText:async value=>{window.copied=value}}}))
    const page=await ctx.newPage()
    page.setDefaultTimeout(6500)
    page.on('pageerror',e=>errors.push(e.message))
    page.on('console',msg=>{if(leaked(msg.text()))errors.push('Question in console')})
    const at=s=>page.locator(s).first()
    const tap=async item=>mobile?item.tap():item.click()
    async function search(q){
      await at('.app').waitFor()
      if(mobile)await tap(at('header .search'))
      else await page.keyboard.press('Control+k')
      await at('dialog.search input').fill(q)
    }
    async function privacy(){
      const state=await page.evaluate(()=>JSON.stringify([decodeURIComponent(location.href),history.state,
        sessionStorage,localStorage,window.copied,Array.from(document.links,a=>decodeURIComponent(a.href))]))
      assert.equal(leaked(state),false,'Search text left the input')
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1))
      assert.deepEqual(errors,[])
    }
    for(const q of queries){
      const overview=page.waitForResponse(r=>new URL(r.url()).pathname==='/api/overview')
      await page.goto(origin+'/?page=research&country=USA')
      const snapshot=await (await overview).json()
      await at('.studyHome input').waitFor()
      const before=studies.length
      await search(q)
      const list=at('dialog.search .results')
      if(q.endsWith('失业率')){
        assert.match(await list.innerText(),/中国.*最新可用值/)
        for(const [id,heading] of [['unemployment_rate','总体失业率'],['youth_unemployment_rate','青年失业率']]){
          const choice=at('[data-choice="'+id+'"]')
          const latest=snapshot.economies.find(e=>e.iso==='CHN').cards.find(c=>c.indicator_id===id).latest
          assert.match(await choice.innerText(),new RegExp(heading))
          assert.equal(await choice.locator('small b').innerText(),(latest.value_display||latest.value.toFixed(2))+'%')
          assert.match(await choice.locator('time').innerText(),new RegExp(latest.period.slice(0,4)))
        }
        assert.equal(studies.length,before)
        await tap(at('[data-choice=unemployment_rate]'))
        await at('.lead .plot svg').waitFor()
        const params=new URL(page.url()).searchParams
        assert.equal(params.get('country'),'CHN')
        assert.equal(params.get('metric'),'unemployment_rate')
      }else{
        const pair=at('[data-search=pair]')
        assert.match(await pair.innerText(),/中国.*日本.*CPI/)
        assert.equal(studies.length,before)
        const response=page.waitForResponse(r=>new URL(r.url()).pathname==='/api/comparison')
        await tap(pair)
        const matrix=await (await response).json()
        const legend=at('.cmp-legend')
        await legend.locator('time').waitFor()
        const params=new URL(page.url()).searchParams
        assert.deepEqual(['country','peer','metric'].map(k=>params.get(k)),['CHN','JPN','cpi_inflation'])
        assert.match(await legend.locator('time').innerText(),/2025/)
        const index=matrix.periods.indexOf('2025-01-01')
        assert.ok(index>=0)
        const values=matrix.cells.map(row=>row[index].value)
        const gap=values[1]-values[0]
        assert.deepEqual([...values,gap].map(n=>n.toFixed(2)),['0.06','3.17','3.11'])
        const cells=legend.locator(':scope > span')
        assert.deepEqual(await cells.locator('small').allTextContents(),['中国','日本'])
        assert.deepEqual(await cells.locator('b').allTextContents(),values.map(n=>n.toFixed(3)+'%'))
        assert.equal(await legend.locator('.cursorGap b').innerText(),gap.toFixed(3))
        assert.match(await legend.locator('.cursorGap').innerText(),/日本高于中国[\s\S]+个百分点/)
      }
      await privacy()
    }
    for(const q of [handoff,unsupported,missing]){
      await page.goto(origin+'/?page=research')
      await at('.studyHome input').waitFor()
      const before=studies.length
      await search(q)
      assert.equal(await page.locator('[data-choice],[data-search=pair]').count(),0)
      await tap(at('[data-search=ask]'))
      const box=at('.guideAsk input')
      await box.waitFor()
      assert.equal(await box.inputValue(),q)
      if(q===handoff){
        await at('.economyOffer a').waitFor()
        assert.match(await at('.economyOffer h2').innerText(),/中国.*日本.*(?:CPI|通胀)/)
        assert.match(await at('.economyOffer').innerText(),/\d{4}–\d{4}/)
      }else{
        assert.equal(await page.locator('.economyOffer a, .guideResult').count(),0)
      }
      await privacy()
      assert.equal(studies.length,before)
    }
    await page.goto(origin+'/?page=research')
    await at('.studyHome input').waitFor()
    assert.match(await at('.studyPrompts').innerText(),/示例/)
    assert.match(await at('.quickJobs').innerText(),/示例/)
    assert.match(await at('aside').textContent(),/关注列表.*默认/)
    await at('.startPref input').check()
    await page.goto(origin+'/')
    await at('.studyHome input').waitFor()
    assert.ok(await at('.startPref input').isChecked())
    await page.goto(origin+'/?page=overview&country=CHN&metric=unemployment_rate')
    await at('.saveMetric').waitFor()
    const copy=at('.copy')
    assert.match(await copy.getAttribute('aria-label'),/本机链接/)
    await tap(copy)
    await at('.toast').waitFor()
    assert.match(await at('.toast').innerText(),/本机链接/)
    assert.equal(new URL(await page.evaluate(()=>window.copied)).origin,origin)
    await search('我的收藏')
    await tap(at('[data-search=saved]'))
    const panel=at('[data-panel=indicators]')
    await panel.waitFor()
    assert.match(await panel.innerText(),/本机收藏/)
    assert.match(await panel.innerText(),/默认关注五个经济体/)
    assert.match(await panel.locator('.deskEmpty').innerText(),/收藏当前指标/)
    await tap(panel.locator('.deskFit'))
    await panel.locator('.deskRow').waitFor()
    assert.equal(await panel.locator('.deskCountries a').count(),5)
    await privacy()
    console.log('PASS',width,'four searches, three handoffs, retained lab preference, local links and first save')
  }finally{await ctx.close()}
}
;(async()=>{
  const browser=await chromium.launch({channel:'chrome',headless:true,args:['--disable-background-networking']})
  try{await Promise.all([390,1440].map(width=>check(browser,width)))}finally{await browser.close()}
})().catch(error=>{console.error(error);process.exitCode=1})
