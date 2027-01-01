// Local template data, simulated AI replies. Never forward an AI request.
const assert=require('node:assert/strict')
const {chromium}=require('playwright-core')
const port=Number(process.argv[2])
assert.ok(Number.isInteger(port)&&port>0&&port<65536)
const origin='http://127.0.0.1:'+port

async function check(browser){
  const ctx=await browser.newContext({viewport:{width:1440,height:900},serviceWorkers:'block'})
  const page=await ctx.newPage()
  page.setDefaultNavigationTimeout(60000)
  page.setDefaultTimeout(45000)
  const at=s=>page.locator(s)
  const errors=[],calls=[]
  let preview='',generate=false,report,focus
  page.on('pageerror',e=>errors.push(e.message))
  await ctx.route('**/*',async route=>{
    const req=route.request(),url=new URL(req.url()),h=req.headers()
    try{
      assert.equal(url.origin,origin)
      if(url.pathname==='/api/briefing/ai'){
        assert.ok(generate,'unexpected AI request')
        generate=false
        assert.equal(req.method(),'POST')
        assert.equal(url.search,'?country='+report.country)
        assert.equal(req.postData(),null)
        assert.equal(h['x-macropulse-intent'],'generate-once')
        assert.equal(h['x-macropulse-batch'],report.batch)
        assert.equal(h['x-macropulse-report'],report.report_id)
        calls.push(report.country)
        const ids=report.country==='CHN'?focus:[focus[0],'unknown-claim']
        return route.fulfill({json:{...report,ai:{state:'completed',focus:ids}}})
      }
      if(req.method()==='GET')return route.continue()
      assert.ok(preview,'unexpected POST')
      assert.equal(req.method(),'POST')
      assert.equal(url.pathname,'/api/briefing')
      assert.equal(url.search,'?country='+preview)
      assert.equal(h['x-macropulse-intent'],'preview')
      const country=preview
      preview=''
      const response=await route.fetch({maxRedirects:0,maxRetries:0})
      assert.equal(response.status(),200)
      const result=await response.json(),audit=JSON.parse(result.evidence)
      assert.equal(audit.country,country)
      assert.equal(audit.source,'deterministic-template')
      report={country,batch:result.batch,report_id:audit.report_id}
      focus=[...new Map(audit.claims.map(c=>[c.indicator,c.claim_id])).values()].slice(0,3)
      assert.ok(focus.length)
      return route.fulfill({response,json:{...result,ai:{state:'ready'}}})
    }catch(error){
      errors.push(error.message)
      return route.abort()
    }
  })
  async function submit(country,expected){
    await at('.brAction').waitFor()
    assert.equal(await at('.briefEconomy').inputValue(),country)
    assert.equal(await at('.brAi,.brReport').count(),0)
    await at('.brLead h2').waitFor()
    const lead=await at('.brLead h2').innerText()
    assert.ok(await at('.brChapters section').count()>=2)
    assert.ok(await at('.brExhibit .brCitations a').count()===1)
    assert.equal(await at('.brArticle').evaluate(el=>el.firstElementChild.matches('.brIssue')),true)
    const year=at('.brYears button').first()
    await year.click()
    assert.equal(await at('.brHistory strong').innerText(),await year.innerText())
    preview=country
    await at('.brAction').click()
    await at('.brAi[data-state=ready] .brAiGenerate').waitFor()
    assert.deepEqual(errors,[])
    generate=true
    await at('.brAiGenerate').click()
    await at('.brAi[data-state='+expected+']').waitFor()
    assert.equal(await at('.brAiGenerate').count(),0)
    assert.ok(await at('.brReport').isVisible())
    assert.equal(await at('.brLead h2').innerText(),lead)
  }
  try{
    await page.goto(origin+'/?page=briefing&country=CHN')
    await submit('CHN','completed')
    const buttons=at('.brAiFocus button')
    assert.deepEqual(await buttons.evaluateAll(nodes=>nodes.map(n=>n.getAttribute('aria-controls'))),
      focus.map(id=>'br-claim-'+id))
    const proof=at('.brDetails:has(table)').first()
    await proof.locator('summary').click()
    assert.ok(await proof.locator('tbody tr').count()>=3)
    for(const width of [1440,390,320]){
      await page.setViewportSize({width,height:900})
      await page.evaluate(()=>document.fonts.ready)
      const clipped=await page.evaluate(()=>[document.documentElement,...document.querySelectorAll('.brArticle,.brHistory,.brArticle button,.brDetails table,.brAi')]
        .filter(el=>el.scrollWidth>el.clientWidth+2).map(el=>el.className||el.tagName))
      assert.deepEqual(clipped,[],'overflow at '+width)
      if(process.argv[3])await at('.brAi').screenshot({path:process.argv[3]+'/simulated-focus-'+width+'.png'})
    }
    const evidence=proof.locator('button').first()
    const reference=await evidence.getAttribute('aria-controls')
    await evidence.click()
    await at('.brFinding[open] .brProof #'+reference+':focus').waitFor()
    await buttons.first().click()
    await at('.brFinding[open] .brProof #br-claim-'+focus[0]+':focus').waitFor()
    await at('.briefEconomy').selectOption('USA')
    await submit('USA','failed')
    assert.equal(await at('.brAiFocus').count(),0)
    assert.doesNotMatch(await at('.brAi').innerText(),/unknown-claim/)
    assert.deepEqual(calls,['CHN','USA'])
    assert.deepEqual(errors,[])
    console.log('Simulated AI passed. Explicit calls, traced highlights, country reset, unknown ID rejected, mobile fit.')
  }finally{await ctx.close()}
}
;(async()=>{
  const browser=await chromium.launch({channel:'chrome',headless:true,args:['--disable-background-networking']})
  try{await check(browser)}finally{await browser.close()}
})().catch(error=>{console.error(error);process.exitCode=1})
