// Select a real result for every search, with no saved filters or network access outside the app.
const assert=require('node:assert/strict')
const {chromium}=require('playwright-core')
const {search}=require('./mp313.json')
const port=Number(process.argv[2])
assert.ok(Number.isInteger(port)&&port>0&&port<65536)
const base='http://127.0.0.1:'+port+'/'
const failures=[]
async function verify(browser,width){
  const context=await browser.newContext({viewport:{width,height:width===390?844:900},hasTouch:width<500,serviceWorkers:'block'})
  await context.route('**/*',r=>r.request().method()==='GET'&&r.request().url().startsWith(base)?r.continue():r.abort())
  const page=await context.newPage()
  page.on('pageerror',e=>failures.push(e.message))
  page.setDefaultTimeout(10000)
  const at=s=>page.locator(s).first()
  for(const {id,input,expected:e,baselineHadChoice} of search){
    let label=''
    try{
      await page.goto(base)
      await at('.storyEvidence').waitFor()
      assert.equal(await at('.storyCountry select').inputValue(),'CHN')
      await page.keyboard.press('Control+k')
      const box=at('dialog.search input')
      await box.fill(input)
      const results='dialog.search .results '
      const top=at(results+'button:enabled')
      await top.waitFor({timeout:2400})
      label=await top.innerText()
      const list=await at('dialog.search .results').innerText()
      if(id==='S05')assert.match(list,/联邦基金有效利率.*市场/)
      if(id==='S14')assert.match(list,/年度.*月度/)
      if(id==='S27')assert.match(list,/实际.*名义/)
      if(e.destination==='choice'&&id!=='S05'){
        for(const metric of e.targets)assert.ok(await at(results+'[data-choice="'+metric+'"]:enabled').isVisible(),metric)
      }
      if(id==='S01'){
        await box.dispatchEvent('keydown',{key:'Enter',isComposing:true})
        assert.ok(await box.isVisible())
      }
      await top.click()
      const params=new URL(page.url()).searchParams
      const dest=e.destination
      if(['choice','metric','source'].includes(dest)){
        await at('.lead .plot svg').waitFor()
        assert.equal(params.get('country'),e.scope==='current'?'CHN':e.scope==='any'?'USA':e.scope)
        if(dest==='source')assert.match(label,/FRED/)
        else assert.ok(e.targets.includes(params.get('metric')),params.get('metric'))
      }else if(dest==='comparison'){
        await at('[data-page=comparison] .cmp-presets').waitFor({state:'attached'})
        if(Array.isArray(e.scope)){
          assert.deepEqual(params.has('opt_group')?JSON.parse(params.get('opt_group')):[params.get('country'),params.get('peer')],e.scope)
          if(!e.targets.length)await at('.metricChoice [data-metric]').waitFor()
          else assert.equal(params.get('metric'),e.targets[0])
        }
      }else if(dest==='daily_series'){
        await at('.librarySeries[aria-expanded=true],.library .notice').waitFor()
        assert.equal(await at('.library input').inputValue(),'SOFR')
        if(await at('.librarySeries').count())assert.ok(await page.locator('.libraryRow').count()>0)
      }else{
        await at(({ranking:'#peer-ranking .rankNote',report:'#review-report',provenance:'.readingTimeline',
          journal:'.jHeading',research:'.studyHome input',saved:'[data-panel=indicators]'})[dest]).waitFor()
        if(dest==='ranking')assert.match(await at('.rankNote').innerText(),/可比经济体/)
        if(e.scope==='current')assert.equal(params.get('country'),'CHN')
      }
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),'overflow')
      console.log(width,id,baselineHadChoice?'old':'added','PASS',page.url().slice(base.length))
    }catch(error){
      console.log(width,id,'FAIL',error.message.slice(0,380),label,page.url().slice(base.length))
      failures.push(width+' '+id)
    }
  }
  await context.close()
}
;(async()=>{
  const browser=await chromium.launch({channel:'chrome',headless:true})
  try{await Promise.all([390,1440].map(width=>verify(browser,width)))}finally{await browser.close()}
  assert.deepEqual(failures,[])
})().catch(error=>{console.error(error);process.exitCode=1})
