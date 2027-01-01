// Use a disposable local preview. Every viewport gets a new, empty profile.
const assert=require('node:assert/strict')
const {chromium}=require('playwright-core')
const {origin}=require('./continuity.cjs')
const guide=origin+'/?page=research&guide=1&'
const study=guide+'factors=1&country=USA&start=1992&end=2023'
const note='PRIVATE-MP314-UNSAVED'
const historyKey='macropulse.factor-history.v1'

async function check(browser,width){
  const mobile=width===390
  const ctx=await browser.newContext({viewport:{width,height:mobile?844:900},hasTouch:mobile,isMobile:mobile,serviceWorkers:'block'})
  try{
    const errors=[],requests=[]
    await ctx.route('**/*',route=>{
      const req=route.request(),url=new URL(req.url())
      if(url.origin!==origin||req.method()!=='GET'||decodeURIComponent(url.href).includes(note)||JSON.stringify(req.headers()).includes(note)){
        errors.push('Unexpected request')
        return route.abort()
      }
      if(['/api/research','/api/labor'].includes(url.pathname))requests.push(url)
      return route.continue()
    })
    await ctx.addInitScript(()=>Object.defineProperty(navigator,'clipboard',{value:{writeText:async s=>{window.copied=s}}}))
    const page=await ctx.newPage()
    page.on('pageerror',e=>errors.push(e.message))
    page.on('console',msg=>{if(msg.text().includes(note))errors.push('Draft in console')})
    page.setDefaultTimeout(18000)
    const at=s=>page.locator(s)
    const field=at('.factorNote'),years=at('.factorSetup input[type=number]')
    const button=name=>page.getByRole('button',{name,exact:true})
    const seen=()=>page.evaluate(()=>Object.keys(localStorage).filter(k=>k.startsWith('macropulse.factor.seen.')).sort())
    async function returnFromDesk(method){
      const url=page.url()
      await at(mobile?'.phoneBar [data-to=desk]':'aside [data-view=desk]').click()
      await at('dialog.desk .deskNav').waitFor()
      if(method==='close')await at('dialog.desk .panelHead button').click()
      else if(method==='escape')await page.keyboard.press('Escape')
      else await page.goBack()
      await at('dialog.desk').waitFor({state:'detached'})
      assert.equal(page.url(),url)
    }

    await page.goto(study+'&write=1')
    async function blind(){
      await field.waitFor()
      assert.equal(new URL(page.url()).searchParams.get('write'),'1')
      assert.equal(await at('.factorResults,.factorResultsDot,.factorPublic,.weeklyDraft').count(),0)
      assert.deepEqual(await seen(),[])
    }
    async function apply(control,value,key){
      if(key==='country')await control.selectOption(value)
      else await control.fill(value)
      await at('.factorSetup button').click()
      await page.waitForURL(u=>u.searchParams.get(key)===value)
      await blind()
      assert.equal(await field.inputValue(),'')
    }
    await blind()
    await field.fill(note)
    await apply(years.last(),'2024','end')
    await page.reload()
    await blind()
    await returnFromDesk('escape')
    await blind()
    await apply(years.first(),'1999','start')
    await apply(at('.factorSetup select'),'JPN','country')
    await button('先看结果').click()
    await at('.factorResultsDot').first().waitFor()
    assert.deepEqual(await seen(),['macropulse.factor.seen.growth-jobs-1-JPN-1999-2024'])

    await page.goto(study)
    await at('.factorResultsDot').first().waitFor()
    const runs=requests.length
    await field.fill(note)
    await years.first().fill('1999')
    await years.first().blur() // Expose the mobile navigation after dismissing the keyboard.
    for(const method of ['close','escape','back']){
      await returnFromDesk(method)
      assert.equal(await field.inputValue(),note)
      assert.equal(await years.first().inputValue(),'1999')
      assert.equal(requests.length,runs)
    }
    await at('.sourceTools button.secondary').click()
    assert.equal(await page.evaluate(()=>window.copied),study)
    assert.ok(!await page.evaluate(s=>JSON.stringify([location.href,history.state,localStorage,sessionStorage]).includes(s),note))

    // Saving a first judgment reveals only its own run. An archive never recomputes it.
    await page.goto(study.replace('2023','2024')+'&write=1')
    await field.fill(note)
    assert.equal(await at('.factorResults').count(),0)
    await at('.factorFollow').click()
    await at('.factorResults').waitFor()
    const version=await page.evaluate(k=>JSON.parse(localStorage.getItem(k)).histories[0].original,historyKey)
    assert.equal(version.note.exposure,'first')
    assert.equal(version.run.id,'growth-jobs-1-USA-1992-2024')
    assert.deepEqual(await seen(),['JPN-1999-2024','USA-1992-2023','USA-1992-2024'].map(id=>'macropulse.factor.seen.growth-jobs-1-'+id))
    const beforeArchive=requests.length
    await page.goto(study.replace('2023','2024')+'&archive=1')
    await at('.factorArchive blockquote').waitFor()
    assert.equal(await at('.factorArchive blockquote').innerText(),note)
    assert.equal(requests.length,beforeArchive)

    await page.goto(guide+'policy=clean')
    await at('.policyEstimates').waitFor()
    await at('.policySpec summary').click()
    const beforePolicy=requests.length
    for(const method of ['close','escape','back']){
      await returnFromDesk(method)
      assert.equal(await at('.policySpec[open]').count(),1)
      assert.equal(requests.length,beforePolicy)
    }
    await page.goto(guide+'policy=clean&country=USA')
    await at('main [role=alert]').filter({hasText:'仅可选择内置合成面板'}).waitFor()
    assert.equal(requests.length,beforePolicy)

    await page.goto(guide+'topic=labor&country=CHN&draftYear=2023')
    await button('我先判断').click()
    await at('[name=judgment]').fill(note)
    const beforeSearch=requests.length
    await page.keyboard.press('Control+k')
    await at('dialog.search input').waitFor()
    await page.keyboard.press('Escape')
    await at('dialog.search').waitFor({state:'detached'})
    assert.equal(await at('[name=judgment]').inputValue(),note)
    assert.equal(await at('.jAdvice,.guideResult').count(),0)
    assert.equal(requests.length,beforeSearch)
    assert.deepEqual(errors,[])
    console.log(width,'factor drafts, write-first, history, policy and judgment overlays passed')
  }finally{await ctx.close()}
}

;(async()=>{
  const browser=await chromium.launch({channel:'chrome',headless:true,args:['--disable-background-networking']})
  try{for(const width of [1440,390])await check(browser,width)}finally{await browser.close()}
})().catch(error=>{console.error(error);process.exitCode=1})
